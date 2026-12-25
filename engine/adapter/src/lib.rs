//! The Adapter: a library with which a program in C++ uses the `SimMediator`.
//!
//! **If you write that program, read `include/xpired_adapter.h` and not this.** It describes the same four
//! functions for somebody who has never seen Rust, and every request with an example.
//! `docs/architecture.md#how-a-program-in-c-calls-her` says how the library gets into a game. A game in
//! Rust does not need the Adapter, and calls the [`SimMediator`] herself.
//!
//! # Why there is `unsafe` here
//!
//! The compiler checks what our own code does with memory. It cannot see the code in C++, so it has to
//! believe us what comes from there. `unsafe` marks the places where it does. No other package may have
//! any, and all of it is in this file. The rest of the Adapter is in `requests.rs`, and is ordinary code.
//!
//! What C++ gives us can be wrong in ways that we notice: a null pointer, or bytes that are no text. Each
//! of those is a [`Problem`]. It can also be wrong in ways that nobody can notice, such as a pointer to
//! memory that was given back already. The header forbids those.

mod requests;

use std::ffi::{CStr, CString, c_char};
use std::mem::MaybeUninit;
use std::panic::UnwindSafe;
use std::path::PathBuf;
use std::ptr;
use std::sync::{Mutex, MutexGuard};

use xpired_mediator::crash::catch;
use xpired_mediator::mediator::SimMediator;
use xpired_mediator::problem::Problem;

use crate::requests::{answer, carry_out, crashed, not_understood, refusal};

/// What a program in C++ holds on to: the [`SimMediator`], and what it takes to make a new one.
///
/// C++ sees only a pointer to it, and cannot look inside.
#[derive(Debug)]
pub struct XpiredAdapter {
    folder: PathBuf,
    build: String,
    /// She does one thing at a time, and a game may call from several threads. So a second call waits here
    /// until the first is done.
    mediator: Mutex<SimMediator>,
}

/// Several threads of a game share one Adapter. In Rust, the compiler checks for every type whether that is
/// allowed. It cannot see the threads of C++, so this line asks it.
const _: () = can_be_shared::<XpiredAdapter>();

const fn can_be_shared<Type>()
where
    Type: Send + Sync,
{
}

impl XpiredAdapter {
    fn new(folder: &str, build: &str) -> Self {
        Self {
            folder: folder.into(),
            build: build.to_owned(),
            mediator: Mutex::new(SimMediator::new(folder, build)),
        }
    }

    /// Wait until nobody else uses her.
    ///
    /// A `Mutex` is poisoned when a thread panics while it has the lock. Rust does that because what the
    /// lock protects may be half changed then: a battle in which half of an order has happened, for example.
    /// Nobody may play on with that, and it MUST NOT be saved over the last good save. So a new
    /// `SimMediator` takes the place of the old one. She has no open battle, and she never saves one
    /// when she goes. Her saves are on the disk, where the new one finds them.
    fn lock(&self) -> MutexGuard<'_, SimMediator> {
        self.mediator.lock().unwrap_or_else(|poisoned| {
            let mut mediator = poisoned.into_inner();
            *mediator = SimMediator::new(self.folder.clone(), self.build.clone());
            self.mediator.clear_poison();
            mediator
        })
    }
}

/// Make an Adapter, and put a pointer to it into `adapter`. The header says more.
///
/// # Safety
///
/// `folder` and `build` are null, or point to text that ends with a zero byte. `adapter` is null, or points to
/// where a pointer fits.
#[expect(unsafe_code, reason = "C++ calls this")]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn xpired_new(
    folder: *const c_char,
    build: *const c_char,
    adapter: *mut *mut XpiredAdapter,
) -> *mut c_char {
    reply(move || {
        // `MaybeUninit` says that what is there now can be anything, and that nobody reads it.
        // SAFETY: The caller promises that it is null, or that a pointer fits there.
        let place = unsafe { adapter.cast::<MaybeUninit<*mut XpiredAdapter>>().as_mut() };
        let place = place.ok_or_else(|| not_understood(&"`adapter` is a null pointer."))?;
        place.write(ptr::null_mut());
        // SAFETY: The caller promises it.
        let folder = unsafe { text("folder", folder) }?;
        // SAFETY: The caller promises it.
        let build = unsafe { text("build", build) }?;
        // `into_raw` leaves it in memory, until `xpired_free` takes it back.
        place.write(Box::into_raw(Box::new(XpiredAdapter::new(folder, build))));
        Ok(answer(()))
    })
}

/// Do what a request asks for. The header has all requests.
///
/// # Safety
///
/// `adapter` is null, or comes from [`xpired_new`] and has not been given to [`xpired_free`]. `request` is
/// null, or points to text that ends with a zero byte and that nobody changes during the call.
#[expect(unsafe_code, reason = "C++ calls this")]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn xpired_ask(
    adapter: *const XpiredAdapter,
    request: *const c_char,
) -> *mut c_char {
    reply(move || {
        // SAFETY: The caller promises that it is null or an Adapter that is still there. Several threads may
        // have it at the same time, because nobody can change it without the lock inside.
        let adapter = unsafe { adapter.as_ref() };
        let adapter = adapter.ok_or_else(|| not_understood(&"`adapter` is a null pointer."))?;
        // SAFETY: The caller promises it.
        let request = unsafe { text("request", request) }?;
        carry_out(&mut adapter.lock(), request)
    })
}

/// Take back a text that [`xpired_new`] or [`xpired_ask`] returned.
///
/// # Safety
///
/// `text` is null, or comes from one of those two, and nobody has given it back before.
#[expect(unsafe_code, reason = "C++ calls this")]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn xpired_free_text(text: *mut c_char) {
    if !text.is_null() {
        // SAFETY: The caller promises that it comes from `into_raw` in `reply`, and that this happens once.
        drop(unsafe { CString::from_raw(text) });
    }
}

/// Take back an Adapter. The open battle is closed, and is not saved once more.
///
/// # Safety
///
/// `adapter` is null, or comes from [`xpired_new`], and nobody uses it any more or has given it back before.
#[expect(unsafe_code, reason = "C++ calls this")]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn xpired_free(adapter: *mut XpiredAdapter) {
    // A panic must not get to C++ here either. There is nobody left to tell about it, and it was printed.
    catch(move || {
        if !adapter.is_null() {
            // SAFETY: The caller promises that it comes from `into_raw` in `xpired_new`, and that this
            // happens once, when no other thread uses it.
            drop(unsafe { Box::from_raw(adapter) });
        }
    })
    .unwrap_or_default();
}

/// Work out an answer, and turn it into text that C++ can read. Every answer to C++ goes through here.
///
/// When a panic leaves a function that C++ has called, Rust ends the whole program. So nothing here happens
/// outside of `catch`, apart from writing down what it caught.
fn reply<Work>(work: Work) -> *mut c_char
where
    Work: FnOnce() -> Result<String, Problem> + UnwindSafe,
{
    let done = catch(work).unwrap_or_else(|crash| Err(crashed(crash)));
    let text = done.unwrap_or_else(refusal);
    // Text ends with a zero byte in C++, so there cannot be one in the middle. JSON writes it as `\u0000`.
    // An `expect` would be outside of `catch` here. An empty text is no JSON, so the game would notice.
    CString::new(text).unwrap_or_default().into_raw()
}

/// Read text that C++ gave us, or say what is wrong with it. `name` is what the header calls it.
///
/// # Safety
///
/// `start` is null, or points to text that ends with a zero byte and that stays as it is until nobody uses
/// what this returns.
#[expect(unsafe_code, reason = "Only C++ knows how long its text is there")]
unsafe fn text<'text>(name: &str, start: *const c_char) -> Result<&'text str, Problem> {
    if start.is_null() {
        return Err(not_understood(&format!("`{name}` is a null pointer.")));
    }
    // SAFETY: It is not null, and the caller promises the rest.
    let bytes = unsafe { CStr::from_ptr(start) };
    let text = bytes.to_str();
    text.map_err(|error| not_understood(&format!("`{name}` is not UTF-8: {error}.")))
}

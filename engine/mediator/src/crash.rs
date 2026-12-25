//! Catches the panics of the sim engine.
//!
//! For what can go wrong in a usual way, such as an order that is not allowed, the sim engine returns
//! an error. A panic is something else: a mistake in our own code, which nobody could plan for.
//! `docs/adr/0007-rust-for-the-wave-2-engine.md#what-follows-for-our-code` says that it still MUST NOT
//! end the game.
//!
//! This is public only for the Adapter, the library with which a program in C++ calls the
//! `SimMediator`. The Adapter catches the panics of her own code and of its own. **A game in Rust does
//! not need any of this.** She catches the panics of the sim engine by herself.

use std::any::Any;
use std::backtrace::Backtrace;
use std::cell::Cell;
use std::panic::{PanicHookInfo, UnwindSafe, catch_unwind, set_hook, take_hook};
use std::sync::Once;
use std::thread;

use crate::log::CodeLocation;

#[cfg(panic = "abort")]
compile_error!("A panic of the sim engine has to be caught, so it must not end the program.");

/// Our own code made a mistake and stopped.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Crash {
    /// What it said.
    pub message: String,
    /// Is `None` when nothing panicked, or when another panic hook has taken the place of ours.
    pub location: Option<CodeLocation>,
}

thread_local! {
    /// Whether this thread is inside of `catch`.
    static IS_CATCHING: Cell<bool> = const { Cell::new(false) };
    /// Where the last panic inside of `catch` was, until `catch` takes it.
    static LOCATION: Cell<Option<CodeLocation>> = const { Cell::new(None) };
}

static HOOK: Once = Once::new();

/// Do some work, and return an error if it panics.
///
/// The work can call `catch` itself. A panic goes to the innermost one around it.
///
/// A panic ends one function after the other and drops what each of them owns, until the thread
/// ends. `catch_unwind` stops that here. So a mistake in the sim engine costs one battle, and the
/// game goes on.
///
/// What the work was changing at that moment may be half changed. That is what the bound
/// `UnwindSafe` is about: the compiler refuses work that borrows something as `&mut`, because the
/// half changed thing would still be there after the panic. Work that owns what it changes is fine,
/// because all of that is gone. `OpenBattle::ask` shows how to do that with a battle.
///
/// When `catch_unwind` returns, the functions that led to the panic have ended, and nobody can find
/// out any more which they were. Only a panic hook runs before that, so `add_hook` adds one.
///
/// # Errors
///
/// A [`Crash`] when the work panicked.
pub fn catch<Answer, Work>(work: Work) -> Result<Answer, Crash>
where
    Work: FnOnce() -> Answer + UnwindSafe,
{
    // Nobody may change the hook while a thread panics, and trying it would end the program. That
    // could happen when a game calls the `SimMediator` in a `drop`.
    if !thread::panicking() {
        HOOK.call_once(add_hook);
    }
    // When this `catch` is inside another one, that one still has to notice what panics later.
    let is_inside = IS_CATCHING.replace(true);
    let done = catch_unwind(work);
    IS_CATCHING.set(is_inside);
    done.map_err(|said| Crash {
        message: message_in(&*said),
        location: LOCATION.take(),
    })
}

/// Write down where a panic is, if it is one that `catch` will catch.
///
/// A panic hook is a function that Rust calls at the start of every panic. The whole program has only
/// one, and it belongs to the game and not to us. So ours calls the one that was there before, for
/// every panic, and the game notices no difference.
fn add_hook() {
    let before = take_hook();
    set_hook(Box::new(move |info| {
        if IS_CATCHING.get() {
            LOCATION.set(location_of(info));
        }
        before(info);
    }));
}

fn location_of(info: &PanicHookInfo<'_>) -> Option<CodeLocation> {
    let location = info.location()?;
    Some(CodeLocation {
        file: location.file().to_owned(),
        line: location.line(),
        // `capture` would do nothing unless somebody has set `RUST_BACKTRACE`, and no player has.
        backtrace: Backtrace::force_capture().to_string(),
    })
}

/// Find the text in what a panic left behind.
///
/// That can be a value of any type, so its type is only known while the program runs. `panic!`
/// leaves a `&str` for a fixed text, and a `String` when a value was put into the text.
fn message_in(said: &(dyn Any + Send)) -> String {
    let text = said.downcast_ref::<&str>().copied();
    let text = text.or_else(|| said.downcast_ref::<String>().map(String::as_str));
    text.unwrap_or("The code did not say why.").to_owned()
}

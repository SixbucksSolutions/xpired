//! What `catch` writes down about a panic, and what it does with the panic hook of the program.
//!
//! A program has only one panic hook. So this is a program of its own with a single test, and no
//! other test can get in its way.

use std::cell::Cell;
use std::panic::{catch_unwind, resume_unwind, set_hook};

use xpired_mediator::crash::{Crash, catch};

thread_local! {
    /// How many panics the hook of this program was told about.
    static HEARD: Cell<u32> = const { Cell::new(0) };
}

#[expect(clippy::panic, reason = "This is about panics")]
fn stumble() {
    panic!("This is on purpose.");
}

/// Asks for something when it is dropped, as a game may do that saves at its end.
struct Asks;

impl Drop for Asks {
    fn drop(&mut self) {
        assert!(catch(|| ()).is_ok(), "Nothing panics in here.");
    }
}

fn crash_of(work: fn()) -> Option<Crash> {
    catch(work).err()
}

#[test]
fn a_program_keeps_its_own_panic_hook() {
    let hook = || set_hook(Box::new(|_| HEARD.set(HEARD.get() + 1)));
    hook();
    // The very first call can come while the program is panicking already. Nobody may change the hook
    // then, and a second panic would end the program.
    let while_panicking = catch_unwind(|| {
        let _asks = Asks;
        stumble();
    });
    assert!(while_panicking.is_err(), "It panics.");
    HEARD.set(0);

    let first = crash_of(stumble);
    assert_eq!(
        HEARD.get(),
        1,
        "The hook from before still hears of a crash."
    );
    let location = first.and_then(|crash| crash.location);
    let location = location.map_or_default(|location| location.file);
    assert!(location.ends_with("panic_hook.rs"), "{location}");

    // The Adapter catches around everything, and the `SimMediator` inside of that around the sim engine.
    // What panics after her `catch` has ended still has its location.
    let outer = catch(|| {
        let inner = crash_of(stumble).and_then(|crash| crash.location);
        assert!(inner.is_some(), "The inner one gets its own.");
        stumble();
    });
    let outer = outer.err().and_then(|crash| crash.location);
    assert!(outer.is_some(), "The outer one gets one too.");
    assert_eq!(HEARD.replace(1), 3, "The hook hears of both.");

    // A panic somewhere else in the program is none of our business.
    assert!(catch_unwind(stumble).is_err(), "It panics.");
    assert_eq!(HEARD.get(), 2, "The hook hears of every other panic.");
    // `resume_unwind` calls no hook. So nobody knows where this one was, and it MUST NOT get the
    // location of the panic before it.
    let silent = crash_of(|| resume_unwind(Box::new("This was silent.")));
    let silent = silent.map(|crash| (crash.message, crash.location));
    assert_eq!(
        silent,
        Some(("This was silent.".to_owned(), None)),
        "Silent"
    );

    // A hook that comes later and does not call the one before it takes ours away. The panic is
    // caught all the same, and only its location is missing.
    hook();
    let last = crash_of(stumble).map(|crash| (crash.message, crash.location));
    let expected = ("This is on purpose.".to_owned(), None);
    assert_eq!(last, Some(expected), "Without our hook");
    assert_eq!(HEARD.get(), 3, "The new hook hears of it.");
}

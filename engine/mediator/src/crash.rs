//! Catches the panics of the sim engine.

use std::any::Any;
use std::error::Error;
use std::fmt;
use std::panic::{UnwindSafe, catch_unwind};

#[cfg(panic = "abort")]
compile_error!("A panic of the sim engine has to be caught, so it must not end the program.");

/// The sim engine made a mistake and stopped. This is what it said.
#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct Crash(pub String);

impl fmt::Display for Crash {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl Error for Crash {}

/// Do some work, and return an error if it panics.
///
/// A panic ends one function after the other and drops what each of them owns, until the thread
/// ends. `catch_unwind` stops that here. So a mistake in the sim engine costs one battle, and the
/// game goes on.
///
/// What the work was changing at that moment may be half changed. That is what the bound
/// `UnwindSafe` is about: the compiler refuses work that borrows something as `&mut`, because the
/// half changed thing would still be there after the panic. Work that owns what it changes is fine,
/// because all of that is gone. `OpenBattle::ask` shows how to do that with a battle.
pub(crate) fn catch<Answer, Work>(work: Work) -> Result<Answer, Crash>
where
    Work: FnOnce() -> Answer + UnwindSafe,
{
    catch_unwind(work).map_err(|said| Crash(message_in(&*said)))
}

/// Find the text in what a panic left behind.
///
/// That can be a value of any type, so its type is only known while the program runs. `panic!`
/// leaves a `&str` for a fixed text, and a `String` when a value was put into the text.
fn message_in(said: &(dyn Any + Send)) -> String {
    let text = said.downcast_ref::<&str>().copied();
    let text = text.or_else(|| said.downcast_ref::<String>().map(String::as_str));
    text.unwrap_or("The sim engine did not say why.").to_owned()
}

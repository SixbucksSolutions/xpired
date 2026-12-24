//! Catches the panics of the sim engine.

use std::any::Any;
use std::error::Error;
use std::fmt;
use std::panic::{UnwindSafe, catch_unwind};

#[cfg(panic = "abort")]
compile_error!("A panic of the sim engine has to be caught, so it must not end the program.");

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct Crash(pub String);

impl fmt::Display for Crash {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl Error for Crash {}

pub(crate) fn catch<Answer, Work>(work: Work) -> Result<Answer, Crash>
where
    Work: FnOnce() -> Answer + UnwindSafe,
{
    catch_unwind(work).map_err(|said| Crash(message_in(&*said)))
}

fn message_in(said: &(dyn Any + Send)) -> String {
    let text = said.downcast_ref::<&str>().copied();
    let text = text.or_else(|| said.downcast_ref::<String>().map(String::as_str));
    text.unwrap_or("The sim engine did not say why.").to_owned()
}

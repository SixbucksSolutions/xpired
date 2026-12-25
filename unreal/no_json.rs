//! A library that can take the place of the one with the `SimMediator`, and never answers in JSON.
//!
//! The real one always does, so screen.py uses this to see what the player reads if it ever does not.
//! `engine/adapter/include/xpired_adapter.h` describes these four functions.

use std::ffi::{c_char, c_void};
use std::ptr::null_mut;

#[unsafe(no_mangle)]
pub extern "C" fn xpired_new(
    _saves: *const c_char,
    _build: *const c_char,
    adapter: *mut *mut c_void,
) -> *mut c_char {
    // The game only gives it back, and never looks at what is there.
    unsafe { *adapter = adapter.cast() };
    null_mut()
}

#[unsafe(no_mangle)]
pub extern "C" fn xpired_ask(_adapter: *const c_void, _request: *const c_char) -> *mut c_char {
    // The game only reads it.
    c"This is not in JSON.".as_ptr().cast_mut()
}

#[unsafe(no_mangle)]
pub extern "C" fn xpired_free_text(_text: *mut c_char) {}

#[unsafe(no_mangle)]
pub extern "C" fn xpired_free(_adapter: *mut c_void) {}

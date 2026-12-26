//! A library that can take the place of the one with the `SimMediator`, for what the real one hardly ever does.
//!
//! It answers `load` with two notices at once, and everything else with something that is no JSON. So screen.py
//! can see what the player reads then.
//! `engine/adapter/include/xpired_adapter.h` describes these four functions.

use std::ffi::{CStr, c_char, c_void};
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
pub extern "C" fn xpired_ask(_adapter: *const c_void, request: *const c_char) -> *mut c_char {
    let request = unsafe { CStr::from_ptr(request) }.to_bytes();
    let answer = if request.windows(6).any(|part| part == br#""load""#) {
        cr#"{"answer":{"battle_id":"1","is_over":false,"notices":["One.","Two."]}}"#
    } else {
        c"This is not in JSON."
    };
    // The game only reads it.
    answer.as_ptr().cast_mut()
}

#[unsafe(no_mangle)]
pub extern "C" fn xpired_free_text(_text: *mut c_char) {}

#[unsafe(no_mangle)]
pub extern "C" fn xpired_free(_adapter: *mut c_void) {}

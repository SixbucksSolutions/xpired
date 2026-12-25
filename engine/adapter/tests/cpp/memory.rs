//! What is in the finished library, and whether anybody would notice a mistake with memory.

use std::env;
use std::fs;

use crate::Tested;
#[cfg(target_os = "linux")]
use crate::folder::Folder;
#[cfg(target_os = "linux")]
use crate::game::for_tests;
use crate::game::{PACKAGE, finished};

/// All other tests rely on this: when the program in C++ forgets to give a text back, it does not end well.
/// `AddressSanitizer` looks for that on Linux only.
#[cfg(target_os = "linux")]
#[test]
fn a_text_that_nobody_gives_back_is_noticed() -> Tested {
    let folder = Folder::new();
    let done = for_tests()?.command("forget", &folder)?.output()?;
    let errors = String::from_utf8_lossy(&done.stderr);
    assert!(!done.status.success(), "Nobody noticed it.");
    assert!(errors.contains("LeakSanitizer"), "{errors}");
    assert!(errors.contains("in 1 allocation(s)"), "Only one: {errors}");
    Ok(())
}

fn has(bytes: &[u8], text: &[u8]) -> bool {
    bytes.windows(text.len()).any(|part| part == text)
}

/// Cargo reads `debug` and `trim-paths` only in `engine/Cargo.toml`, and does not say so when a package has
/// them in vain. So this looks at what came out.
#[test]
fn a_finished_library_has_its_lines_and_not_who_built_it() -> Tested {
    let library = finished()?;
    let itself = fs::read(library.itself()?)?;
    // On Windows, the lines are in a file of their own.
    let lines = if cfg!(windows) {
        fs::read(library.file(".pdb")?)?
    } else {
        itself.clone()
    };
    // The text of a panic has the name of a file too, with its folder and without a zero byte in front. A
    // name that stands alone is from the table of lines.
    let name: &[u8] = if cfg!(windows) {
        b"open_battle.rs"
    } else {
        b"\0open_battle.rs\0"
    };
    assert!(has(&lines, name), "It has no lines.");
    let home = env::home_dir().ok_or("There is no home folder.")?;
    for private in [PACKAGE, &home.to_string_lossy()] {
        assert!(!has(&itself, private.as_bytes()), "{private}");
    }
    Ok(())
}

//! A folder for the battles of one test.

use std::env::temp_dir;
use std::fs;
use std::path::{Path, PathBuf};

use uuid::Uuid;

/// A folder that does not exist yet, and that is gone after the test.
pub(crate) struct Folder(PathBuf);

impl Folder {
    pub(crate) fn new() -> Self {
        Self(temp_dir().join(format!("xpired-test-{}", Uuid::new_v4())))
    }

    pub(crate) fn path(&self) -> &Path {
        &self.0
    }

    /// Name a file in the folder of a battle.
    pub(crate) fn file(&self, id: Uuid, name: &str) -> PathBuf {
        self.0.join(id.to_string()).join(name)
    }
}

impl Drop for Folder {
    fn drop(&mut self) {
        // It does not matter if some test never made the folder.
        fs::remove_dir_all(&self.0).unwrap_or_default();
    }
}

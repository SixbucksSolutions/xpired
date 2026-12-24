//! Every change to a save is noticed, and the problem names the part that is wrong.
//!
//! Most tests change a save twice: once only that, and once with a new `file_checksum`, as somebody
//! would do who knows how it is made. Then only some changes to the label go unnoticed, because no
//! battle depends on it.

use std::error::Error;
use std::fs;
use std::io;

use serde_json::{Value, json};
use uuid::Uuid;
use xpired_engine::events::Order;
use xpired_mediator::checksum::Checksum;
use xpired_mediator::mediator::SimMediator;
use xpired_mediator::players::person_against_bot;
use xpired_mediator::problem::{Problem, ProblemKind};
use xpired_mediator::save_file::FORMAT;

use crate::Tested;
use crate::folder::Folder;
use crate::helpers::{BREAK_THE_HUT, SOLDIERS, doomed_hut, kind_of, mediator, read_save};

struct Case {
    folder: Folder,
    mediator: SimMediator,
    id: Uuid,
    /// The lines of the right save, without their ends.
    lines: Vec<String>,
}

// The numbers of the lines in a save, counted from 0. Line 0 is the format.
const LABEL: usize = 1;
const SETUP: usize = 2;
const FIRST_ORDER: usize = 3;

impl Case {
    fn new() -> Result<Self, Box<dyn Error>> {
        let folder = Folder::new();
        let mut mediator = mediator(&folder);
        let id = mediator
            .start_from(doomed_hut(), person_against_bot())?
            .battle_id;
        for order in [
            Order::Overwatch { unit: 1 },
            Order::EndTurn {},
            BREAK_THE_HUT,
        ] {
            mediator.order(id, SOLDIERS, order)?;
        }
        let lines = read_save(&folder, id).lines().map(str::to_owned).collect();
        Ok(Self {
            folder,
            mediator,
            id,
            lines,
        })
    }

    /// Return what is wrong with a save, or None if it can be loaded.
    fn blame<Bytes>(&mut self, save: Bytes) -> io::Result<Option<ProblemKind>>
    where
        Bytes: AsRef<[u8]>,
    {
        fs::write(self.folder.file(self.id, "save.jsonl"), save)?;
        let checked = kind_of(self.mediator.check(self.id));
        let loaded = kind_of(self.mediator.load(self.id, person_against_bot(), None));
        assert_eq!(
            checked, loaded,
            "To check and to load ask the same questions."
        );
        Ok(checked)
    }

    /// Change the lines without the last one, and return what is wrong before and after somebody
    /// makes a new `file_checksum`.
    fn change(
        &mut self,
        change: impl FnOnce(&mut Vec<String>),
    ) -> io::Result<[Option<ProblemKind>; 2]> {
        let mut lines = self.lines.clone();
        let old = lines.pop().unwrap_or_default();
        change(&mut lines);
        let above = joined(&lines, "\n");
        let before = self.blame(format!("{above}{old}\n"))?;
        Ok([before, self.blame(sealed(&above))?])
    }

    fn change_json(
        &mut self,
        line: usize,
        change: impl FnOnce(&mut Value),
    ) -> Result<[Option<ProblemKind>; 2], Box<dyn Error>> {
        let mut json = serde_json::from_str(&self.lines[line])?;
        change(&mut json);
        Ok(self.change(|lines| lines[line] = json.to_string())?)
    }
}

fn joined(lines: &[String], end: &str) -> String {
    lines.iter().flat_map(|line| [line, end]).collect()
}

/// Add the last line of a save, with the right checksum of the lines above it.
pub(crate) fn sealed(above: &str) -> String {
    let checksum = json!({"file_checksum": Checksum::of(above.as_bytes())});
    format!("{above}{checksum}\n")
}

/// The file is to blame first, and this kind of problem comes up with a new `file_checksum`.
const fn then(kind: ProblemKind) -> [Option<ProblemKind>; 2] {
    [Some(ProblemKind::File), Some(kind)]
}

/// List every place in some JSON, in the way that `Value::pointer` finds it again, such as
/// `/map/tiles/0`. `leaves` gets the single values and the empty lists, and `objects` whatever has
/// names in it.
fn places(json: &Value, at: &str, leaves: &mut Vec<String>, objects: &mut Vec<String>) {
    match json {
        Value::Object(fields) => {
            objects.push(at.to_owned());
            for (name, value) in fields {
                places(value, &format!("{at}/{name}"), leaves, objects);
            }
        }
        Value::Array(items) if !items.is_empty() => {
            for (number, value) in items.iter().enumerate() {
                places(value, &format!("{at}/{number}"), leaves, objects);
            }
        }
        Value::Array(_) | Value::Null | Value::Bool(_) | Value::Number(_) | Value::String(_) => {
            leaves.push(at.to_owned());
        }
    }
}

/// Return another value of the same kind. A list of one tile takes the place of an empty list or of
/// nothing.
fn other(value: &Value) -> Value {
    match value {
        Value::Bool(is_true) => json!(!is_true),
        Value::Number(number) => json!(number.as_i64().unwrap_or_default() + 1),
        // The seed has to stay a seed. Otherwise this would show only that it cannot be read, and not
        // that another one is noticed.
        Value::String(text) if text.parse::<u32>().is_ok() => json!(format!("{text}1")),
        // A letter of the map has to stay one letter, or it could not be read.
        Value::String(text) if text.chars().count() == 1 => json!("?"),
        Value::String(text) => json!(format!("{text}s")),
        Value::Null | Value::Array(_) | Value::Object(_) => json!([[1, 1, 0]]),
    }
}

#[test]
fn the_right_save_can_be_loaded() -> Tested {
    let mut case = Case::new()?;
    // If a right save had a problem too, the other tests here would show nothing.
    assert_eq!(case.change(|_| {})?, [None, None]);
    assert!(case.lines.len() > FIRST_ORDER + 5);
    Ok(())
}

#[test]
fn every_byte_counts() -> Tested {
    let case = Case::new()?;
    let save = joined(&case.lines, "\n").into_bytes();
    let last_line = joined(&case.lines[..case.lines.len() - 1], "\n").len();
    for place in 0..save.len() {
        // The checksum notices whatever happens to the bytes that it covers, so one other value is
        // enough for each of those. It does not cover the last line. There, this tries eight: one
        // of them turns a small letter into a capital.
        let bits = if place < last_line { 0..1 } else { 0..8 };
        for bit in bits {
            let mut changed = save.clone();
            changed[place] ^= 1 << bit;
            fs::write(case.folder.file(case.id, "save.jsonl"), changed)?;
            let blamed = kind_of(case.mediator.check(case.id));
            assert_eq!(blamed, Some(ProblemKind::File), "Byte {place}, bit {bit}");
        }
    }
    Ok(())
}

#[test]
fn every_field_of_the_setup_counts() -> Tested {
    let mut case = Case::new()?;
    let setup = serde_json::from_str(&case.lines[SETUP])?;
    let (mut leaves, mut objects) = (Vec::new(), Vec::new());
    places(&setup, "", &mut leaves, &mut objects);
    let late = [
        ProblemKind::Setup,
        ProblemKind::Replay,
        ProblemKind::ReplayChecksum,
    ];
    let mut seen = Vec::new();
    for leaf in leaves {
        // There are 144 tiles that are all alike, and then four of a roof. The first and the last
        // are enough.
        let tile = leaf.strip_prefix("/battle_setup/map/tiles/");
        if tile.is_some_and(|tile| !tile.starts_with("0/") && !tile.starts_with("147/")) {
            continue;
        }
        let [before, after] = case.change_json(SETUP, |json| {
            if let Some(value) = json.pointer_mut(&leaf) {
                *value = other(value);
            }
        })?;
        assert_eq!(before, Some(ProblemKind::File), "{leaf}");
        let after = after.ok_or_else(|| format!("Nobody noticed {leaf}"))?;
        assert!(late.contains(&after), "{leaf}: {after:?}");
        seen.push(after);
    }
    assert!(late.iter().all(|kind| seen.contains(kind)), "{seen:?}");
    for object in objects {
        let result = case.change_json(SETUP, |json| {
            if let Some(Value::Object(fields)) = json.pointer_mut(&object) {
                fields.insert("more".to_owned(), json!(1));
            }
        })?;
        assert_eq!(result, then(ProblemKind::Setup), "{object}");
    }
    Ok(())
}

#[test]
fn every_order_counts() -> Tested {
    let mut case = Case::new()?;
    // The last two lines are the checksums. Before them, there is one line for each order, also for
    // those of the bot.
    for line in FIRST_ORDER..case.lines.len() - 2 {
        // Nobody has the ID 9.
        let not_allowed = json!({"order": {"type": "overwatch", "unit": 9}});
        let result = case.change_json(line, |json| *json = not_allowed)?;
        assert_eq!(result, then(ProblemKind::Replay), "Line {line}");
        let result = case.change_json(line, |json| json["order"]["more"] = json!(1))?;
        assert_eq!(result, then(ProblemKind::Replay), "Line {line}");
        let result = case.change_json(line, |json| json["more"] = json!(1))?;
        assert_eq!(result, then(ProblemKind::Replay), "Line {line}");
    }
    // This is allowed, but nobody did it. So only the checksum of the events can notice.
    let other = json!({"order": {"type": "end_turn"}});
    let result = case.change(|lines| {
        let end = lines.len() - 1;
        lines.insert(end, other.to_string());
    })?;
    assert_eq!(result, then(ProblemKind::ReplayChecksum));
    // The last order is missing.
    let result = case.change(|lines| {
        lines.remove(lines.len() - 2);
    })?;
    assert_eq!(result, then(ProblemKind::ReplayChecksum));
    Ok(())
}

#[test]
fn no_battle_depends_on_its_label() -> Tested {
    let mut case = Case::new()?;
    let load = |case: &mut Case| {
        let opened = case.mediator.load(case.id, person_against_bot(), None)?;
        let update = case.mediator.update(case.id, SOLDIERS, 0)?;
        Ok::<_, Problem>((opened, update))
    };
    let right = load(&mut case)?;
    for (field, value) in [
        ("turn", json!(9)),
        ("is_over", json!(true)),
        ("winner", json!("aliens")),
        ("saved_at", json!(5)),
    ] {
        let result = case.change_json(LABEL, |json| json["label"][field] = value)?;
        assert_eq!(result, [Some(ProblemKind::File), None], "{field}");
        // The changed save is still there, and the battle in it is the same.
        assert_eq!(load(&mut case)?, right, "{field}");
    }
    for (field, value) in [
        ("more", json!(1)),
        ("turn", json!("9")),
        ("winner", json!("nobody")),
        ("battle_id", json!(5)),
        ("battle_id", json!(Uuid::new_v4())),
    ] {
        let result = case.change_json(LABEL, |json| json["label"][field] = value)?;
        assert_eq!(result, then(ProblemKind::File), "{field}");
    }
    Ok(())
}

#[test]
fn only_a_random_id_names_a_battle() -> Tested {
    let case = Case::new()?;
    let copy_to = |id: Uuid| -> io::Result<Option<ProblemKind>> {
        let path = case.folder.file(id, "save.jsonl");
        if let Some(folder) = path.parent() {
            fs::create_dir_all(folder)?;
        }
        let above = joined(&case.lines[..case.lines.len() - 1], "\n");
        let above = above.replace(&case.id.to_string(), &id.to_string());
        fs::write(path, sealed(&above))?;
        Ok(kind_of(case.mediator.check(id)))
    };
    assert_eq!(copy_to(Uuid::new_v4())?, None);
    // This is a UUID of version 7. It has the time in it, and a random one is of version 4.
    let other = Uuid::from_u128(0x0193_6f3e_7b1c_7000_8000_0000_0000_0000);
    assert_eq!(copy_to(other)?, Some(ProblemKind::File));
    Ok(())
}

#[test]
fn the_layout_counts() -> Tested {
    let mut case = Case::new()?;
    // Whatever takes the place of the setup or of an order is judged as one.
    let missing = [
        (0, ProblemKind::File),
        (LABEL, ProblemKind::File),
        (SETUP, ProblemKind::Setup),
        // Without the end of the turn, it is not the turn of whoever comes next.
        (FIRST_ORDER + 1, ProblemKind::Replay),
    ];
    for (line, kind) in missing {
        let result = case.change(|lines| {
            lines.remove(line);
        })?;
        assert_eq!(result, then(kind), "Without line {line}");
    }
    let checksum = case.lines.len() - 2;
    let result = case.change(|lines| {
        lines.remove(checksum);
    })?;
    assert_eq!(result, then(ProblemKind::File));
    let swapped = [
        ProblemKind::File,
        ProblemKind::File,
        ProblemKind::Setup,
        ProblemKind::Replay,
    ];
    for (line, kind) in swapped.into_iter().enumerate() {
        let result = case.change(|lines| lines.swap(line, line + 1))?;
        assert_eq!(result, then(kind), "Line {line} after the next");
    }
    let result = case.change(|lines| lines.insert(FIRST_ORDER, String::new()))?;
    assert_eq!(result, then(ProblemKind::Replay));
    Ok(())
}

#[test]
fn only_a_whole_file_with_the_right_ends_of_lines_is_accepted() -> Tested {
    let mut case = Case::new()?;
    let save = joined(&case.lines, "\n");
    let start = save.get(..save.len() / 2).unwrap_or_default();
    let above = joined(&case.lines[..case.lines.len() - 1], "\r\n");
    let broken = [
        String::new(),
        "\n".to_owned(),
        start.to_owned(),
        joined(&case.lines[..5], "\n"),
        save.trim_end().to_owned(),
        format!("{save}\n"),
        format!("{save}{save}"),
        format!("\u{feff}{save}"),
        save.replace('\n', "\r\n"),
        format!("{}\r\n", save.trim_end()),
        format!(" {save}"),
        format!("{} \n", save.trim_end()),
        sealed(&above),
        sealed(""),
    ];
    for text in broken {
        assert_eq!(case.blame(&text)?, Some(ProblemKind::File), "{text:.40}");
    }
    assert_eq!(case.blame([0xff, 0xfe, b'\n'])?, Some(ProblemKind::File));
    Ok(())
}

#[test]
fn every_other_algorithm_is_refused() -> Tested {
    let mut case = Case::new()?;
    let checksum = case.lines.len() - 2;
    for name in ["sha3-256", "sha2-512", "sha256", "SHA2-256", "md5", ""] {
        let rename = |line: &mut String| *line = line.replace("sha2-256", name);
        let result = case.change(|lines| rename(&mut lines[checksum]))?;
        assert_eq!(result, then(ProblemKind::File), "{name}");
        let mut lines = case.lines.clone();
        rename(&mut lines[checksum + 1]);
        let blamed = case.blame(joined(&lines, "\n"))?;
        assert_eq!(blamed, Some(ProblemKind::File), "{name}");
    }
    // This one has the right algorithm, and is the checksum of something else.
    let wrong = json!({"replay_checksum": Checksum::of(b"")}).to_string();
    let result = case.change(|lines| lines[checksum] = wrong)?;
    assert_eq!(result, then(ProblemKind::ReplayChecksum));
    Ok(())
}

#[test]
fn another_format_is_named_before_anything_else_is_read() -> Tested {
    let mut case = Case::new()?;
    for (format, word) in [(FORMAT - 1, "older"), (FORMAT + 1, "newer")] {
        let result = case.change(|lines| {
            *lines = vec![
                json!({ "format": format }).to_string(),
                "{\"something\":\"else\"}".to_owned(),
            ];
        })?;
        assert_eq!(result, then(ProblemKind::Format));
        let problem = case.mediator.check(case.id).err();
        let message = problem.map_or_default(|problem| problem.message);
        assert!(message.contains(word), "{message}");
    }
    Ok(())
}

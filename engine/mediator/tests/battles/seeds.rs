use std::error::Error;
use std::fs;

use serde::Serialize;
use serde_json::Value;
use uuid::Uuid;
use xpired_engine::events::{Order, TeamId};
use xpired_engine::seed::Seed;
use xpired_engine::seeded_random::{Purpose, SeededRandom};
use xpired_mediator::players::{Players, only_bots, person_against_bot};
use xpired_mediator::problem::{Problem, ProblemKind};

use crate::Tested;
use crate::changed_saves::sealed;
use crate::folder::Folder;
use crate::helpers::{SOLDIERS, events_of, kind_of, mediator, play_on, read_save};

/// The digits of this one cannot be in an answer by accident.
const SMALL: u32 = 3_141_592_653;
/// This one has all 256 bits.
const LARGE: [u8; 32] = *b"Nobody who plays may know this.\xFF";

/// Look for a seed in decimal digits, and in hexadecimal ones from both ends.
fn shows(seed: Seed, bytes: &[u8], text: &str) -> bool {
    let text = text.to_lowercase();
    let hex = |byte: &u8| format!("{byte:02x}");
    let up: String = bytes.iter().map(hex).collect();
    let down: String = bytes.iter().rev().map(hex).collect();
    let written = [seed.to_string(), up, down];
    written.iter().any(|seed| text.contains(seed))
}

/// Everything that a person was told, as one long text.
#[derive(Default)]
struct Told(String);

impl Told {
    fn add<Answer>(&mut self, answer: &Answer) -> Result<(), serde_json::Error>
    where
        Answer: Serialize,
    {
        self.0.push_str(&serde_json::to_string(answer)?);
        self.0.push('\n');
        Ok(())
    }

    fn add_problem<Answer>(&mut self, answer: Result<Answer, Problem>) -> Tested {
        let problem = answer.err().ok_or("This has to be refused.")?;
        Ok(self.add(&problem)?)
    }
}

#[test]
fn nobody_who_plays_is_told_the_seed() -> Tested {
    play_and_look_for(Seed::from(SMALL), &[0x4D, 0xE6, 0x40, 0xBB])?;
    play_and_look_for(Seed::from(LARGE), &LARGE)
}

fn play_and_look_for(seed: Seed, bytes: &[u8]) -> Result<(), Box<dyn Error>> {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let mut told = Told::default();
    let opened = mediator.start(seed, person_against_bot())?;
    told.add(&opened)?;
    let id = opened.battle_id;
    told.add(&mediator.start_again(id, person_against_bot())?)?;
    told.add(&mediator.load(id, person_against_bot(), None)?)?;
    // The save has the seed. So this shows that it would be found if an answer had it too.
    assert!(shows(seed, bytes, &read_save(&folder, id)), "{seed}");

    let mut dice = SeededRandom::new(Seed::from(1), Purpose::Map);
    let (mut orders, mut throws, mut is_over) = (0_u32, 0, false);
    while !is_over {
        for update in play_on(&mut mediator, &mut dice, id, 1)? {
            is_over = update.is_over;
            for choice in &update.choices {
                if let Some(&at) = choice.throws.first() {
                    let blast = mediator.preview(id, SOLDIERS, choice.unit, at);
                    // The first of the two updates is from before the order, so its throws may not
                    // be possible any more.
                    if let Ok(blast) = blast {
                        told.add(&blast)?;
                        throws += 1;
                    }
                }
            }
            told.add(&update)?;
        }
        told.add_problem(mediator.order(id, SOLDIERS, Order::Overwatch { unit: 9 }))?;
        told.add(&mediator.saves()?)?;
        orders += 1;
        // To load a battle after every order would take long.
        if orders % 10 == 1 {
            told.add(&mediator.check(id)?)?;
            told.add(&mediator.load(id, person_against_bot(), None)?)?;
        }
    }
    assert!(throws > 0, "Nobody could throw anything.");
    told.add_problem(mediator.update(id, TeamId::Aliens, 0))?;
    told.add_problem(mediator.load(id, person_against_bot(), Some(10_000)))?;
    told.add_problem(mediator.load(Uuid::new_v4(), person_against_bot(), None))?;
    told.add_problem(mediator.start_again(Uuid::new_v4(), person_against_bot()))?;
    told.add_problem(mediator.start_again(id, Players::new()))?;
    assert!(!shows(seed, bytes, &told.0), "Somebody was told {seed}.");
    // The log is not for a player who still plays, and even so the seed MUST NOT be in it.
    let log = fs::read_to_string(folder.file(id, "log.jsonl"))?;
    assert!(!shows(seed, bytes, &log), "The log has {seed}.");
    Ok(())
}

/// A save that somebody wrote by hand can have its seed in a wrong way. The error of the JSON library
/// would repeat what it found there, and that can still be the seed.
#[test]
fn no_error_repeats_what_is_in_the_place_of_the_seed() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let id = mediator
        .start(Seed::from(SMALL), person_against_bot())?
        .battle_id;
    let save = read_save(&folder, id);
    let (above, _) = save.split_once("{\"file_checksum\"").ok_or("No checksum")?;
    let right = format!("\"seed\":\"{SMALL}\"");
    assert_eq!(above.matches(&right).count(), 1);
    let many = SMALL.to_string().repeat(7);
    for wrong in [
        format!("{SMALL}"),
        format!("-{SMALL}"),
        format!("{SMALL}.5"),
        many.clone(),
        format!("\"{many}{many}\""),
        format!("\"0{SMALL}\""),
        format!("\"{SMALL} \""),
        format!("\"{SMALL}"),
        format!("[{SMALL}]"),
        format!("[\"{SMALL}\"]"),
        format!("{{\"{SMALL}\":{SMALL}}}"),
    ] {
        let changed = above.replace(&right, &format!("\"seed\":{wrong}"));
        fs::write(folder.file(id, "save.jsonl"), sealed(&changed))?;
        let mut told = Told::default();
        for problem in [
            mediator.check(id).err(),
            mediator.load(id, person_against_bot(), None).err(),
            mediator.start_again(id, person_against_bot()).err(),
        ] {
            let problem = problem.ok_or_else(|| format!("This is no seed: {wrong}"))?;
            assert_eq!(problem.kind, ProblemKind::Setup, "{wrong}");
            told.add(&problem)?;
        }
        let log = fs::read_to_string(folder.file(id, "log.jsonl"))?;
        assert!(log.contains("{\"failed\""));
        // A long number can come back rounded, as in 3.14159e69.
        let text = format!("{}{log}", told.0).replace('.', "");
        assert!(!text.contains("31415"), "{wrong}: {}", told.0);
    }
    Ok(())
}

fn setup_in(save: &str) -> Result<Value, serde_json::Error> {
    serde_json::from_str(save.lines().nth(2).unwrap_or_default())
}

#[test]
fn a_battle_with_a_random_seed_does_not_tell_it() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let mut seeds = Vec::new();
    for _ in 0..2 {
        let opened = mediator.start_random(person_against_bot())?;
        let id = opened.battle_id;
        let mut told = Told::default();
        told.add(&opened)?;
        told.add(&mediator.update(id, SOLDIERS, 0)?)?;
        let setup = setup_in(&read_save(&folder, id))?;
        let seed = setup["battle_setup"]["seed"].as_str().ok_or("No seed")?;
        assert!(!told.0.contains(seed), "{seed}");
        assert!(!told.0.contains("\"seed\""));
        // All 256 bits are random. A seed with fewer than 60 digits comes up less than once in
        // 10^17 times, so a shorter one means that somebody could try them all.
        assert!(seed.len() >= 60, "{seed}");
        seeds.push(seed.to_owned());
    }
    assert_ne!(seeds[0], seeds[1]);
    Ok(())
}

#[test]
fn a_battle_can_be_started_again_from_its_save() -> Tested {
    let folder = Folder::new();
    let mut first = mediator(&folder);
    let id = first
        .start(Seed::from(LARGE), person_against_bot())?
        .battle_id;
    let played = play_on(
        &mut first,
        &mut SeededRandom::new(Seed::from(5), Purpose::Map),
        id,
        300,
    )?;
    assert!(played.last().is_some_and(|update| update.is_over));
    let read = |name| fs::read(folder.file(id, name));
    let (save, log) = (read("save.jsonl")?, read("log.jsonl")?);

    // The save is enough, and nobody has to open it before.
    let mut second = mediator(&folder);
    let again = second.start_again(id, person_against_bot())?;
    assert_ne!(again.battle_id, id);
    assert!(!again.is_over);
    let started = setup_in(&read_save(&folder, again.battle_id))?;
    assert_eq!(started, setup_in(&read_save(&folder, id))?);
    let replayed = play_on(
        &mut second,
        &mut SeededRandom::new(Seed::from(5), Purpose::Map),
        again.battle_id,
        300,
    )?;
    assert_eq!(events_of(&replayed), events_of(&played));
    second.check(again.battle_id)?;
    assert_eq!((read("save.jsonl")?, read("log.jsonl")?), (save, log));

    assert!(second.start_again(id, only_bots())?.is_over);
    assert_eq!(second.saves()?.len(), 3);
    Ok(())
}

#[test]
fn a_save_that_cannot_be_loaded_cannot_be_started_again() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let id = mediator
        .start(Seed::from(1), person_against_bot())?
        .battle_id;
    mediator.order(id, SOLDIERS, Order::EndTurn {})?;
    let save = read_save(&folder, id);
    let mut lines: Vec<&str> = save.lines().collect();
    lines.pop();
    let above = |lines: &[&str]| format!("{}\n", lines.join("\n"));
    // Its start is fine, and only what comes later is wrong: an order that nobody can give, or one
    // order less than there was.
    let mut not_allowed = lines.clone();
    not_allowed[3] = "{\"order\":{\"type\":\"overwatch\",\"unit\":99}}";
    let mut one_less = lines.clone();
    one_less.remove(lines.len() - 2);
    for (text, kind) in [
        ("Nonsense".to_owned(), ProblemKind::File),
        (sealed(&above(&not_allowed)), ProblemKind::Replay),
        (sealed(&above(&one_less)), ProblemKind::ReplayChecksum),
    ] {
        fs::write(folder.file(id, "save.jsonl"), text)?;
        let again = mediator.start_again(id, person_against_bot());
        assert_eq!(kind_of(again), Some(kind));
        let load = mediator.load(id, person_against_bot(), None);
        assert_eq!(kind_of(load), Some(kind));
    }
    let nothing = mediator.start_again(Uuid::new_v4(), person_against_bot());
    assert_eq!(kind_of(nothing), Some(ProblemKind::Missing));
    assert_eq!(mediator.saves()?.len(), 1);
    Ok(())
}

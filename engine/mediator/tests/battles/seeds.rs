//! Nobody who plays is told the seed of their battle.

use std::error::Error;

use serde::Serialize;
use uuid::Uuid;
use xpired_engine::events::{Order, TeamId};
use xpired_engine::seeded_random::SeededRandom;
use xpired_mediator::players::person_against_bot;
use xpired_mediator::problem::Problem;

use crate::Tested;
use crate::folder::Folder;
use crate::helpers::{SOLDIERS, mediator, play_on, read_save};

/// Its digits cannot be in an answer by accident.
const SEED: u32 = 3_141_592_653;

fn shows_the_seed(text: &str) -> bool {
    text.contains(&SEED.to_string()) || text.to_lowercase().contains(&format!("{SEED:x}"))
}

/// Everything that a player was sent, as text.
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

    /// Add something that has to be refused, with the reason for a developer.
    fn add_problem<Answer>(&mut self, answer: Result<Answer, Problem>) -> Tested {
        let problem = answer.err().ok_or("This has to be refused.")?;
        Ok(self.add(&problem)?)
    }
}

#[test]
fn nobody_who_plays_is_told_the_seed() -> Result<(), Box<dyn Error>> {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let mut told = Told::default();
    let opened = mediator.start(SEED, person_against_bot())?;
    told.add(&opened)?;
    let id = opened.battle_id;
    // The save has it, so it would be found if an answer had it too.
    assert!(shows_the_seed(&read_save(&folder, id)));

    let mut dice = SeededRandom::new(1);
    let (mut throws, mut is_over) = (0, false);
    while !is_over {
        for update in play_on(&mut mediator, &mut dice, id, 1)? {
            is_over = update.is_over;
            for choice in &update.choices {
                if let Some(&at) = choice.throws.first() {
                    let blast = mediator.preview(id, SOLDIERS, choice.unit, at);
                    // The first of the two updates is from before the order.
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
        told.add(&mediator.check(id)?)?;
        told.add(&mediator.load(id, person_against_bot(), None)?)?;
    }
    assert!(throws > 0, "Nobody could throw anything.");
    told.add_problem(mediator.update(id, TeamId::Aliens, 0))?;
    told.add_problem(mediator.load(id, person_against_bot(), Some(10_000)))?;
    told.add_problem(mediator.load(Uuid::new_v4(), person_against_bot(), None))?;
    assert!(!shows_the_seed(&told.0));
    Ok(())
}

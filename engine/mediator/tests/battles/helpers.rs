use std::fs;

use uuid::Uuid;
use xpired_engine::choices::UnitChoices;
use xpired_engine::events::{BattleSetup, Event, Order, TeamId, UnitSetup};
use xpired_engine::map_data::Position;
use xpired_engine::seeded_random::SeededRandom;
use xpired_mediator::mediator::{SimMediator, TeamUpdate};
use xpired_mediator::problem::{Problem, ProblemKind};

use crate::engine_helpers::{alien, at, hut, setup, soldier};
use crate::folder::Folder;

pub(crate) const SOLDIERS: TeamId = TeamId::Soldiers;
pub(crate) const ALIENS: TeamId = TeamId::Aliens;

pub(crate) fn mediator(folder: &Folder) -> SimMediator {
    SimMediator::new(folder.path(), "Test")
}

pub(crate) fn read_save(folder: &Folder, id: Uuid) -> String {
    fs::read_to_string(folder.file(id, "save.jsonl")).unwrap_or_default()
}

pub(crate) fn kind_of<Answer>(answer: Result<Answer, Problem>) -> Option<ProblemKind> {
    answer.err().map(|problem| problem.kind)
}

/// A soldier can throw a grenade that makes a hut fall at the end of the aliens' next turn, with an
/// alien on its roof.
pub(crate) fn doomed_hut() -> BattleSetup {
    let above = alien(
        2,
        Position {
            level: 1,
            ..at(4, 4)
        },
    );
    // Nobody can win before the hut falls, whatever the dice roll.
    let hardy = UnitSetup {
        hp: 99,
        ..soldier(1, at(0, 4))
    };
    let units = vec![hardy, above, alien(3, at(11, 11))];
    setup(hut(12), units)
}

pub(crate) const BREAK_THE_HUT: Order = Order::ThrowGrenade {
    unit: 1,
    at: Position {
        x: 3,
        y: 4,
        level: 0,
    },
};

/// Pick a random one of the orders that the choices allow. These dice are not those of the battle.
pub(crate) fn any_order(dice: &mut SeededRandom, choices: &[UnitChoices]) -> Order {
    let mut orders = vec![Order::EndTurn {}];
    for choice in choices {
        let unit = choice.unit;
        if let Some(step) = pick(dice, &choice.steps) {
            // Each step names the tile before it, so the path is put together from its end.
            let mut path = vec![step.to];
            let mut before = step.before;
            while let Some(step) = choice.steps.iter().find(|step| step.to == before) {
                path.insert(0, step.to);
                before = step.before;
            }
            orders.push(Order::Move { unit, path });
        }
        if let Some(shot) = pick(dice, &choice.shots) {
            let target = shot.target;
            orders.push(Order::Shoot { unit, target });
        }
        if let Some(&at) = pick(dice, &choice.throws) {
            orders.push(Order::ThrowGrenade { unit, at });
        }
        if let Some(&door) = pick(dice, &choice.doors) {
            orders.push(Order::UseDoor { unit, door });
        }
        if choice.overwatch {
            orders.push(Order::Overwatch { unit });
        }
        if choice.reload {
            orders.push(Order::Reload { unit });
        }
    }
    pick(dice, &orders).cloned().unwrap_or(Order::EndTurn {})
}

fn pick<'list, Item>(dice: &mut SeededRandom, items: &'list [Item]) -> Option<&'list Item> {
    let last = items.len().checked_sub(1)?;
    let last = i32::try_from(last).ok()?;
    items.get(usize::try_from(dice.roll(0, last)).ok()?)
}

/// Give some orders for the soldiers, and return every answer. The first one is from before the
/// first order, and has everything since the start.
pub(crate) fn play_on(
    mediator: &mut SimMediator,
    dice: &mut SeededRandom,
    id: Uuid,
    orders: usize,
) -> Result<Vec<TeamUpdate>, Problem> {
    let mut updates = vec![mediator.update(id, SOLDIERS, 0)?];
    for _ in 0..orders {
        let Some(last) = updates.last().filter(|update| !update.is_over) else {
            break;
        };
        let order = any_order(dice, &last.choices);
        updates.push(mediator.order(id, SOLDIERS, order)?);
    }
    Ok(updates)
}

pub(crate) fn events_of(updates: &[TeamUpdate]) -> Vec<Event> {
    let events = updates.iter().map(|update| update.events.clone());
    events.flatten().collect()
}

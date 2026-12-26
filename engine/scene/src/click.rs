//! Which order a click means.
//!
//! What a unit can do is in its [`UnitChoices`], and this only looks it up. It never works out whether
//! something is allowed.

use serde::Deserialize;
use xpired_engine::choices::UnitChoices;
use xpired_engine::events::Order;
use xpired_engine::map_data::Position;

use crate::things::Scene;

/// What somebody clicked on.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum Target {
    Tile(Position),
    /// The ID of a unit.
    Unit(u32),
    /// The ID of an obstacle.
    Obstacle(u32),
}

/// Say which order a click means for the unit that these choices belong to, or `None` when it means none.
///
/// - `scene` is what the player sees.
/// - `throwing` is whether the player wants to throw a grenade.
#[must_use]
pub fn order_for(
    scene: &Scene,
    choices: &UnitChoices,
    on: Target,
    throwing: bool,
) -> Option<Order> {
    if throwing {
        return throw(scene, choices, on);
    }
    match on {
        Target::Tile(tile) => {
            let there = scene
                .units
                .values()
                .find(|unit| unit.at == tile && !unit.is_dead);
            match there {
                Some(unit) => shoot(choices, unit.id),
                None => walk(choices, tile),
            }
        }
        Target::Unit(unit) => shoot(choices, unit),
        Target::Obstacle(door) => {
            let unit = choices.unit;
            let is_offered = choices.doors.contains(&door);
            is_offered.then_some(Order::UseDoor { unit, door })
        }
    }
}

fn throw(scene: &Scene, choices: &UnitChoices, on: Target) -> Option<Order> {
    let at = match on {
        Target::Tile(tile) => tile,
        Target::Unit(unit) => scene.units.get(&unit)?.at,
        // A crate hides its tile from the mouse. A wall stands on no tile, so it means nothing.
        Target::Obstacle(id) => {
            let tiles = &scene.obstacles.get(&id)?.tiles;
            *tiles.iter().find(|at| choices.throws.contains(at))?
        }
    };
    let unit = choices.unit;
    let is_offered = choices.throws.contains(&at);
    is_offered.then_some(Order::ThrowGrenade { unit, at })
}

fn shoot(choices: &UnitChoices, target: u32) -> Option<Order> {
    let unit = choices.unit;
    let is_offered = choices.shots.iter().any(|shot| shot.target == target);
    is_offered.then_some(Order::Shoot { unit, target })
}

/// Each step says only which tile comes before it. So this goes backward from the goal, up to the tile
/// where the unit stands. No step leads there, and the loop ends.
fn walk(choices: &UnitChoices, goal: Position) -> Option<Order> {
    let step_to = |tile| choices.steps.iter().find(|step| step.to == tile);
    let mut path = Vec::new();
    let mut next = step_to(goal);
    while let Some(step) = next {
        path.push(step.to);
        next = step_to(step.before);
    }
    path.reverse();
    let unit = choices.unit;
    (!path.is_empty()).then_some(Order::Move { unit, path })
}

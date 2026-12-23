//! What the units of a team can do next, and what a grenade would do.
//!
//! All of this comes from what the team knows, so it can be shown to whoever commands it.

use serde::Serialize;

use crate::battle::battlefield::unit::Unit;
use crate::battle::team_view::{Enemy, TeamView};
use crate::cover::cover_around;
use crate::events::Grenade;
use crate::explosions::{can_throw, danger_zone};
use crate::map_data::{DIRECTIONS, Position};
use crate::paths;
use crate::shots::{critical_chance, has_shot, shot_odds};

/// A tile a unit can reach. Follow `before` back to the unit to get the path.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub struct Step {
    pub to: Position,
    pub before: Position,
    pub cost: u32,
    /// To the north, east, south and west.
    pub cover: [i32; 4],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub struct ShotChoice {
    pub target: u32,
    pub chance: i32,
    pub critical: i32,
    pub cover: i32,
    pub flanked: bool,
}

/// Everything one unit is allowed to do now.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[expect(
    clippy::module_name_repetitions,
    reason = "The Python engine calls it that too"
)]
pub struct UnitChoices {
    pub unit: u32,
    pub actions: u32,
    pub ammo: u32,
    pub grenades: Vec<Grenade>,
    /// In the order of the tiles they lead to.
    pub steps: Vec<Step>,
    /// In the order of the targets' IDs.
    pub shots: Vec<ShotChoice>,
    pub throws: Vec<Position>,
    pub overwatch: bool,
    pub reload: bool,
    /// The doors beside it that it can open or close. Nothing its team knows of is in their way.
    pub doors: Vec<u32>,
}

/// What a grenade would do, as far as the team that throws it knows.
#[derive(Clone, Debug, Default, Eq, PartialEq, Serialize)]
pub struct Blast {
    /// Everywhere people would be hurt, on any level, after the walls have broken.
    pub tiles: Vec<Position>,
    /// Who stands there, friends and enemies alike.
    pub units: Vec<u32>,
}

/// List what a unit of a team can do now.
#[must_use]
#[expect(
    clippy::module_name_repetitions,
    reason = "The Python engine calls it that too"
)]
pub fn choices_for(view: &TeamView<'_>, unit: &Unit) -> UnitChoices {
    let mut choices = UnitChoices {
        unit: unit.id(),
        actions: unit.actions(),
        ammo: unit.ammo(),
        grenades: unit.grenades().to_vec(),
        steps: Vec::new(),
        shots: Vec::new(),
        throws: Vec::new(),
        overwatch: unit.can_fire(),
        reload: false,
        doors: Vec::new(),
    };
    if unit.can_fire() {
        let shots = view
            .enemies()
            .iter()
            .filter_map(|&enemy| shot_at(view, unit, enemy));
        choices.shots = shots.collect();
    }
    if unit.actions() > 0 {
        choices.steps = steps_of(view, unit);
        choices.throws = throws_of(view, unit);
        choices.reload = unit.ammo() < unit.setup().weapon.clip;
        choices.doors = view.grid().doors_beside(unit.position());
        choices.doors.retain(|&door| view.can_use_door(unit, door));
    }
    choices
}

/// Work out what a grenade would do to the map and to everybody the team knows of.
pub(crate) fn blast_of(view: &TeamView<'_>, grenade: &Grenade, at: Position) -> Blast {
    let tiles = danger_zone(view.grid(), at, grenade);
    let friends = view.squad().iter().map(|unit| (unit.id(), unit.position()));
    let enemies = view.enemies().iter();
    let mut units: Vec<u32> = friends
        .chain(enemies.map(|enemy| (enemy.id(), enemy.position())))
        .filter(|(_, position)| tiles.contains(position))
        .map(|(id, _)| id)
        .collect();
    units.sort_unstable();
    Blast { tiles, units }
}

fn steps_of(view: &TeamView<'_>, unit: &Unit) -> Vec<Step> {
    let occupied: Vec<Position> = view.occupied().into_iter().collect();
    let budget = Some(unit.setup().speed);
    paths::reach(view.grid(), unit.position(), budget, &occupied)
        .into_iter()
        .filter_map(|stop| {
            let before = stop.previous?;
            Some(Step {
                to: stop.tile,
                before,
                cost: stop.cost,
                cover: cover_after(view, before, stop.tile),
            })
        })
        .collect()
}

/// Return the cover around a tile for a unit that comes from the one before it.
///
/// A door it came through stays open, so that one protects nobody.
fn cover_after(view: &TeamView<'_>, before: Position, tile: Position) -> [i32; 4] {
    let mut cover = cover_around(view.grid(), tile);
    if !view.grid().closed_doors_between(before, tile).is_empty() {
        for (amount, (dx, dy)) in cover.iter_mut().zip(DIRECTIONS) {
            if tile.beside(dx, dy) == before {
                *amount = 0;
            }
        }
    }
    cover
}

fn shot_at(view: &TeamView<'_>, unit: &Unit, enemy: Enemy<'_>) -> Option<ShotChoice> {
    let (grid, shooter) = (view.grid(), unit.shooter());
    let (start, target) = (unit.position(), enemy.position());
    has_shot(grid, shooter, start, target).then(|| {
        let odds = shot_odds(grid, shooter, start, target, false);
        ShotChoice {
            target: enemy.id(),
            chance: odds.chance,
            critical: critical_chance(grid.rules(), shooter.weapon, &odds),
            cover: odds.cover.amount,
            flanked: odds.is_flanked,
        }
    })
}

fn throws_of(view: &TeamView<'_>, unit: &Unit) -> Vec<Position> {
    let Some(grenade) = unit.grenades().first() else {
        return Vec::new();
    };
    let (start, reach) = (unit.position(), u64::from(grenade.reach).pow(2));
    let mut tiles = view.knowledge().sight().to_vec();
    tiles.retain(|&tile| {
        start.distance_squared(tile) <= reach && can_throw(view.grid(), start, tile)
    });
    tiles
}

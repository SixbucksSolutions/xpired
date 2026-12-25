//! What the units of a team can do next, and what a grenade would do.
//!
//! All of this comes from what the team knows, so it can be shown to whoever commands it.

use serde::Serialize;

use crate::battle::battlefield::unit::Unit;
use crate::battle::team_view::{Enemy, TeamView};
use crate::cover::cover_around;
use crate::events::Grenade;
use crate::explosions::{broken_by, can_throw, danger_zone};
use crate::map_data::{DIRECTIONS, Position};
use crate::paths;
use crate::shots::{critical_chance, has_shot, shot_odds};

/// A tile that a unit can reach with one move.
///
/// To get the `path` of the order, start here and look up the step whose `to` is this `before`, and so
/// on, until `before` is where the unit stands.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub struct Step {
    pub to: Position,
    /// The tile before this one on the cheapest way there.
    pub before: Position,
    /// What the whole way costs.
    pub cost: u32,
    /// The cover that the unit would have there, to the north, east, south and west. Each is what it
    /// takes off an enemy's chance to hit, and 0 when there is none.
    pub cover: [i32; 4],
}

/// An enemy that a unit can shoot now, and what the odds are.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub struct ShotChoice {
    /// The ID of the enemy.
    pub target: u32,
    /// The chance to hit in percent, with everything counted in, the cover too.
    pub chance: i32,
    /// The chance in percent that a hit is critical.
    pub critical: i32,
    /// What the target's cover takes off the chance.
    pub cover: i32,
    /// Whether the target has less than low cover against this shot.
    pub flanked: bool,
}

/// Everything that one unit can do now, as far as its team knows.
///
/// Every choice in here is an order that the rules allow. Somebody unseen can still be in the way.
/// Then a move ends early, or a door stays as it is.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[expect(
    clippy::module_name_repetitions,
    reason = "The sim engine in Python calls it that too"
)]
pub struct UnitChoices {
    /// The ID of the unit.
    pub unit: u32,
    /// How many actions it has left in this turn.
    pub actions: u32,
    /// How many shots are left in its weapon.
    pub ammo: u32,
    /// The grenades that it still carries. It throws the first one next.
    pub grenades: Vec<Grenade>,
    /// Where it can walk with one action, in the order of the tiles.
    pub steps: Vec<Step>,
    /// Whom it can shoot, in the order of their IDs.
    pub shots: Vec<ShotChoice>,
    /// Where its next grenade can explode.
    pub throws: Vec<Position>,
    /// Whether it can go on overwatch.
    pub overwatch: bool,
    /// Whether it can reload.
    pub reload: bool,
    /// The IDs of the doors beside it that it can open or close. Nothing its team knows of is in
    /// their way.
    pub doors: Vec<u32>,
}

/// What a grenade would do, as far as the team that throws it knows.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Blast {
    /// Everywhere people would be hurt, on any level, after the walls have broken.
    pub tiles: Vec<Position>,
    /// The IDs of those who stand there, friends and enemies in view alike.
    pub units: Vec<u32>,
    /// The buildings that this throw would bring to the point of collapse, by their numbers in the
    /// map's list, counted from 0. Those that are about to collapse already are left out.
    pub buildings: Vec<usize>,
}

/// List what a unit can do now. It has to be on the team that `view` belongs to.
#[must_use]
#[expect(
    clippy::module_name_repetitions,
    reason = "The sim engine in Python calls it that too"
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

/// Work out what a grenade would do that this unit throws. The unit has to be on the team that `view`
/// belongs to.
pub(crate) fn blast_of(view: &TeamView<'_>, unit: &Unit, grenade: &Grenade, at: Position) -> Blast {
    let tiles = danger_zone(view.grid(), unit.position(), at, grenade);
    let friends = view.squad().iter().map(|own| (own.id(), own.position()));
    let enemies = view.enemies().iter();
    let mut units: Vec<u32> = friends
        .chain(enemies.map(|enemy| (enemy.id(), enemy.position())))
        .filter(|(_, position)| tiles.contains(position))
        .map(|(id, _)| id)
        .collect();
    units.sort_unstable();
    let broken = broken_by(view.grid(), unit.position(), at, grenade);
    Blast {
        tiles,
        units,
        buildings: view.grid().weakened_without(&broken),
    }
}

fn steps_of(view: &TeamView<'_>, unit: &Unit) -> Vec<Step> {
    let occupied: Vec<Position> = view.occupied().into_iter().collect();
    let budget = Some(unit.setup().speed);
    paths::reach(view.grid(), unit.position(), budget, &occupied)
        .into_iter()
        .filter_map(|stop| {
            // Only the tile where the unit stands has none before it. It is no step, so `?` skips
            // it.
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

/// Return the cover around a tile for a unit that comes from the tile `before`.
///
/// On the map as it is now, a closed door between the two protects. But the unit opens it on its
/// way, and it stays open, so there is no cover on that side when the unit gets there.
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
    let mut tiles = view.sight().to_vec();
    tiles.retain(|&tile| {
        start.distance_squared(tile) <= reach && can_throw(view.grid(), start, tile)
    });
    tiles
}

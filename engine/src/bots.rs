//! Squads that the computer commands.
//!
//! A bot decides from a [`TeamView`], which holds what its team knows and nothing else. It never
//! rolls dice and remembers nothing, so the same view always gets the same order. What it needs from
//! the start of the battle, which is where its own team stood, is part of the view.
//!
//! Wherever several choices are equally good, the documentation of the function says which one it
//! takes. The sim engine in Python has to take the same one.

use std::cmp::Reverse;

use crate::battle::Battle;
use crate::battle::battlefield::unit::Unit;
use crate::battle::team_view::{Enemy, TeamView};
use crate::battle::terrain_grid::{Spot, TerrainGrid};
use crate::cover::cover_against;
use crate::errors::IllegalOrderError;
use crate::events::{Order, Outcome, TeamId};
use crate::explosions::{can_throw, danger_zone};
use crate::map_data::Position;
use crate::paths::{Stop, reach};
use crate::shots::{Shooter, ShotOdds, has_shot, shot_odds};

const WORTH_A_GRENADE: usize = 2;
const POOR_SHOT: i32 = 45;

const TYPICAL_DAMAGE: i64 = 3;

const SNIPER_GAP: u64 = 5;

const PATIENCE: u32 = 15;

const FROM_THE_EDGE: i32 = 3;

/// How a squad behaves.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Temper {
    /// How much the enemy's best shot at a tile counts compared with the unit's own best shot from
    /// there, in percent. With 100, both count the same.
    pub caution: i32,
    /// Whether a unit moves only once in a turn while no enemy is in view, and then goes on
    /// overwatch. Otherwise it uses all of its actions to move, and so does a sniper who is too far
    /// behind.
    pub creeps: bool,
    /// The lowest chance to hit that is worth a shot, in percent.
    pub lowest_shot: i32,
    /// How much better another tile has to be before somebody moves there. This is in percent of a
    /// hit chance, for a weapon that does as much damage as a rifle.
    pub move_gain: i32,
}

/// A squad that creeps. [`play`] gives this to the soldiers.
pub const CAREFUL: Temper = Temper {
    caution: 80,
    creeps: true,
    lowest_shot: 25,
    move_gain: 10,
};

/// A squad that does not creep, and counts danger half as much as [`CAREFUL`]. [`play`] gives this
/// to the aliens.
pub const HUNTER: Temper = Temper {
    caution: 40,
    creeps: false,
    ..CAREFUL
};

type Choice = (Order, String);

/// Choose the next order for a team, which has to be the one whose turn it is. The text says why
/// the bot gives it, in English.
///
/// Units with a weapon that tears cover apart go first, so that the others get better shots. Apart
/// from that, they go in the order of their IDs. The first one that has something useful left to do
/// gets the order. When nobody has, the order ends the turn.
#[must_use]
pub fn next_order(view: &TeamView<'_>, temper: &Temper) -> (Order, String) {
    let mut squad = view.squad().to_vec();
    squad.sort_by_key(|unit| !unit.setup().weapon.tears);
    squad
        .into_iter()
        .filter(|unit| unit.actions() > 0)
        .find_map(|unit| Mind { view, temper, unit }.choose())
        .unwrap_or_else(|| (Order::EndTurn {}, "Everyone has acted".to_owned()))
}

/// Play a battle to its end, with careful soldiers against aliens that hunt them.
///
/// It returns what came of each order, and why the bot gave it.
///
/// # Errors
///
/// Returns an error when a bot gives an order that the rules do not allow, which is a mistake in the
/// bot.
pub fn play(battle: &mut Battle) -> Result<Vec<(Outcome, String)>, IllegalOrderError> {
    let mut steps = Vec::new();
    while !battle.is_over() {
        let team = battle.team_moving();
        let temper = match team {
            TeamId::Soldiers => CAREFUL,
            TeamId::Aliens => HUNTER,
            #[cfg(test)]
            TeamId::Others => HUNTER,
        };
        let (order, why) = next_order(&battle.view(team), &temper);
        steps.push((battle.submit(order)?, why));
    }
    Ok(steps)
}

#[derive(Clone, Copy)]
struct Worth {
    value: i64,
    chance: i32,
}

struct Mind<'view> {
    view: &'view TeamView<'view>,
    temper: &'view Temper,
    unit: &'view Unit,
}

impl Mind<'_> {
    fn choose(&self) -> Option<Choice> {
        let (view, unit) = (self.view, self.unit);
        if view.unsafe_tiles().contains(&unit.position())
            && let Some(way_out) = self.leave()
        {
            return Some(way_out);
        }
        if unit.ammo() == 0 && unit.setup().weapon.clip > 0 {
            let order = Order::Reload { unit: unit.id() };
            return Some((order, "Out of ammunition".to_owned()));
        }
        if view.enemies().is_empty() {
            return self.advance();
        }
        let shot = self.best_shot();
        let chance = shot.map_or(0, |(_, chance)| chance);
        if let Some(grenade) = self.grenade(chance) {
            return Some(grenade);
        }
        if self.is_fresh()
            && !self.is_settled(chance)
            && let Some(step) = self.better_tile()
        {
            return Some(step);
        }
        if let Some((target, _)) = shot
            && chance >= self.temper.lowest_shot
        {
            let order = Order::Shoot {
                unit: unit.id(),
                target,
            };
            return Some((order, format!("Best shot available, {chance}%")));
        }
        if view.turn() > PATIENCE && self.is_fresh() {
            return self.advance();
        }
        self.wait("No good shot, waiting for one")
    }

    const fn is_fresh(&self) -> bool {
        self.unit.actions() == self.view.grid().rules().actions_per_turn
    }

    const fn is_slow(&self) -> bool {
        self.unit.setup().weapon.actions == self.view.grid().rules().actions_per_turn
    }

    fn best_shot(&self) -> Option<(u32, i32)> {
        let unit = self.unit;
        if !unit.can_fire() {
            return None;
        }
        let chance_at = |enemy: Enemy<'_>| {
            let (from, to) = (unit.position(), enemy.position());
            Some(self.odds(unit.shooter(), from, to)?.chance)
        };
        let enemies = self.view.enemies().iter();
        enemies
            .filter_map(|&enemy| Some((enemy, chance_at(enemy)?)))
            .min_by_key(|(enemy, chance)| (Reverse(*chance), enemy.hp(), enemy.id()))
            .map(|(enemy, chance)| (enemy.id(), chance))
    }

    fn odds(&self, shooter: Shooter<'_>, start: Position, target: Position) -> Option<ShotOdds> {
        let grid = self.view.grid();
        has_shot(grid, shooter, start, target)
            .then(|| shot_odds(grid, shooter, start, target, false))
    }

    fn is_settled(&self, chance: i32) -> bool {
        let here = self.unit.position();
        let is_threat =
            |enemy: &Enemy<'_>| has_shot(self.view.grid(), enemy.shooter(), enemy.position(), here);
        self.is_slow()
            && (chance >= self.temper.lowest_shot || !self.view.enemies().iter().any(is_threat))
    }

    fn wait(&self, why: &str) -> Option<Choice> {
        let unit = self.unit.id();
        let order = Order::Overwatch { unit };
        self.unit.can_fire().then(|| (order, why.to_owned()))
    }

    fn walk(&self, path: Vec<Position>, why: &str) -> Choice {
        let unit = self.unit.id();
        (Order::Move { unit, path }, why.to_owned())
    }

    fn leave(&self) -> Option<Choice> {
        let (view, unit) = (self.view, self.unit);
        let mut avoid: Vec<Position> = view.occupied().into_iter().collect();
        avoid.extend(self.held_tiles());
        let speed = unit.setup().speed;
        let budget = unit.actions().saturating_mul(speed);
        let stops = reach(view.grid(), unit.position(), Some(budget), &avoid);
        let outside = stops
            .iter()
            .filter(|stop| !view.unsafe_tiles().contains(&stop.tile))
            .min_by_key(|stop| (stop.cost, stop.tile))?;
        let mut path = path_to(&stops, outside.tile);
        path.retain(|&tile| find(&stops, tile).is_some_and(|stop| stop.cost <= speed));
        let why = "Getting out before the building collapses";
        (!path.is_empty()).then(|| self.walk(path, why))
    }

    fn held_tiles(&self) -> Vec<Position> {
        let known = self.view.knowledge().last_known();
        self.view
            .grid()
            .obstacles()
            .filter(|obstacle| obstacle.is_open() != Some(true))
            .filter_map(|door| door.data().swings_into)
            .filter(|tile| known.values().any(|at| at == tile))
            .collect()
    }

    fn grenade(&self, chance: i32) -> Option<Choice> {
        let (view, unit) = (self.view, self.unit);
        let grenade = unit.grenades().first()?;
        let farthest = u64::from(grenade.reach).pow(2);
        let count_at = |at: Position| {
            let is_possible = unit.position().distance_squared(at) <= farthest
                && view.knowledge().sees(at)
                && can_throw(view.grid(), unit.position(), at);
            if !is_possible {
                return None;
            }
            let tiles = danger_zone(view.grid(), at, grenade);
            let is_hurt = |tile: Position| tiles.binary_search(&tile).is_ok();
            if view.squad().iter().any(|friend| is_hurt(friend.position())) {
                return None;
            }
            let caught = view.enemies().iter();
            let caught = caught.filter(|enemy| is_hurt(enemy.position()));
            let value = caught
                .map(|enemy| 1 + usize::from(enemy.hp() <= grenade.damage))
                .sum::<usize>();
            (value >= WORTH_A_GRENADE || chance < POOR_SHOT).then_some((value, at))
        };
        let targets = view.enemies().iter().map(|enemy| enemy.position());
        let (_, at) = targets
            .filter_map(count_at)
            .min_by_key(|&(value, _)| Reverse(value))?;
        let order = Order::ThrowGrenade {
            unit: unit.id(),
            at,
        };
        Some((order, "A grenade beats any shot from here".to_owned()))
    }

    fn better_tile(&self) -> Option<Choice> {
        let unit = self.unit;
        let stops = self.reach_safely();
        let stay = self.worth_of(unit.position());
        let (tile, best) = stops
            .iter()
            .map(|stop| (stop.tile, self.worth_of(stop.tile)))
            .min_by_key(|(_, worth)| Reverse(worth.value))?;
        if best.value <= stay.value || best.value < stay.value + i64::from(self.temper.move_gain) {
            return None;
        }
        let path = path_to(&stops, tile);
        if self.before_held_door(&path) < path.len() {
            return None;
        }
        let why = format!("Better position, {}% shot from there", best.chance);
        Some(self.walk(path, &why))
    }

    fn reach_safely(&self) -> Vec<Stop> {
        let (view, unit) = (self.view, self.unit);
        let mut avoid: Vec<Position> = view.occupied().into_iter().collect();
        avoid.extend(view.unsafe_tiles());
        reach(
            view.grid(),
            unit.position(),
            Some(unit.setup().speed),
            &avoid,
        )
    }

    fn worth_of(&self, tile: Position) -> Worth {
        let own = self.unit.shooter();
        let (mut chance, mut shot, mut danger) = (0, 0, 0);
        for enemy in self.view.enemies() {
            if let Some(odds) = self.odds(own, tile, enemy.position()) {
                chance = chance.max(odds.chance);
                shot = shot.max(worth_of_shot(own, &odds));
            }
            let other = enemy.shooter();
            if let Some(odds) = self.odds(other, enemy.position(), tile) {
                danger = danger.max(worth_of_shot(other, &odds));
            }
        }
        if tile != self.unit.position() && self.is_slow() {
            shot = shot.div_euclid(2);
        }
        let share = (danger * i64::from(self.temper.caution)).div_euclid(100);
        Worth {
            value: shot - share,
            chance,
        }
    }

    fn advance(&self) -> Option<Choice> {
        if self.is_slow() && self.keeps_up() {
            return self.wait("Covering the others from behind");
        }
        let has_moved = self.unit.actions() < self.view.grid().rules().actions_per_turn;
        if self.temper.creeps && has_moved && !self.is_slow() {
            return self.wait("Covering the others");
        }
        let (goal, why) = self.goal();
        let stops = self.reach_safely();
        let here = self.unit.position();
        let best = self.closest_to(goal, &stops).unwrap_or(here);
        if best == here {
            return self.wait("Holding this position");
        }
        let mut path = path_to(&stops, best);
        let free = self.before_held_door(&path);
        if free > 0 {
            path.truncate(free);
            return Some(self.walk(path, why));
        }
        if self.is_fresh() {
            path.truncate(1);
            return Some(self.walk(path, "Trying the door"));
        }
        self.wait("Waiting for whoever holds the door")
    }

    fn closest_to(&self, goal: Position, stops: &[Stop]) -> Option<Position> {
        let ways = reach(self.view.grid(), goal, None, &[]);
        stops
            .iter()
            .filter_map(|stop| find(&ways, stop.tile))
            .map(|way| (i64::from(way.cost) - self.shelter(way.tile, goal), way.tile))
            .min()
            .map(|(_, tile)| tile)
    }

    fn shelter(&self, tile: Position, goal: Position) -> i64 {
        let grid = self.view.grid();
        let cover = cover_against(grid, tile, goal);
        let owner = cover.owner.and_then(|owner| grid.obstacle(owner));
        let is_lasting = owner.is_none_or(|owner| !owner.data().crossable);
        if cover.amount >= grid.rules().high_cover && is_lasting {
            3
        } else if cover.amount >= grid.rules().low_cover {
            2
        } else {
            0
        }
    }

    fn keeps_up(&self) -> bool {
        let all_actions = self.view.grid().rules().actions_per_turn;
        self.view.squad().iter().any(|friend| {
            let distance = self.unit.position().distance_squared(friend.position());
            friend.setup().weapon.actions < all_actions && distance <= SNIPER_GAP.pow(2)
        })
    }

    fn goal(&self) -> (Position, &'static str) {
        let view = self.view;
        let here = self.unit.position();
        let nearness = |tile: &Position| (here.distance_squared(*tile), *tile);
        let enemies = view.enemies().iter().map(|enemy| enemy.position());
        if let Some(nearest) = enemies.min_by_key(nearness) {
            return (nearest, "Closing in for a better shot");
        }
        let known = view.knowledge().last_known().values().copied();
        if let Some(nearest) = known.min_by_key(nearness) {
            return (nearest, "Heading for an enemy's last known position");
        }
        (self.place_to_search(), "Searching for the enemy")
    }

    fn place_to_search(&self) -> Position {
        let (view, here) = (self.view, self.unit.position());
        let knowledge = view.knowledge();
        let seen = knowledge.last_seen();
        let places = usual_places(view).map(|tile| open_tile_near(view.grid(), tile, here));
        let is_new = |tile: &Position| !knowledge.sees(*tile) && !seen.contains_key(tile);
        if let Some(place) = places.into_iter().find(is_new) {
            return place;
        }
        let [first, ..] = places;
        reach(view.grid(), here, None, &[])
            .iter()
            .filter(|stop| !knowledge.sees(stop.tile))
            .min_by_key(|stop| (seen.get(&stop.tile), stop.cost, stop.tile))
            .map_or(first, |stop| stop.tile)
    }

    fn before_held_door(&self, path: &[Position]) -> usize {
        let (grid, known) = (self.view.grid(), self.view.knowledge().last_known());
        let is_taken = |tile| known.values().any(|&at| at == tile);
        let starts = [self.unit.position()]
            .into_iter()
            .chain(path.iter().copied());
        starts
            .zip(path)
            .position(|(from, &to)| {
                let doors = grid.closed_doors_between(from, to);
                doors
                    .into_iter()
                    .any(|door| !grid.can_swing(door, is_taken))
            })
            .unwrap_or(path.len())
    }
}

fn worth_of_shot(shooter: Shooter<'_>, odds: &ShotOdds) -> i64 {
    let weapon = shooter.weapon;
    let twice_the_damage = i64::from(weapon.damage_low) + i64::from(weapon.damage_high);
    (i64::from(odds.chance) * twice_the_damage).div_euclid(2 * TYPICAL_DAMAGE)
}

fn usual_places(view: &TeamView<'_>) -> [Position; 6] {
    let (width, height) = view.grid().size();
    let across = |size: i32, of: fn(&Position) -> i32| {
        let starts = view.starts().iter().map(of);
        let sum: i64 = starts.map(i64::from).sum();
        let count = i64::try_from(view.starts().len()).unwrap_or(i64::MAX);
        let average = sum.checked_div_euclid(count).unwrap_or(0);
        size - 1 - i32::try_from(average).unwrap_or(0)
    };
    let (east, south) = (width - 1 - FROM_THE_EDGE, height - 1 - FROM_THE_EDGE);
    [
        (across(width, |tile| tile.x), across(height, |tile| tile.y)),
        (width.div_euclid(2), height.div_euclid(2)),
        (FROM_THE_EDGE, FROM_THE_EDGE),
        (east, FROM_THE_EDGE),
        (east, south),
        (FROM_THE_EDGE, south),
    ]
    .map(|(x, y)| Position { x, y, level: 0 })
}

fn open_tile_near(grid: &TerrainGrid, place: Position, here: Position) -> Position {
    let spots = grid.spots().iter().filter(|spot| spot.is_standable());
    spots
        .map(Spot::position)
        .filter(|tile| tile.level == 0)
        .min_by_key(|tile| (place.distance_squared(*tile), *tile))
        .unwrap_or(here)
}

fn find(stops: &[Stop], tile: Position) -> Option<&Stop> {
    let index = stops.binary_search_by_key(&tile, |stop| stop.tile).ok()?;
    stops.get(index)
}

fn path_to(stops: &[Stop], end: Position) -> Vec<Position> {
    let mut path = Vec::new();
    let mut tile = end;
    while let Some(before) = find(stops, tile).and_then(|stop| stop.previous) {
        path.push(tile);
        tile = before;
    }
    path.reverse();
    path
}

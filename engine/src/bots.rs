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

/// A grenade is worth it for two hits or for one kill.
const WORTH_A_GRENADE: usize = 2;
/// If the best shot has a lower chance to hit than this, a grenade is worth it for a single hit
/// too.
const POOR_SHOT: i32 = 45;

/// What a rifle does on average. Weapons that hit harder are worth more than their hit chance.
const TYPICAL_DAMAGE: i64 = 3;

/// How far a sniper lets the squad get ahead, in tiles, before giving up a shot to follow.
const SNIPER_GAP: u64 = 5;

/// After this many turns, a unit without a good shot at the enemies in view moves closer. Before
/// that it waits for one, and two squads that both wait would never finish.
const PATIENCE: u32 = 15;

/// Where to look for the enemy: this many tiles from the edges of the map.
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

/// An order, and why the bot gives it.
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

/// How good a tile is to fight from.
#[derive(Clone, Copy)]
struct Worth {
    value: i64,
    /// The best chance to hit somebody from there.
    chance: i32,
}

/// What a bot thinks about while it chooses an order for one unit.
struct Mind<'view> {
    view: &'view TeamView<'view>,
    temper: &'view Temper,
    unit: &'view Unit,
}

impl Mind<'_> {
    /// Choose an order, or None when the unit has nothing useful left to do.
    fn choose(&self) -> Option<Choice> {
        let (view, unit) = (self.view, self.unit);
        if view.unsafe_tiles().contains(&unit.position())
            && let Some(way_out) = self.leave()
        {
            return Some(way_out);
        }
        // Loading a weapon that never holds anything is not an order anybody can carry out.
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

    /// Say whether the unit has all of its actions left.
    const fn is_fresh(&self) -> bool {
        self.unit.actions() == self.view.grid().rules().actions_per_turn
    }

    /// Say whether firing takes the unit's whole turn, so that it cannot move and fire.
    const fn is_slow(&self) -> bool {
        self.unit.setup().weapon.actions == self.view.grid().rules().actions_per_turn
    }

    /// Return the ID of the best target now, and the chance to hit it.
    ///
    /// Of equal chances, it is the target with the fewest hp, and then the one with the lowest ID.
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

    /// Return the odds of a shot between two tiles, or None if there is no shot.
    fn odds(&self, shooter: Shooter<'_>, start: Position, target: Position) -> Option<ShotOdds> {
        let grid = self.view.grid();
        has_shot(grid, shooter, start, target)
            .then(|| shot_odds(grid, shooter, start, target, false))
    }

    /// Say whether the unit should stay where it is.
    ///
    /// A sniper who moves cannot fire, so it leaves only when it has no shot worth taking and
    /// somebody could shoot at it.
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

    /// Take the shortest way out of a building that is about to collapse, as far as one action goes.
    ///
    /// Of two tiles outside that cost the same, it is the first by position. Returns None when there
    /// is no time to get out, or when climbing something takes more than one action has.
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

    /// List where an enemy was last known to stand in the way of a closed door.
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

    /// Throw a grenade if that beats a shot with this chance to hit.
    ///
    /// The bot aims at an enemy, and never where the grenade would hurt its own team. Each enemy it
    /// hurts counts once, and once more if it dies. Of equal targets, it is the enemy with the
    /// lowest ID.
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

    /// Move to the best tile to fight from, if one action gets the unit there and it is better by
    /// at least `move_gain`.
    ///
    /// Of equal tiles, it is the first by position. If the way there leads through a door that an
    /// enemy holds, the unit does not go anywhere, not even to the second best tile.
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

    /// List where one action can get the unit, around everybody it knows of and without entering
    /// buildings that are about to collapse. They come in the order of their positions.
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

    /// Score a tile by the best shot from it and the worst shot at it.
    ///
    /// The unit may fire at one enemy and be in danger from another one. A share of the danger is
    /// rounded down before it is taken off.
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
            // Moving means firing next turn instead of now, if the target is still there.
            shot = shot.div_euclid(2);
        }
        let share = (danger * i64::from(self.temper.caution)).div_euclid(100);
        Worth {
            value: shot - share,
            chance,
        }
    }

    /// Move closer to where the enemy is or might be, or cover those who do.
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
        // Whoever held the door may have left without anybody noticing.
        if self.is_fresh() {
            path.truncate(1);
            return Some(self.walk(path, "Trying the door"));
        }
        self.wait("Waiting for whoever holds the door")
    }

    /// Return which of some tiles is closest to a goal on foot, where cover makes up for a detour.
    ///
    /// Of equal tiles, it is the first by position. A tile without any way to the goal does not
    /// count, so this is None when there is no way from any of them.
    fn closest_to(&self, goal: Position, stops: &[Stop]) -> Option<Position> {
        // Every step costs the same in both directions.
        let ways = reach(self.view.grid(), goal, None, &[]);
        stops
            .iter()
            .filter_map(|stop| find(&ways, stop.tile))
            .map(|way| (i64::from(way.cost) - self.shelter(way.tile, goal), way.tile))
            .min()
            .map(|(_, tile)| tile)
    }

    /// Return how much of a detour the cover on a tile is worth.
    ///
    /// Whoever hides behind a closed door still has to go through it. If it counted as much as a
    /// wall, the bot would wait there forever.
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

    /// Say whether a sniper is close enough to somebody who scouts ahead.
    fn keeps_up(&self) -> bool {
        let all_actions = self.view.grid().rules().actions_per_turn;
        self.view.squad().iter().any(|friend| {
            let distance = self.unit.position().distance_squared(friend.position());
            friend.setup().weapon.actions < all_actions && distance <= SNIPER_GAP.pow(2)
        })
    }

    /// Return where to go, and why.
    ///
    /// That is the nearest enemy in view, or else the nearest place where one was last known to be.
    /// Of two that are equally near, it is the first by position. Without either, the bot searches.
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

    /// Return where to look for the enemy next.
    ///
    /// That is the first of the usual places that nobody has looked at yet. After those, whoever is
    /// left hides somewhere else, maybe upstairs. Then it is a tile that the unit can get to and
    /// that nobody sees now: one that nobody has ever seen, or else the one that was seen longest
    /// ago. Of equal ones, it is the one with the cheapest way there, and then the first by
    /// position. When everything is in view, it is the first of the usual places again.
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

    /// Return how many steps of a path come before a closed door that has no room to open, because
    /// of an obstacle or of somebody who was last known to stand there. That is all of them if
    /// there is no such door.
    ///
    /// A bot tries such a door once a turn and waits the rest of it. Whoever is behind it can still
    /// open it, because the door swings toward them.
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

/// Return the hit chance of a shot, scaled by how hard the weapon hits and rounded down.
fn worth_of_shot(shooter: Shooter<'_>, odds: &ShotOdds) -> i64 {
    let weapon = shooter.weapon;
    let twice_the_damage = i64::from(weapon.damage_low) + i64::from(weapon.damage_high);
    (i64::from(odds.chance) * twice_the_damage).div_euclid(2 * TYPICAL_DAMAGE)
}

/// List where the enemy might be when nobody knows: as far from the middle of the map as this team
/// started, but on the opposite side, then in the middle, and then near the northwest, northeast,
/// southeast and southwest corners.
///
/// Where the team started is the average of its units, rounded down. On a small map, some of these
/// places are outside of it.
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

/// Return the tile nearest to a place on the ground that somebody can stand on.
///
/// Of two that are equally near, it is the first by position. When nobody can stand anywhere on the
/// ground, it is `here`.
fn open_tile_near(grid: &TerrainGrid, place: Position, here: Position) -> Position {
    let spots = grid.spots().iter().filter(|spot| spot.is_standable());
    spots
        .map(Spot::position)
        .filter(|tile| tile.level == 0)
        .min_by_key(|tile| (place.distance_squared(*tile), *tile))
        .unwrap_or(here)
}

/// Find a tile in a list that is in the order of the positions.
fn find(stops: &[Stop], tile: Position) -> Option<&Stop> {
    let index = stops.binary_search_by_key(&tile, |stop| stop.tile).ok()?;
    stops.get(index)
}

/// List the steps to a tile, without the one where the path starts.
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

//! What units do: they move, use doors, fire and throw grenades.

use crate::events::{Event, Order, ShotResult};
use crate::explosions::{blast_tiles, glass_in_the_way, obstacles_in_blast};
use crate::map_data::{ANYTHING, EXPLOSIONS, Position};
use crate::shots::{critical_chance, has_shot, shot_odds};
use crate::sight::{self, Flight};

use super::Battle;
use super::battlefield::unit::Unit;

impl Battle {
    /// Do what a legal order says.
    pub(super) fn carry_out(&mut self, order: Order) {
        match order {
            Order::Move { unit, path } => {
                self.state.battlefield.change(unit, Unit::use_one_action);
                self.walk(unit, &path);
            }
            Order::Shoot { unit, target } => {
                self.state.battlefield.change(unit, Unit::use_all_actions);
                self.fire(unit, target, false);
            }
            Order::ThrowGrenade { unit, at } => self.throw(unit, at),
            Order::Overwatch { unit } => {
                self.state.battlefield.change(unit, |unit| {
                    unit.use_all_actions();
                    unit.go_on_overwatch();
                });
                self.record(Event::OverwatchSet { unit });
            }
            Order::Reload { unit } => {
                self.state.battlefield.change(unit, |unit| {
                    unit.use_one_action();
                    unit.reload();
                });
                self.record(Event::Reloaded { unit });
            }
            Order::UseDoor { unit, door } => {
                self.state.battlefield.change(unit, Unit::use_one_action);
                self.use_door(unit, door);
            }
            Order::EndTurn {} => self.end_turn(),
        }
    }

    /// Say whether a unit has a line of fire to an enemy its team can see.
    pub(super) fn can_target(&self, unit: u32, target: u32) -> bool {
        let is_in_view = |team| self.known(team).spotted().contains(&target);
        let (Some(shooter), Some(enemy)) = (self.unit(unit), self.unit(target)) else {
            return false;
        };
        self.team_of(unit).is_some_and(is_in_view)
            && has_shot(
                self.grid(),
                shooter.shooter(),
                shooter.position(),
                enemy.position(),
            )
    }

    /// Take one step after the other, until something is in the way or the unit is dead.
    ///
    /// Enemies on overwatch look twice at a step through a door: when it opens, and after the step.
    fn walk(&mut self, unit: u32, path: &[Position]) {
        for &step in path {
            let Some(from) = self.unit(unit).map(Unit::position) else {
                return;
            };
            let doors = self.grid().closed_doors_between(from, step);
            if !doors.iter().all(|&door| self.use_door(unit, door)) {
                return;
            }
            if !doors.is_empty() && !self.survives_overwatch(unit) {
                return;
            }
            // Somebody unseen can be in the way.
            if !self.state.battlefield.move_unit(unit, step) {
                return;
            }
            for enemy in self.enemies_of(unit) {
                let known = self.state.battlefield.knowledge_mut(enemy);
                if known.spotted().contains(&unit) {
                    // Whoever watches this step knows where it leads, even if that is out of sight.
                    known.locate(unit, step);
                }
            }
            self.record(Event::UnitMoved { unit, to: step });
            self.refresh_sight();
            if !self.survives_overwatch(unit) {
                return;
            }
        }
    }

    /// Let every enemy on overwatch that sees a moving unit fire, and say whether it lives.
    fn survives_overwatch(&mut self, unit: u32) -> bool {
        let team = self.team_of(unit);
        let enemies = team.map(|team| self.state.battlefield.enemy_units(team));
        let watchers: Vec<u32> = enemies
            .into_iter()
            .flatten()
            .filter(|enemy| enemy.is_on_overwatch())
            .map(Unit::id)
            .collect();
        for watcher in watchers {
            if self.can_target(watcher, unit) {
                let battlefield = &mut self.state.battlefield;
                battlefield.change(watcher, Unit::end_overwatch);
                self.fire(watcher, unit, true);
                if self.unit(unit).is_none() {
                    return false;
                }
            }
        }
        true
    }

    /// Open or close a door, and say whether it could move.
    fn use_door(&mut self, unit: u32, door: u32) -> bool {
        let others: Vec<(u32, Position)> = self
            .units()
            .into_iter()
            .filter(|other| other.id() != unit)
            .map(|other| (other.id(), other.position()))
            .collect();
        let is_taken = |space| others.iter().any(|&(_, position)| position == space);
        if self.grid().can_swing(door, is_taken)
            && let Some(is_open) = self.state.battlefield.use_door(door)
        {
            self.record(Event::DoorUsed {
                unit,
                door,
                is_open,
            });
            self.refresh_sight();
            return true;
        }
        self.record(Event::DoorBlocked { unit, door });
        let obstacle = self.grid().obstacle(door);
        let space = obstacle.and_then(|there| there.data().swings_into);
        for (other, position) in others {
            if Some(position) == space {
                // Each of the two now knows that somebody is on the other side of the door.
                self.reveal(unit);
                self.reveal(other);
            }
        }
        false
    }

    /// Fire at an enemy. The dice roll for a hit, then for a critical one, then for the damage.
    ///
    /// A shot on overwatch is never critical and does not roll for that.
    fn fire(&mut self, unit: u32, target: u32, is_reaction: bool) {
        let battlefield = &mut self.state.battlefield;
        battlefield.change(unit, Unit::use_one_shot);
        let (Some(shooter), Some(enemy)) = (self.unit(unit), self.unit(target)) else {
            return;
        };
        let odds = shot_odds(
            self.grid(),
            shooter.shooter(),
            shooter.position(),
            enemy.position(),
            is_reaction,
        );
        let weapon = &shooter.setup().weapon;
        let critical = critical_chance(self.grid().rules(), weapon, &odds);
        let (cover_damage, tears) = (weapon.cover_damage, weapon.tears);
        let (damage_low, damage_high) = (weapon.damage_low, weapon.damage_high);

        let roll = self.state.random.roll(1, 100);
        let result = if roll <= odds.chance {
            if !is_reaction && self.state.random.roll(1, 100) <= critical {
                ShotResult::Critical
            } else {
                ShotResult::Hit
            }
        } else if roll <= odds.chance + odds.cover.amount {
            ShotResult::Cover
        } else {
            ShotResult::Miss
        };
        self.record(Event::ShotFired {
            unit,
            target,
            start: odds.start,
            end: odds.end,
            reaction: is_reaction,
            chance: odds.chance,
            cover: odds.cover.amount,
            flanked: odds.is_flanked,
            roll,
            result,
        });
        self.reveal(unit);
        let panes = sight::shattered_by(self.grid(), odds.start, odds.end, Flight::Line);
        self.shatter(&panes, unit);
        if let Some(owner) = odds.cover.owner
            && (result == ShotResult::Cover || tears)
        {
            let damage = self.damage(&[owner], cover_damage, ANYTHING);
            self.report(damage, unit);
        }
        let extra = match result {
            ShotResult::Cover | ShotResult::Miss => return,
            ShotResult::Hit => 0,
            ShotResult::Critical => self.grid().rules().critical_damage,
        };
        let damage = self.state.random.roll(damage_low, damage_high) + extra;
        self.hurt(target, damage, unit);
        self.after_losses();
    }

    fn throw(&mut self, unit: u32, at: Position) {
        let Some(thrower) = self.unit(unit) else {
            return;
        };
        let Some(grenade) = thrower.grenades().first().cloned() else {
            return;
        };
        let glass = glass_in_the_way(self.grid(), thrower.position(), at);
        self.state.battlefield.change(unit, |unit| {
            unit.use_all_actions();
            unit.use_one_grenade();
        });
        self.shatter(&glass, unit);
        // Break things first, because only what is still there after that protects anybody.
        let obstacles = obstacles_in_blast(self.grid(), at, &grenade);
        let damage = self.damage(&obstacles, grenade.wall_damage, EXPLOSIONS);
        let tiles = blast_tiles(self.grid(), at, grenade.blast);
        let victims: Vec<u32> = self
            .units()
            .into_iter()
            .filter(|person| tiles.contains(&person.position()))
            .map(Unit::id)
            .collect();
        self.record(Event::GrenadeExploded { unit, at, tiles });
        self.report(damage, unit);
        for victim in victims {
            self.hurt(victim, grenade.damage, unit);
        }
        self.after_losses();
    }
}

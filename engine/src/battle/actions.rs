//! What units do: they move, use doors, fire and throw grenades.
//!
//! In which order things happen is a rule: `docs/rules.md#the-order-of-events`.

use crate::events::{Event, Order, ShotResult};
use crate::explosions::{blast_tiles, glass_in_the_way, obstacles_in_blast};
use crate::map_data::{ANYTHING, EXPLOSIONS, Position};
use crate::shots::{critical_chance, shot_odds};
use crate::sight::{self, Flight};

use super::battlefield::unit::Unit;
use super::referee::Referee;

impl Referee<'_> {
    pub(super) fn carry_out(&mut self, order: Order) {
        match order {
            Order::Move { unit, path } => {
                self.battlefield().change(unit, Unit::use_one_action);
                self.walk(unit, &path);
            }
            Order::Shoot { unit, target } => {
                self.battlefield().change(unit, Unit::use_all_actions);
                self.fire(unit, target, false);
            }
            Order::ThrowGrenade { unit, at } => self.throw(unit, at),
            Order::Overwatch { unit } => {
                self.battlefield().change(unit, |unit| {
                    unit.use_all_actions();
                    unit.go_on_overwatch();
                });
                self.record(Event::OverwatchSet { unit });
            }
            Order::Reload { unit } => {
                self.battlefield().change(unit, |unit| {
                    unit.use_one_action();
                    unit.reload();
                });
                self.record(Event::Reloaded { unit });
            }
            Order::UseDoor { unit, door } => {
                self.battlefield().change(unit, Unit::use_one_action);
                self.use_door(unit, door);
            }
            Order::EndTurn {} => self.end_turn(),
        }
    }

    /// Take the steps of a move, one after the other. Enemies on overwatch can fire after each of
    /// them, and also when a door on the way opens, before the step through it.
    ///
    /// The order was allowed by what the team knew. Whatever it did not know comes out here, and
    /// ends the move.
    fn walk(&mut self, unit: u32, path: &[Position]) {
        for &step in path {
            let Some(from) = self.battle.unit(unit).map(Unit::position) else {
                return;
            };
            let doors = self.battle.grid().closed_doors_between(from, step);
            if !doors.iter().all(|&door| self.use_door(unit, door)) {
                return;
            }
            if !doors.is_empty() && !self.survives_overwatch(unit) {
                return;
            }
            // `move_unit` refuses when somebody is on the tile. The order was checked against
            // everybody the team saw then, so this is somebody it did not see.
            if !self.battlefield().move_unit(unit, step) {
                return;
            }
            // `spotted` is still from before this step, because nobody has looked around yet. So an
            // enemy who watched the unit start the step learns where it went, even when that is out
            // of sight.
            for enemy in self.enemies_of(unit) {
                let known = self.battlefield().knowledge_mut(enemy);
                if known.spotted().contains(&unit) {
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

    /// Let every enemy on overwatch who has a shot at a unit fire, in the order of their IDs. The
    /// answer is whether the unit is still alive.
    fn survives_overwatch(&mut self, unit: u32) -> bool {
        let team = self.battle.team_of(unit);
        let enemies = team.map(|team| self.battle.state.battlefield.enemy_units(team));
        let watchers: Vec<u32> = enemies
            .into_iter()
            .flatten()
            .filter(|enemy| enemy.is_on_overwatch())
            .map(Unit::id)
            .collect();
        // Who has a shot is asked again for each of them, because the shot before can have broken
        // something. Whoever has none stays on overwatch.
        for watcher in watchers {
            if self.battle.can_target(watcher, unit) {
                let battlefield = self.battlefield();
                battlefield.change(watcher, Unit::end_overwatch);
                self.fire(watcher, unit, true);
                if self.battle.unit(unit).is_none() {
                    return false;
                }
            }
        }
        true
    }

    /// Try to open or close a door, and say whether it moved.
    ///
    /// This asks who is really in the way. `Battle::check` could not, because its refusal would
    /// tell the team about somebody it does not see.
    fn use_door(&mut self, unit: u32, door: u32) -> bool {
        let others: Vec<(u32, Position)> = self
            .battle
            .units()
            .into_iter()
            .filter(|other| other.id() != unit)
            .map(|other| (other.id(), other.position()))
            .collect();
        let is_taken = |space| others.iter().any(|&(_, position)| position == space);
        if self.battle.grid().can_swing(door, is_taken)
            && let Some(is_open) = self.battlefield().use_door(door)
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
        let obstacle = self.battle.grid().obstacle(door);
        let space = obstacle.and_then(|there| there.data().swings_into);
        for (other, position) in others {
            if Some(position) == space {
                // The two met at the door, so each team learns where the other one's unit is.
                self.reveal(unit);
                self.reveal(other);
            }
        }
        false
    }

    /// Fire at an enemy.
    ///
    /// Both sim engines have to roll the dice in the same order: for the hit, then for a critical
    /// hit, then for the damage. Only a hit rolls again, and a shot on overwatch never rolls for a
    /// critical one. The roll for the damage comes after the glass and the cover have been dealt
    /// with.
    fn fire(&mut self, unit: u32, target: u32, is_reaction: bool) {
        let battlefield = self.battlefield();
        battlefield.change(unit, Unit::use_one_shot);
        let (Some(shooter), Some(enemy)) = (self.battle.unit(unit), self.battle.unit(target))
        else {
            return;
        };
        let odds = shot_odds(
            self.battle.grid(),
            shooter.shooter(),
            shooter.position(),
            enemy.position(),
            is_reaction,
        );
        let weapon = &shooter.setup().weapon;
        let critical = critical_chance(self.battle.grid().rules(), weapon, &odds);
        let (cover_damage, tears) = (weapon.cover_damage, weapon.tears);
        let (damage_low, damage_high) = (weapon.damage_low, weapon.damage_high);

        let roll = self.battle.state.random.roll(1, 100);
        // One roll decides between three things. With a chance of 60 and 20 for the cover, 1 to 60
        // hits, 61 to 80 hits the cover, and 81 to 100 hits nothing.
        let result = if roll <= odds.chance {
            if !is_reaction && self.battle.state.random.roll(1, 100) <= critical {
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
        let panes = sight::shattered_by(self.battle.grid(), odds.start, odds.end, Flight::Line);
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
            ShotResult::Critical => self.battle.grid().rules().critical_damage,
        };
        let damage = self.battle.state.random.roll(damage_low, damage_high) + extra;
        self.hurt(target, damage, unit);
        self.after_losses();
    }

    fn throw(&mut self, unit: u32, at: Position) {
        let Some(thrower) = self.battle.unit(unit) else {
            return;
        };
        let Some(grenade) = thrower.grenades().first().cloned() else {
            return;
        };
        let glass = glass_in_the_way(self.battle.grid(), thrower.position(), at);
        self.battlefield().change(unit, |unit| {
            unit.use_all_actions();
            unit.use_one_grenade();
        });
        self.shatter(&glass, unit);
        // Things break before anybody is hurt, because only what still stands then protects people.
        // The events are told in another order: the explosion first, and then what it broke.
        let obstacles = obstacles_in_blast(self.battle.grid(), at, &grenade);
        let damage = self.damage(&obstacles, grenade.wall_damage, EXPLOSIONS);
        let tiles = blast_tiles(self.battle.grid(), at, grenade.blast);
        let victims: Vec<u32> = self
            .battle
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

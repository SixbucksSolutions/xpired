//! Who sees what, and who learns of what happened.

use crate::events::{Event, Side, UNKNOWN_UNIT};
use crate::map_data::Position;

use super::Battle;
use super::unit::Unit;

impl Battle {
    /// Work out what both sides see now, and tell them what changed. The soldiers come first.
    pub(super) fn refresh_sight(&mut self) {
        for side in Side::BOTH {
            let mut now: Vec<Position> = Vec::new();
            for unit in self.units.values() {
                if unit.is_alive() && unit.side() == side {
                    let view = self
                        .field
                        .view(unit.id(), unit.position(), unit.setup().sight);
                    now.extend(view);
                }
            }
            now.sort_unstable();
            now.dedup();
            self.change_sight(side, now);
            self.update_spotted(side);
        }
    }

    fn change_sight(&mut self, side: Side, now: Vec<Position>) {
        let time = self.events.len();
        let [gained, lost] = self.known.of_mut(side).look(now, time);
        if !gained.is_empty() || !lost.is_empty() {
            self.record(Event::SightChanged {
                side,
                gained: self.numbers(&gained),
                lost: self.numbers(&lost),
            });
        }
    }

    fn update_spotted(&mut self, side: Side) {
        let enemies: Vec<(u32, Position)> = self
            .living(side.other())
            .map(|enemy| (enemy.id(), enemy.position()))
            .collect();
        for (unit, position) in enemies {
            let known = self.known.of_mut(side);
            let news = if known.sees(position) {
                known.locate(unit, position);
                let is_new = known.spot(unit);
                is_new.then_some(Event::UnitSpotted { side, unit })
            } else {
                let is_lost = known.lose(unit);
                is_lost.then_some(Event::UnitLost { side, unit })
            };
            if let Some(event) = news {
                self.record(event);
            }
        }
    }

    /// Tell the enemy where a unit is that it does not see.
    pub(super) fn reveal(&mut self, unit: u32) {
        let (side, at) = (self.who(unit).side().other(), self.who(unit).position());
        let known = self.known.of_mut(side);
        if !known.spotted().contains(&unit) {
            known.locate(unit, at);
            self.record(Event::UnitRevealed { side, unit, at });
        }
    }

    /// Add an event to everything that happened, and to what each side knows if it learns of it.
    pub(super) fn record(&mut self, event: Event) {
        for side in Side::BOTH {
            if let Some(known) = self.as_known_to(side, &event) {
                self.known.of_mut(side).learn(known);
            }
        }
        self.events.push(event);
    }

    /// Return what a side learns from an event, or None if it learns nothing.
    fn as_known_to(&self, me: Side, event: &Event) -> Option<Event> {
        // Orders and what a side sees are its own business.
        if let Event::OrderGiven { side, .. }
        | Event::SightChanged { side, .. }
        | Event::UnitSpotted { side, .. }
        | Event::UnitLost { side, .. }
        | Event::UnitRevealed { side, .. } = event
            && *side != me
        {
            return None;
        }
        // What happens to somebody out of view goes unnoticed.
        if let Event::UnitMoved { unit, .. }
        | Event::UnitDamaged { unit, .. }
        | Event::UnitKilled { unit, .. }
        | Event::OverwatchSet { unit }
        | Event::Reloaded { unit } = event
            && !self.knows(me, *unit)
        {
            return None;
        }
        if let Event::UnitSpotted { side, unit } = event {
            return Some(sighting(*side, self.who(*unit)));
        }
        let mut learned = event.clone();
        if let Event::BattleStarted(setup) = &mut learned {
            setup.units.retain(|unit| unit.side == me);
        }
        // Everybody notices these, but not always who did it.
        if let Event::UnitRevealed { unit, .. }
        | Event::ShotFired { unit, .. }
        | Event::GrenadeExploded { unit, .. }
        | Event::DoorUsed { unit, .. }
        | Event::DoorBlocked { unit, .. }
        | Event::UnitKilled { by: unit, .. } = &mut learned
            && !self.knows(me, *unit)
        {
            *unit = UNKNOWN_UNIT;
        }
        Some(learned)
    }

    /// Say whether a side can tell who a unit is.
    fn knows(&self, side: Side, unit: u32) -> bool {
        self.who(unit).side() == side || self.known(side).spotted().contains(&unit)
    }

    /// Return the numbers that events have for these tiles, from the lowest to the highest.
    fn numbers(&self, tiles: &[Position]) -> Vec<u32> {
        let (width, height) = self.grid().size();
        let number = |tile: &Position| {
            let row = i64::from(tile.y) + i64::from(height) * i64::from(tile.level);
            u32::try_from(i64::from(tile.x) + i64::from(width) * row).ok()
        };
        let mut numbers: Vec<u32> = tiles.iter().filter_map(number).collect();
        numbers.sort_unstable();
        numbers
    }
}

/// Describe an enemy as it is when a side spots it.
fn sighting(side: Side, enemy: &Unit) -> Event {
    let mut setup = enemy.setup().clone();
    setup.position = enemy.position();
    Event::EnemySighted {
        side,
        unit: Box::new(setup),
        hp: enemy.hp(),
        overwatch: enemy.is_on_overwatch(),
    }
}

//! Who sees what, and who learns of what happened.

use crate::events::{Event, TeamId, UNKNOWN_UNIT};
use crate::map_data::Position;

use super::Battle;
use super::battlefield::Watcher;
use super::unit::Unit;

impl Battle {
    /// Work out what both teams see now, and tell them what changed. The soldiers come first.
    pub(super) fn refresh_sight(&mut self) {
        for team in TeamId::BOTH {
            let squad = self.units.values();
            let watchers = squad.filter(|unit| unit.is_alive() && unit.team() == team);
            let now = self.field.seen_by(watchers.map(|unit| Watcher {
                unit: unit.id(),
                from: unit.position(),
                radius: unit.setup().sight,
            }));
            self.change_sight(team, now);
            self.update_spotted(team);
        }
    }

    fn change_sight(&mut self, team: TeamId, now: Vec<Position>) {
        let time = self.events.len();
        let [gained, lost] = self.known.of_mut(team).look(now, time);
        if !gained.is_empty() || !lost.is_empty() {
            self.record(Event::SightChanged {
                team,
                gained: self.numbers(&gained),
                lost: self.numbers(&lost),
            });
        }
    }

    fn update_spotted(&mut self, team: TeamId) {
        let enemies: Vec<(u32, Position)> = self
            .living(team.other())
            .map(|enemy| (enemy.id(), enemy.position()))
            .collect();
        for (unit, position) in enemies {
            let known = self.known.of_mut(team);
            let news = if known.sees(position) {
                known.locate(unit, position);
                let is_new = known.spot(unit);
                is_new.then_some(Event::UnitSpotted { team, unit })
            } else {
                let is_lost = known.lose(unit);
                is_lost.then_some(Event::UnitLost { team, unit })
            };
            if let Some(event) = news {
                self.record(event);
            }
        }
    }

    /// Tell the enemy where a unit is that it does not see.
    pub(super) fn reveal(&mut self, unit: u32) {
        let (team, at) = (self.who(unit).team().other(), self.who(unit).position());
        let known = self.known.of_mut(team);
        if !known.spotted().contains(&unit) {
            known.locate(unit, at);
            self.record(Event::UnitRevealed { team, unit, at });
        }
    }

    /// Add an event to everything that happened, and to what each team knows if it learns of it.
    pub(super) fn record(&mut self, event: Event) {
        for team in TeamId::BOTH {
            if let Some(known) = self.as_known_to(team, &event) {
                self.known.of_mut(team).learn(known);
            }
        }
        self.events.push(event);
    }

    /// Return what a team learns from an event, or None if it learns nothing.
    fn as_known_to(&self, me: TeamId, event: &Event) -> Option<Event> {
        // Orders and what a team sees are its own business.
        if let Event::OrderGiven { team, .. }
        | Event::SightChanged { team, .. }
        | Event::UnitSpotted { team, .. }
        | Event::UnitLost { team, .. }
        | Event::UnitRevealed { team, .. } = event
            && *team != me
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
        if let Event::UnitSpotted { team, unit } = event {
            return Some(sighting(*team, self.who(*unit)));
        }
        let mut learned = event.clone();
        if let Event::BattleStarted(setup) = &mut learned {
            setup.units.retain(|unit| unit.team == me);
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

    /// Say whether a team can tell who a unit is.
    fn knows(&self, team: TeamId, unit: u32) -> bool {
        self.who(unit).team() == team || self.known(team).spotted().contains(&unit)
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

/// Describe an enemy as it is when a team spots it.
fn sighting(team: TeamId, enemy: &Unit) -> Event {
    let mut setup = enemy.setup().clone();
    setup.position = enemy.position();
    Event::EnemySighted {
        team,
        unit: Box::new(setup),
        hp: enemy.hp(),
        overwatch: enemy.is_on_overwatch(),
    }
}

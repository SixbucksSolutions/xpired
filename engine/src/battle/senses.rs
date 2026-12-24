//! Who sees what, and who learns of what happened.

use crate::events::{BattleSetup, Event, TeamBriefing, TeamId, UNKNOWN_UNIT};
use crate::map_data::Position;

use super::battlefield::unit::Unit;
use super::referee::Referee;

impl Referee<'_> {
    /// Work out what every team sees now, and tell it what changed.
    pub(super) fn refresh_sight(&mut self) {
        for team in self.battle.teams() {
            let now = self.battlefield().seen_by(team);
            self.change_sight(team, now);
            self.update_spotted(team);
        }
    }

    fn change_sight(&mut self, team: TeamId, now: Vec<Position>) {
        let time = self.battle.state.event_count;
        let known = self.battlefield().knowledge_mut(team);
        let [gained, lost] = known.look(now, time);
        if !gained.is_empty() || !lost.is_empty() {
            self.record(Event::SightChanged {
                team,
                gained: self.numbers(&gained),
                lost: self.numbers(&lost),
            });
        }
    }

    fn update_spotted(&mut self, team: TeamId) {
        let enemies = self.battle.state.battlefield.enemy_units(team);
        let enemies: Vec<(u32, Position)> = enemies
            .into_iter()
            .map(|enemy| (enemy.id(), enemy.position()))
            .collect();
        for (unit, position) in enemies {
            let known = self.battlefield().knowledge_mut(team);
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

    /// Tell the enemies where a unit is, if they do not see it.
    pub(super) fn reveal(&mut self, unit: u32) {
        let Some(at) = self.battle.unit(unit).map(Unit::position) else {
            return;
        };
        for team in self.enemies_of(unit) {
            let known = self.battlefield().knowledge_mut(team);
            if !known.spotted().contains(&unit) {
                known.locate(unit, at);
                self.record(Event::UnitRevealed { team, unit, at });
            }
        }
    }

    /// List the teams that fight against the team of a unit.
    pub(super) fn enemies_of(&self, unit: u32) -> Vec<TeamId> {
        let team = self.battle.team_of(unit);
        let enemies = team.map(|team| self.battle.state.battlefield.enemies_of(team));
        enemies.into_iter().flatten().collect()
    }

    /// Write down an event, and what each team learns from it.
    pub(super) fn record(&mut self, event: Event) {
        for team in self.battle.teams() {
            if let Some(known) = self.as_known_to(team, &event) {
                self.outcome.learned.entry(team).or_default().push(known);
            }
        }
        self.outcome.events.push(event);
        self.battle.state.event_count += 1;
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
        if let Event::BattleStarted(setup) = event {
            return Some(briefing(me, setup));
        }
        if let Event::UnitSpotted { team, unit } = event {
            return self
                .battle
                .unit(*unit)
                .map(|enemy| self.sighting(*team, enemy));
        }
        let mut learned = event.clone();
        // Whoever learns of one of these does not always see who did it.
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
        self.battle.team_of(unit) == Some(team) || self.battle.known(team).spotted().contains(&unit)
    }

    /// Return the numbers that events have for these tiles, from the lowest to the highest.
    fn numbers(&self, tiles: &[Position]) -> Vec<u32> {
        let (width, height) = self.battle.grid().size();
        let number = |tile: &Position| {
            let row = i64::from(tile.y) + i64::from(height) * i64::from(tile.level);
            u32::try_from(i64::from(tile.x) + i64::from(width) * row).ok()
        };
        let mut numbers: Vec<u32> = tiles.iter().filter_map(number).collect();
        numbers.sort_unstable();
        numbers
    }

    /// Describe an enemy as it is when a team spots it.
    fn sighting(&self, team: TeamId, enemy: &Unit) -> Event {
        let mut setup = enemy.setup().clone();
        setup.position = enemy.position();
        setup.team = self.battle.team_of(enemy.id()).unwrap_or(setup.team);
        Event::EnemySighted {
            team,
            unit: Box::new(setup),
            hp: enemy.hp(),
            overwatch: enemy.is_on_overwatch(),
        }
    }
}

/// Describe the start of a battle for a team.
fn briefing(team: TeamId, setup: &BattleSetup) -> Event {
    let units = setup.units.iter().filter(|unit| unit.team == team);
    Event::TeamBriefed(Box::new(TeamBriefing {
        team,
        max_turns: setup.max_turns,
        rules: setup.rules,
        map: setup.map.clone(),
        units: units.cloned().collect(),
    }))
}

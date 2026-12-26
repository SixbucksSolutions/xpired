//! Who sees what, and who learns of what happened.

use crate::events::{BattleSetup, Event, TeamBriefing, TeamId, UNKNOWN_UNIT};
use crate::map_data::Position;
use crate::sight;

use super::battlefield::unit::Unit;
use super::referee::Referee;

impl Referee<'_> {
    /// Let every team look around, in the order of their turns, and record what is new for each of
    /// them.
    ///
    /// This MUST come after everything that can change what somebody sees: a step, a door,
    /// something that breaks, a death that does not end the battle. Until then,
    /// `BattlefieldKnowledge` has what the teams saw before. Some of the code depends on that, such
    /// as `walk`.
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

    /// Compare every living enemy with the tiles that the team sees now. The events come in the
    /// order of the enemies' IDs, spotted and lost ones mixed.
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

    /// Tell the enemies of a unit where it is, because they met it at a door. Those who see it know
    /// that already.
    pub(super) fn reveal(&mut self, unit: u32) {
        let at = self.battle.living(unit).position();
        for team in self.enemies_of(unit) {
            self.give_away(team, unit, at);
        }
    }

    /// Tell the enemies of a unit from where its shot came into their view, on the line from `start`
    /// to `end`. Those who see the unit know more than that already.
    pub(super) fn reveal_shot(&mut self, unit: u32, start: Position, end: Position) {
        for team in self.enemies_of(unit) {
            let at = self.last_out_of_view(team, unit, start, end);
            self.give_away(team, unit, at);
        }
    }

    fn give_away(&mut self, team: TeamId, unit: u32, at: Position) {
        let known = self.battlefield().knowledge_mut(team);
        if !known.spotted().contains(&unit) {
            known.locate(unit, at);
            self.record(Event::UnitRevealed { team, unit, at });
        }
    }

    /// Return the last tile on the way of a shot that a team does not see, before the shot comes into
    /// its view. The team does not see the shooter.
    ///
    /// This goes from the target back to the shooter. The shot can start beside the shooter, on a tile
    /// that the team sees, because sight counts to where somebody stands and not to where they lean.
    /// Then it is the shooter's own tile, which comes right before that one. The rule is in
    /// `docs/rules.md#a-shot-from-out-of-view`.
    fn last_out_of_view(
        &self,
        team: TeamId,
        unit: u32,
        start: Position,
        end: Position,
    ) -> Position {
        let known = self.battle.known(team);
        sight::tiles_below(self.battle.grid(), end, start)
            .into_iter()
            .chain([start])
            .find(|&tile| !known.sees(tile))
            .unwrap_or_else(|| self.battle.living(unit).position())
    }

    pub(super) fn enemies_of(&self, unit: u32) -> Vec<TeamId> {
        let team = self.battle.team_with(unit);
        self.battle.state.battlefield.enemies_of(team).collect()
    }

    /// Write down that something has happened, and what each team learns from it.
    ///
    /// Every event goes through here. What a team learns depends on what it sees at this moment, so
    /// it cannot be worked out later from the list of events.
    pub(super) fn record(&mut self, event: Event) {
        for team in self.battle.teams() {
            if let Some(known) = self.as_known_to(team, &event) {
                self.outcome.learned.entry(team).or_default().push(known);
            }
        }
        self.outcome.events.push(event);
        self.battle.state.event_count += 1;
    }

    /// Return what the team `me` learns from an event, or `None` if it learns nothing.
    ///
    /// The rules for this are in `docs/rules.md#what-a-team-knows`.
    ///
    /// This names every kind of event, and MUST NOT get a `_` for the others. So whoever adds a kind
    /// cannot compile it before they have decided here what each team learns of it.
    fn as_known_to(&self, me: TeamId, event: &Event) -> Option<Event> {
        let mut learned = event.clone();
        let is_told = match &mut learned {
            // Everybody learns all of it.
            Event::TurnStarted { .. }
            | Event::ObstacleDamaged { .. }
            | Event::BuildingWeakened { .. }
            | Event::BuildingCollapsed { .. }
            | Event::BattleEnded { .. } => true,

            // This is the business of one team.
            Event::OrderGiven { team, .. }
            | Event::SightChanged { team, .. }
            | Event::UnitLost { team, .. } => *team == me,
            // `reveal` leaves out every team that sees the unit, so this team does not know who it is.
            Event::UnitRevealed { team, unit, .. } => {
                *unit = UNKNOWN_UNIT;
                *team == me
            }

            // Only whoever sees the unit notices.
            Event::UnitMoved { unit, .. }
            | Event::UnitDamaged { unit, .. }
            | Event::OverwatchSet { unit }
            | Event::Reloaded { unit } => self.knows(me, *unit),
            Event::UnitKilled { unit, by } => {
                self.hide(me, by);
                self.knows(me, *unit)
            }

            // Everybody notices, and only whoever sees the unit learns who did it.
            Event::ShotFired {
                unit,
                start,
                end,
                chance,
                cover,
                flanked,
                roll,
                ..
            } => {
                if !self.knows(me, *unit) {
                    *start = self.last_out_of_view(me, *unit, *start, *end);
                    // The chance depends on the distance. With many shots, so does what they rolled:
                    // a hit with 60 says that the chance was at least that. Which cover counts
                    // depends on where the line starts, so it could rule out the tile that the team
                    // is told.
                    (*chance, *cover, *flanked, *roll) = (None, None, None, None);
                    *unit = UNKNOWN_UNIT;
                }
                true
            }
            Event::GrenadeExploded { unit, .. }
            | Event::DoorUsed { unit, .. }
            | Event::DoorBlocked { unit, .. } => {
                self.hide(me, unit);
                true
            }

            // A team learns something else in the place of these two.
            Event::BattleStarted(setup) => return Some(briefing(me, setup)),
            Event::UnitSpotted { team, unit } => {
                return (*team == me).then(|| self.sighting(me, self.battle.living(*unit)));
            }
            #[expect(
                clippy::unreachable,
                reason = "Only this function makes these two, and nothing records what it returns"
            )]
            Event::TeamBriefed(_) | Event::EnemySighted { .. } => {
                unreachable!("Something was recorded that only a team is told.")
            }
        };
        is_told.then_some(learned)
    }

    /// Put [`UNKNOWN_UNIT`] in the place of somebody whom a team does not see.
    fn hide(&self, team: TeamId, unit: &mut u32) {
        if !self.knows(team, *unit) {
            *unit = UNKNOWN_UNIT;
        }
    }

    /// Say whether a team can tell who somebody is: one of its own, alive or dead, or an enemy in
    /// view.
    fn knows(&self, team: TeamId, unit: u32) -> bool {
        self.battle.team_with(unit) == team || self.battle.known(team).spotted().contains(&unit)
    }

    /// Return the numbers that events have for tiles, from the lowest to the highest.
    ///
    /// They count along X first, then Y, then level. On a map 10 wide, the tile at x 3 and y 2 on
    /// the ground is 3 + 10 * 2 = 23. This is not the number that a tile has in
    /// `TerrainGrid::spots`. That one counts only tiles that exist, in the order of positions,
    /// which goes by X first.
    fn numbers(&self, tiles: &[Position]) -> Vec<u32> {
        let size = self.battle.grid().size();
        let mut numbers: Vec<u32> = tiles.iter().map(|&tile| number_of(tile, size)).collect();
        numbers.sort_unstable();
        numbers
    }

    /// Describe an enemy to a team that has just spotted it. It is the setup of the enemy, with the
    /// position and the team that it has now.
    fn sighting(&self, team: TeamId, enemy: &Unit) -> Event {
        let mut setup = enemy.setup().clone();
        setup.position = enemy.position();
        setup.team = self.battle.team_with(enemy.id());
        Event::EnemySighted {
            team,
            unit: Box::new(setup),
            hp: enemy.hp(),
            overwatch: enemy.is_on_overwatch(),
        }
    }
}

/// Return the number of one tile, on a map with this width and height. `Referee::numbers` explains
/// it.
///
/// The highest one that a map allows fits into 32 bits. The steps on the way there use 64.
#[expect(
    clippy::panic,
    reason = "`TerrainGrid::new` refuses a map that is too large for this"
)]
pub(super) fn number_of(tile: Position, (width, height): (i32, i32)) -> u32 {
    let row = i64::from(tile.y) + i64::from(height) * i64::from(tile.level);
    let Ok(number) = u32::try_from(i64::from(tile.x) + i64::from(width) * row) else {
        panic!("{tile:?} has no number on a map of {width} by {height} tiles.")
    };
    number
}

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

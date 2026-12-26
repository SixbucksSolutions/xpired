//! What to tell the player about an event.
//!
//! A text says nothing that the team does not know. Where an event has `UNKNOWN_UNIT`, nobody has that ID,
//! and it is "somebody out of view". A shot out of the dark comes "from an unknown source".

use std::collections::BTreeMap;

use xpired_engine::events::{EndReason, Event, Order, ShotResult, TeamId, UNKNOWN_UNIT};

use crate::story::{Story, refuse};
use crate::things::Building;

impl Story {
    /// Say in words what an event means, or `None` when the player does not want to read about it. This
    /// has to be asked before the story goes on, because a wall that breaks is gone after that.
    ///
    /// The header of the Adapter lists every event without a text, and a test compares the two. This names
    /// every kind of event, and MUST NOT get a `_` for the others. So nobody can add one without deciding
    /// what to tell the player.
    pub(crate) fn text_for(&self, event: &Event) -> Option<String> {
        Some(match event {
            Event::TeamBriefed(_) => "The battle begins.".to_owned(),
            Event::TurnStarted { turn, team } => {
                format!("Turn {turn} of the {} begins.", plural(*team))
            }
            Event::OrderGiven { order, .. } => return self.text_for_order(order),
            Event::EnemySighted { unit, .. } => format!("{} comes into view.", unit.name),
            Event::UnitLost { unit, .. } => format!("{} is out of view.", self.name(*unit)),
            // Whether it was a shot on overwatch is only about the shooter, and nobody knows that one.
            Event::ShotFired {
                unit: UNKNOWN_UNIT,
                target,
                result,
                ..
            } => {
                let target = self.name(*target);
                let result = match result {
                    ShotResult::Hit => format!("hits {target}"),
                    ShotResult::Critical => format!("hits {target} critically"),
                    ShotResult::Cover => format!("hits the cover of {target}"),
                    ShotResult::Miss => format!("misses {target}"),
                };
                format!("A shot from an unknown source {result}.")
            }
            Event::ShotFired {
                unit,
                target,
                reaction,
                result,
                ..
            } => {
                let reaction = if *reaction { " on overwatch" } else { "" };
                let result = match result {
                    ShotResult::Hit => "hits",
                    ShotResult::Critical => "lands a critical hit",
                    ShotResult::Cover => "hits the cover",
                    ShotResult::Miss => "misses",
                };
                let (shooter, target) = (self.name(*unit), self.name(*target));
                format!("{shooter} fires at {target}{reaction} and {result}.")
            }
            Event::GrenadeExploded { unit, .. } => {
                format!("{} throws a grenade.", self.name(*unit))
            }
            // Something that is only damaged still does everything that it did before.
            Event::ObstacleDamaged { obstacle, hp, .. } => {
                if *hp > 0 {
                    return None;
                }
                format!("Destroyed: {}.", self.kind(*obstacle))
            }
            Event::BuildingWeakened { building, team } => format!(
                "About to collapse: {}. It comes down when the {} end their turn.",
                self.standing_building(*building).name,
                plural(*team)
            ),
            Event::BuildingCollapsed { building, .. } => {
                let building = self.standing_building(*building);
                let last_seen = self.last_seen_in(building);
                format!("Collapsed: {}.{last_seen}", building.name)
            }
            Event::DoorUsed {
                unit,
                door,
                is_open,
            } => {
                let action = if *is_open { "opens" } else { "closes" };
                format!("{} {action} the {}.", self.name(*unit), self.kind(*door))
            }
            Event::DoorBlocked { unit, door } => {
                let is_open = self.scene.obstacles.get(door).and_then(|door| door.is_open);
                let action = if is_open == Some(true) {
                    "close"
                } else {
                    "open"
                };
                let (name, kind) = (self.name(*unit), self.kind(*door));
                format!("{name} cannot {action} the {kind}. Something is in its way.")
            }
            Event::UnitDamaged { unit, amount, hp } => {
                format!(
                    "{} loses {amount} health and has {hp} left.",
                    self.name(*unit)
                )
            }
            Event::UnitKilled { unit, .. } => format!("{} is dead.", self.name(*unit)),
            Event::OverwatchSet { unit } => format!("{} goes on overwatch.", self.name(*unit)),
            Event::Reloaded { unit } => format!("{} reloads.", self.name(*unit)),
            Event::BattleEnded {
                winner,
                reason,
                turn,
            } => match (winner, reason) {
                (Some(team), _) => format!("The {} win in turn {turn}.", plural(*team)),
                (None, EndReason::TurnLimit) => "Time has run out. Nobody wins.".to_owned(),
                (None, EndReason::Eliminated) => "Everybody is dead. Nobody wins.".to_owned(),
            },
            // The player sees both on the map, and there are too many of them to read. A move of the
            // player's own has a text already, from the order.
            //
            // The text of a shot, or of a door that is held, comes right before `UnitRevealed` and is enough.
            Event::UnitMoved { .. } | Event::SightChanged { .. } | Event::UnitRevealed { .. } => {
                return None;
            }
            Event::BattleStarted(_) | Event::UnitSpotted { .. } => refuse(),
        })
    }

    /// Only a move needs a text here. For everything else, what comes of the order says it.
    fn text_for_order(&self, order: &Order) -> Option<String> {
        match order {
            Order::Move { unit, .. } => Some(format!("{} moves.", self.name(*unit))),
            Order::Shoot { .. }
            | Order::ThrowGrenade { .. }
            | Order::Overwatch { .. }
            | Order::Reload { .. }
            | Order::UseDoor { .. }
            | Order::EndTurn {} => None,
        }
    }

    /// Whenever a team is told an ID, it knows who that is. In all battles that the tests compare with the sim
    /// engine, no text needs the name of anybody else who is not in the scene. So that would be a mistake of
    /// ours, and it must not look like somebody out of view.
    #[expect(
        clippy::panic,
        reason = "The sim engine hides whom a team does not know"
    )]
    fn name(&self, unit: u32) -> &str {
        if unit == UNKNOWN_UNIT {
            return "Somebody out of view";
        }
        let Some(unit) = self.scene.units.get(&unit) else {
            panic!("An event names unit {unit}, whom the team does not see.")
        };
        &unit.name
    }

    #[expect(
        clippy::panic,
        reason = "Everybody knows the map, and learns of everything that breaks"
    )]
    fn kind(&self, obstacle: u32) -> &str {
        let Some(there) = self.scene.obstacles.get(&obstacle) else {
            panic!("An event names obstacle {obstacle}, which is not there.")
        };
        &there.kind
    }

    #[expect(
        clippy::panic,
        reason = "Everybody knows the map, and learns of every building that falls"
    )]
    fn standing_building(&self, number: usize) -> &Building {
        let Some(building) = self.scene.buildings.get(&number) else {
            panic!("An event names building {number}, which is not there.")
        };
        building
    }

    /// Say who may have died in a building that comes down, or nothing when it had no marker.
    ///
    /// This goes by the markers alone. So it is the same whether or not somebody was still in there, and
    /// the player cannot tell. Whoever is seen dying has an event of their own.
    fn last_seen_in(&self, building: &Building) -> String {
        let mut inside: BTreeMap<TeamId, usize> = BTreeMap::new();
        let markers = self.scene.markers.values();
        for marker in markers.filter(|marker| building.tiles.contains(&marker.at)) {
            *inside.entry(marker.team).or_default() += 1;
        }
        let said = inside.into_iter().map(|(team, count)| match (team, count) {
            (TeamId::Aliens, 1) => " An alien was last seen in there. It may have died.".to_owned(),
            (TeamId::Soldiers, 1) => {
                " A soldier was last seen in there. They may have died.".to_owned()
            }
            _ => {
                let team = plural(team);
                format!(" {count} {team} were last seen in there. They may have died.")
            }
        });
        said.collect()
    }
}

const fn plural(team: TeamId) -> &'static str {
    match team {
        TeamId::Soldiers => "soldiers",
        TeamId::Aliens => "aliens",
    }
}

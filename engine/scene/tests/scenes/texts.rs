//! What the player reads: every text word for word, and that every event has one or is in the list of those
//! that have none.

use std::collections::BTreeSet;
use std::error::Error;

use serde_json::{Value, json};
use xpired_engine::battle::Battle;
use xpired_engine::events::{EndReason, Event, Order, ShotResult, TeamBriefing, TeamId, UnitSetup};
use xpired_engine::map_data::{NORTH_EDGE, Structure};
use xpired_scene::showing::{Change, changes_since};

use crate::Tested;
use crate::battles::saved;
use crate::helpers::{RULES, a_crate, alien, at, door, edge, hut, soldier};

const SOLDIERS: TeamId = TeamId::Soldiers;
const ALIENS: TeamId = TeamId::Aliens;
const HEADER: &str = include_str!("../../../adapter/include/xpired_adapter.h");

/// Return what both teams are shown in every saved battle.
fn all_changes() -> Result<Vec<Change>, Box<dyn Error>> {
    let mut all = Vec::new();
    for (_, setup, orders) in saved()? {
        let (battle, outcomes) = Battle::replay(setup, orders)?;
        for team in battle.teams() {
            let learned = outcomes.iter().flat_map(|each| each.learned_by(team));
            all.extend(changes_since(&learned.cloned().collect::<Vec<_>>(), 0));
        }
    }
    Ok(all)
}

fn name_of(event: &Event) -> Result<String, Box<dyn Error>> {
    let event = serde_json::to_value(event)?;
    Ok(event["type"].as_str().ok_or("It has no type.")?.to_owned())
}

/// Return the names of all events. Rust lists them when somebody uses one that does not exist: "unknown
/// variant `jump`, expected one of `battle_started`, `team_briefed`".
fn all_names() -> Result<BTreeSet<String>, Box<dyn Error>> {
    let wrong = serde_json::from_value::<Event>(json!({"type": "jump"}));
    let list = wrong.err().ok_or("There is such an event.")?.to_string();
    // Every second part is between two backticks. The first of those is the wrong one.
    let names = list.split('`').skip(1).step_by(2).skip(1);
    Ok(names.map(str::to_owned).collect())
}

/// Return the names in the list of the header. Each of them begins a line, and what follows is further to the
/// right.
fn without_text_in_the_header() -> Result<BTreeSet<String>, Box<dyn Error>> {
    let (_, list) = HEADER
        .split_once("// EVENTS WITHOUT A TEXT.")
        .ok_or("There is no list.")?;
    let lines = list.lines().skip_while(|line| *line != "//").skip(1);
    let lines = lines.take_while(|line| *line != "//");
    let names = lines.filter_map(|line| line.strip_prefix("//   "));
    let names = names.filter(|line| !line.starts_with(' '));
    let names = names.filter_map(|line| line.split_whitespace().next());
    Ok(names.map(str::to_owned).collect())
}

#[test]
fn every_event_has_a_text_or_is_in_the_list_of_the_header() -> Tested {
    let (mut with, mut without) = (BTreeSet::new(), BTreeSet::new());
    for change in all_changes()? {
        let names = if change.text.is_some() {
            &mut with
        } else {
            &mut without
        };
        names.insert(name_of(&change.event)?);
    }
    assert_eq!(without, without_text_in_the_header()?);
    // The battles have each kind of event that a team can learn. So none is missing in this comparison.
    let mut all = all_names()?;
    for never in ["battle_started", "unit_spotted"] {
        assert!(all.remove(never), "No team learns {never}.");
    }
    assert_eq!(with.union(&without).cloned().collect::<BTreeSet<_>>(), all);
    Ok(())
}

#[test]
fn a_text_is_made_of_whole_sentences() -> Tested {
    for change in all_changes()? {
        let Some(text) = &change.text else {
            continue;
        };
        let first = text.chars().next();
        assert!(first.is_some_and(|first| !first.is_lowercase()), "{text}");
        assert!(text.ends_with('.'), "{text}");
        // Only the one who does something can be unknown, and their name comes first.
        assert!(!text.contains(" Somebody"), "{text}");
        // An ID is not for the player, and neither is a name from the code.
        assert!(!text.contains('_'), "{text}");
        let event: Value = serde_json::to_value(&change.event)?;
        if event["unit"] == 0 {
            let is_shot = text.starts_with("A shot from an unknown source ");
            assert!(
                is_shot || text.starts_with("Somebody out of view "),
                "{text}"
            );
        }
    }
    Ok(())
}

/// Return the briefing of a team. There is a name for everybody, a crate and a door, and two buildings: a hut in the west and a
/// barn in the east. Everybody stands in the hut. What happens is made up, so that each
/// text and each number in it can come up.
fn briefing(team: TeamId) -> Event {
    let mut map = hut(12);
    let mut steel_door = door(9, edge(9, 9, NORTH_EDGE), false);
    "steel door".clone_into(&mut steel_door.kind);
    map.obstacles.extend([a_crate(8, at(8, 8), 4), steel_door]);
    map.structures.push(Structure {
        name: "Barn".to_owned(),
        tiles: vec![at(9, 1), at(10, 1)],
        obstacles: Vec::new(),
        links: Vec::new(),
        supports: Vec::new(),
        needs: 0,
    });
    let own = everybody().into_iter().filter(|unit| unit.team == team);
    Event::TeamBriefed(Box::new(TeamBriefing {
        team,
        max_turns: 10,
        rules: RULES,
        map,
        units: own.collect(),
    }))
}

fn everybody() -> Vec<UnitSetup> {
    let units = [
        ("Vega", soldier(1, at(4, 4))),
        ("Okafor", soldier(2, at(5, 5))),
        ("Lurker A", alien(5, at(4, 5))),
        ("Lurker B", alien(6, at(5, 4))),
    ];
    let units = units.into_iter().map(|(name, unit)| UnitSetup {
        name: name.to_owned(),
        ..unit
    });
    units.collect()
}

fn sighted(team: TeamId, id: u32) -> Event {
    let unit = everybody().into_iter().find(|unit| unit.id == id);
    Event::EnemySighted {
        team,
        unit: Box::new(unit.unwrap_or_else(|| soldier(id, at(0, 0)))),
        hp: 5,
        overwatch: false,
    }
}

const fn shot(unit: u32, target: u32, reaction: bool, result: ShotResult) -> Event {
    Event::ShotFired {
        unit,
        target,
        start: at(4, 4),
        end: at(4, 5),
        reaction,
        chance: Some(61),
        cover: Some(20),
        flanked: Some(false),
        roll: Some(47),
        result,
    }
}

const fn collapsed(building: usize) -> Event {
    Event::BuildingCollapsed {
        building,
        rubble: Vec::new(),
    }
}

const fn ended(winner: Option<TeamId>, reason: EndReason, turn: u32) -> Event {
    Event::BattleEnded {
        winner,
        reason,
        turn,
    }
}

/// Go through a list of events after the briefing of a team, and compare each text.
fn compare_texts(team: TeamId, expected: &[(Event, Option<&str>)]) {
    let events = expected.iter().map(|(event, _)| event.clone());
    let learned: Vec<Event> = [briefing(team)].into_iter().chain(events).collect();
    let changes = changes_since(&learned, 1);
    assert_eq!(changes.len(), expected.len(), "One for each event");
    for (change, (event, text)) in changes.iter().zip(expected) {
        assert_eq!(change.text.as_deref(), *text, "{event:?}");
    }
}

/// The comparison with the sim engine looks at things, and never at words. So every text is in one of the next
/// tests, with every name, number and branch.
#[test]
#[expect(clippy::too_many_lines, reason = "It is one table")]
fn a_soldier_reads_these_texts() -> Tested {
    let us = SOLDIERS;
    let begun = changes_since(&[briefing(us)], 0);
    let begun = begun.first().and_then(|change| change.text.as_deref());
    assert_eq!(begun, Some("The battle begins."));
    let texts = [
        (
            Event::TurnStarted { turn: 3, team: us },
            Some("Turn 3 of the soldiers begins."),
        ),
        (sighted(us, 5), Some("Lurker A comes into view.")),
        (sighted(us, 6), Some("Lurker B comes into view.")),
        (
            Event::SightChanged {
                team: us,
                gained: vec![0],
                lost: vec![],
            },
            None,
        ),
        (
            Event::UnitMoved {
                unit: 1,
                to: at(3, 4),
            },
            None,
        ),
        (
            shot(1, 5, false, ShotResult::Hit),
            Some("Vega fires at Lurker A and hits."),
        ),
        (
            shot(6, 2, false, ShotResult::Critical),
            Some("Lurker B fires at Okafor and lands a critical hit."),
        ),
        (
            shot(2, 6, true, ShotResult::Cover),
            Some("Okafor fires at Lurker B on overwatch and hits the cover."),
        ),
        (
            shot(5, 1, true, ShotResult::Miss),
            Some("Lurker A fires at Vega on overwatch and misses."),
        ),
        (
            shot(0, 1, false, ShotResult::Hit),
            Some("A shot from an unknown source hits Vega."),
        ),
        (
            shot(0, 2, false, ShotResult::Critical),
            Some("A shot from an unknown source hits Okafor critically."),
        ),
        (
            shot(0, 1, false, ShotResult::Cover),
            Some("A shot from an unknown source hits the cover of Vega."),
        ),
        // Whether the shooter was on overwatch is about somebody whom nobody sees.
        (
            shot(0, 1, true, ShotResult::Miss),
            Some("A shot from an unknown source misses Vega."),
        ),
        (
            Event::UnitRevealed {
                team: us,
                unit: 0,
                at: at(11, 11),
            },
            None,
        ),
        (
            Event::UnitDamaged {
                unit: 1,
                amount: 3,
                hp: 2,
            },
            Some("Vega loses 3 health and has 2 left."),
        ),
        (
            Event::UnitDamaged {
                unit: 6,
                amount: 6,
                hp: 0,
            },
            Some("Lurker B loses 6 health and has 0 left."),
        ),
        (
            Event::UnitKilled { unit: 6, by: 2 },
            Some("Lurker B is dead."),
        ),
        (
            Event::GrenadeExploded {
                unit: 2,
                at: at(8, 8),
                tiles: vec![],
            },
            Some("Okafor throws a grenade."),
        ),
        (
            Event::GrenadeExploded {
                unit: 0,
                at: at(8, 8),
                tiles: vec![],
            },
            Some("Somebody out of view throws a grenade."),
        ),
        (
            Event::ObstacleDamaged {
                obstacle: 8,
                amount: 2,
                hp: 4,
            },
            None,
        ),
        (
            Event::ObstacleDamaged {
                obstacle: 8,
                amount: 8,
                hp: 0,
            },
            Some("Destroyed: crate."),
        ),
        (
            Event::DoorBlocked { unit: 1, door: 9 },
            Some("Vega cannot open the steel door. Something is in its way."),
        ),
        (
            Event::DoorUsed {
                unit: 2,
                door: 9,
                is_open: true,
            },
            Some("Okafor opens the steel door."),
        ),
        (
            Event::DoorBlocked { unit: 0, door: 9 },
            Some("Somebody out of view cannot close the steel door. Something is in its way."),
        ),
        (
            Event::DoorUsed {
                unit: 0,
                door: 9,
                is_open: false,
            },
            Some("Somebody out of view closes the steel door."),
        ),
        (
            Event::OverwatchSet { unit: 5 },
            Some("Lurker A goes on overwatch."),
        ),
        (Event::Reloaded { unit: 1 }, Some("Vega reloads.")),
        (
            Event::UnitLost { team: us, unit: 5 },
            Some("Lurker A is out of view."),
        ),
        (
            Event::BuildingWeakened {
                building: 0,
                team: ALIENS,
            },
            Some("About to collapse: Hut. It comes down when the aliens end their turn."),
        ),
        (
            Event::BuildingWeakened {
                building: 1,
                team: us,
            },
            Some("About to collapse: Barn. It comes down when the soldiers end their turn."),
        ),
        // The marker is in the hut, and not in the barn.
        (collapsed(1), Some("Collapsed: Barn.")),
        (
            collapsed(0),
            Some("Collapsed: Hut. An alien was last seen in there. It may have died."),
        ),
        (
            ended(Some(us), EndReason::Eliminated, 7),
            Some("The soldiers win in turn 7."),
        ),
    ];
    compare_texts(us, &texts);
    // So nobody can add an event without adding its text here.
    let names = texts.iter().map(|(event, _)| name_of(event));
    let mut names: BTreeSet<_> = names.collect::<Result<_, _>>()?;
    for elsewhere in [
        "battle_started",
        "team_briefed",
        "unit_spotted",
        "order_given",
    ] {
        assert!(names.insert(elsewhere.to_owned()), "{elsewhere}");
    }
    assert_eq!(names, all_names()?);
    Ok(())
}

#[test]
fn an_alien_reads_these_texts() {
    let us = ALIENS;
    let lost = |unit| Event::UnitLost { team: us, unit };
    compare_texts(
        us,
        &[
            (
                Event::TurnStarted { turn: 4, team: us },
                Some("Turn 4 of the aliens begins."),
            ),
            (sighted(us, 1), Some("Vega comes into view.")),
            (lost(1), Some("Vega is out of view.")),
            (
                collapsed(0),
                Some("Collapsed: Hut. A soldier was last seen in there. They may have died."),
            ),
            (
                ended(Some(us), EndReason::Eliminated, 5),
                Some("The aliens win in turn 5."),
            ),
        ],
    );
    compare_texts(
        us,
        &[
            (sighted(us, 1), Some("Vega comes into view.")),
            (sighted(us, 2), Some("Okafor comes into view.")),
            (lost(1), Some("Vega is out of view.")),
            (lost(2), Some("Okafor is out of view.")),
            (
                collapsed(0),
                Some("Collapsed: Hut. 2 soldiers were last seen in there. They may have died."),
            ),
            (
                ended(None, EndReason::TurnLimit, 10),
                Some("Time has run out. Nobody wins."),
            ),
        ],
    );
    let nobody_left = ended(None, EndReason::Eliminated, 6);
    compare_texts(
        us,
        &[(nobody_left, Some("Everybody is dead. Nobody wins."))],
    );
}

#[test]
fn several_aliens_in_a_building_are_counted() {
    compare_texts(
        SOLDIERS,
        &[
            (sighted(SOLDIERS, 5), Some("Lurker A comes into view.")),
            (sighted(SOLDIERS, 6), Some("Lurker B comes into view.")),
            (
                Event::UnitLost {
                    team: SOLDIERS,
                    unit: 5,
                },
                Some("Lurker A is out of view."),
            ),
            (
                Event::UnitLost {
                    team: SOLDIERS,
                    unit: 6,
                },
                Some("Lurker B is out of view."),
            ),
            (
                collapsed(0),
                Some("Collapsed: Hut. 2 aliens were last seen in there. They may have died."),
            ),
        ],
    );
}

#[test]
fn of_the_orders_only_a_move_has_a_text() {
    let given = |order| Event::OrderGiven {
        team: SOLDIERS,
        order,
    };
    let path = vec![at(3, 5)];
    compare_texts(
        SOLDIERS,
        &[
            (given(Order::Move { unit: 2, path }), Some("Okafor moves.")),
            (given(Order::Shoot { unit: 2, target: 5 }), None),
            (
                given(Order::ThrowGrenade {
                    unit: 2,
                    at: at(8, 8),
                }),
                None,
            ),
            (given(Order::Overwatch { unit: 2 }), None),
            (given(Order::Reload { unit: 2 }), None),
            (given(Order::UseDoor { unit: 2, door: 9 }), None),
            (given(Order::EndTurn {}), None),
        ],
    );
}

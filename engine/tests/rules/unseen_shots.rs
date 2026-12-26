//! What a team learns of a shot when it does not see who fired.
//!
//! The shot always goes from unit 2 to unit 1, and misses. Unit 1 is alone, so its team sees only what
//! it sees itself.

use std::collections::{BTreeMap, BTreeSet};

use xpired_engine::battle::Battle;
use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::bots::{CAREFUL, HUNTER, next_order};
use xpired_engine::events::{Event, Order, ShotResult, TeamId, UNKNOWN_UNIT, UnitSetup};
use xpired_engine::map_data::{HIGH, MapData, Position, WEST_EDGE};
use xpired_engine::scenario::new_battle;
use xpired_engine::seed::Seed;
use xpired_engine::sight::tiles_below;

use crate::helpers::{
    Fight, a_crate, alien, at, edge, field, floor, hut, other_team, raise, shots, soldier,
    upstairs, wall,
};

/// Let unit 2 fire at unit 1, once with a soldier as unit 1 and once with an alien. Each fight comes
/// with the team of unit 1, right after the shot.
fn after_a_shot(
    map: &MapData,
    sight: u32,
    target: Position,
    shooter: Position,
) -> [(TeamId, Fight); 2] {
    [TeamId::Soldiers, TeamId::Aliens].map(|team| {
        let mut units: Vec<UnitSetup> = vec![soldier(1, target), alien(2, shooter)];
        for unit in &mut units {
            unit.team = if unit.id == 1 { team } else { other_team(team) };
            unit.sight = if unit.id == 1 { sight } else { 20 };
        }
        let mut fight = Fight::new(map.clone(), units, &[100]);
        if fight.0.team_moving() == team {
            fight.end_turn();
        }
        fight.shoot(2, 1);
        (team, fight)
    })
}

/// Check that both teams are told this tile in every place, and nothing that depends on the distance.
fn check(map: &MapData, sight: u32, [target, shooter]: [Position; 2], told: Position) {
    for (team, fight) in after_a_shot(map, sight, target, shooter) {
        let last = fight.1.last();
        let expected = [
            Event::ShotFired {
                unit: UNKNOWN_UNIT,
                target: 1,
                start: told,
                end: target,
                reaction: false,
                chance: None,
                cover: None,
                flanked: None,
                roll: None,
                result: ShotResult::Miss,
            },
            Event::UnitRevealed {
                team,
                unit: UNKNOWN_UNIT,
                at: told,
            },
        ];
        assert_eq!(last.map(|each| each.learned_by(team)), Some(&expected[..]));
        let known = fight.0.known(team).last_known();
        assert_eq!(known, &BTreeMap::from([(2, told)]));
        assert_eq!(fight.0.view(team).last_known(), &BTreeSet::from([told]));
        // What really happened has the real start, and the dice.
        let real = last.map_or_default(|each| each.events.as_slice());
        assert!(real.iter().any(|event| matches!(
            event,
            Event::ShotFired { unit: 2, start, chance: Some(_), roll: Some(100), .. } if start.distance_squared(shooter) <= 1
        )));
    }
}

#[test]
fn a_shot_out_of_the_dark_comes_from_the_last_tile_before_the_view() {
    let map = field(12, 3, vec![]);
    let shot = [at(0, 1), at(8, 1)];
    // The target sees the tiles up to column 3, only its own one, or all but that of the shooter.
    for (sight, told) in [(3, at(4, 1)), (0, at(1, 1)), (7, at(8, 1))] {
        check(&map, sight, shot, told);
    }
    // From (7, 2) back to (0, 1), the line is on the row of the target up to column 3, and goes over
    // to the other row in column 4.
    check(&map, 2, [at(0, 1), at(7, 2)], at(3, 1));
    check(&map, 4, [at(0, 1), at(7, 2)], at(4, 2));
}

#[test]
fn a_team_that_sees_the_shooter_is_told_everything() {
    let map = field(12, 3, vec![]);
    for (team, fight) in after_a_shot(&map, 8, at(0, 1), at(8, 1)) {
        let last = fight.1.last();
        let shot = Event::ShotFired {
            unit: 2,
            target: 1,
            start: at(8, 1),
            end: at(0, 1),
            reaction: false,
            chance: Some(70),
            cover: Some(0),
            flanked: Some(true),
            roll: Some(100),
            result: ShotResult::Miss,
        };
        assert_eq!(last.map(|each| each.learned_by(team)), Some(&[shot][..]));
        let known = fight.0.known(team).last_known();
        assert_eq!(known.get(&2), Some(&at(8, 1)));
    }
}

#[test]
fn the_first_tile_out_of_view_counts_from_the_target_on() {
    // Nobody sees the bottom of the ditch in column 2. Column 3 is in view again.
    let ditch = raise(
        field(12, 1, vec![]),
        |tile| if tile.x == 2 { -10 } else { 0 },
    );
    check(&ditch, 3, [at(0, 0), at(8, 0)], at(2, 0));
}

#[test]
fn a_shot_comes_over_the_highest_floor_that_is_not_above_it() {
    // It leaves the roof of the hut on its way down.
    let from_the_roof = [at(9, 4), upstairs(4, 4, 1)];
    check(&hut(12), 3, from_the_roof, upstairs(5, 4, 1));
    // Here it goes below a roof, which is 8 high.
    let mut map = field(12, 1, vec![]);
    map.tiles.push(floor(upstairs(4, 0, 1), 8));
    check(&map, 3, [at(0, 0), at(8, 0)], at(4, 0));
}

#[test]
fn a_shooter_who_leans_into_view_is_on_the_tile_before_that() {
    // A wall is east of unit 2, so it leans south. That tile is 7 away from the target, and its own
    // one is farther.
    let map = field(9, 3, vec![wall(1, edge(1, 0, WEST_EDGE), HIGH)]);
    for (team, fight) in after_a_shot(&map, 7, at(7, 1), at(0, 0)) {
        let line = shots(&fight.events()).pop().map(|shot| shot.line);
        assert_eq!(line, Some((at(0, 1), at(7, 1))), "It has to lean.");
        assert!(fight.0.known(team).sees(at(0, 1)));
    }
    check(&map, 7, [at(7, 1), at(0, 0)], at(0, 0));
    // When the tile to lean into is out of view, nobody is told more than that one.
    check(&map, 6, [at(7, 1), at(0, 0)], at(0, 1));
    check(&map, 5, [at(7, 1), at(0, 0)], at(1, 1));
}

#[test]
fn a_bot_goes_where_the_shot_came_from_and_does_not_wait_beside_a_place_for_nobody() {
    let going = |fight: &mut Fight, team| {
        fight.end_turn();
        let (order, why) = next_order(&fight.0.view(team), &HUNTER);
        let goal = if let Order::Move { path, .. } = &order {
            path.last().copied()
        } else {
            None
        };
        assert_eq!(fight.0.check(&order), Ok(()));
        (goal, why)
    };
    let heading = "Heading for an enemy's last known position";
    let open = field(16, 1, vec![]);
    for (team, mut fight) in after_a_shot(&open, 3, at(0, 0), at(12, 0)) {
        assert_eq!(
            going(&mut fight, team),
            (Some(at(4, 0)), heading.to_owned())
        );
    }
    // Now the shot comes into view above a crate in a pit, where nobody can stand and nobody ever sees
    // anything. The bot goes to the tile behind it, and gives up when that one is in view.
    let pit = |tile: Position| if tile == at(8, 1) { -8 } else { 0 };
    let map = raise(field(16, 3, vec![a_crate(1, at(8, 1), HIGH)]), pit);
    for (sight, expected) in [(3, heading), (6, "Searching for the enemy")] {
        for (team, mut fight) in after_a_shot(&map, sight, at(12, 1), at(0, 1)) {
            let known = fight.0.known(team).last_known();
            assert_eq!(known, &BTreeMap::from([(2, at(8, 1))]));
            let (goal, why) = going(&mut fight, team);
            assert!(goal.is_some());
            assert_eq!(why, expected, "Sight {sight}");
        }
    }
}

/// Follows what really happens, to compare it with what one team is told.
#[derive(Default)]
struct Truth {
    positions: BTreeMap<u32, Position>,
    /// The numbers of the tiles that the team sees, as `Event::SightChanged` has them.
    tiles: BTreeSet<u32>,
    /// Where the team last saw each enemy who is out of view, or what it was told since.
    places: BTreeMap<u32, Position>,
}

/// Check one order in a whole battle, and return for each shot out of the dark whether the team was
/// told the tile of the shooter.
#[expect(
    clippy::wildcard_enum_match_arm,
    reason = "The rest says nothing about where anybody is"
)]
fn check_order(
    battle: &Battle,
    team: TeamId,
    truth: &mut Truth,
    events: &[Event],
    told: &[Event],
) -> Vec<bool> {
    let (width, height) = battle.grid().size();
    let number = |tile: Position| tile.x + width * (tile.y + height * tile.level);
    let mut shots = told
        .iter()
        .filter(|event| matches!(event, Event::ShotFired { .. }));
    let mut revealed = told
        .iter()
        .filter(|event| matches!(event, Event::UnitRevealed { .. }));
    let mut found = Vec::new();
    // The tile that the team was told for the last shot, and that of the shooter, or nothing when the
    // team saw them.
    let mut last_shot = None;
    for event in events {
        match event {
            Event::UnitMoved { unit, to } => {
                truth.positions.insert(*unit, *to);
            }
            Event::SightChanged {
                team: other,
                gained,
                lost,
            } if *other == team => {
                truth.tiles.retain(|tile| !lost.contains(tile));
                truth.tiles.extend(gained);
            }
            Event::UnitLost { team: other, unit } if *other == team => {
                truth.places.insert(*unit, truth.positions[unit]);
            }
            Event::ShotFired {
                unit, start, end, ..
            } => {
                let shot = shots.next();
                let Some(Event::ShotFired {
                    unit: UNKNOWN_UNIT,
                    start: place,
                    chance,
                    cover,
                    flanked,
                    roll,
                    ..
                }) = shot
                else {
                    assert_eq!(
                        shot,
                        Some(event),
                        "Whoever sees the shooter learns everything."
                    );
                    last_shot = None;
                    continue;
                };
                assert_eq!((chance, cover, flanked, roll), (&None, &None, &None, &None));
                let sees = |tile: Position| {
                    u32::try_from(number(tile)).is_ok_and(|tile| truth.tiles.contains(&tile))
                };
                assert!(!sees(*place), "{place:?} is in view.");
                let shooter = truth.positions[unit];
                let is_exact = *place == shooter;
                if is_exact {
                    let mut way = tiles_below(battle.grid(), *end, *start).into_iter();
                    assert!(
                        way.all(sees),
                        "{shooter:?} is not the last tile out of view."
                    );
                    assert!(
                        *start == shooter || sees(*start),
                        "{start:?} comes after {shooter:?}."
                    );
                }
                found.push(is_exact);
                last_shot = Some(*place);
            }
            Event::DoorBlocked { .. } => last_shot = None,
            Event::UnitRevealed {
                team: other,
                unit,
                at,
            } if *other == team => {
                assert!(last_shot.is_none_or(|place| place == *at));
                let expected = Event::UnitRevealed {
                    team,
                    unit: UNKNOWN_UNIT,
                    at: *at,
                };
                assert_eq!(revealed.next(), Some(&expected));
                truth.places.insert(*unit, *at);
            }
            _ => {}
        }
    }
    let known = battle.known(team);
    for (enemy, at) in known.last_known() {
        if !known.spotted().contains(enemy) {
            assert_eq!(truth.places.get(enemy), Some(at), "Unit {enemy}");
        }
    }
    found
}

#[test]
fn no_team_ever_learns_the_tile_of_an_unseen_shooter_unless_the_rule_says_so() {
    let mut found = BTreeMap::from([(true, 0), (false, 0)]);
    for seed in 0..12_u32 {
        let started = new_battle(Seed::from(seed))
            .ok()
            .and_then(|setup| Battle::new(setup).ok());
        let Some((mut battle, mut outcome)) = started else {
            unreachable!("There is a battle for every seed.");
        };
        let positions: BTreeMap<_, _> = battle
            .units()
            .into_iter()
            .map(|unit: &Unit| (unit.id(), unit.position()))
            .collect();
        let mut truths = [TeamId::Soldiers, TeamId::Aliens].map(|team| {
            (
                team,
                Truth {
                    positions: positions.clone(),
                    ..Truth::default()
                },
            )
        });
        loop {
            for (team, truth) in &mut truths {
                for is_exact in check_order(
                    &battle,
                    *team,
                    truth,
                    &outcome.events,
                    outcome.learned_by(*team),
                ) {
                    *found.entry(is_exact).or_default() += 1;
                }
            }
            if battle.is_over() {
                break;
            }
            let team = battle.team_moving();
            let temper = if team == TeamId::Aliens {
                HUNTER
            } else {
                CAREFUL
            };
            let (order, _) = next_order(&battle.view(team), &temper);
            let Ok(next) = battle.submit(order) else {
                unreachable!("A bot gives only orders that are allowed.");
            };
            outcome = next;
        }
    }
    assert!(found.values().all(|&count| count > 5), "{found:?}");
}

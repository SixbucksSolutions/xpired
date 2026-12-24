use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::battle::terrain_grid::Obstacle;
use xpired_engine::events::{Event, Order, TeamId, UNKNOWN_UNIT, UnitSetup};
use xpired_engine::map_data::{
    EXPLOSIONS, HIGH, LOW, MapData, NORTH_EDGE, ObstacleData, Position, UNBREAKABLE, WEST_EDGE,
};

use crate::helpers::{
    Fight, a_crate, alien, at, door, edge, field, raise, soldier, wall, without_tiles,
};

/// The tiles on both sides of the door.
const WEST: Position = at(3, 1);
const EAST: Position = at(4, 1);

const BLOCKED: &str = "The door cannot move, because something is in its way.";

const fn use_door(unit: u32) -> Order {
    Order::UseDoor { unit, door: 1 }
}

const fn used(unit: u32, is_open: bool) -> Event {
    Event::DoorUsed {
        unit,
        door: 1,
        is_open,
    }
}

const fn spotted(team: TeamId, unit: u32) -> Event {
    Event::UnitSpotted { team, unit }
}

/// Close off the east of a map that is 3 tiles high, with a door in the middle.
fn front(is_open: bool, swings_into: Position) -> Vec<ObstacleData> {
    //   x=  2 3   4 5
    //   y=0 . . 2 . .     1: the door
    //   y=1 . W 1 E .     2 and 3: high walls
    //   y=2 . . 3 . .     W and E: `WEST` and `EAST`
    let mut way_in = door(1, edge(4, 1, WEST_EDGE), is_open);
    way_in.swings_into = Some(swings_into);
    vec![
        wall(2, edge(4, 0, WEST_EDGE), HIGH),
        way_in,
        wall(3, edge(4, 2, WEST_EDGE), HIGH),
    ]
}

fn hall(is_open: bool, swings_into: Position) -> MapData {
    field(10, 3, front(is_open, swings_into))
}

/// Let nobody see farther than their own tile, so that nobody knows of anybody else.
fn in_the_dark(mut units: Vec<UnitSetup>) -> Vec<UnitSetup> {
    for unit in &mut units {
        unit.sight = 0;
    }
    units
}

fn is_open(fight: &Fight) -> Option<bool> {
    fight.0.grid().obstacle(1).and_then(Obstacle::is_open)
}

fn actions(fight: &Fight, unit: u32) -> Option<u32> {
    fight.0.unit(unit).map(Unit::actions)
}

/// List the doors that the choices of a unit have.
fn offered(fight: &Fight, unit: u32) -> Option<Vec<u32>> {
    let mut choices = fight.0.choices().into_iter();
    Some(choices.find(|each| each.unit == unit)?.doors)
}

/// Return what came of an order, apart from the order itself and the tiles in view.
fn after(fight: &mut Fight, order: Order) -> Vec<Event> {
    let events = without_tiles(&fight.give(order));
    events.into_iter().skip(1).collect()
}

fn walk(unit: u32, path: &[Position]) -> Order {
    let path = path.to_vec();
    Order::Move { unit, path }
}

#[test]
fn walking_through_a_door_opens_it_before_the_step_and_leaves_it_open() {
    let units = vec![soldier(1, at(2, 1)), alien(2, at(8, 1))];
    let mut fight = Fight::new(hall(false, EAST), units, &[]);
    assert!(fight.0.known(TeamId::Soldiers).spotted().is_empty());
    let step = |to| Event::UnitMoved { unit: 1, to };
    // The step through the door costs 3, and each of the other five costs 2.
    let too_far = [WEST, EAST, at(5, 1), at(6, 1), at(7, 1), at(7, 2)];
    let refused = fight.refusal(walk(1, &too_far));
    assert_eq!(refused, "That path costs 13, but the limit is 12.");
    let expected = [
        step(WEST),
        used(1, true),
        spotted(TeamId::Soldiers, 2),
        spotted(TeamId::Aliens, 1),
        step(EAST),
    ];
    assert_eq!(after(&mut fight, walk(1, &[WEST, EAST])), expected);
    assert_eq!(actions(&fight, 1), Some(1));
    // Nobody has to open it again on the way back.
    assert_eq!(after(&mut fight, walk(1, &[WEST])), [step(WEST)]);
}

#[test]
fn a_unit_beside_a_door_can_open_and_close_it_from_both_sides() {
    let units = vec![
        soldier(1, WEST),
        soldier(4, at(8, 0)),
        soldier(5, EAST),
        alien(2, at(8, 1)),
    ];
    let mut fight = Fight::new(hall(false, EAST), units, &[]);
    // Unit 5 stands where the door swings. That is in the way of unit 1, but whoever uses a door is
    // never in their own way.
    assert_eq!(fight.refusal(use_door(1)), BLOCKED);
    let seen = spotted(TeamId::Aliens, 1);
    assert_eq!(after(&mut fight, use_door(5)), [used(5, true), seen]);
    assert_eq!(is_open(&fight), Some(true));
    // It cannot be closed on somebody either.
    assert_eq!(fight.refusal(use_door(1)), BLOCKED);
    fight.walk(5, &[at(5, 1)]);
    fight.give(use_door(1));
    assert_eq!(is_open(&fight), Some(false));
    assert_eq!(actions(&fight, 1), Some(1));
    let far_away = fight.refusal(use_door(4));
    assert_eq!(far_away, "Unit 4 is not beside a door with the ID 1.");
    for (door, what) in [(2, "a wall"), (9, "nothing")] {
        let refused = fight.refusal(Order::UseDoor { unit: 1, door });
        let expected = format!("Unit 1 is not beside a door with the ID {door}.");
        assert_eq!(refused, expected, "{what}");
    }
}

#[test]
fn a_door_that_closes_leaves_the_memory_of_who_was_behind_it() {
    let units = vec![soldier(1, WEST), alien(2, at(8, 1))];
    let mut fight = Fight::new(hall(true, EAST), units, &[]);
    let lost = |team, unit| Event::UnitLost { team, unit };
    let expected = [
        used(1, false),
        lost(TeamId::Soldiers, 2),
        lost(TeamId::Aliens, 1),
    ];
    assert_eq!(after(&mut fight, use_door(1)), expected);
    let known = fight.0.known(TeamId::Soldiers).last_known();
    assert_eq!(known.get(&2), Some(&at(8, 1)));
}

#[test]
fn whatever_a_team_knows_of_where_a_door_swings_holds_it_until_it_is_gone() {
    // Something is where the door swings, and unit 1 clears that tile with a grenade. The door has
    // to survive that, so nothing can break it. It is a low one, because the thrower has to see
    // (5, 1) behind it.
    let hold = |is_open, crates: Vec<ObstacleData>, others: Vec<UnitSetup>| {
        let mut map = hall(is_open, EAST);
        map.obstacles.extend(crates);
        for part in map.obstacles.iter_mut().filter(|part| part.id == 1) {
            part.height = LOW;
            part.toughness = UNBREAKABLE;
        }
        let mut units = vec![soldier(1, at(2, 1)), soldier(3, WEST), alien(9, at(9, 2))];
        units.extend(others);
        Fight::new(map, units, &[])
    };
    let mut weak = alien(2, EAST);
    weak.hp = 3;
    let mut friend = soldier(2, EAST);
    friend.hp = 3;
    for is_open in [false, true] {
        for (crates, others) in [
            (vec![a_crate(4, EAST, LOW)], vec![]),
            (vec![], vec![weak.clone()]),
            (vec![], vec![friend.clone()]),
        ] {
            let mut fight = hold(is_open, crates, others);
            assert_eq!(fight.refusal(use_door(3)), BLOCKED);
            assert_eq!(offered(&fight, 3), Some(vec![]));
            fight.throw(1, at(5, 1));
            assert_eq!(offered(&fight, 3), Some(vec![1]));
            assert_eq!(
                after(&mut fight, use_door(3)).first(),
                Some(&used(3, !is_open))
            );
        }
    }
    // Nobody can stand in water either, and water stays.
    let mut flooded = hall(false, EAST);
    for tile in flooded.tiles.iter_mut().filter(|tile| tile.at == EAST) {
        tile.terrain = '~';
    }
    let units = vec![soldier(1, WEST), alien(2, at(8, 1))];
    let mut fight = Fight::new(flooded, units, &[]);
    assert_eq!(fight.refusal(use_door(1)), BLOCKED);
}

#[test]
fn an_unseen_unit_holds_a_door_and_both_learn_where_the_other_is() {
    let through = || walk(1, &[EAST, at(5, 1)]);
    for (starts_open, order) in [
        (false, through()),
        (false, use_door(1)),
        (true, use_door(1)),
    ] {
        let mut units = in_the_dark(vec![soldier(1, WEST), alien(2, EAST)]);
        if !starts_open {
            // A closed door hides them well enough, so they can see as far as usual.
            for unit in &mut units {
                unit.sight = 10;
            }
        }
        let mut fight = Fight::new(hall(starts_open, EAST), units, &[]);
        assert_eq!(offered(&fight, 1), Some(vec![1]));
        // Two events: the door is blocked, and a team learns where somebody is.
        let told = |unit, team, revealed, at| {
            let blocked = Event::DoorBlocked { unit, door: 1 };
            let revealed = Event::UnitRevealed {
                team,
                unit: revealed,
                at,
            };
            (blocked, revealed)
        };
        let events = fight.give(order.clone());
        let (blocked, first) = told(1, TeamId::Aliens, 1, WEST);
        let (_, second) = told(1, TeamId::Soldiers, 2, EAST);
        assert_eq!(events.get(1..), Some([blocked, first, second].as_slice()));
        // Each team is told less than what happened. It learns where the other one is, but the ID
        // is replaced by `UNKNOWN_UNIT`.
        let news = |team| {
            fight
                .1
                .last()
                .map(|outcome| outcome.learned_by(team).to_vec())
        };
        let (blocked, revealed) = told(1, TeamId::Soldiers, UNKNOWN_UNIT, EAST);
        let given = Event::OrderGiven {
            team: TeamId::Soldiers,
            order: order.clone(),
        };
        assert_eq!(news(TeamId::Soldiers), Some(vec![given, blocked, revealed]));
        let (blocked, revealed) = told(UNKNOWN_UNIT, TeamId::Aliens, UNKNOWN_UNIT, WEST);
        assert_eq!(news(TeamId::Aliens), Some(vec![blocked, revealed]));
        for (team, enemy, tile) in [(TeamId::Soldiers, 2, EAST), (TeamId::Aliens, 1, WEST)] {
            let known = fight.0.known(team).last_known().iter();
            assert_eq!(known.collect::<Vec<_>>(), [(&enemy, &tile)]);
        }
        assert_eq!(fight.position(1), Some(WEST));
        assert_eq!(actions(&fight, 1), Some(1));
        assert_eq!(is_open(&fight), Some(starts_open));
        // Now the team remembers somebody there. That does not count as something in the way, so
        // trying again is allowed, and costs the second action.
        fight.give(order);
        assert_eq!(actions(&fight, 1), Some(0));
    }
}

#[test]
fn a_door_that_swings_toward_the_walker_opens_although_somebody_is_behind_it() {
    // The door swings to the west, where only its user stands. So the alien behind it does not hold
    // it, but does stand on the first tile of the way, and ends the move there.
    let units = vec![soldier(1, WEST), alien(2, EAST)];
    let mut fight = Fight::new(hall(false, WEST), units, &[]);
    let expected = [
        used(1, true),
        spotted(TeamId::Soldiers, 2),
        spotted(TeamId::Aliens, 1),
    ];
    assert_eq!(after(&mut fight, walk(1, &[EAST, at(5, 1)])), expected);
    assert_eq!(fight.position(1), Some(WEST));
    assert_eq!(actions(&fight, 1), Some(1));
}

#[test]
fn nobody_goes_through_a_closed_door_at_a_high_step() {
    let ledge = raise(hall(false, EAST), |tile| if tile.x >= 4 { LOW } else { 0 });
    let units = vec![soldier(1, WEST), alien(2, at(8, 1))];
    let mut fight = Fight::new(ledge, units, &[]);
    let no_way = "There is no way from (3, 1, 0) to (4, 1, 0).";
    assert_eq!(fight.refusal(walk(1, &[EAST])), no_way);
    // Once it is open, only the step is left to climb.
    fight.give(use_door(1));
    fight.walk(1, &[EAST]);
    assert_eq!(fight.position(1), Some(EAST));
}

#[test]
fn an_open_door_can_be_destroyed_and_then_nobody_can_close_it() {
    for starts_open in [false, true] {
        let mut map = hall(starts_open, EAST);
        for part in &mut map.obstacles {
            part.toughness = EXPLOSIONS;
        }
        let units = vec![soldier(1, at(0, 1)), soldier(3, WEST), alien(2, at(9, 2))];
        let mut fight = Fight::new(map, units, &[]);
        let destroyed = Event::ObstacleDamaged {
            obstacle: 1,
            amount: 8,
            hp: 0,
        };
        assert!(fight.throw(1, at(2, 1)).contains(&destroyed));
        let refused = fight.refusal(use_door(3));
        assert_eq!(refused, "Unit 3 is not beside a door with the ID 1.");
    }
}

#[test]
fn doors_are_listed_by_their_ids_whatever_their_place_in_the_map() {
    // Doors 7 and 9 are on the same edge, so one step opens both. The others are on two other sides
    // of the unit.
    let obstacles = vec![
        door(9, edge(1, 1, WEST_EDGE), false),
        door(4, edge(1, 2, NORTH_EDGE), true),
        door(7, edge(1, 1, WEST_EDGE), false),
        door(5, edge(2, 1, WEST_EDGE), false),
    ];
    let map = field(4, 3, obstacles);
    let units = vec![soldier(1, at(1, 1)), alien(2, at(3, 1))];
    let mut fight = Fight::new(map, units, &[]);
    let doors = fight.0.choices().into_iter().map(|unit| unit.doors);
    assert_eq!(doors.collect::<Vec<_>>(), [[4, 5, 7, 9]]);
    let events = fight.walk(1, &[at(0, 1)]);
    let used = events.iter().filter_map(|event| {
        let Event::DoorUsed { door, .. } = event else {
            return None;
        };
        Some(*door)
    });
    assert_eq!(used.collect::<Vec<_>>(), [7, 9]);
}

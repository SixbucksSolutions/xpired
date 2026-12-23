//! Buildings that lose their supports, and what happens to the people in them.

use xpired_engine::battle::terrain_grid::{Building, PendingCollapse};
use xpired_engine::cover::cover_around;
use xpired_engine::events::{Event, Order, TeamId, UnitSetup};
use xpired_engine::map_data::{MapData, Position};

use crate::helpers::{Fight, alien, at, field, floor, grid, hut, soldier, upstairs};

/// Break two of the four supports of the hut. It needs three.
fn broken(units: Vec<UnitSetup>) -> Fight {
    let mut fight = Fight::new(hut(12), units, &[]);
    fight.throw(1, at(3, 4));
    fight
}

fn thrower() -> UnitSetup {
    soldier(1, at(0, 4))
}

/// Throw in the first turn, and end two turns, so that the building falls.
fn fallen(units: Vec<UnitSetup>) -> (Fight, Vec<Event>) {
    let mut fight = broken(units);
    fight.end_turn();
    let events = fight.end_turn();
    (fight, events)
}

#[test]
fn a_weakened_building_falls_at_the_end_of_the_other_teams_turn() {
    let mut fight = broken(vec![thrower(), alien(2, at(11, 11))]);
    let warning = Event::BuildingWeakened {
        building: 0,
        team: TeamId::Aliens,
    };
    for team in fight.0.teams() {
        assert!(fight.learned_by(team).contains(&warning));
        assert_eq!(fight.0.view(team).unsafe_tiles().len(), 8);
    }
    fight.end_turn();
    assert!(fight.0.grid().spot(upstairs(4, 4, 1)).is_some());
    let events = fight.end_turn();
    let rubble = events.iter().find_map(|event| {
        let Event::BuildingCollapsed {
            building: 0,
            rubble,
        } = event
        else {
            return None;
        };
        let parts = rubble.iter();
        let parts = parts.map(|part| (part.id, part.kind.as_str(), part.height, part.hp));
        Some(parts.collect::<Vec<_>>())
    });
    assert_eq!(rubble, Some(vec![(3, "rubble", 4, 6), (4, "rubble", 4, 6)]));
    assert!(fight.0.unsafe_tiles().is_empty());
    assert!(fight.0.grid().spot(upstairs(4, 4, 1)).is_none());
    assert_eq!(cover_around(fight.0.grid(), at(5, 4)), [0, 20, 0, 0]);
}

#[test]
fn people_on_the_roof_fall_and_people_inside_are_buried() {
    let mut inside = alien(2, at(4, 4));
    inside.hp = 9;
    let mut above = alien(3, upstairs(4, 4, 1));
    above.hp = 9;
    let units = vec![thrower(), above, inside, alien(4, at(7, 4))];
    let mut fight = Fight::new(hut(12), units, &[]);
    fight.throw(1, at(3, 4));
    let before = (fight.hp(2), fight.hp(3));
    fight.end_turn();
    fight.end_turn();
    // The tile right below is taken, so the one from the roof lands on the first tile beside it.
    assert_eq!(fight.position(3), Some(at(3, 4)));
    // A fall of 8 costs 2, and a roof that comes down costs 3.
    assert_eq!((fight.hp(2), fight.hp(3)), (before.0 - 3, before.1 - 2));
    assert_eq!(fight.hp(4), 5);
}

#[test]
fn whoever_dies_in_a_collapse_was_killed_by_whoever_caused_it() {
    let mut weak = alien(3, upstairs(5, 5, 1));
    weak.hp = 2;
    let (_, events) = fallen(vec![thrower(), weak, alien(2, at(11, 11))]);
    assert!(events.contains(&Event::UnitKilled { unit: 3, by: 1 }));
}

#[test]
fn both_teams_look_below_for_somebody_they_last_saw_on_the_roof() {
    let units = vec![thrower(), alien(3, upstairs(5, 4, 1)), alien(2, at(11, 11))];
    let mut map = hut(12);
    map.obstacles
        .retain(|wall| wall.id != 4 || !wall.tiles.is_empty());
    if let Some(building) = map.structures.first_mut() {
        building.obstacles.retain(|&id| id != 4);
        building.supports.retain(|&id| id != 4);
        building.needs = 2;
    }
    let mut fight = Fight::new(map, units, &[]);
    fight.throw(1, at(3, 4));
    let known = |fight: &Fight| {
        fight
            .0
            .known(TeamId::Soldiers)
            .last_known()
            .get(&3)
            .copied()
    };
    assert_eq!(known(&fight), Some(upstairs(5, 4, 1)));
    fight.end_turn();
    fight.end_turn();
    assert_eq!(known(&fight), Some(at(5, 4)));
}

#[test]
fn the_ladder_of_a_fallen_building_is_gone() {
    let climb = |fight: &Fight| {
        let order = Order::Move {
            unit: 5,
            path: vec![upstairs(4, 5, 1)],
        };
        fight.0.check(&order).map_err(|error| error.to_string())
    };
    let units = vec![thrower(), soldier(5, at(4, 6)), alien(2, at(11, 11))];
    let mut fight = Fight::new(hut(12), units, &[]);
    assert_eq!(climb(&fight), Ok(()));
    fight.throw(1, at(3, 4));
    fight.end_turn();
    fight.end_turn();
    let gone = "There is no way from (4, 6, 0) to (4, 5, 1).";
    assert_eq!(climb(&fight), Err(gone.to_owned()));
}

#[test]
fn people_of_all_teams_fall_and_are_buried_in_the_order_of_their_ids() {
    let mut units = vec![
        soldier(7, upstairs(5, 5, 1)),
        alien(6, upstairs(5, 4, 1)),
        soldier(5, at(5, 5)),
        alien(4, at(5, 4)),
        soldier(3, upstairs(4, 5, 1)),
        alien(2, at(11, 11)),
    ];
    for unit in &mut units {
        unit.hp = 20;
    }
    units.push(thrower());
    let (fight, events) = fallen(units);
    let moved = events.iter().filter_map(|event| {
        let Event::UnitMoved { unit, to } = event else {
            return None;
        };
        Some((*unit, *to))
    });
    let hurt = events.iter().filter_map(|event| {
        let Event::UnitDamaged { unit, amount, .. } = event else {
            return None;
        };
        Some((*unit, *amount))
    });
    // Two of them find the tile below them taken, and the first of the two has the first pick.
    let landed = [(3, at(4, 5)), (6, at(4, 4)), (7, at(5, 6))];
    assert_eq!(moved.collect::<Vec<_>>(), landed);
    let expected = [(3, 2), (6, 2), (7, 2), (4, 3), (5, 3)];
    assert_eq!(hurt.collect::<Vec<_>>(), expected);
    for (unit, tile) in landed {
        assert_eq!(fight.position(unit), Some(tile));
    }
}

#[test]
fn nothing_that_a_team_can_print_says_who_caused_a_collapse() {
    // The ID of the thrower is nowhere else in what the aliens know.
    let units = vec![soldier(777, at(0, 4)), alien(2, at(11, 11))];
    let mut fight = Fight::new(hut(12), units, &[]);
    fight.throw(777, at(3, 4));
    let view = fight.0.view(TeamId::Aliens);
    assert!(view.enemies().is_empty());
    let pending = view.grid().buildings().get(&0);
    let pending = pending.and_then(Building::pending_collapse);
    let falls_after = pending.map(PendingCollapse::falls_after_turn_of);
    assert_eq!(falls_after, Some(TeamId::Aliens));
    let printed = format!("{:?} {view:?}", view.grid());
    assert!(printed.contains("falls_after_turn_of"));
    assert!(!printed.contains("777"), "{printed}");
}

/// Put roofs over a row of tiles, one building for each pair.
fn falling_from(level: i32) -> MapData {
    let mut map = field(8, 1, vec![]);
    map.tiles.push(floor(upstairs(3, 0, 1), 8));
    map.tiles.push(floor(upstairs(3, 0, level), 8 * level));
    map
}

#[test]
fn somebody_who_falls_lands_on_the_surface_below_or_the_nearest_tile_under_it() {
    let map = grid(&falling_from(2));
    let from = upstairs(3, 0, 2);
    assert_eq!(map.landing(from, |_| false), Some(upstairs(3, 0, 1)));
    let is_upstairs = |tile: Position| tile.level == 1;
    assert_eq!(map.landing(from, is_upstairs), Some(at(3, 0)));
    let is_middle = |tile: Position| tile.level == 1 || tile.x == 3;
    assert_eq!(map.landing(from, is_middle), Some(at(2, 0)));
    assert_eq!(map.landing(from, |_| true), None);
}

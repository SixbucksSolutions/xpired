use xpired_engine::battle::terrain_grid::{Building, PendingCollapse};
use xpired_engine::cover::cover_around;
use xpired_engine::events::{EndReason, Event, Order, TeamId, UnitSetup};
use xpired_engine::map_data::{EXPLOSIONS, HIGH, LOW, LOW_COVER, MapData, ObstacleData, Position};
use xpired_engine::sight::{can_see, visible_from};

use crate::helpers::{
    Fight, a_crate, alien, at, door, edge, floor, hurt, hut, names, raise, setup, soldier, upstairs,
};

/// Somebody who can throw at the western side of the hut, and is not hurt when it falls.
fn thrower() -> UnitSetup {
    soldier(1, at(0, 4))
}

/// An enemy far away, so that the battle goes on.
fn bystander() -> UnitSetup {
    alien(2, at(11, 11))
}

fn with_hp(mut unit: UnitSetup, hp: i32) -> UnitSetup {
    unit.hp = hp;
    unit
}

/// Break the western walls of the first hut on a map, which are two of its four supports. It needs
/// three.
fn broken(map: MapData, units: Vec<UnitSetup>) -> Fight {
    let mut fight = Fight::new(map, units, &[]);
    fight.throw(1, at(3, 4));
    fight
}

/// Bring that hut down. It falls at the end of the next turn of the other team, so this ends two
/// turns. The events are those of the second one.
fn fallen(map: MapData, units: Vec<UnitSetup>) -> (Fight, Vec<Event>) {
    let mut fight = broken(map, units);
    fight.end_turn();
    let events = fight.end_turn();
    (fight, events)
}

fn falling(events: &[Event]) -> Vec<usize> {
    let building = |event: &Event| {
        let Event::BuildingCollapsed { building, .. } = event else {
            return None;
        };
        Some(*building)
    };
    events.iter().filter_map(building).collect()
}

/// List the warnings in some events, each with the team after whose turn the building falls.
fn warnings(events: &[Event]) -> Vec<(usize, TeamId)> {
    let warning = |event: &Event| {
        let Event::BuildingWeakened { building, team } = event else {
            return None;
        };
        Some((*building, *team))
    };
    events.iter().filter_map(warning).collect()
}

/// Add a second storey to the hut, so that it has a floor at 8 and a roof at 16.
fn tower() -> MapData {
    let mut map = hut(12);
    let above = [(4, 4), (4, 5), (5, 4), (5, 5)].map(|(x, y)| upstairs(x, y, 2));
    map.tiles.extend(above.map(|tile| floor(tile, 16)));
    for building in &mut map.structures {
        building.tiles.extend(above);
    }
    map
}

#[test]
fn a_building_falls_at_the_end_of_the_next_turn_of_the_other_team() {
    for (team, other) in [
        (TeamId::Soldiers, TeamId::Aliens),
        (TeamId::Aliens, TeamId::Soldiers),
    ] {
        let units = vec![
            UnitSetup { team, ..thrower() },
            UnitSetup {
                team: other,
                ..bystander()
            },
        ];
        let mut fight = Fight::new(hut(12), units, &[]);
        if team == TeamId::Aliens {
            fight.end_turn();
        }
        assert_eq!(warnings(&fight.throw(1, at(3, 4))), [(0, other)]);
        for each in fight.0.teams() {
            assert_eq!(warnings(&fight.learned_by(each)), [(0, other)]);
            // The 4 tiles inside and the 4 of the roof.
            assert_eq!(fight.0.view(each).unsafe_tiles().len(), 8);
        }
        assert_eq!(falling(&fight.end_turn()), [0_usize; 0]);
        assert_eq!(falling(&fight.end_turn()), [0]);
        assert!(fight.0.unsafe_tiles().is_empty());
        for each in fight.0.teams() {
            assert_eq!(falling(&fight.learned_by(each)), [0]);
        }
        // It falls only once.
        fight.end_turn();
        assert_eq!(falling(&fight.end_turn()), [0_usize; 0]);
    }
}

#[test]
fn whoever_leaves_too_few_supports_has_caused_the_collapse() {
    // Each of the soldiers breaks one support: wall 1 can go, and without wall 2 too few are left.
    // So it was unit 5, who gets the kill when the alien falls from the roof.
    let units = vec![
        soldier(1, at(0, 3)),
        soldier(5, at(0, 6)),
        with_hp(alien(3, upstairs(4, 4, 1)), 2),
        alien(2, at(11, 4)),
    ];
    let mut fight = Fight::new(hut(12), units, &[]);
    assert_eq!(warnings(&fight.throw(1, at(3, 3))), []);
    assert_eq!(fight.wall_hp(1), None);
    assert_eq!(warnings(&fight.throw(5, at(3, 6))), [(0, TeamId::Aliens)]);
    fight.end_turn();
    // More damage changes neither who it was nor when it falls.
    let events = fight.throw(2, at(7, 4));
    assert_eq!((fight.wall_hp(3), fight.wall_hp(4)), (None, None));
    assert_eq!(warnings(&events), []);
    let events = fight.end_turn();
    // Only supports that still stood leave rubble, and none did.
    let rubble = vec![];
    assert!(events.contains(&Event::BuildingCollapsed {
        building: 0,
        rubble
    }));
    assert!(events.contains(&Event::UnitKilled { unit: 3, by: 5 }));
}

#[test]
fn a_building_broken_in_the_turn_of_the_other_team_falls_at_the_end_of_it() {
    // A soldier on overwatch fires while the aliens move. The weapon tears down the low wall that
    // the alien steps behind, and here the hut needs all four. No map of ours has a support that a
    // shot can break.
    let mut map = hut(12);
    for support in map.obstacles.iter_mut().filter(|each| each.id == 1) {
        support.height = LOW;
        support.cover = LOW_COVER;
    }
    for building in &mut map.structures {
        building.needs = 4;
    }
    let mut watcher = thrower();
    (watcher.weapon.tears, watcher.weapon.cover_damage) = (true, 6);
    let mut fight = Fight::new(map, vec![watcher, alien(2, at(4, 3))], &[100]);
    fight.give(Order::Overwatch { unit: 1 });
    fight.end_turn();
    let events = fight.walk(2, &[at(4, 4)]);
    assert_eq!(warnings(&events), [(0, TeamId::Aliens)]);
    let events = fight.end_turn();
    assert_eq!((falling(&events), hurt(&events)), (vec![0], vec![(2, 3)]));
}

/// Put a copy of the hut 5 rows farther south. The IDs of its walls are 10 higher.
fn two_huts() -> MapData {
    let mut map = hut(14);
    let south = |tile: Position| Position {
        y: tile.y + 5,
        ..tile
    };
    let copies: Vec<ObstacleData> = map
        .obstacles
        .iter()
        .cloned()
        .map(|mut wall| {
            wall.id += 10;
            if let Some(place) = &mut wall.edge {
                place.y += 5;
            }
            wall
        })
        .collect();
    map.obstacles.extend(copies);
    let mut other = map.structures.clone();
    for building in &mut other {
        building.tiles = building.tiles.iter().copied().map(south).collect();
        for id in building.obstacles.iter_mut().chain(&mut building.supports) {
            *id += 10;
        }
        building.links.clear();
        let above = building.tiles.iter().filter(|tile| tile.level > 0);
        map.tiles.extend(above.map(|&tile| floor(tile, 8)));
    }
    map.structures.extend(other);
    map
}

#[test]
fn several_buildings_fall_one_after_the_other_in_the_order_of_the_map() {
    let units = vec![
        thrower(),
        soldier(3, at(0, 9)),
        alien(2, at(5, 9)),
        alien(4, at(5, 4)),
    ];
    let mut fight = Fight::new(two_huts(), units, &[]);
    // The second one breaks first, and still falls last.
    assert_eq!(warnings(&fight.throw(3, at(3, 9))), [(1, TeamId::Aliens)]);
    assert_eq!(warnings(&fight.throw(1, at(3, 4))), [(0, TeamId::Aliens)]);
    fight.end_turn();
    let events = fight.end_turn();
    assert_eq!(falling(&events), [0, 1]);
    // Alien 4 is in the first hut and alien 2 in the second. Everything about one building happens
    // before the next one falls, so here the order is not that of the IDs.
    assert_eq!(hurt(&events), [(4, 3), (2, 3)]);
}

#[test]
fn all_buildings_fall_before_anybody_has_won() {
    // The first hut kills the last alien. A soldier is in the second one, which still falls.
    let units = vec![
        thrower(),
        soldier(3, at(0, 9)),
        with_hp(alien(2, at(5, 5)), 3),
        soldier(4, at(5, 10)),
    ];
    let mut fight = Fight::new(two_huts(), units, &[]);
    fight.throw(1, at(3, 4));
    fight.throw(3, at(3, 9));
    fight.end_turn();
    let events = fight.end_turn();
    assert_eq!(falling(&events), [0, 1]);
    assert_eq!(hurt(&events), [(2, 3), (4, 3)]);
    let end = Event::BattleEnded {
        winner: Some(TeamId::Soldiers),
        reason: EndReason::Eliminated,
        turn: 1,
    };
    assert_eq!(events.last(), Some(&end));
}

#[test]
fn supports_become_rubble_and_the_rest_of_the_building_is_gone() {
    let mut map = hut(12);
    // A pillar, a crate and an open door belong to the hut, and only the pillar carries it. Another
    // crate stands outside.
    let mut pillar = a_crate(7, at(5, 4), HIGH);
    pillar.toughness = EXPLOSIONS;
    let mut parts = [
        pillar,
        a_crate(8, at(5, 5), LOW),
        door(9, edge(5, 4, 1), true),
    ];
    // All of them outlast the grenade.
    for part in &mut parts {
        part.hp = 99;
    }
    map.obstacles.extend(parts);
    map.obstacles.push(a_crate(10, at(8, 8), LOW));
    for building in &mut map.structures {
        building.obstacles.extend([7, 8, 9]);
        building.supports.insert(0, 7);
        building.needs = 4;
    }
    if let Some(window) = map.obstacles.iter_mut().find(|part| part.id == 3) {
        window.glass = true;
    }
    let before = map.obstacles.clone();
    let (fight, events) = fallen(map, vec![thrower(), bystander()]);
    let rubble = events.iter().find_map(|event| {
        let Event::BuildingCollapsed { rubble, .. } = event else {
            return None;
        };
        Some(rubble.clone())
    });
    // The rubble goes by the IDs, although the hut lists its supports the other way around.
    let expected = before
        .into_iter()
        .filter(|part| [3, 4, 7].contains(&part.id));
    let expected = expected.map(|part| ObstacleData {
        kind: "rubble".to_owned(),
        height: 4,
        crossable: true,
        cover: 20,
        hp: 6,
        toughness: EXPLOSIONS,
        glass: false,
        ..part
    });
    assert_eq!(rubble, Some(expected.collect()));
    // Rubble keeps the ID of the support, and has 6 hp, like the crate outside.
    let left = [1, 2, 3, 4, 7, 8, 9, 10].map(|id| fight.wall_hp(id));
    let (whole, gone) = (Some(6), None);
    assert_eq!(left, [gone, gone, whole, whole, whole, gone, gone, whole]);
    assert!(
        fight
            .0
            .grid()
            .spots()
            .iter()
            .all(|spot| spot.position().level == 0)
    );
}

#[test]
fn people_walk_see_and_hide_where_a_building_stood() {
    // Before and after the collapse: up the ladder, and in through the eastern wall.
    let climb = Order::Move {
        unit: 5,
        path: vec![upstairs(4, 5, 1)],
    };
    let cross = Order::Move {
        unit: 6,
        path: vec![at(5, 5)],
    };
    let units = vec![
        thrower(),
        soldier(5, at(4, 6)),
        soldier(6, at(6, 5)),
        alien(2, at(11, 11)),
    ];
    let mut fight = Fight::new(hut(12), units, &[]);
    let refusal = |fight: &Fight, order| {
        let checked = fight.0.check(order);
        checked.err().map(|error| error.to_string())
    };
    let no_way = |from, to| Some(format!("There is no way from {from} to {to}."));
    assert_eq!(refusal(&fight, &climb), None);
    assert_eq!(refusal(&fight, &cross), no_way("(6, 5, 0)", "(5, 5, 0)"));
    fight.throw(1, at(3, 4));
    assert!(!can_see(fight.0.grid(), at(8, 4), at(4, 4)));
    // Unit 6 is right behind the eastern wall, and does not move before it falls. Whatever it saw
    // before must not count any more.
    let view = |fight: &Fight| fight.0.remembered_view(6).map(|(_, tiles)| tiles);
    let before = view(&fight);
    fight.end_turn();
    let events = fight.end_turn();
    assert_eq!(names(&events)[2], "SightChanged");
    assert_eq!(refusal(&fight, &climb), no_way("(4, 6, 0)", "(4, 5, 1)"));
    assert_eq!(refusal(&fight, &cross), None);
    assert!(can_see(fight.0.grid(), at(8, 4), at(4, 4)));
    let now = visible_from(fight.0.grid(), at(6, 5), 10);
    assert!(now.contains(&at(5, 4)) && !before.is_some_and(|tiles| tiles.contains(&at(5, 4))));
    assert_eq!(view(&fight), Some(now));
    assert_eq!(cover_around(fight.0.grid(), at(5, 4)), [0, 20, 0, 0]);
}

#[test]
fn people_of_all_teams_fall_and_are_buried_in_the_order_of_their_ids() {
    // The list is not in the order of the IDs, and the IDs of the two teams are mixed.
    let mut units = vec![
        soldier(7, upstairs(5, 5, 1)),
        alien(6, upstairs(5, 4, 1)),
        soldier(5, at(5, 5)),
        alien(4, at(5, 4)),
        soldier(3, upstairs(4, 5, 1)),
        // Right beside the hut, nothing happens to anybody.
        alien(8, at(6, 4)),
        alien(2, at(11, 11)),
    ];
    for unit in &mut units {
        unit.hp = 20;
    }
    units.push(thrower());
    let (fight, events) = fallen(hut(12), units);
    let moved = events.iter().filter_map(|event| {
        let Event::UnitMoved { unit, to } = event else {
            return None;
        };
        Some((*unit, *to))
    });
    // Units 6 and 7 find the tile below them taken. Unit 7 would get (4, 5) if unit 3 had not
    // landed there first.
    let landed = [(3, at(4, 5)), (6, at(4, 4)), (7, at(5, 6))];
    assert_eq!(moved.collect::<Vec<_>>(), landed);
    for (unit, tile) in landed {
        assert_eq!(fight.position(unit), Some(tile));
    }
    // First everybody falls, for 2 damage each, and then everybody below is buried, for 3.
    assert_eq!(hurt(&events), [(3, 2), (6, 2), (7, 2), (4, 3), (5, 3)]);
    let order = [
        "OrderGiven",
        "BuildingCollapsed",
        "SightChanged",
        "SightChanged",
        "UnitMoved",
        "UnitDamaged",
        "UnitMoved",
        "UnitDamaged",
        "UnitMoved",
        "UnitDamaged",
        "UnitDamaged",
        "UnitDamaged",
        "TurnStarted",
    ];
    assert_eq!(names(&events), order);
}

#[test]
fn every_floor_counts_for_a_fall_and_whoever_had_one_above_them_is_buried_too() {
    // Who loses how much. The grenade has hurt units 4 and 6 before that:
    //
    // - Unit 2 falls from the roof by two storeys: 4.
    // - Unit 3 falls by one storey, and has the roof above: 2 and 3.
    // - Unit 4 is on the ground floor: 3.
    // - Unit 5 dies of the fall, and the dead are not hurt again: 2.
    // - Unit 6 is on the ground floor too, below a hole in both floors: nothing.
    let units = vec![
        thrower(),
        with_hp(alien(2, upstairs(5, 4, 2)), 9),
        with_hp(alien(3, upstairs(5, 5, 1)), 9),
        with_hp(alien(4, at(4, 5)), 12),
        with_hp(alien(5, upstairs(4, 5, 1)), 2),
        with_hp(alien(6, at(4, 4)), 12),
    ];
    let mut map = tower();
    let is_whole = |tile: Position| (tile.x, tile.y) != (4, 4) || tile.level == 0;
    map.tiles.retain(|tile| is_whole(tile.at));
    for building in &mut map.structures {
        building.tiles.retain(|&tile| is_whole(tile));
    }
    let (fight, events) = fallen(map, units);
    assert_eq!(hurt(&events), [(2, 4), (3, 2), (5, 2), (3, 3), (4, 3)]);
    assert!(events.contains(&Event::UnitKilled { unit: 5, by: 1 }));
    assert_eq!([2, 3, 4].map(|unit| fight.hp(unit)), [5, 4, 6]);
}

#[test]
fn a_fall_hurts_by_its_height_rounded_down() {
    // 2 damage for every 8 of height. A fall of 7 would be 1.75, and is 1. The last two cases have
    // other ground below, because only the way down counts.
    for (height, ground, amount) in [
        (3, 0, 0),
        (4, 0, 1),
        (7, 0, 1),
        (8, 0, 2),
        (11, 0, 2),
        (12, 0, 3),
        (12, 4, 2),
        (6, -2, 2),
    ] {
        let map = raise(
            hut(12),
            |tile| if tile.level == 1 { height - 8 } else { ground },
        );
        let units = vec![thrower(), bystander(), alien(3, upstairs(5, 5, 1))];
        let (fight, events) = fallen(map, units);
        assert_eq!(fight.position(3), Some(at(5, 5)));
        let expected: Vec<_> = (amount > 0).then_some((3, amount)).into_iter().collect();
        assert_eq!(hurt(&events), expected, "From {height} to {ground}");
    }
}

#[test]
fn whoever_falls_lands_on_the_surface_below_or_on_the_nearest_free_tile() {
    // The roof is one tile on level 2. The cases put floors on level 1 below it. Those belong to no
    // building, so they stay. `taken` is where other people stand.
    let from = upstairs(4, 4, 2);
    let near = [at(3, 4), at(4, 3), at(4, 5), at(5, 4)];
    for (name, floors, taken, expected) in [
        ("The ground", vec![], vec![], at(4, 4)),
        ("A floor", vec![at(4, 4)], vec![], upstairs(4, 4, 1)),
        // The next surface right below counts, even when a floor beside it is higher.
        ("Beside a floor", vec![at(5, 4)], vec![], at(4, 4)),
        (
            // A free tile on the same level is better than a closer one farther down.
            "Farther away",
            vec![at(4, 4), at(8, 4)],
            vec![upstairs(4, 4, 1)],
            upstairs(8, 4, 1),
        ),
        (
            "A lower level",
            vec![at(4, 4)],
            vec![upstairs(4, 4, 1)],
            at(4, 4),
        ),
        // Four tiles are equally near, and the first position counts.
        ("West", vec![], vec![at(4, 4)], near[0]),
        ("North", vec![], vec![at(4, 4), near[0]], near[1]),
        ("South", vec![], vec![at(4, 4), near[0], near[1]], near[2]),
    ] {
        let mut map = hut(12);
        map.tiles.retain(|tile| tile.at.level == 0);
        map.links.clear();
        map.tiles.push(floor(from, 16));
        for tile in floors {
            map.tiles.push(floor(upstairs(tile.x, tile.y, 1), 8));
        }
        for building in &mut map.structures {
            building.tiles = vec![at(4, 4), from];
            building.links.clear();
        }
        let mut units = vec![soldier(1, at(0, 4)), with_hp(alien(9, from), 20)];
        // Their IDs are higher, and still they keep their tiles, because they were there first.
        let others = (10..).zip(taken);
        units.extend(others.map(|(id, tile)| with_hp(alien(id, tile), 20)));
        let (fight, _) = fallen(map, units);
        assert_eq!(fight.position(9), Some(expected), "{name}");
    }
}

#[test]
fn nobody_lands_in_water_or_on_an_obstacle() {
    // The alien falls onto water at (5, 4). The first tile beside it has a crate, so the second one
    // counts.
    let mut map = hut(12);
    for tile in map.tiles.iter_mut().filter(|tile| tile.at == at(5, 4)) {
        tile.terrain = '~';
    }
    let mut sturdy = a_crate(9, at(4, 4), LOW);
    sturdy.hp = 99;
    map.obstacles.push(sturdy);
    let units = vec![thrower(), bystander(), alien(3, upstairs(5, 4, 1))];
    let (fight, _) = fallen(map, units);
    assert_eq!(fight.position(3), Some(at(5, 3)));
}

#[test]
fn a_battle_ends_after_everybody_in_the_building_was_hurt() {
    // The soldier falls for 2 damage and alien 3 is buried for 3. Alien 2 always dies of the fall.
    for (soldier_hp, alien_hp, winner, reason) in [
        (2, 3, None, EndReason::Eliminated),
        (9, 3, Some(TeamId::Soldiers), EndReason::Eliminated),
        (2, 9, Some(TeamId::Aliens), EndReason::Eliminated),
        // In the last turn, the building falls before time runs out.
        (9, 9, None, EndReason::TurnLimit),
    ] {
        let units = vec![
            with_hp(soldier(1, upstairs(5, 5, 1)), soldier_hp),
            with_hp(alien(2, upstairs(5, 4, 1)), 2),
            with_hp(alien(3, at(5, 5)), alien_hp),
        ];
        let mut battle = setup(hut(12), units);
        battle.max_turns = 1;
        let mut fight = Fight::from_setup(battle, &[]);
        fight.throw(1, at(3, 4));
        fight.end_turn();
        let events = fight.end_turn();
        assert_eq!(falling(&events), [0]);
        assert_eq!(hurt(&events), [(1, 2), (2, 2), (3, 3)]);
        let end = Event::BattleEnded {
            winner,
            reason,
            turn: 1,
        };
        assert_eq!(events.last(), Some(&end));
        let is_end = |event: &&Event| matches!(event, Event::BattleEnded { .. });
        assert_eq!(events.iter().filter(is_end).count(), 1);
    }
}

#[test]
fn nothing_that_a_team_can_print_says_who_caused_a_collapse() {
    // The aliens must not learn who threw. The ID of the thrower is an odd number that is nowhere
    // else in what they know, so it would stand out in the text.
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

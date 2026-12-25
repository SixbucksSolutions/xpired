use xpired_engine::battle::terrain_grid::{Building, PendingCollapse};
use xpired_engine::cover::cover_around;
use xpired_engine::events::{EndReason, Event, Order, TeamId, UnitSetup};
use xpired_engine::map_data::{
    EXPLOSIONS, HIGH, LOW, LOW_COVER, MapData, NORTH_EDGE, ObstacleData, Position, WEST_EDGE,
};
use xpired_engine::sight::{can_see, visible_from};

use crate::helpers::{
    Fight, a_crate, alien, at, door, edge, field, floor, from_both_sides, hurt, hut, names, pane,
    setup, soldier, upstairs, wall,
};

/// Somebody who can throw at the western side of the hut, and stands outside of it.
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
    // So it was unit 5, who gets the kill when the alien on the roof dies.
    let units = vec![
        soldier(1, at(0, 3)),
        soldier(5, at(0, 6)),
        alien(3, upstairs(4, 4, 1)),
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
    assert_eq!((falling(&events), hurt(&events)), (vec![0], vec![(2, 5)]));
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
    // The grenades did 3 damage to each of them before.
    assert_eq!(hurt(&events), [(4, 2), (2, 2)]);
    let order = [
        "OrderGiven",
        "BuildingCollapsed",
        "UnitDamaged",
        "UnitKilled",
        "SightChanged",
        "SightChanged",
        "BuildingCollapsed",
        "UnitDamaged",
        "UnitKilled",
        "BattleEnded",
    ];
    assert_eq!(names(&events), order);
}

#[test]
fn all_buildings_fall_before_anybody_has_won() {
    // The first hut kills the last alien. A soldier is in the second one, which still falls.
    let units = vec![
        thrower(),
        soldier(3, at(0, 9)),
        alien(2, at(5, 5)),
        soldier(4, at(5, 10)),
    ];
    let mut fight = Fight::new(two_huts(), units, &[]);
    fight.throw(1, at(3, 4));
    fight.throw(3, at(3, 9));
    fight.end_turn();
    let events = fight.end_turn();
    assert_eq!(falling(&events), [0, 1]);
    assert_eq!(hurt(&events), [(2, 5), (4, 5)]);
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
fn everybody_in_the_building_dies_on_any_level_and_nobody_beside_it() {
    // The list is not in the order of the IDs, and those of the two teams are mixed. Above unit 8,
    // there is neither a floor nor a roof.
    let mut units = vec![
        with_hp(soldier(7, upstairs(5, 5, 2)), 1_000_000),
        alien(6, upstairs(5, 4, 1)),
        with_hp(soldier(5, at(5, 5)), 99),
        with_hp(alien(4, at(5, 4)), 98),
        with_hp(soldier(3, upstairs(4, 5, 1)), 1),
        with_hp(alien(8, at(4, 4)), 97),
        alien(2, at(11, 11)),
        thrower(),
    ];
    // Right beside the tower, on every side and at a corner.
    let beside = [(3, 4), (4, 3), (6, 5), (5, 6), (6, 6)];
    let beside = (10..).zip(beside);
    units.extend(beside.map(|(id, (x, y))| with_hp(alien(id, at(x, y)), 50)));
    let mut map = tower();
    let is_whole = |tile: Position| (tile.x, tile.y) != (4, 4) || tile.level == 0;
    map.tiles.retain(|tile| is_whole(tile.at));
    for building in &mut map.structures {
        building.tiles.retain(|&tile| is_whole(tile));
    }
    let mut fight = broken(map, units);
    fight.end_turn();
    // The grenade has hurt some of them already.
    let left = [3, 4, 5, 6, 7, 8].map(|unit| (unit, fight.hp(unit)));
    let outside = [1, 2, 10, 11, 12, 13, 14];
    let before = outside.map(|unit| fight.hp(unit));
    let events = fight.end_turn();
    // Each loses all that it has left, and dies right after that.
    assert_eq!(hurt(&events), left);
    for (unit, amount) in left {
        let last = Event::UnitDamaged {
            unit,
            amount,
            hp: 0,
        };
        let damage = events.iter().position(|event| *event == last);
        let death = damage.and_then(|place| events.get(place + 1));
        assert_eq!(death, Some(&Event::UnitKilled { unit, by: 1 }));
        assert!(fight.0.unit(unit).is_none());
    }
    assert_eq!(outside.map(|unit| fight.hp(unit)), before);
}

#[test]
fn whoever_is_below_a_building_and_not_in_it_lives() {
    // The hut is a single tile on level 2. The terrace below it and the ground are not part of it.
    let top = upstairs(5, 5, 2);
    let mut map = hut(12);
    map.tiles.retain(|tile| tile.at.level == 0);
    map.tiles
        .extend([floor(upstairs(5, 5, 1), 8), floor(top, 16)]);
    map.links.clear();
    for building in &mut map.structures {
        building.tiles = vec![top];
        building.links.clear();
    }
    let units = vec![
        thrower(),
        alien(2, at(5, 5)),
        alien(3, upstairs(5, 5, 1)),
        alien(4, top),
    ];
    let (fight, events) = fallen(map, units);
    assert_eq!(hurt(&events), [(4, 5)]);
    assert_eq!([2, 3].map(|unit| fight.hp(unit)), [5, 5]);
}

#[test]
fn nobody_looks_around_before_everybody_inside_is_dead() {
    // Unit 5 is inside, right behind the eastern wall, and two enemies are on the other side of it.
    // The collapse takes that wall away. More walls to the north and south keep everybody from looking
    // around it before that. Unit 1 does not see that far.
    let mut map = hut(12);
    let more = (10..).zip([1, 2, 3, 6, 7, 8]);
    let more = more.map(|(id, y)| wall(id, edge(6, y, WEST_EDGE), HIGH));
    map.obstacles.extend(more);
    let short = UnitSetup {
        sight: 3,
        ..thrower()
    };
    let units = [
        short,
        soldier(5, at(5, 5)),
        alien(8, at(8, 5)),
        alien(9, at(8, 4)),
    ];
    for (team, mut fight) in from_both_sides(&map, &units) {
        fight.throw(1, at(3, 4));
        fight.end_turn();
        let events = fight.end_turn();
        assert!(can_see(fight.0.grid(), at(5, 5), at(8, 5)));
        let first = [
            "OrderGiven",
            "BuildingCollapsed",
            "UnitDamaged",
            "UnitKilled",
            "SightChanged",
        ];
        assert_eq!(
            names(&events).get(..first.len()),
            Some(first.map(str::to_owned).as_slice())
        );
        let told = fight.learned_by(team);
        let is_sighting = |event: &Event| matches!(event, Event::EnemySighted { .. });
        assert!(!told.iter().any(is_sighting), "{team:?}");
        assert!(fight.0.known(team).last_known().is_empty());
    }
}

#[test]
fn a_battle_ends_after_everybody_in_the_building_is_dead() {
    let (inside, outside) = (upstairs(5, 5, 1), at(11, 0));
    let (cellar, far) = (at(5, 5), at(11, 11));
    for (soldier_at, alien_at, dead, winner, reason) in [
        (inside, cellar, vec![2, 3, 4], None, EndReason::Eliminated),
        (
            outside,
            cellar,
            vec![2, 3],
            Some(TeamId::Soldiers),
            EndReason::Eliminated,
        ),
        (
            inside,
            far,
            vec![2, 4],
            Some(TeamId::Aliens),
            EndReason::Eliminated,
        ),
        // In the last turn, the building falls before time runs out.
        (outside, far, vec![2], None, EndReason::TurnLimit),
    ] {
        // Soldier 4 throws from where the hut falls on them, or from outside.
        let mut thrower = soldier(4, soldier_at);
        for grenade in &mut thrower.grenades {
            grenade.reach = 20;
        }
        let units = vec![thrower, alien(2, upstairs(5, 4, 1)), alien(3, alien_at)];
        let mut battle = setup(hut(12), units);
        battle.max_turns = 1;
        let mut fight = Fight::from_setup(battle, &[]);
        let events = fight.throw(4, at(3, 4));
        assert_eq!(warnings(&events), [(0, TeamId::Aliens)]);
        fight.end_turn();
        let events = fight.end_turn();
        assert_eq!(falling(&events), [0]);
        let killed = hurt(&events).into_iter().map(|(unit, _)| unit);
        assert_eq!(killed.collect::<Vec<_>>(), dead);
        let end = Event::BattleEnded {
            winner,
            reason,
            turn: 1,
        };
        assert_eq!(events.last(), Some(&end));
        // Nobody looks around any more when a team is gone.
        let has_looked = names(&events).contains(&"SightChanged".to_owned());
        assert_eq!(has_looked, reason == EndReason::TurnLimit);
        let is_end = |event: &&Event| matches!(event, Event::BattleEnded { .. });
        assert_eq!(events.iter().filter(is_end).count(), 1);
    }
}

/// Ask what a grenade of unit 1 would bring down, check that the throw does just that, and return
/// it.
fn previewed(fight: &mut Fight, tile: Position) -> Vec<usize> {
    let preview = fight.0.preview(1, tile).map(|blast| blast.buildings);
    let events = fight.throw(1, tile);
    let warned = warnings(&events).into_iter().map(|(building, _)| building);
    let warned: Vec<usize> = warned.collect();
    assert_eq!(preview.as_ref(), Ok(&warned));
    warned
}

#[test]
fn the_preview_of_a_grenade_names_the_buildings_that_it_would_break() {
    // The grenade breaks the walls 1 and 2 of four. `needs` says how many have to be left.
    for (needs, expected) in [(2, vec![]), (3, vec![0]), (4, vec![0])] {
        let mut map = hut(12);
        for building in &mut map.structures {
            building.needs = needs;
        }
        for (team, mut fight) in from_both_sides(&map, &[thrower(), bystander()]) {
            let found = previewed(&mut fight, at(3, 4));
            assert_eq!(found, expected, "{team:?}, needs {needs}");
        }
    }
    // A wall that only gets damaged still carries the hut. The grenade does 8 damage.
    let mut map = hut(12);
    for wall in map.obstacles.iter_mut().filter(|each| each.id <= 2) {
        wall.hp = 9;
    }
    let mut fight = Fight::new(map, vec![thrower(), bystander()], &[]);
    assert_eq!(previewed(&mut fight, at(3, 4)), [0_usize; 0]);
    // Both huts at once, with a grenade that reaches far enough.
    let mut strong = soldier(1, at(0, 7));
    for grenade in &mut strong.grenades {
        grenade.wall_blast = 16;
    }
    let mut fight = Fight::new(two_huts(), vec![strong, bystander()], &[]);
    assert_eq!(previewed(&mut fight, at(3, 7)), [0, 1]);
}

#[test]
fn a_building_that_is_about_to_collapse_is_not_in_the_preview_again() {
    let units = [soldier(1, at(8, 2)), soldier(3, at(0, 5)), bystander()];
    for (_, mut fight) in from_both_sides(&hut(12), &units) {
        fight.throw(3, at(3, 5));
        assert_eq!(fight.0.unsafe_tiles().len(), 8);
        assert_eq!(previewed(&mut fight, at(6, 4)), [0_usize; 0]);
        assert_eq!((fight.wall_hp(3), fight.wall_hp(4)), (None, None));
    }
}

#[test]
fn the_preview_counts_glass_that_the_grenade_breaks_on_its_way() {
    // The western walls are glass. The grenade flies through one of them, and its explosion breaks
    // nothing.
    for (needs, expected) in [(3, vec![]), (4, vec![0])] {
        let mut map = hut(12);
        for (wall, y) in map.obstacles.iter_mut().zip([4, 5]) {
            *wall = pane(wall.id, edge(4, y, WEST_EDGE));
        }
        for building in &mut map.structures {
            building.needs = needs;
        }
        let mut weak = thrower();
        for grenade in &mut weak.grenades {
            grenade.wall_damage = 0;
        }
        let mut fight = Fight::new(map, vec![weak, bystander()], &[]);
        assert_eq!(previewed(&mut fight, at(4, 4)), expected);
        assert_eq!((fight.wall_hp(1), fight.wall_hp(2)), (None, Some(1)));
    }
}

#[test]
fn the_preview_counts_what_the_explosion_reaches_only_without_that_glass() {
    // The grenade flies west through the pane, to C. The support is on level 1, on the far side of U.
    // An explosion damages something on another level only if somebody at C could see that tile. The
    // wall is too high for that, and nobody can lean out to L while the pane is there.
    //
    //        x=0 x=1
    //   y=1   C | L        |  The pane
    //        ===           =  A wall that is 16 high
    //   y=2   U            U  A tile 7 above the ground
    //        ---           -  The support, on level 1
    let above = upstairs(0, 2, 1);
    let mut support = wall(3, edge(0, 3, NORTH_EDGE), HIGH);
    if let Some(place) = &mut support.edge {
        place.level = 1;
    }
    let mut tall = wall(2, edge(0, 2, NORTH_EDGE), 2 * HIGH);
    tall.hp = 99;
    let glass = pane(1, edge(1, 1, WEST_EDGE));
    let mut map = field(11, 6, vec![glass, tall, support]);
    map.tiles.push(floor(above, 7));
    map.structures = hut(8).structures;
    for building in &mut map.structures {
        building.tiles = vec![at(0, 2), above];
        building.obstacles = vec![3];
        building.supports = vec![3];
        building.links.clear();
        building.needs = 1;
    }
    // Thrown from closer by, it would come down in an arc over the pane.
    let mut far = soldier(1, at(10, 1));
    far.sight = 20;
    for grenade in &mut far.grenades {
        grenade.reach = 10;
    }
    let units = vec![far, alien(2, at(7, 5))];
    let mut fight = Fight::new(map, units, &[]);
    assert!(!can_see(fight.0.grid(), at(0, 1), above));
    assert_eq!(previewed(&mut fight, at(0, 1)), [0]);
    assert_eq!((fight.wall_hp(1), fight.wall_hp(3)), (None, None));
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

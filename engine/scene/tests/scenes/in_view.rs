//! Which obstacles and links are drawn as things in view.
//!
//! Most maps here are a single row, and nothing in them blocks sight. So a unit sees as many tiles far as its
//! `sight` says, and everybody can count along.

use xpired_engine::events::{Event, TeamId};
use xpired_engine::map_data::{
    Edge, HIGH, Link, MapData, NORTH_EDGE, ObstacleData, Position, WEST_EDGE,
};
use xpired_scene::showing::{changes_since, scene_after};
use xpired_scene::things::Scene;

use crate::helpers::{Fight, a_crate, alien, at, edge, field, floor, hut, soldier, upstairs, wall};

/// Start a battle in which the soldier sees 3 tiles far. The alien only has to be somewhere.
fn fight(map: MapData, soldier_at: Position, alien_at: Position) -> Fight {
    let mut watcher = soldier(1, soldier_at);
    watcher.sight = 3;
    Fight::new(map, vec![watcher, alien(2, alien_at)], &[])
}

fn scene(fight: &Fight) -> Scene {
    scene_after(&fight.learned_by(TeamId::Soldiers)).0
}

/// List the IDs of the obstacles that are in view.
fn in_view(scene: &Scene) -> Vec<u32> {
    let obstacles = scene.obstacles.values();
    let seen = obstacles.filter(|obstacle| obstacle.in_view);
    seen.map(|obstacle| obstacle.id).collect()
}

/// Make something that people see through, on a higher level.
fn railing(id: u32, x: i32, level: i32) -> ObstacleData {
    let place = Edge {
        level,
        ..edge(x, 0, WEST_EDGE)
    };
    wall(id, place, 0)
}

/// There is a fence on every edge of the row, and the first and the last one are at the border of the map.
#[test]
fn a_wall_is_in_view_from_either_side_and_at_the_border_from_the_only_one() {
    let from_west = |place: i32| edge(place, 0, WEST_EDGE);
    let from_north = |place: i32| edge(0, place, NORTH_EDGE);
    let fences = |on: &dyn Fn(i32) -> Edge| {
        let places = (0..=9).zip(100..);
        places.map(|(place, id)| wall(id, on(place), 0)).collect()
    };
    let row = field(9, 1, fences(&from_west));
    let column = field(1, 9, fences(&from_north));
    for (map, [first, last]) in [(row, [at(0, 0), at(8, 0)]), (column, [at(0, 0), at(0, 8)])] {
        // The team sees the tiles 0 to 3. The fence 104 is between the tiles 3 and 4.
        let seen = in_view(&scene(&fight(map.clone(), first, last)));
        assert_eq!(seen, [100, 101, 102, 103, 104]);
        // Now it sees the tiles 5 to 8, and the fence 105 is between the tiles 4 and 5.
        let seen = in_view(&scene(&fight(map, last, first)));
        assert_eq!(seen, [105, 106, 107, 108, 109]);
    }
}

#[test]
fn something_on_several_tiles_is_in_view_with_any_of_them() {
    let on = |id, tiles: &[i32]| ObstacleData {
        tiles: tiles.iter().map(|&x| at(x, 0)).collect(),
        ..a_crate(id, at(0, 0), 0)
    };
    // The team sees the tiles 0 to 3, and the tile 4 is beside those.
    for (tiles, is_seen) in [
        (&[4, 5, 6], true),
        (&[6, 5, 4], true),
        (&[5, 4, 6], true),
        (&[5, 6, 7], false),
    ] {
        let map = field(9, 1, vec![on(7, tiles)]);
        let scene = scene(&fight(map, at(0, 0), at(8, 0)));
        assert_eq!(!in_view(&scene).is_empty(), is_seen, "{tiles:?}");
    }
}

/// Its near side is in the way, so nobody sees the tile that it stands on.
#[test]
fn a_high_crate_is_in_view_from_the_tile_in_front_of_it() {
    let map = field(9, 1, vec![a_crate(7, at(2, 0), HIGH)]);
    let scene = scene(&fight(map, at(0, 0), at(8, 0)));
    let sees = |x| scene.tiles.get(&at(x, 0)).map(|tile| tile.in_view);
    assert_eq!([1, 2].map(sees), [true, false].map(Some));
    assert_eq!(in_view(&scene), [7]);
}

/// The team is in the middle, at (4, 4), and sees 3 tiles far.
#[test]
fn a_crate_is_in_view_from_four_sides_and_not_from_a_corner() {
    let beside = [(4, 0), (8, 4), (4, 8), (0, 4)];
    // Each of these touches a tile in view only at a corner, such as (7, 7) the one at (6, 6).
    let at_a_corner = [(1, 1), (7, 1), (7, 7), (1, 7)];
    let crates = beside.iter().chain(&at_a_corner);
    let crates = (100..)
        .zip(crates)
        .map(|(id, &(x, y))| a_crate(id, at(x, y), 0));
    let scene = scene(&fight(field(9, 9, crates.collect()), at(4, 4), at(0, 0)));
    assert_eq!(
        scene.tiles.get(&at(6, 6)).map(|tile| tile.in_view),
        Some(true)
    );
    assert_eq!(in_view(&scene), [100, 101, 102, 103]);
}

/// Return the row with a ladder from the ground at 5 to a floor above 6.
fn with_ladder(from_below: bool) -> MapData {
    let mut map = field(12, 1, vec![]);
    let top = upstairs(6, 0, 1);
    map.tiles.push(floor(top, 8));
    let (a, b) = if from_below {
        (at(5, 0), top)
    } else {
        (top, at(5, 0))
    };
    let (kind, cost) = ("ladder".to_owned(), 4);
    map.links = vec![Link { a, b, kind, cost }];
    map
}

#[test]
fn a_ladder_is_in_view_with_either_end() {
    for from_below in [true, false] {
        // From 2, the team sees only the foot. From 9, it sees only the top. From 1 and 10, it sees neither.
        for (x, ends) in [(1, [false; 2]), (2, [true, false]), (9, [false, true])] {
            let scene = scene(&fight(with_ladder(from_below), at(x, 0), at(11, 0)));
            let sees = |tile| scene.tiles.get(&tile).map(|tile| tile.in_view);
            assert_eq!([sees(at(5, 0)), sees(upstairs(6, 0, 1))], ends.map(Some));
            let link = scene.links.get(&0).map(|link| link.in_view);
            assert_eq!(link, Some(ends != [false; 2]), "From {x}, {from_below}");
        }
    }
}

/// On our own maps, this is a wall or a railing beside the hole above some stairs.
#[test]
fn a_wall_with_no_tile_on_either_side_goes_by_the_next_level_below() {
    // The only floor is above the tile 3, on level 1. The railing 100 is two levels above the ground, and the
    // floor is next to it and one level lower. The railing 101 has only the ground below it.
    let mut map = field(12, 1, vec![railing(100, 4, 2), railing(101, 6, 1)]);
    map.tiles.push(floor(upstairs(3, 0, 1), 8));
    for (x, seen) in [
        // The floor
        (0, &[100][..]),
        // The floor, and the ground at 5
        (2, &[100, 101]),
        // The ground at 4 and at 5, and not the floor. So the floor counts for 100, and not the ground.
        (7, &[101]),
        (10, &[]),
    ] {
        let scene = scene(&fight(map.clone(), at(x, 0), at(11, 0)));
        assert_eq!(in_view(&scene), seen, "From {x}");
    }
}

#[test]
fn a_wall_with_no_tile_below_it_either_is_never_in_view() {
    let mut map = field(6, 1, vec![wall(100, edge(3, 0, WEST_EDGE), 0)]);
    map.tiles.retain(|tile| ![2, 3].contains(&tile.at.x));
    let scene = scene(&fight(map, at(1, 0), at(5, 0)));
    assert_eq!(in_view(&scene), Vec::<u32>::new());
}

#[test]
fn a_step_changes_only_whether_things_are_in_view() {
    let mut map = with_ladder(true);
    let railings = (103..).zip(3..=6).map(|(id, x)| railing(id, x, 0));
    map.obstacles = railings.collect();
    let mut fight = fight(map, at(1, 0), at(11, 0));
    let before = scene(&fight);
    assert_eq!(in_view(&before), [103, 104, 105]);
    let known = fight.learned_by(TeamId::Soldiers).len();
    fight.walk(1, &[at(2, 0)]);
    let changes = changes_since(&fight.learned_by(TeamId::Soldiers), known);
    // The tile 5 came into view, with the foot of the ladder and the railing between 5 and 6.
    let (mut railing, mut ladder) = (before.obstacles, before.links);
    railing.retain(|&id, _| id == 106);
    for there in railing.values_mut() {
        there.in_view = true;
    }
    for there in ladder.values_mut() {
        there.in_view = true;
    }
    let things = changes.iter().map(|change| &change.changed);
    let mut different = things.filter(|now| !now.obstacles.is_empty() || !now.links.is_empty());
    let now = different.next().map(|now| (&now.obstacles, &now.links));
    assert_eq!(now, Some((&railing, &ladder)));
    assert!(different.next().is_none());
}

/// Beside the hut is a platform on level 1 that belongs to nobody, and a railing stands between it and the
/// roof. The team sees the roof up to the railing, and not the platform.
#[test]
fn a_collapse_brings_up_to_date_what_is_in_view() {
    let mut map = hut(12);
    map.tiles.push(floor(upstairs(6, 4, 1), 6));
    let mut between = wall(9, edge(6, 4, WEST_EDGE), 4);
    between.edge = between.edge.map(|edge| Edge { level: 1, ..edge });
    map.obstacles.push(between);
    let mut watcher = soldier(1, at(0, 4));
    watcher.sight = 5;
    let mut fight = Fight::new(map, vec![watcher, alien(2, at(11, 11))], &[]);
    fight.throw(1, at(3, 4));
    assert!(in_view(&scene(&fight)).contains(&9));
    fight.end_turn();
    fight.end_turn();
    let changes = changes_since(&fight.learned_by(TeamId::Soldiers), 0);
    let mut changes = changes.into_iter();
    let fallen = changes.find(|change| matches!(change.event, Event::BuildingCollapsed { .. }));
    let obstacles = fallen.map(|change| change.changed.obstacles);
    let seen = |id| Some(obstacles.as_ref()?.get(&id)?.in_view);
    // The roof is gone, and now the platform decides. The rubble 3 is beside the tile (5, 4), which the team
    // sees, and the rubble 4 is beside (5, 5), which is too far away.
    assert_eq!([9, 3, 4].map(seen), [false, true, false].map(Some));
}

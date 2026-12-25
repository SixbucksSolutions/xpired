use xpired_engine::bots::{HUNTER, next_order};
use xpired_engine::choices::Blast;
use xpired_engine::events::{Event, Grenade, Order};
use xpired_engine::map_data::{
    EXPLOSIONS, Edge, HIGH, LOW, Link, MapData, NORTH_EDGE, ObstacleData, Position, UNBREAKABLE,
    WEST_EDGE,
};
use xpired_engine::sight::can_see;

use crate::helpers::{
    Fight, a_crate, alien, at, damaged, door, edge, field, floor, frag, grid, hurt, hut, names,
    pane, raise, soldier, upstairs, wall,
};

const CENTER: Position = at(5, 5);
const BESIDE: Position = at(6, 5);

/// An obstacle with this much hp still stands after a grenade of `frag`, which does 8 damage to it.
const TOUGH: i32 = 99;

fn with_hp(mut obstacle: ObstacleData, hp: i32) -> ObstacleData {
    obstacle.hp = hp;
    obstacle
}

fn with_toughness(mut obstacle: ObstacleData, toughness: i32) -> ObstacleData {
    obstacle.toughness = toughness;
    obstacle
}

struct Explosion {
    tiles: Vec<Position>,
    /// Each obstacle that was damaged, with what it has left.
    damaged: Vec<(u32, i32)>,
    hurt: Vec<u32>,
}

const fn weakened(event: &Event) -> Option<usize> {
    if let Event::BuildingWeakened { building, .. } = event {
        Some(*building)
    } else {
        None
    }
}

/// Let unit 1 throw, and check that the preview said the same.
///
/// A player gets that preview before the throw, so it may only name people in view. Whoever is hurt
/// without being seen is in what this returns, and must not be in the preview.
fn explode(fight: &mut Fight, tile: Position) -> Explosion {
    let preview = fight.0.preview(1, tile);
    let view = fight.0.view(fight.0.team_moving());
    let in_view = |unit: &u32| {
        view.enemies().iter().any(|enemy| enemy.id() == *unit)
            || view.squad().iter().any(|own| own.id() == *unit)
    };
    let mut known: Vec<u32> = (1..10).collect();
    known.retain(in_view);
    let events = fight.throw(1, tile);
    let tiles = events.iter().find_map(|event| {
        let Event::GrenadeExploded { unit: 1, at, tiles } = event else {
            return None;
        };
        (*at == tile).then(|| tiles.clone())
    });
    let found = Explosion {
        tiles: tiles.unwrap_or_default(),
        damaged: damaged(&events),
        hurt: hurt(&events).into_iter().map(|(unit, _)| unit).collect(),
    };
    known.retain(|unit| found.hurt.contains(unit));
    let expected = Blast {
        tiles: found.tiles.clone(),
        units: known,
        buildings: events.iter().filter_map(weakened).collect(),
    };
    assert_eq!(preview, Ok(expected));
    found
}

fn explode_near(map: MapData, victim: Position) -> Explosion {
    let units = vec![soldier(1, at(5, 1)), alien(2, victim)];
    explode(&mut Fight::new(map, units, &[]), CENTER)
}

#[test]
fn a_blast_hurts_people_as_far_as_its_grenade_says() {
    // `blast` is the square of a distance, and `farthest` is that distance in tiles. Alien 2 stands
    // that far away, and alien 3 one tile farther.
    for (blast, farthest) in [(0, 0), (1, 1), (4, 2), (9, 3)] {
        let mut thrower = soldier(1, at(0, 0));
        thrower.grenades = vec![Grenade { blast, ..frag() }];
        let aliens =
            [(2, farthest), (3, farthest + 1)].map(|(id, away)| alien(id, at(4, 4 + away)));
        let units = [thrower].into_iter().chain(aliens).collect();
        let mut fight = Fight::new(field(11, 11, vec![]), units, &[]);
        let found = explode(&mut fight, at(4, 4));
        let mut expected = Vec::new();
        for x in 0..11_i32 {
            for y in 0..11_i32 {
                if (x - 4).pow(2) + (y - 4).pow(2) <= farthest * farthest {
                    expected.push(at(x, y));
                }
            }
        }
        assert_eq!(found.tiles, expected, "With a blast of {blast}");
        assert_eq!(found.hurt, [2], "With a blast of {blast}");
    }
}

#[test]
fn a_grenade_brings_its_own_damage() {
    let mut thrower = soldier(1, at(0, 5));
    thrower.grenades = vec![Grenade {
        damage: 2,
        wall_blast: 4,
        wall_damage: 5,
        ..frag()
    }];
    // The west side of column 8 is the east side of column 7, which is 2 tiles from the middle.
    let far = wall(1, edge(8, 5, WEST_EDGE), LOW);
    let too_far = wall(2, edge(9, 5, WEST_EDGE), LOW);
    let units = vec![thrower, alien(2, BESIDE)];
    let mut fight = Fight::new(field(11, 11, vec![far, too_far]), units, &[]);
    assert_eq!(explode(&mut fight, CENTER).damaged, [(1, 1)]);
    assert_eq!(fight.hp(2), 3);
}

fn damaged_among(obstacles: Vec<ObstacleData>) -> Vec<u32> {
    let sturdy = obstacles.into_iter().map(|each| with_hp(each, TOUGH));
    let units = vec![soldier(1, at(0, 5)), alien(2, at(10, 10))];
    let mut fight = Fight::new(field(11, 11, sturdy.collect()), units, &[]);
    let found = explode(&mut fight, CENTER);
    found.damaged.into_iter().map(|(id, _)| id).collect()
}

#[test]
fn obstacles_are_damaged_that_touch_a_tile_in_reach_from_any_side() {
    // The grenade explodes at (5, 5), and reaches the 9 tiles marked `o`. An obstacle on a tile
    // right beside one of them (`x`) touches it, and is damaged too. The corners do not touch any.
    //
    //   . x x x .
    //   x o o o x
    //   x o o o x
    //   x o o o x
    //   . x x x .
    //
    // This puts an obstacle on each of 49 tiles, and then on one side of each. The IDs go down, but
    // what was damaged is still listed from the lowest ID up.
    let square = || (2..9_i32).flat_map(|x| (2..9_i32).map(move |y| (x, y)));
    let numbered = || square().zip((100..200_u32).rev());
    let ids = |is_hit: &dyn Fn(i32, i32) -> bool| {
        let hit = numbered().filter(|&((x, y), _)| is_hit(x - 5, y - 5));
        let mut ids: Vec<u32> = hit.map(|(_, id)| id).collect();
        ids.sort_unstable();
        ids
    };
    let crates = numbered().map(|((x, y), id)| a_crate(id, at(x, y), LOW));
    let beside = |dx: i32, dy: i32| {
        let (near, far) = (dx.abs().min(dy.abs()), dx.abs().max(dy.abs()));
        near <= 1 && far <= 2
    };
    assert_eq!(damaged_among(crates.collect()), ids(&beside));
    let walls = |axis| numbered().map(move |((x, y), id)| wall(id, edge(x, y, axis), LOW));
    // The west side of column 7 (`dx` 2) counts, because it is the east side of column 6.
    let west = |dx: i32, dy: i32| (-1..=2).contains(&dx) && dy.abs() <= 1;
    assert_eq!(damaged_among(walls(WEST_EDGE).collect()), ids(&west));
    let north = |dx: i32, dy: i32| (-1..=2).contains(&dy) && dx.abs() <= 1;
    assert_eq!(damaged_among(walls(NORTH_EDGE).collect()), ids(&north));
}

#[test]
fn height_says_who_and_what_is_in_reach() {
    for (height, rise, is_hit) in [
        (7, 0, true),
        (8, 0, false),
        (-7, 0, true),
        (-8, 0, false),
        // The middle of a slope counts: 5 + 2 is in reach, and 6 + 2 is not.
        (5, 4, true),
        (6, 4, false),
    ] {
        // The only tile in reach that the crate touches is the one that the alien is on.
        let crate_behind = with_hp(a_crate(1, at(7, 5), 0), TOUGH);
        let mut map = field(11, 11, vec![crate_behind]);
        for tile in map.tiles.iter_mut().filter(|tile| tile.at.x > 5) {
            (tile.height, tile.up, tile.rise) = (height, 1, rise);
        }
        let units = vec![soldier(1, at(1, 5)), alien(2, BESIDE)];
        let mut fight = Fight::new(map, units, &[]);
        let found = explode(&mut fight, CENTER);
        let name = format!("On ground that is {height} high and rises by {rise}");
        assert_eq!(found.hurt.len(), usize::from(is_hit), "{name}");
        assert_eq!(found.damaged.len(), usize::from(is_hit), "{name}");
    }
}

#[test]
fn an_obstacle_on_another_level_needs_a_line_of_sight_from_before_the_explosion() {
    // The ground from column 6 on is 8 high, and so is a roof of one tile right west of it. The
    // grenade explodes on that ground, and the alien stands on the roof. They are equally high, but
    // on different levels. The low wall with the ID 20 is on the far side of the roof. The cases
    // put high walls in between.
    let cliff = |y, hp| with_hp(wall(y, edge(6, y.cast_signed(), WEST_EDGE), HIGH), hp);
    for (name, walls, is_damaged, is_hurt) in [
        ("Nothing in between", vec![], true, true),
        // Somebody where it explodes could lean out and see the roof, which is enough to damage the
        // low wall. But nobody leans to be hurt.
        ("Around a wall", vec![cliff(5, TOUGH)], true, false),
        // What to damage is decided before anything breaks, and who is hurt is decided after that.
        (
            "Behind walls that break",
            vec![cliff(4, 1), cliff(5, 1), cliff(6, 1)],
            false,
            true,
        ),
    ] {
        let mut map = raise(field(11, 11, walls), |tile| if tile.x > 5 { 8 } else { 0 });
        map.tiles.push(floor(upstairs(5, 5, 1), 8));
        let mut railing = with_hp(wall(20, edge(5, 5, WEST_EDGE), LOW), TOUGH);
        railing.edge = Some(Edge {
            level: 1,
            ..edge(5, 5, WEST_EDGE)
        });
        map.obstacles.push(railing);
        let units = vec![soldier(1, at(9, 5)), alien(2, upstairs(5, 5, 1))];
        let found = explode(&mut Fight::new(map, units, &[]), BESIDE);
        let is_in = found.damaged.iter().any(|&(id, _)| id == 20);
        assert_eq!((is_in, found.hurt == [2]), (is_damaged, is_hurt), "{name}");
    }
}

/// This rule will change, see `docs/rules.md#decided-but-not-built-yet`.
#[test]
fn a_wall_does_not_protect_the_obstacles_behind_it_on_the_same_level() {
    // Three walls that nothing can break are between the explosion and the crate. From the middle,
    // nobody could see the tile that the crate touches, not even by leaning out.
    let front = (1..4).zip(4..7);
    let front = front.map(|(id, y)| wall(id, edge(6, y, WEST_EDGE), HIGH));
    let mut obstacles: Vec<_> = front
        .map(|solid| with_toughness(solid, UNBREAKABLE))
        .collect();
    obstacles.push(a_crate(9, at(7, 5), LOW));
    let map = field(11, 11, obstacles);
    assert!(!can_see(&grid(&map), CENTER, BESIDE));
    let found = explode_near(map, BESIDE);
    assert_eq!((found.damaged, found.hurt), (vec![(9, 0)], vec![]));
}

#[test]
fn only_what_still_stands_and_is_high_protects_people() {
    // The grenade does 8 damage to obstacles. So one with 9 hp still stands after it, and one with
    // 8 is gone.
    let between = |height| with_toughness(wall(1, edge(6, 5, WEST_EDGE), height), EXPLOSIONS);
    let closed = |is_open| {
        let door = door(1, edge(6, 5, WEST_EDGE), is_open);
        with_toughness(door, UNBREAKABLE)
    };
    let next = |id, hp| with_hp(wall(id, edge(7, 5, WEST_EDGE), HIGH), hp);
    let container = |height, hp| with_hp(a_crate(1, BESIDE, height), hp);
    let behind = at(7, 5);
    let cases: Vec<(&str, Vec<ObstacleData>, Position, bool)> = vec![
        ("Nothing", vec![], behind, true),
        (
            "A wall with 1 left",
            vec![with_hp(between(HIGH), 9)],
            BESIDE,
            false,
        ),
        (
            "A wall that breaks",
            vec![with_hp(between(HIGH), 8)],
            BESIDE,
            true,
        ),
        ("A closed door", vec![closed(false)], BESIDE, false),
        ("An open door", vec![closed(true)], BESIDE, true),
        (
            "A low wall",
            vec![with_hp(between(LOW), TOUGH)],
            BESIDE,
            true,
        ),
        (
            "Glass",
            vec![with_hp(pane(1, edge(6, 5, WEST_EDGE)), TOUGH)],
            BESIDE,
            true,
        ),
        ("A container", vec![container(HIGH, 9)], behind, false),
        ("One that breaks", vec![container(HIGH, 8)], behind, true),
        ("A low one", vec![container(LOW, 9)], behind, true),
        (
            "Two that break",
            vec![between(HIGH), next(2, 8)],
            behind,
            true,
        ),
        (
            "The second stands",
            vec![between(HIGH), next(2, 9)],
            behind,
            false,
        ),
        (
            "The first stands",
            vec![with_hp(between(HIGH), 9), next(2, 8)],
            behind,
            false,
        ),
        (
            "In another order",
            vec![next(0, 9), between(HIGH)],
            behind,
            false,
        ),
    ];
    for (name, obstacles, victim, is_hurt) in cases {
        let found = explode_near(field(11, 11, obstacles), victim);
        assert_eq!(found.hurt == [2], is_hurt, "{name}");
        assert_eq!(found.tiles.contains(&victim), is_hurt, "{name}");
    }
}

#[test]
fn a_low_wall_on_top_of_a_step_protects_whoever_is_behind_it() {
    // Seen from below, the step and the wall together are 8 high. The step alone protects nobody.
    let low = with_hp(wall(1, edge(6, 5, WEST_EDGE), LOW), TOUGH);
    for (obstacles, is_hurt) in [(vec![], true), (vec![low], false)] {
        let map = raise(
            field(11, 11, obstacles),
            |tile| if tile.x > 5 { 4 } else { 0 },
        );
        assert_eq!(explode_near(map, at(7, 5)).hurt == [2], is_hurt);
    }
}

#[test]
fn nobody_leans_into_a_blast_and_a_ladder_gives_no_way_in() {
    // Whoever stands right behind this wall could lean out and see the explosion.
    let screen = with_hp(wall(1, edge(7, 5, WEST_EDGE), HIGH), TOUGH);
    let around = field(11, 11, vec![screen]);
    assert!(can_see(&grid(&around), CENTER, at(7, 5)));
    assert_eq!(explode_near(around, at(7, 5)).hurt, [0_u32; 0]);

    // This roof is only 7 high, because a whole storey would be out of reach.
    let top = upstairs(6, 5, 1);
    let mut roof = field(11, 11, vec![]);
    roof.tiles.push(floor(top, 7));
    roof.links.push(Link {
        a: CENTER,
        b: top,
        kind: "ladder".to_owned(),
        cost: 4,
    });
    assert_eq!(explode_near(roof.clone(), top).hurt, [2]);
    let mut railing = with_hp(wall(1, edge(6, 5, WEST_EDGE), LOW), TOUGH);
    railing.edge = Some(Edge {
        level: 1,
        ..edge(6, 5, WEST_EDGE)
    });
    roof.obstacles.push(railing);
    assert!(can_see(&grid(&roof), CENTER, top));
    assert_eq!(explode_near(roof, top).hurt, [0_u32; 0]);
}

#[test]
fn whoever_is_in_the_middle_is_always_hurt() {
    let sides = [
        (5, 5, WEST_EDGE),
        (6, 5, WEST_EDGE),
        (5, 5, NORTH_EDGE),
        (5, 6, NORTH_EDGE),
    ];
    let walls = (1..).zip(sides);
    let walls = walls.map(|(id, (x, y, axis))| with_hp(wall(id, edge(x, y, axis), HIGH), TOUGH));
    let map = field(11, 11, walls.collect());
    let units = vec![soldier(1, CENTER), soldier(3, BESIDE), alien(2, at(10, 10))];
    let found = explode(&mut Fight::new(map, units, &[]), CENTER);
    assert_eq!((found.tiles, found.hurt), (vec![CENTER], vec![1]));
}

#[test]
fn a_floor_protects_people_and_walls_on_the_other_side_of_it() {
    // There is a second floor above the whole map, with one low wall on each level. The grenade
    // explodes on the ground and then upstairs. The floor is only 7 high, so height alone would
    // protect nobody.
    for (level, hurt, damaged) in [(0, 3, 1), (1, 2, 2)] {
        let mut map = field(11, 11, vec![]);
        let above = (0..11).flat_map(|x| (0..11).map(move |y| floor(upstairs(x, y, 1), 7)));
        map.tiles.extend(above);
        for (id, level) in [(1, 0), (2, 1)] {
            let mut low = wall(id, edge(6, 5, WEST_EDGE), LOW);
            low.edge = Some(Edge {
                level,
                ..edge(6, 5, WEST_EDGE)
            });
            map.obstacles.push(low);
        }
        let units = vec![
            soldier(1, upstairs(1, 5, level)),
            alien(2, upstairs(6, 5, 1)),
            alien(3, BESIDE),
        ];
        let found = explode(&mut Fight::new(map, units, &[]), upstairs(5, 5, level));
        assert_eq!(
            (found.hurt, found.damaged),
            (vec![hurt], vec![(damaged, 0)])
        );
    }
}

#[test]
fn a_grenade_can_land_where_nobody_can_stand() {
    // 13 tiles are within 2 tiles of the middle. The one with water is not in the list, because
    // nobody can stand there to be hurt.
    let mut pond = field(11, 11, vec![]);
    for tile in pond.tiles.iter_mut().filter(|tile| tile.at == CENTER) {
        tile.terrain = '~';
    }
    let found = explode_near(pond, BESIDE);
    assert_eq!((found.tiles.len(), found.hurt), (12, vec![2]));
    assert!(!found.tiles.contains(&CENTER));

    // From high above, the thrower looks into a container, which has no lid. Its sides keep the
    // blast inside, unless they break.
    for (hp, tiles) in [(9, 1), (8, 13)] {
        let map = field(11, 11, vec![with_hp(a_crate(1, CENTER, HIGH), hp)]);
        let map = raise(map, |tile| if tile.x > 7 { 16 } else { 0 });
        let units = vec![soldier(1, at(8, 5)), alien(2, at(4, 5))];
        let found = explode(&mut Fight::new(map, units, &[]), CENTER);
        assert_eq!(
            (found.tiles.len(), found.damaged),
            (tiles, vec![(1, hp - 8)])
        );
    }
}

#[test]
fn an_explosion_comes_before_the_damage_and_people_come_last() {
    // The grenade breaks the western wall of the hut, and hurts two people behind it and two
    // outside. Unit 6 dies. A list of obstacles or people always goes by their IDs, whichever team
    // they belong to.
    let mut map = hut(12);
    // What nothing can break is not in the events.
    let stone = with_toughness(a_crate(9, at(2, 5), LOW), UNBREAKABLE);
    // This one stands on two tiles in reach, and is damaged once.
    let mut long = with_hp(a_crate(7, at(3, 3), LOW), 10);
    long.tiles.push(at(2, 3));
    map.obstacles.extend([stone, long]);
    let mut weak = soldier(6, at(4, 5));
    weak.hp = 3;
    let units = vec![
        soldier(1, at(0, 4)),
        soldier(7, at(2, 4)),
        weak,
        alien(3, at(4, 4)),
        soldier(2, at(3, 5)),
        alien(8, at(11, 11)),
    ];
    let mut fight = Fight::new(map, units, &[]);
    let events = fight.throw(1, at(3, 4));
    let expected = [
        "OrderGiven",
        "GrenadeExploded",
        "ObstacleDamaged",
        "ObstacleDamaged",
        "ObstacleDamaged",
        "SightChanged",
        "SightChanged",
        "BuildingWeakened",
        "UnitDamaged",
        "UnitDamaged",
        "UnitDamaged",
        "UnitKilled",
        "UnitDamaged",
    ];
    assert_eq!(names(&events), expected);
    assert_eq!(damaged(&events), [(1, 0), (2, 0), (7, 2)]);
    assert_eq!(hurt(&events), [(2, 3), (3, 3), (6, 3), (7, 3)]);
    assert!(events.contains(&Event::UnitKilled { unit: 6, by: 1 }));
}

#[test]
fn a_bot_expects_walls_to_break_too() {
    // A friend is behind a wall, right beside an alien that one grenade would kill. The wall
    // protects the friend only if it would still stand after the 8 damage.
    for (hp, throws) in [(8, false), (9, true)] {
        let screen = with_hp(wall(1, edge(6, 5, WEST_EDGE), HIGH), hp);
        let mut weak = alien(2, CENTER);
        weak.hp = 1;
        let mut friend = soldier(3, BESIDE);
        friend.grenades.clear();
        let units = vec![soldier(1, at(5, 1)), friend, weak];
        let mut fight = Fight::new(field(11, 11, vec![screen]), units, &[]);
        // The friend has nothing left to do, so that the bot can only command the thrower.
        fight.give(Order::Overwatch { unit: 3 });
        let (order, _) = next_order(&fight.0.view(fight.0.team_moving()), &HUNTER);
        let throw = Order::ThrowGrenade {
            unit: 1,
            at: CENTER,
        };
        assert_eq!(order == throw, throws);
    }
}

#[test]
fn a_preview_counts_whom_the_explosion_reaches_only_without_the_glass_on_the_way() {
    // The grenade breaks pane 3 on its way to (2, 1). Only then could somebody there lean out and see
    // the upper floor, so the explosion breaks the wall on it that protects unit 2.
    let place = |x, y, level, axis| Edge { x, y, level, axis };
    let obstacles = vec![
        wall(1, place(0, 1, 0, NORTH_EDGE), HIGH),
        wall(2, place(2, 1, 0, WEST_EDGE), HIGH),
        pane(3, place(2, 1, 0, NORTH_EDGE)),
        pane(4, place(1, 2, 0, WEST_EDGE)),
        wall(5, place(2, 2, 0, WEST_EDGE), HIGH),
        wall(6, place(1, 0, 1, WEST_EDGE), LOW),
        wall(7, place(2, 0, 1, WEST_EDGE), LOW),
        wall(8, place(1, 1, 1, NORTH_EDGE), HIGH),
    ];
    let mut map = raise(field(3, 3, obstacles), |tile| match (tile.x, tile.y) {
        (0, _) | (2, 0) => 4,
        (1, 1) | (2, _) => 2,
        _ => 0,
    });
    map.tiles.push(floor(upstairs(1, 0, 1), 8));
    let units = vec![soldier(1, at(1, 0)), alien(2, upstairs(1, 0, 1))];
    let found = explode(&mut Fight::new(map, units, &[]), at(2, 1));
    assert_eq!(found.hurt, [1, 2]);
    assert!(found.damaged.contains(&(3, 0)));
}

#[test]
fn a_bot_counts_the_glass_on_the_way_too() {
    // The same corner, and the thrower is far enough away to be safe. The grenade would kill the alien
    // at (2, 6). It would hurt the friend upstairs too, if the walls that protect them break.
    let place = |x, y, level, axis| Edge { x, y, level, axis };
    for (hp, throws) in [(6, false), (TOUGH, true)] {
        let obstacles = vec![
            with_hp(wall(1, place(2, 6, 0, WEST_EDGE), HIGH), TOUGH),
            pane(2, place(2, 6, 0, NORTH_EDGE)),
            with_hp(wall(3, place(2, 7, 0, WEST_EDGE), HIGH), TOUGH),
            with_hp(wall(4, place(1, 6, 1, NORTH_EDGE), HIGH), hp),
            with_hp(wall(5, place(2, 5, 1, WEST_EDGE), LOW), hp),
        ];
        let mut map = raise(field(3, 8, obstacles), |tile| match (tile.x, tile.y) {
            (2, 5) => 4,
            (1 | 2, 6..) => 2,
            _ => 0,
        });
        let above = upstairs(1, 5, 1);
        map.tiles.push(floor(above, 8));
        let mut target = alien(9, at(2, 6));
        target.hp = 3;
        let units = vec![soldier(1, at(2, 1)), soldier(2, above), target];
        let fight = Fight::new(map, units, &[]);
        let view = fight.0.view(fight.0.team_moving());
        assert_eq!(view.enemies().len(), 1);
        let (order, _) = next_order(&view, &HUNTER);
        let is_throw = matches!(order, Order::ThrowGrenade { unit: 1, .. });
        assert_eq!(is_throw, throws, "With {hp} hp, the bot orders {order:?}");
    }
}

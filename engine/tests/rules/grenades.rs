//! Grenades: where they can fly, what they break and whom they hurt.

use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::events::{Event, Order};
use xpired_engine::explosions::can_throw;
use xpired_engine::map_data::{EXPLOSIONS, Edge, HIGH, LOW, MapData, UNBREAKABLE, WEST_EDGE};

use crate::helpers::{
    Fight, a_crate, alien, at, edge, field, floor, grid, raise, soldier, upstairs, wall,
};

const fn throw(x: i32, y: i32) -> Order {
    Order::ThrowGrenade {
        unit: 1,
        at: at(x, y),
    }
}

/// Put a solid house on a row of tiles, with walls and floors up to its roof.
fn with_house(from: i32, to: i32, storeys: i32) -> MapData {
    let mut map = field(14, 1, vec![]);
    let mut id = 0;
    for level in 0..storeys {
        for x in [from, to] {
            id += 1;
            let mut side = wall(id, edge(x, 0, WEST_EDGE), HIGH);
            side.edge = Some(Edge {
                level,
                ..edge(x, 0, WEST_EDGE)
            });
            map.obstacles.push(side);
        }
        let above = (from..to).map(|x| floor(upstairs(x, 0, level + 1), 8 * (level + 1)));
        map.tiles.extend(above);
    }
    map
}

#[test]
fn a_grenade_flies_over_a_low_house_and_not_over_a_deep_or_a_high_one() {
    // The thrower and the target are 7 tiles apart, as far as a grenade can go.
    let over =
        |from, to, storeys| can_throw(&grid(&with_house(from, to, storeys)), at(2, 0), at(9, 0));
    assert!(over(3, 9, 1));
    assert!(over(5, 7, 2));
    assert!(!over(4, 8, 2));
    assert!(!over(5, 7, 3));
}

#[test]
fn a_ceiling_stops_an_arc_and_not_a_line() {
    let mut map = field(9, 1, vec![]);
    map.tiles
        .extend((0..3).map(|x| floor(upstairs(x, 0, 1), 8)));
    assert!(can_throw(&grid(&map), at(1, 0), at(7, 0)));
    map.obstacles.push(wall(1, edge(4, 0, WEST_EDGE), HIGH));
    assert!(!can_throw(&grid(&map), at(1, 0), at(7, 0)));
}

#[test]
fn a_throw_is_refused_with_the_first_reason_against_it() {
    let mut map = field(12, 3, vec![]);
    map.obstacles = (0..3_i32)
        .map(|y| wall(2 + y.unsigned_abs(), edge(4, y, WEST_EDGE), HIGH))
        .collect();
    map.tiles
        .extend((0..12).flat_map(|x| (0..3).map(move |y| floor(upstairs(x, y, 1), 8))));
    let mut empty = soldier(3, at(0, 0));
    empty.grenades.clear();
    let units = vec![soldier(1, at(1, 1)), empty, alien(2, at(11, 1))];
    let mut fight = Fight::new(map.clone(), units.clone(), &[]);
    assert_eq!(
        fight.refusal(throw(9, 1)),
        "That tile is too far to throw to."
    );
    assert_eq!(
        fight.refusal(throw(6, 1)),
        "Nobody on this side can see that tile."
    );
    let none = Order::ThrowGrenade {
        unit: 3,
        at: at(1, 0),
    };
    assert_eq!(fight.refusal(none), "Unit 3 has no grenades.");

    let mut spotter = units;
    spotter.push(soldier(4, at(7, 0)));
    let mut seen = Fight::new(map, spotter, &[]);
    let solid = "Something solid is in the way of a throw to that tile.";
    assert_eq!(seen.refusal(throw(6, 1)), solid);
}

#[test]
fn an_explosion_breaks_things_in_the_order_of_their_ids_and_then_hurts_people() {
    let mut stone = a_crate(7, at(6, 1), HIGH);
    stone.toughness = UNBREAKABLE;
    let mut plain = wall(3, edge(5, 1, WEST_EDGE), HIGH);
    plain.toughness = EXPLOSIONS;
    let mut thick = wall(5, edge(4, 2, WEST_EDGE), LOW);
    thick.hp = 10;
    let map = field(12, 3, vec![stone, thick, plain]);
    let units = vec![soldier(1, at(1, 1)), alien(9, at(5, 1)), alien(8, at(4, 1))];
    let mut fight = Fight::new(map, units, &[]);
    let events = fight.throw(1, at(4, 1));
    let mut kept = events.iter().filter(|event| {
        matches!(
            event,
            Event::ObstacleDamaged { .. }
                | Event::UnitDamaged { .. }
                | Event::GrenadeExploded { .. }
        )
    });
    assert!(matches!(
        kept.next(),
        Some(Event::GrenadeExploded { unit: 1, .. })
    ));
    let damaged = |obstacle, hp| Event::ObstacleDamaged {
        obstacle,
        amount: 8,
        hp,
    };
    // The wall with the ID 3 breaks, so it does not protect whoever is behind it.
    let hurt = |unit| Event::UnitDamaged {
        unit,
        amount: 3,
        hp: 2,
    };
    let rest: Vec<&Event> = kept.collect();
    assert_eq!(rest, [&damaged(3, 0), &damaged(5, 2), &hurt(8), &hurt(9)]);
    assert_eq!(fight.wall_hp(7), Some(6));
}

#[test]
fn a_high_wall_that_stands_protects_and_a_low_one_does_not() {
    for (height, hp) in [(LOW, 2), (HIGH, 5)] {
        let mut stone = wall(1, edge(5, 1, WEST_EDGE), height);
        stone.toughness = UNBREAKABLE;
        let units = vec![soldier(1, at(1, 1)), alien(2, at(6, 1))];
        let mut fight = Fight::new(field(12, 3, vec![stone]), units, &[]);
        fight.throw(1, at(4, 1));
        assert_eq!(fight.hp(2), hp);
    }
}

#[test]
fn height_and_not_the_level_says_who_is_in_reach() {
    for (height, hp) in [(7, 2), (8, 5), (-7, 2), (-8, 5)] {
        let map = raise(
            field(12, 3, vec![]),
            |tile| if tile.x >= 5 { height } else { 0 },
        );
        let units = vec![
            soldier(1, at(1, 1)),
            alien(2, at(5, 1)),
            alien(3, at(11, 1)),
        ];
        let mut fight = Fight::new(map, units, &[]);
        fight.throw(1, at(4, 1));
        assert_eq!(fight.hp(2), hp, "On ground that is {height} high");
    }
}

#[test]
fn a_floor_protects_people_and_walls_on_the_other_side_of_it() {
    let mut map = field(9, 3, vec![]);
    let above = (0..9).flat_map(|x| (0..3).map(move |y| floor(upstairs(x, y, 1), 7)));
    map.tiles.extend(above);
    let mut upper = wall(1, edge(5, 1, WEST_EDGE), HIGH);
    if let Some(place) = &mut upper.edge {
        place.level = 1;
    }
    map.obstacles.push(upper);
    let units = vec![
        soldier(1, at(1, 1)),
        alien(2, upstairs(4, 1, 1)),
        alien(3, at(4, 2)),
    ];
    let mut fight = Fight::new(map, units, &[]);
    fight.throw(1, at(4, 1));
    assert_eq!((fight.hp(2), fight.hp(3)), (5, 2));
    assert_eq!(fight.wall_hp(1), Some(6));
}

#[test]
fn grenades_are_thrown_in_the_order_of_the_list() {
    let mut thrower = soldier(1, at(1, 1));
    if let Some(mut weak) = thrower.grenades.first().cloned() {
        weak.damage = 1;
        thrower.grenades.insert(0, weak);
    }
    let units = vec![thrower, alien(2, at(6, 1)), alien(3, at(11, 1))];
    let mut fight = Fight::new(field(12, 3, vec![]), units, &[]);
    fight.throw(1, at(6, 1));
    assert_eq!(fight.hp(2), 4);
    assert_eq!(fight.0.unit(1).map(Unit::actions), Some(0));
    fight.end_turn();
    fight.end_turn();
    fight.throw(1, at(6, 1));
    assert_eq!(fight.hp(2), 1);
    assert_eq!(fight.0.unit(1).map(|unit| unit.grenades().len()), Some(0));
}

#[test]
fn a_grenade_can_land_in_water_and_hurts_nobody_there() {
    let mut map = field(12, 3, vec![]);
    for tile in &mut map.tiles {
        if tile.at.x == 5 {
            tile.terrain = '~';
        }
    }
    let units = vec![soldier(1, at(1, 1)), alien(2, at(6, 1))];
    let mut fight = Fight::new(map, units, &[]);
    let events = fight.throw(1, at(5, 1));
    let tiles = events.iter().find_map(|event| {
        let Event::GrenadeExploded { tiles, .. } = event else {
            return None;
        };
        Some(tiles.iter().all(|tile| tile.x != 5) && tiles.contains(&at(6, 1)))
    });
    assert_eq!(tiles, Some(true));
}

#[test]
fn a_grenade_hurts_people_of_all_teams_in_the_order_of_their_ids() {
    let units = vec![
        soldier(1, at(1, 1)),
        soldier(7, at(5, 1)),
        alien(6, at(6, 1)),
        soldier(3, at(6, 2)),
        alien(2, at(6, 0)),
    ];
    let mut fight = Fight::new(field(12, 3, vec![]), units, &[]);
    let events = fight.throw(1, at(6, 1));
    let hurt = events.iter().filter_map(|event| {
        let Event::UnitDamaged { unit, .. } = event else {
            return None;
        };
        Some(*unit)
    });
    assert_eq!(hurt.collect::<Vec<_>>(), [2, 3, 6, 7]);
}

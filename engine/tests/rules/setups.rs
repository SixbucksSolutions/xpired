use proptest::prelude::*;
use xpired_engine::battle::Battle;
use xpired_engine::bots::play;
use xpired_engine::events::{BattleSetup, Event, Order};
use xpired_engine::map_data::{Edge, LOW, MapData, NORTH_EDGE, WEST_EDGE};
use xpired_engine::rules::Rules;
use xpired_engine::scenario::new_battle;
use xpired_engine::seed::Seed;

use crate::helpers::{
    Fight, a_crate, alien, at, door, edge, field, floor, frag, hut, setup, soldier, upstairs,
};

fn plain() -> BattleSetup {
    let mut plain = setup(hut(8), vec![soldier(1, at(0, 0)), alien(2, at(7, 7))]);
    plain.rules.version = 1;
    plain
}

/// Return what is wrong with a setup after a change to it.
fn error(change: impl Fn(&mut BattleSetup)) -> String {
    let mut changed = plain();
    change(&mut changed);
    let battle = Battle::new(changed);
    battle.map_or_else(|error| error.to_string(), |_| "It is fine.".to_owned())
}

#[test]
fn a_bad_setup_is_an_error_that_says_what_is_wrong() {
    type Change = fn(&mut BattleSetup);
    let changes: &[(Change, &str)] = &[
        (|_| (), "It is fine."),
        (|setup| setup.max_turns = 0, "at least one turn"),
        (|setup| setup.units.truncate(1), "At least two teams need"),
        (|setup| setup.units[1].id = 1, "its own ID"),
        (|setup| setup.units[1].id = 0, "cannot have the ID 0"),
        (|setup| setup.units[1].position = at(0, 0), "its own tile"),
        (
            |setup| setup.units[1].position = at(9, 0),
            "cannot stand at (9, 0, 0)",
        ),
        (
            |setup| setup.map.obstacles.push(a_crate(9, at(7, 7), LOW)),
            "cannot stand at (7, 7, 0)",
        ),
        (|setup| setup.units[0].hp = 0, "0 as its hp"),
        (|setup| setup.units[0].hp = 1_000_001, "as its hp"),
        (|setup| setup.units[0].aim = 1_001, "as its aim."),
        (|setup| setup.units[0].aim = -1_001, "as its aim."),
        (
            |setup| setup.units[0].weapon.aim = 1_001,
            "as its aim of its weapon",
        ),
        (
            |setup| setup.units[0].weapon.near = 1_001,
            "as its near of its weapon",
        ),
        (
            |setup| setup.units[0].weapon.far = 1_001,
            "as its far of its weapon",
        ),
        (
            |setup| setup.units[0].weapon.critical = 1_001,
            "as its critical of its weapon",
        ),
        (
            |setup| setup.units[0].weapon.damage_high = 1_000_001,
            "as its damage_high",
        ),
        (
            |setup| setup.units[0].weapon.damage_low = 5,
            "as its damage_low",
        ),
        (
            |setup| setup.units[0].weapon.damage_low = -1,
            "as its damage_low",
        ),
        (
            |setup| setup.units[0].weapon.cover_damage = -1,
            "as its cover_damage",
        ),
        (
            |setup| setup.units[0].grenades[0].damage = -1,
            "as its damage of a grenade",
        ),
        (
            |setup| setup.units[0].grenades[0].wall_damage = -1,
            "as its wall_damage of a grenade",
        ),
        (|setup| setup.units[0].sight = 100, "It is fine."),
        (|setup| setup.units[0].sight = 101, "as its sight"),
        (|setup| setup.rules.fall_height = 0, "fall_height of 0"),
        (
            |setup| setup.rules.lowest_chance = 96,
            "lowest_chance of 96",
        ),
        (|setup| setup.rules.throw_height = 5, "throw_height of 5"),
    ];
    for (change, message) in changes {
        let found = error(change);
        assert!(found.contains(message), "{found} does not say {message}");
    }
}

type MapChange = fn(&mut MapData);

fn check_changes(changes: &[(MapChange, &str)]) {
    for (change, message) in changes {
        let found = map_error(change);
        assert!(found.contains(message), "{found} does not say {message}");
    }
}

/// Return what is wrong with a map after a change to it. In its list of obstacles, 0 to 3 are the
/// walls of the hut, 4 is a crate and 5 is a door.
fn map_error(change: impl Fn(&mut MapData)) -> String {
    error(|setup| {
        let map = &mut setup.map;
        map.obstacles.push(a_crate(5, at(2, 2), LOW));
        map.obstacles.push(door(6, edge(1, 5, WEST_EDGE), false));
        change(map);
    })
}

#[test]
fn land_that_makes_no_sense_is_an_error_that_says_what_is_wrong() {
    check_changes(&[
        (|_| (), "It is fine."),
        (|map| map.width = 2_001, "2001 by 8 tiles"),
        (|map| map.height = -1, "8 by -1 tiles"),
        (
            |map| map.tiles = vec![map.tiles[0]; 1_000_001],
            "have 1000001 tiles",
        ),
        (
            |map| map.terrain[1].letter = '.',
            "two kinds of terrain called '.'",
        ),
        (
            |map| map.terrain[1].cost = 1_000_000,
            "'m' cannot cost 1000000",
        ),
        (|map| map.tiles[1] = map.tiles[0], "two tiles at (0, 0, 0)"),
        (|map| map.tiles[0].at.x = -1, "(-1, 0, 0) is outside"),
        (|map| map.tiles[0].at.x = 8, "(8, 0, 0) is outside"),
        (|map| map.tiles[0].at.y = -1, "(0, -1, 0) is outside"),
        (|map| map.tiles[0].at.y = 8, "(0, 8, 0) is outside"),
        (|map| map.tiles[0].at.level = -1, "(0, 0, -1) is outside"),
        (
            |map| map.tiles[0].at.level = 1_001,
            "(0, 0, 1001) is outside",
        ),
        (|map| map.tiles[0].terrain = '?', "unknown terrain '?'"),
        (|map| map.tiles[0].height = -10_001, "-10001 high"),
        (|map| map.tiles[0].height = 10_001, "10001 high"),
        (|map| map.tiles[0].rise = 10_002, "rise by 10002"),
        (|map| map.tiles[0].rise = 3, "rise by 3"),
        (|map| map.tiles[0].rise = -2, "rise by -2"),
        (|map| map.tiles[0].up = 4, "toward direction 4"),
        (|map| map.links[0].a = at(9, 9), "Link 0 leads to a place"),
        (|map| map.links[0].b = at(9, 9), "Link 0 leads to a place"),
        (|map| map.links[0].cost = 1_000_000, "Link 0 cannot cost"),
    ]);
}

#[test]
fn an_obstacle_that_makes_no_sense_is_an_error() {
    check_changes(&[
        (|map| map.obstacles[0].id = 2, "two obstacles with the ID 2"),
        (|map| map.obstacles[0].height = -1, "cannot be -1 high"),
        (|map| map.obstacles[0].height = 10_001, "be 10001 high"),
        (|map| map.obstacles[0].cover = -1, "a cover of -1"),
        (|map| map.obstacles[0].cover = 1_001, "a cover of 1001"),
        (|map| map.obstacles[0].hp = 0, "a hp of 0"),
        (|map| map.obstacles[0].hp = 1_000_001, "a hp of 1000001"),
        (|map| map.obstacles[0].toughness = -1, "a toughness of -1"),
        (|map| map.obstacles[0].toughness = 3, "a toughness of 3"),
        (|map| map.obstacles[0].edge = None, "on an edge or on tiles"),
        (
            |map| map.obstacles[0].tiles = vec![at(1, 1)],
            "on an edge or on tiles",
        ),
        // The map is 8 by 8 tiles, so the last tile of a row has its east side at 8.
        (
            |map| map.obstacles[0].edge = Some(edge(8, 0, WEST_EDGE)),
            "It is fine.",
        ),
        (
            |map| map.obstacles[0].edge = Some(edge(9, 0, WEST_EDGE)),
            "not on the map",
        ),
        (
            |map| map.obstacles[0].edge = Some(edge(-1, 0, WEST_EDGE)),
            "not on the map",
        ),
        (
            |map| map.obstacles[0].edge = Some(edge(0, 9, WEST_EDGE)),
            "not on the map",
        ),
        (
            |map| {
                map.obstacles[0].edge = Some(Edge {
                    level: 1_001,
                    ..edge(0, 0, WEST_EDGE)
                });
            },
            "not on the map",
        ),
        (
            |map| map.obstacles[0].edge = Some(edge(0, 0, 2)),
            "not on the map",
        ),
        (
            |map| map.obstacles[4].tiles = vec![at(2, 2); 2],
            "the same tile twice",
        ),
        (
            |map| map.obstacles[4].tiles = vec![at(8, 2)],
            "not on the map",
        ),
        (
            |map| map.obstacles[0].swings_into = Some(at(4, 4)),
            "only then",
        ),
        (|map| map.obstacles[4].starts_open = Some(true), "only then"),
        (|map| map.obstacles[5].swings_into = None, "only then"),
        (
            |map| map.obstacles[5].swings_into = Some(at(2, 5)),
            "only then",
        ),
        (
            |map| map.obstacles[5].edge = Some(edge(1, 5, NORTH_EDGE)),
            "It is fine.",
        ),
        (
            |map| map.obstacles[5].edge = Some(edge(0, 5, WEST_EDGE)),
            "only then",
        ),
        (
            |map| {
                map.obstacles[5].edge = Some(edge(0, 5, WEST_EDGE));
                map.obstacles[5].swings_into = Some(at(-1, 5));
            },
            "only then",
        ),
    ]);
}

#[test]
fn a_building_that_makes_no_sense_is_an_error() {
    check_changes(&[
        (
            |map| map.structures[0].tiles.push(at(9, 9)),
            "parts that are not",
        ),
        (
            |map| map.structures[0].obstacles.push(9),
            "parts that are not",
        ),
        (|map| map.structures[0].links.push(1), "parts that are not"),
        (
            |map| map.structures[0].supports.push(9),
            "a door or not on the map",
        ),
        (
            |map| map.structures[0].supports.push(6),
            "a door or not on the map",
        ),
        (
            |map| map.structures[0].supports.push(1),
            "the same support twice",
        ),
        (|map| map.structures[0].needs = 4, "It is fine."),
        (
            |map| map.structures[0].needs = 5,
            "cannot need 5 of 4 supports",
        ),
    ]);
}

fn generated(seed: u32) -> BattleSetup {
    new_battle(Seed::from(seed)).unwrap_or_else(|error| unreachable!("{error}"))
}

fn played(seed: u32, change: impl Fn(&mut MapData)) -> Vec<Event> {
    let mut setup = generated(seed);
    change(&mut setup.map);
    let (mut battle, _) = Battle::new(setup).unwrap_or_else(|error| unreachable!("{error}"));
    let steps = play(&mut battle).unwrap_or_else(|error| unreachable!("{error}"));
    let events = steps.into_iter().flat_map(|(outcome, _)| outcome.events);
    events.collect()
}

#[test]
fn a_battle_reads_no_names_and_does_not_depend_on_the_order_of_the_tiles() {
    for seed in 0..3 {
        let changed = played(seed, |map| {
            map.tiles.reverse();
            // Every letter of a terrain becomes the character after it, in the list and in the
            // tiles.
            let next = |letter| char::from_u32(u32::from(letter) + 1).unwrap_or(letter);
            for kind in &mut map.terrain {
                (kind.letter, kind.name) = (next(kind.letter), "Ground".to_owned());
            }
            for tile in &mut map.tiles {
                tile.terrain = next(tile.terrain);
            }
            for obstacle in &mut map.obstacles {
                obstacle.kind = "Thing".to_owned();
            }
            for link in &mut map.links {
                link.kind = "Way".to_owned();
            }
        });
        assert!(changed.len() > 50, "Seed {seed}");
        assert!(changed == played(seed, |_| ()), "Seed {seed}");
    }
    // Hardly anybody climbs in those battles. So this asks what a soldier at a ladder can do.
    let choices = |kind: &str| {
        let mut map = hut(8);
        map.links[0].kind = kind.to_owned();
        let units = vec![soldier(1, at(4, 6)), alien(2, at(7, 7))];
        Fight::new(map, units, &[]).0.choices()
    };
    assert_eq!(choices("Way"), choices("ladder"));
}

#[test]
fn a_battle_does_not_read_buildings_until_one_is_about_to_collapse() {
    let mut compared = 0;
    for seed in (0..20).filter(|&seed| !generated(seed).map.structures.is_empty()) {
        let usual = played(seed, |_| ());
        let is_weakened = |event: &Event| matches!(event, Event::BuildingWeakened { .. });
        if !usual.iter().any(is_weakened) {
            assert!(
                usual == played(seed, |map| map.structures.clear()),
                "Seed {seed}"
            );
            compared += 1;
        }
        if compared == 3 {
            return;
        }
    }
    unreachable!("Three battles with buildings that nobody weakens have to come up.");
}

#[test]
fn a_building_can_only_fall_where_there_is_room_to_land() {
    // The whole map is two tiles, with a roof above both. A third person would have no place to
    // land.
    let mut full = plain();
    full.map = field(2, 1, vec![]);
    full.map.structures = hut(8).structures;
    for building in &mut full.map.structures {
        building.tiles = vec![at(0, 0), at(1, 0), upstairs(0, 0, 1), upstairs(1, 0, 1)];
        building.obstacles.clear();
        building.links.clear();
        building.supports.clear();
        building.needs = 0;
    }
    let roof = [0, 1].map(|x| floor(upstairs(x, 0, 1), 8));
    full.map.tiles.extend(roof);
    full.units = vec![soldier(1, at(0, 0)), alien(2, at(1, 0))];
    assert_eq!(Battle::new(full.clone()).err(), None);
    full.units.push(alien(3, upstairs(0, 0, 1)));
    // Without a building, nobody has to land.
    let mut open = full.clone();
    open.map.structures.clear();
    assert_eq!(Battle::new(open).err(), None);
    // A third tile helps only when nothing stands on it.
    let mut wider = full.clone();
    wider.map.width = 3;
    wider.map.tiles.push(floor(at(2, 0), 0));
    assert_eq!(Battle::new(wider.clone()).err(), None);
    wider.map.obstacles.push(a_crate(1, at(2, 0), LOW));
    for crowded in [full, wider] {
        let error = Battle::new(crowded).err().map(|error| error.to_string());
        let expected = "The ground needs room for everybody, in case a building falls.";
        assert_eq!(error.as_deref(), Some(expected));
    }
}

/// Change one number of the rules by its place in the set.
fn with_number(place: usize, number: i64) -> Option<Rules> {
    let mut rules = serde_json::to_value(plain().rules).ok()?;
    let value = rules.as_object_mut()?.values_mut().nth(place)?;
    *value = number.into();
    serde_json::from_value(rules).ok()
}

// Proptest makes random input, as `maps.rs` explains. The rules have 29 numbers, and most ranges
// here are around their limits. A setup may be refused only because of the rules. Every other one
// has to play without a panic.
proptest! {
    #[test]
    fn no_number_in_a_setup_makes_the_sim_engine_panic(
        place in 0..29_usize,
        number in prop_oneof![-3..30_i64, 900..1_100_i64, 9_000..11_000_i64, any::<i32>().prop_map(i64::from)],
        aim in any::<i32>(),
        reach in any::<u32>(),
        // More is refused, and then nothing would be played.
        sight in 0..=100_u32,
        x in any::<i32>(),
        seed in any::<[u8; 32]>(),
    ) {
        prop_assert!(with_number(29, 1).is_none(), "The rules have more numbers than this tries.");
        let mut changed = plain();
        changed.seed = seed.into();
        if let Some(rules) = with_number(place, number) {
            changed.rules = rules;
        }
        let mut wide = frag();
        wide.reach = reach;
        wide.blast = reach;
        wide.wall_blast = reach;
        if let [first, second] = changed.units.as_mut_slice() {
            first.aim = aim.rem_euclid(2_001) - 1_000;
            first.sight = sight;
            first.speed = reach;
            first.weapon.near = aim.rem_euclid(2_001) - 1_000;
            first.weapon.reach = reach;
            first.grenades = vec![wide];
            second.position = upstairs(4, 4, 1);
        }
        let started = Battle::new(changed);
        if let Err(error) = &started {
            prop_assert!(error.to_string().starts_with("The rules cannot"), "{error}");
        }
        if let Ok((mut battle, _)) = started {
            let orders = [
                Order::Move { unit: 1, path: vec![at(1, 0), at(x, x)] },
                Order::Shoot { unit: 1, target: x.unsigned_abs() },
                Order::ThrowGrenade { unit: 1, at: at(x, 1) },
                Order::UseDoor { unit: 1, door: x.unsigned_abs() },
                Order::Shoot { unit: 1, target: 2 },
                Order::EndTurn {},
                Order::EndTurn {},
                Order::ThrowGrenade { unit: 1, at: at(3, 4) },
                Order::EndTurn {},
                Order::EndTurn {},
            ];
            for order in orders {
                let before = battle.orders().len();
                // An order that is allowed has events and is added to the list, and one that is
                // refused does neither.
                let is_legal = battle.submit(order).is_ok_and(|outcome| !outcome.events.is_empty());
                prop_assert_eq!(is_legal, battle.orders().len() > before);
                // There is one unit on each team, so at most one has choices.
                prop_assert!(battle.choices().len() < 2);
            }
        }
    }
}

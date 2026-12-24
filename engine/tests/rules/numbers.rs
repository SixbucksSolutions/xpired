//! Every number in the set of rules that a battle saves, and how far each may go.
//!
//! A battle keeps the rules it started with. So for every number, there is a question here whose
//! answer changes with it, and a sim engine that goes by a number of its own gives the wrong one.

use std::collections::BTreeSet;

use serde_json::Value;
use xpired_engine::battle::terrain_grid::TerrainGrid;
use xpired_engine::bots::play;
use xpired_engine::cover::cover_around;
use xpired_engine::events::{Order, UnitSetup};
use xpired_engine::explosions::{blast_tiles, can_throw};
use xpired_engine::map_data::{ANYTHING, EXPLOSIONS, HIGH, LOW, MapData, Position, WEST_EDGE};
use xpired_engine::rules::Rules;
use xpired_engine::scenario::new_battle;
use xpired_engine::seed::Seed;
use xpired_engine::sight::{Flight, can_see, shattered_by};
use xpired_engine::{battle::Battle, paths};

use crate::helpers::{
    Fight, RULES, a_crate, alien, at, edge, field, hut, pane, raise, setup, shots, soldier,
    upstairs, wall,
};

/// Change one number of the rules by its name. There is no such set of rules when it does not fit
/// its type.
///
/// Rust cannot look for a field by its name while the program runs. So this turns the rules into
/// JSON and back.
fn with(name: &str, number: i64) -> Option<Rules> {
    let mut rules = serde_json::to_value(RULES).ok()?;
    *rules.get_mut(name)? = number.into();
    serde_json::from_value(rules).ok()
}

fn fight(rules: Rules, map: MapData, units: Vec<UnitSetup>, rolls: &[i32]) -> Fight {
    let mut start = setup(map, units);
    start.rules = rules;
    Fight::from_setup(start, rolls)
}

fn grid(rules: Rules, map: &MapData) -> TerrainGrid {
    let grid = TerrainGrid::new(map, rules);
    grid.unwrap_or_else(|error| unreachable!("{error}"))
}

fn chance(rules: Rules, distance: i32, change: fn(&mut UnitSetup)) -> i32 {
    let mut shooter = soldier(1, at(1, 1));
    change(&mut shooter);
    let units = vec![shooter, alien(2, at(1 + distance, 1))];
    let events = fight(rules, field(12, 3, vec![]), units, &[100]).shoot(1, 2);
    shots(&events).first().map_or(0, |shot| shot.chance)
}

fn chance_downhill(rules: Rules) -> i32 {
    let hill = raise(field(9, 1, vec![]), |tile| if tile.x < 2 { 8 } else { 0 });
    let units = vec![soldier(1, at(1, 0)), alien(2, at(8, 0))];
    let events = fight(rules, hill, units, &[100]).shoot(1, 2);
    shots(&events).first().map_or(0, |shot| shot.chance)
}

fn chance_on_overwatch(rules: Rules) -> i32 {
    let units = vec![soldier(1, at(1, 1)), alien(2, at(9, 1))];
    let mut fight = fight(rules, field(12, 3, vec![]), units, &[100]);
    fight.give(Order::Overwatch { unit: 1 });
    fight.end_turn();
    let events = fight.walk(2, &[at(8, 1)]);
    shots(&events).first().map_or(0, |shot| shot.chance)
}

/// Return how much damage a shot does, with or without a fence that gives 20.
fn damage(rules: Rules, is_covered: bool, rolls: &[i32]) -> i32 {
    let fence = is_covered.then(|| wall(1, edge(8, 1, WEST_EDGE), LOW));
    let map = field(12, 3, fence.into_iter().collect());
    let mut target = alien(2, at(8, 1));
    target.hp = 99;
    let mut fight = fight(rules, map, vec![soldier(1, at(1, 1)), target], rolls);
    fight.shoot(1, 2);
    99 - fight.hp(2)
}

/// Count the steps somebody can take in one turn when each is an order of its own.
fn steps_in_a_turn(rules: Rules) -> i32 {
    let units = vec![soldier(1, at(0, 0)), alien(2, at(9, 0))];
    let mut fight = fight(rules, field(10, 1, vec![]), units, &[]);
    let step = |x| Order::Move {
        unit: 1,
        path: vec![at(x, 0)],
    };
    (1..9)
        .take_while(|&x| fight.0.submit(step(x)).is_ok())
        .last()
        .unwrap_or(0)
}

/// Return the cover to the east of (0, 0), where the ground is this much higher.
fn cover_below(rules: Rules, height: i32) -> i32 {
    let step = raise(
        field(3, 1, vec![]),
        |tile| if tile.x > 0 { height } else { 0 },
    );
    cover_around(&grid(rules, &step), at(0, 0))[1]
}

/// Return the cover of a crate that sticks out this far from ground that is this much lower.
fn cover_from_a_ditch(rules: Rules, depth: i32, out: i32) -> i32 {
    let ditch = raise(
        field(3, 1, vec![a_crate(1, at(1, 0), depth + out)]),
        |tile| {
            if tile.x == 1 { -depth } else { 0 }
        },
    );
    cover_around(&grid(rules, &ditch), at(0, 0))[1]
}

/// Return what a step from (1, 1) costs, or -1 if there is no way.
fn cost(rules: Rules, map: &MapData, to: Position) -> i32 {
    let steps = paths::neighbors(&grid(rules, map), at(1, 1));
    let found = steps.into_iter().find(|&(tile, _)| tile == to);
    found.map_or(-1, |(_, cost)| i32::try_from(cost).unwrap_or(-1))
}

fn a_step_of(height: i32) -> MapData {
    raise(
        field(4, 3, vec![]),
        |tile| if tile.x > 1 { height } else { 0 },
    )
}

fn sees_over_a_high_wall(rules: Rules) -> i32 {
    let row = field(8, 1, vec![wall(1, edge(4, 0, WEST_EDGE), HIGH)]);
    can_see(&grid(rules, &row), at(0, 0), at(7, 0)).into()
}

/// Say whether somebody sees around a crate by leaning into a tile that is this much higher.
fn sees_around(rules: Rules, crate_height: i32, height: i32) -> i32 {
    let map = raise(
        field(8, 2, vec![a_crate(1, at(1, 0), crate_height)]),
        |tile| {
            if tile == at(0, 1) { height } else { 0 }
        },
    );
    can_see(&grid(rules, &map), at(0, 0), at(7, 0)).into()
}

fn shatters(rules: Rules) -> i32 {
    let map = field(8, 1, vec![pane(1, edge(4, 0, WEST_EDGE))]);
    let broken = shattered_by(&grid(rules, &map), at(0, 0), at(7, 0), Flight::Line);
    i32::from(!broken.is_empty())
}

fn throws_over_a_tower(rules: Rules) -> i32 {
    let map = field(8, 1, vec![a_crate(1, at(3, 0), 3 * HIGH)]);
    can_throw(&grid(rules, &map), at(0, 0), at(6, 0)).into()
}

fn reaches_up(rules: Rules) -> i32 {
    blast_tiles(&grid(rules, &a_step_of(4)), at(1, 1), 4)
        .contains(&at(2, 1))
        .into()
}

/// Bring the hut down. One alien is on its roof then, and one is inside.
fn after_a_collapse(rules: Rules) -> Fight {
    let mut units = vec![alien(2, upstairs(5, 4, 1)), alien(3, at(5, 5))];
    for unit in &mut units {
        unit.hp = 99;
    }
    units.push(soldier(1, at(0, 4)));
    let mut fight = fight(rules, hut(12), units, &[]);
    fight.throw(1, at(3, 4));
    fight.end_turn();
    fight.end_turn();
    fight
}

fn lost(rules: Rules, unit: u32) -> i32 {
    99 - after_a_collapse(rules).hp(unit)
}

/// Return the height, the cover, the toughness and the hp of what is left of a wall of the hut.
fn rubble(rules: Rules) -> [i32; 4] {
    let fight = after_a_collapse(rules);
    let left = fight.0.grid().obstacle(3);
    left.map_or([0; 4], |rubble| {
        let data = rubble.data();
        assert_eq!(rubble.hp(), data.hp);
        [data.height, data.cover, data.toughness, data.hp]
    })
}

type Question = fn(Rules) -> i32;

/// Each line has the name of a number, another value for it, a question about a battle, and the
/// answer before and after the change. For example, with an `actions_per_turn` of 3 in the place of
/// 2, somebody can take 3 steps in a turn.
///
/// If the sim engine used a constant of its own somewhere, the answer would not change.
const EFFECTS: [(&str, i64, Question, i32, i32); 38] = [
    ("actions_per_turn", 3, steps_in_a_turn, 2, 3),
    ("close_range", 6, |rules| chance(rules, 5, |_| ()), 70, 76),
    (
        "close_range",
        6,
        |rules| chance(rules, 7, |unit| unit.weapon.far = 10),
        50,
        60,
    ),
    ("height_bonus", 10, chance_downhill, 90, 80),
    ("bonus_height", 9, chance_downhill, 90, 70),
    ("reaction_percent", 50, chance_on_overwatch, 49, 35),
    (
        "lowest_chance",
        1,
        |rules| chance(rules, 7, |unit| unit.aim = 0),
        5,
        1,
    ),
    (
        "highest_chance",
        96,
        |rules| chance(rules, 7, |unit| unit.aim = 99),
        95,
        96,
    ),
    (
        "flank_critical_bonus",
        49,
        |rules| damage(rules, false, &[1, 60, 3]),
        5,
        3,
    ),
    (
        "critical_damage",
        4,
        |rules| damage(rules, true, &[1, 1, 3]),
        5,
        7,
    ),
    ("low_cover", 15, |rules| cover_below(rules, 4), 20, 15),
    (
        // Behind a fence that gives 20, somebody is flanked when low cover is more than that.
        "low_cover",
        21,
        |rules| damage(rules, true, &[1, 60, 3]),
        3,
        5,
    ),
    ("low_cover", 15, |rules| rubble(rules)[1], 20, 15),
    ("high_cover", 50, |rules| cover_below(rules, 8), 40, 50),
    ("cliff_height", 5, |rules| cover_below(rules, 5), 20, 40),
    (
        "step_cost",
        4,
        |rules| cost(rules, &a_step_of(0), at(2, 1)),
        2,
        4,
    ),
    (
        "diagonal_cost",
        5,
        |rules| cost(rules, &a_step_of(0), at(2, 2)),
        3,
        5,
    ),
    (
        "vault_cost",
        6,
        |rules| cost(rules, &a_step_of(4), at(2, 1)),
        3,
        6,
    ),
    ("vault_cost", 6, over_a_fence, 3, 6),
    (
        "easy_step",
        3,
        |rules| cost(rules, &a_step_of(3), at(2, 1)),
        3,
        2,
    ),
    (
        "easy_step",
        3,
        |rules| cost(rules, &a_step_of(3), at(2, 2)),
        -1,
        3,
    ),
    ("easy_step", 3, |rules| cover_below(rules, 3), 20, 0),
    (
        "easy_step",
        3,
        |rules| cover_from_a_ditch(rules, 4, 3),
        20,
        0,
    ),
    (
        "easy_step",
        3,
        // This deep, it counts as level ground then, and what stands on it protects as it does
        // there.
        |rules| cover_from_a_ditch(rules, 3, 2),
        0,
        20,
    ),
    ("easy_step", 3, |rules| sees_around(rules, HIGH, 3), 0, 1),
    (
        "highest_step",
        5,
        |rules| cost(rules, &a_step_of(5), at(2, 1)),
        -1,
        3,
    ),
    ("eye_height", 9, sees_over_a_high_wall, 0, 1),
    ("lean_height", 9, |rules| sees_around(rules, HIGH, 0), 1, 0),
    ("lean_height", 7, |rules| sees_around(rules, 7, 0), 0, 1),
    ("glass_height", 6, shatters, 1, 0),
    ("throw_height", 40, throws_over_a_tower, 0, 1),
    ("blast_height", 4, reaches_up, 1, 0),
    ("fall_damage", 3, |rules| lost(rules, 2), 2, 3),
    ("fall_height", 4, |rules| lost(rules, 2), 2, 4),
    ("collapse_damage", 1, |rules| lost(rules, 3), 3, 1),
    ("rubble_height", 3, |rules| rubble(rules)[0], LOW, 3),
    (
        "rubble_toughness",
        0,
        |rules| rubble(rules)[2],
        EXPLOSIONS,
        ANYTHING,
    ),
    ("rubble_hp", 2, |rules| rubble(rules)[3], 6, 2),
];

fn over_a_fence(rules: Rules) -> i32 {
    let map = field(4, 3, vec![wall(1, edge(2, 1, WEST_EDGE), LOW)]);
    cost(rules, &map, at(2, 1))
}

fn names() -> BTreeSet<String> {
    let rules = serde_json::to_value(RULES);
    let names = rules.as_ref().ok().and_then(Value::as_object);
    let names = names.into_iter().flat_map(|all| all.keys().cloned());
    names.filter(|name| name != "version").collect()
}

#[test]
fn a_battle_follows_every_number_of_its_own_rules() {
    for (name, number, question, before, after) in EFFECTS {
        assert_eq!(question(RULES), before, "Before {name} changes");
        let other = with(name, number).map(question);
        assert_eq!(other, Some(after), "With {number} as {name}");
    }
    // A new number in the rules fails here until somebody writes a question about it.
    let tested = EFFECTS.map(|(name, ..)| name.to_owned());
    assert_eq!(BTreeSet::from(tested), names());
}

#[test]
fn nothing_goes_by_the_version() {
    let events = |version| {
        let mut setup = new_battle(Seed::from(3)).ok()?;
        setup.rules.version = version;
        let (mut battle, _) = Battle::new(setup).ok()?;
        play(&mut battle).ok()
    };
    let usual = events(RULES.version);
    assert!(usual.is_some());
    for other in [1, RULES.version + 1] {
        assert_eq!(events(other), usual);
        for (name, _, question, answer, _) in EFFECTS {
            let found = with("version", other.into()).map(question);
            assert_eq!(found, Some(answer), "{name} in version {other}");
        }
    }
}

#[test]
fn every_number_of_the_rules_has_its_limits() {
    let (chance, height, hp) = (1_000, 10_000, 1_000_000);
    // The lowest and the highest value of each. Some limits are other numbers of the rules:
    // `easy_step` ends at `highest_step`, for example, and `eye_height` at `throw_height`.
    let limits = [
        ("version", 1, u32::MAX.into()),
        ("actions_per_turn", 1, 1_000),
        ("close_range", 0, chance),
        ("height_bonus", 0, chance),
        ("bonus_height", 1, height),
        ("reaction_percent", 0, 100),
        ("lowest_chance", 0, 95),
        ("highest_chance", 5, 100),
        ("flank_critical_bonus", 0, chance),
        ("critical_damage", 0, hp),
        ("low_cover", 1, 40),
        ("high_cover", 20, chance),
        ("cliff_height", 2, height),
        ("step_cost", 1, 1_000),
        ("diagonal_cost", 1, 1_000),
        ("vault_cost", 1, 1_000),
        ("easy_step", 0, 4),
        ("highest_step", 2, height),
        ("eye_height", 1, 24),
        ("lean_height", 1, height),
        ("glass_height", 1, height),
        ("throw_height", 6, height),
        ("blast_height", 1, height),
        ("fall_damage", 0, chance),
        ("fall_height", 1, height),
        ("collapse_damage", 0, hp),
        ("rubble_height", 1, height),
        ("rubble_hp", 1, hp),
        ("rubble_toughness", 0, 2),
    ];
    let map = field(1, 1, vec![]);
    let is_fine = |name, number| {
        with(name, number).is_some_and(|rules| TerrainGrid::new(&map, rules).is_ok())
    };
    for (name, least, most) in limits {
        for (number, expected) in [
            (least - 1, false),
            (least, true),
            (most, true),
            (most + 1, false),
        ] {
            assert_eq!(is_fine(name, number), expected, "{number} as {name}");
        }
    }
    // The highest chance ends at the lowest one, which is 5 above. Even without that, it is not 0.
    let without_chance = Rules {
        lowest_chance: 0,
        highest_chance: 0,
        ..RULES
    };
    let error = TerrainGrid::new(&map, without_chance).err();
    assert!(error.is_some_and(|error| error.to_string().contains("highest_chance of 0")));
    // `names` leaves out the version, which has limits too.
    assert_eq!(limits.len(), names().len() + 1);
}

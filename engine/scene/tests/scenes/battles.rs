//! Battles to compare: saved ones, some that bots play, and some with orders at random.

use std::error::Error;
use std::fs;
use std::path::Path;

use xpired_engine::battle::Battle;
use xpired_engine::battle::terrain_grid::Building;
use xpired_engine::bots::play;
use xpired_engine::choices::UnitChoices;
use xpired_engine::events::{BattleSetup, Order};
use xpired_engine::map_data::Position;
use xpired_engine::recordings::read;
use xpired_engine::scenario::new_battle;
use xpired_engine::seed::Seed;
use xpired_engine::seeded_random::{Purpose, SeededRandom};
use xpired_scene::click::{Target, order_for};
use xpired_scene::things::Scene;

/// A name for when something is wrong with it, how it starts, and every order.
pub(crate) type Played = (String, BattleSetup, Vec<Order>);

/// Return the battles that the tests of the sim engine keep, in which rare things happen.
pub(crate) fn saved() -> Result<Vec<Played>, Box<dyn Error>> {
    let folder = Path::new(env!("CARGO_MANIFEST_DIR")).join("../tests/recordings");
    let files = fs::read_dir(folder)?;
    let battles = files.map(|file| {
        let path = file?.path();
        let recording = read(&fs::read_to_string(&path)?)?;
        let name = path.display().to_string();
        Ok((name, recording.setup, recording.orders))
    });
    battles.collect()
}

pub(crate) fn of_bots(seed: u32) -> Result<Played, Box<dyn Error>> {
    let setup = new_battle(Seed::from(seed))?;
    let (mut battle, _) = Battle::new(setup.clone())?;
    play(&mut battle)?;
    let orders = battle.orders().to_vec();
    Ok((format!("Bots with the seed {seed}"), setup, orders))
}

/// Play on a generated map with orders at random.
///
/// Bots hardly ever bring a building down or walk into one that is about to fall. So everybody here is
/// tough, has many grenades, likes buildings, and aims at what carries them.
pub(crate) fn at_random(seed: u32) -> Result<Played, Box<dyn Error>> {
    let mut setup = new_battle(Seed::from(seed))?;
    for unit in &mut setup.units {
        unit.hp = 12;
        let grenade = unit.grenades.first().cloned();
        unit.grenades.extend(grenade.into_iter().cycle().take(5));
    }
    let mut dice = SeededRandom::new(Seed::from(seed), Purpose::Map);
    let (mut battle, _) = Battle::new(setup.clone())?;
    while !battle.is_over() {
        let choices = battle.choices();
        let order = random_order(&battle, &choices, &mut dice);
        battle.submit(order.unwrap_or(Order::EndTurn {}))?;
    }
    let orders = battle.orders().to_vec();
    Ok((format!("Random orders with the seed {seed}"), setup, orders))
}

/// Click on something at random that the choices offer. The battle refuses an order that is not allowed, and
/// then the test stops. So this also checks that every such click means an order that the rules allow.
fn random_order(
    battle: &Battle,
    choices: &[UnitChoices],
    dice: &mut SeededRandom,
) -> Option<Order> {
    let ready = choices.iter().filter(|each| each.actions > 0);
    let unit = pick(&ready.collect::<Vec<_>>(), dice)?;
    // Nobody is drawn here, so nobody stands in the way of a click on a tile.
    let click = |on, throwing| order_for(&Scene::default(), unit, on, throwing);
    let kind = dice.roll(1, 10);
    if kind <= 3
        && let Some(shot) = pick(&unit.shots, dice)
    {
        return click(Target::Unit(shot.target), false);
    }
    if kind <= 4
        && let Some(door) = pick(&unit.doors, dice)
    {
        return click(Target::Obstacle(door), false);
    }
    if kind == 5 && unit.overwatch {
        return Some(Order::Overwatch { unit: unit.unit });
    }
    if kind <= 7
        && let Some(at) = near(&unit.throws, &supports(battle), dice)
    {
        return click(Target::Tile(at), true);
    }
    let goals: Vec<Position> = if dice.roll(1, 2) == 1 {
        battle.units().iter().map(|unit| unit.position()).collect()
    } else {
        let buildings = battle.grid().buildings().values();
        let tiles = buildings.flat_map(|building| building.structure().tiles.clone());
        tiles.collect()
    };
    let steps: Vec<Position> = unit.steps.iter().map(|step| step.to).collect();
    click(Target::Tile(near(&steps, &goals, dice)?), false)
}

/// List the tiles beside what carries a building.
fn supports(battle: &Battle) -> Vec<Position> {
    let grid = battle.grid();
    let buildings = grid.buildings().values().map(Building::structure);
    let supports = buildings.flat_map(|building| &building.supports);
    let there = supports.filter_map(|&support| grid.obstacle(support)?.data().edge);
    there
        .map(|edge| Position {
            x: edge.x,
            y: edge.y,
            level: edge.level,
        })
        .collect()
}

fn pick<Thing>(things: &[Thing], dice: &mut SeededRandom) -> Option<Thing>
where
    Thing: Copy,
{
    let last = i32::try_from(things.len()).ok()? - 1;
    let place = (last >= 0).then(|| dice.roll(0, last))?;
    things.get(usize::try_from(place).ok()?).copied()
}

/// Choose the tile that is nearest to a goal, and choose the goal at random. Without a goal, any will do.
fn near(tiles: &[Position], goals: &[Position], dice: &mut SeededRandom) -> Option<Position> {
    let Some(goal) = pick(goals, dice) else {
        return pick(tiles, dice);
    };
    let away = |tile: &&Position| (tile.distance_squared(goal), tile.level.abs_diff(goal.level));
    tiles.iter().min_by_key(away).copied()
}

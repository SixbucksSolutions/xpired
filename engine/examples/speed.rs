//! Measures how long the engine takes on one map.
//!
//! It reads the map and the rules in JSON from the standard input, as the question "load" in
//! `answers.rs` has them. `tests/compare_engines.py --speed` runs it next to the Python engine.

#![expect(clippy::print_stdout, reason = "A command line prints")]

use std::error::Error;
use std::hint::black_box;
use std::io;
use std::iter::repeat_with;
use std::time::Instant;

use serde::Deserialize;
use xpired_engine::battle::terrain_grid::{Spot, TerrainGrid};
use xpired_engine::map_data::{MapData, Position};
use xpired_engine::rules::Rules;
use xpired_engine::{paths, sight};

/// How often each measurement runs. The fastest one counts, because other work only adds time.
const TIMES: usize = 5;
const RADIUS: u32 = 11;

#[derive(Deserialize)]
struct Setup {
    map: MapData,
    rules: Rules,
}

fn main() -> Result<(), Box<dyn Error>> {
    let text = io::read_to_string(io::stdin())?;
    let load = || -> Result<(TerrainGrid, u32), Box<dyn Error>> {
        let setup: Setup = serde_json::from_str(&text)?;
        let first = setup.map.obstacles.first().map_or(0, |first| first.id);
        Ok((TerrainGrid::new(&setup.map, setup.rules)?, first))
    };
    let (grid, obstacle) = load()?;
    let tiles: Vec<Position> = grid
        .spots()
        .iter()
        .filter(|spot| spot.is_standable())
        .map(Spot::position)
        .collect();
    measure("Load the map", load);
    let mut copies = vec![grid.clone(); TIMES].into_iter();
    measure("Destroy an obstacle", || {
        copies.next().map(|mut copy| {
            copy.destroy(obstacle);
            copy
        })
    });
    measure("Reach from every tile", || {
        let reach = |&tile| paths::reach(&grid, tile, None, &[]).len();
        tiles.iter().map(reach).sum::<usize>()
    });
    measure("TeamView from every tile", || {
        let view = |&tile| sight::visible_from(&grid, tile, RADIUS).len();
        tiles.iter().map(view).sum::<usize>()
    });
    Ok(())
}

fn measure<T>(name: &str, mut work: impl FnMut() -> T) {
    let times = repeat_with(|| {
        let start = Instant::now();
        let result = black_box(work());
        let time = start.elapsed();
        drop(result);
        time
    });
    let fastest = times.take(TIMES).min().unwrap_or_default();
    println!("{name}: {} microseconds", fastest.as_micros());
}

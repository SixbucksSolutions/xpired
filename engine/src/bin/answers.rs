//! Answers questions about a map, so that another engine can compare its own answers.
//!
//! It reads one question in JSON from each line and writes one line with the answer.
//! `tests/compare_engines.py` asks them.

use std::error::Error;
use std::io::{self, BufRead as _, Write as _};

use serde::{Deserialize, Serialize};
use xpired_engine::dice::Dice;
use xpired_engine::events::Event;
use xpired_engine::grid::Grid;
use xpired_engine::map_data::{MapData, Position};
use xpired_engine::rules::Rules;
use xpired_engine::scenario::new_battle;
use xpired_engine::{paths, sight};

#[derive(Deserialize)]
#[serde(tag = "ask", rename_all = "snake_case", deny_unknown_fields)]
enum Question {
    /// What do these pairs of a lowest and a highest number roll, one after the other?
    Rolls {
        seed: u32,
        limits: Vec<(i32, i32)>,
    },
    /// Use this map from now on.
    Load {
        map: Box<MapData>,
        rules: Rules,
    },
    /// Change the map in use.
    Destroy {
        obstacle: u32,
    },
    UseDoor {
        door: u32,
    },
    Collapse {
        building: usize,
    },
    /// What does a step to each neighbor cost?
    Neighbors {
        tile: Position,
    },
    Reach {
        start: Position,
        budget: Option<u32>,
        avoid: Vec<Position>,
    },
    VisibleFrom {
        tile: Position,
        radius: u32,
    },
    SightLines {
        pairs: Vec<(Position, Position)>,
    },
    /// How does the battle for this seed start?
    NewBattle {
        seed: u32,
    },
}

#[derive(Serialize)]
#[serde(untagged)]
enum Answer {
    Done(bool),
    Rolls(Vec<i32>),
    Neighbors(Vec<(Position, u32)>),
    Reach(Vec<(Position, u32, Option<Position>)>),
    Tiles(Vec<Position>),
    Lines(Vec<Vec<(Position, Position)>>),
    Setup(Event),
    Error { error: String },
}

fn main() -> io::Result<()> {
    let mut grid = None;
    let mut output = io::stdout().lock();
    for line in io::stdin().lock().lines() {
        let answer = answer(&mut grid, &line?).unwrap_or_else(|error| Answer::Error {
            error: error.to_string(),
        });
        serde_json::to_writer(&mut output, &answer)?;
        writeln!(output)?;
        output.flush()?;
    }
    Ok(())
}

fn answer(loaded: &mut Option<Grid>, line: &str) -> Result<Answer, Box<dyn Error>> {
    let question = serde_json::from_str(line)?;
    Ok(match question {
        Question::Rolls { seed, limits } => {
            let mut dice = Dice::new(seed);
            let rolls = limits.iter().map(|&(low, high)| dice.roll(low, high));
            Answer::Rolls(rolls.collect())
        }
        Question::Load { map, rules } => {
            *loaded = Some(Grid::new(&map, rules)?);
            Answer::Done(true)
        }
        Question::Destroy { obstacle } => Answer::Done(in_use(loaded)?.destroy(obstacle)),
        Question::UseDoor { door } => Answer::Done(
            in_use(loaded)?
                .use_door(door)
                .ok_or("There is no such door.")?,
        ),
        Question::Collapse { building } => {
            Answer::Done(in_use(loaded)?.collapse(building).is_some())
        }
        Question::Neighbors { tile } => Answer::Neighbors(paths::neighbors(in_use(loaded)?, tile)),
        Question::Reach {
            start,
            budget,
            avoid,
        } => {
            let stops = paths::reach(in_use(loaded)?, start, budget, &avoid);
            let rows = stops
                .iter()
                .map(|stop| (stop.tile, stop.cost, stop.previous));
            Answer::Reach(rows.collect())
        }
        Question::VisibleFrom { tile, radius } => {
            Answer::Tiles(sight::visible_from(in_use(loaded)?, tile, radius))
        }
        Question::SightLines { pairs } => {
            let grid = in_use(loaded)?;
            let lines = pairs.iter().map(|&(a, b)| sight::sight_lines(grid, a, b));
            Answer::Lines(lines.collect())
        }
        Question::NewBattle { seed } => Answer::Setup(new_battle(seed)?.into()),
    })
}

fn in_use(loaded: &mut Option<Grid>) -> Result<&mut Grid, &'static str> {
    loaded.as_mut().ok_or("There is no map yet.")
}

//! Answers questions about a map or a battle, so that another engine can compare its own answers.
//!
//! It reads one question in JSON from each line and writes one line with the answer.
//! `tests/compare_engines.py` asks them. There is one map and one battle at a time, and they have
//! nothing to do with each other.

use std::collections::BTreeSet;
use std::error::Error;
use std::io::{self, BufRead as _, Write as _};

use serde::{Deserialize, Serialize};
use xpired_engine::battle::Battle;
use xpired_engine::battle::terrain_grid::TerrainGrid;
use xpired_engine::bots::{CAREFUL, HUNTER, next_order, play};
use xpired_engine::choices::{Blast, UnitChoices};
use xpired_engine::events::{Event, Order, TeamId};
use xpired_engine::map_data::{MapData, Position};
use xpired_engine::rules::Rules;
use xpired_engine::scenario::new_battle;
use xpired_engine::seeded_random::SeededRandom;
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
    /// Use this battle from now on. What happened first, and who learned what of it?
    StartBattle {
        setup: Event,
    },
    /// What happens after this order?
    Submit {
        order: Order,
        why: String,
    },
    /// What can the units of the active team do now?
    Choices,
    /// What would this throw do?
    Blast {
        order: Order,
    },
    /// What is everything like now?
    State,
    /// What would a bot order the active team to do now?
    BotOrder {
        temper: TemperName,
    },
    /// Let two bots play the battle to its end. What happened from the start on?
    Play,
    /// How does the battle for this seed start?
    NewBattle {
        seed: u32,
    },
}

#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum TemperName {
    Careful,
    Hunter,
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
    Learned(Learned),
    Refused { refused: String },
    Choices(Vec<UnitChoices>),
    Blast(Blast),
    State(Box<State>),
    BotOrder { order: Order, why: String },
    Setup(Event),
    Error { error: String },
}

/// What was added to all events, and to those that each team knows of.
#[derive(Serialize)]
struct Learned {
    events: Vec<Event>,
    soldiers: Vec<Event>,
    aliens: Vec<Event>,
}

/// Everything about a battle that can change. Every list is sorted.
#[derive(Serialize)]
struct State {
    turn: u32,
    active: TeamId,
    units: Vec<UnitState>,
    obstacles: Vec<(u32, i32)>,
    open_doors: Vec<u32>,
    #[serde(rename = "unsafe")]
    unsafe_tiles: BTreeSet<Position>,
    soldiers: TeamState,
    aliens: TeamState,
}

/// The ID, position, hp, ammunition, grenades left and actions of a unit, and whether it is on
/// overwatch.
type UnitState = (u32, Position, i32, u32, usize, u32, bool);

#[derive(Serialize)]
struct TeamState {
    sight: Vec<Position>,
    spotted: BTreeSet<u32>,
    last_known: Vec<(u32, Position)>,
    last_seen: Vec<(Position, usize)>,
    occupied: BTreeSet<Position>,
}

/// The map and the battle that questions are about.
#[derive(Default)]
struct Loaded {
    grid: Option<TerrainGrid>,
    battle: Option<Battle>,
}

impl Loaded {
    fn grid(&mut self) -> Result<&mut TerrainGrid, &'static str> {
        self.grid.as_mut().ok_or("There is no map yet.")
    }

    fn battle(&mut self) -> Result<&mut Battle, &'static str> {
        self.battle.as_mut().ok_or("There is no battle yet.")
    }
}

fn main() -> io::Result<()> {
    let mut loaded = Loaded::default();
    let mut output = io::stdout().lock();
    for line in io::stdin().lock().lines() {
        let answer = answer(&mut loaded, &line?).unwrap_or_else(|error| Answer::Error {
            error: error.to_string(),
        });
        serde_json::to_writer(&mut output, &answer)?;
        writeln!(output)?;
        output.flush()?;
    }
    Ok(())
}

fn answer(loaded: &mut Loaded, line: &str) -> Result<Answer, Box<dyn Error>> {
    let question = serde_json::from_str(line)?;
    Ok(match question {
        Question::Rolls { seed, limits } => {
            let mut random = SeededRandom::new(seed);
            let rolls = limits.iter().map(|&(low, high)| random.roll(low, high));
            Answer::Rolls(rolls.collect())
        }
        Question::Load { map, rules } => {
            loaded.grid = Some(TerrainGrid::new(&map, rules)?);
            Answer::Done(true)
        }
        Question::Destroy { obstacle } => Answer::Done(loaded.grid()?.destroy(obstacle)),
        Question::UseDoor { door } => Answer::Done(
            loaded
                .grid()?
                .use_door(door)
                .ok_or("There is no such door.")?,
        ),
        Question::Collapse { building } => {
            Answer::Done(loaded.grid()?.collapse(building).is_some())
        }
        Question::Neighbors { tile } => Answer::Neighbors(paths::neighbors(loaded.grid()?, tile)),
        Question::Reach {
            start,
            budget,
            avoid,
        } => {
            let stops = paths::reach(loaded.grid()?, start, budget, &avoid);
            let rows = stops
                .iter()
                .map(|stop| (stop.tile, stop.cost, stop.previous));
            Answer::Reach(rows.collect())
        }
        Question::VisibleFrom { tile, radius } => {
            Answer::Tiles(sight::visible_from(loaded.grid()?, tile, radius))
        }
        Question::SightLines { pairs } => {
            let grid = loaded.grid()?;
            let lines = pairs.iter().map(|&(a, b)| sight::sight_lines(grid, a, b));
            Answer::Lines(lines.collect())
        }
        Question::StartBattle { setup } => {
            let Event::BattleStarted(setup) = setup else {
                return Err("A battle starts with a setup.".into());
            };
            let battle = loaded.battle.insert(Battle::new(*setup)?);
            Answer::Learned(learned_since(battle, [0; 3]))
        }
        Question::Submit { order, why } => {
            let battle = loaded.battle()?;
            let before = lengths(battle);
            match battle.submit(order, &why).map(|_| ()) {
                Ok(()) => Answer::Learned(learned_since(battle, before)),
                Err(error) => Answer::Refused {
                    refused: error.to_string(),
                },
            }
        }
        Question::Choices => Answer::Choices(loaded.battle()?.choices()),
        Question::Blast { order } => {
            let Order::ThrowGrenade { unit, at } = order else {
                return Err("Only a throw has a blast.".into());
            };
            match loaded.battle()?.preview(unit, at) {
                Ok(blast) => Answer::Blast(blast),
                Err(error) => Answer::Refused {
                    refused: error.to_string(),
                },
            }
        }
        Question::State => Answer::State(Box::new(state_of(loaded.battle()?))),
        Question::BotOrder { temper } => {
            let battle = loaded.battle()?;
            let temper = match temper {
                TemperName::Careful => CAREFUL,
                TemperName::Hunter => HUNTER,
            };
            let (order, why) = next_order(&battle.view(battle.team_moving()), &temper);
            Answer::BotOrder { order, why }
        }
        Question::Play => {
            let battle = loaded.battle()?;
            play(battle)?;
            Answer::Learned(learned_since(battle, [0; 3]))
        }
        Question::NewBattle { seed } => Answer::Setup(new_battle(seed)?.into()),
    })
}

/// Return how many events there are, and how many each team knows of.
fn lengths(battle: &Battle) -> [usize; 3] {
    let known = |team| battle.known(team).events().len();
    [
        battle.events().len(),
        known(TeamId::Soldiers),
        known(TeamId::Aliens),
    ]
}

fn learned_since(battle: &Battle, [all, soldiers, aliens]: [usize; 3]) -> Learned {
    let since = |events: &[Event], start| events.get(start..).unwrap_or_default().to_vec();
    let known = |team, start| since(battle.known(team).events(), start);
    Learned {
        events: since(battle.events(), all),
        soldiers: known(TeamId::Soldiers, soldiers),
        aliens: known(TeamId::Aliens, aliens),
    }
}

fn state_of(battle: &Battle) -> State {
    let living = battle.units().into_iter().map(|unit| {
        (
            unit.id(),
            unit.position(),
            unit.hp(),
            unit.ammo(),
            unit.grenades().len(),
            unit.actions(),
            unit.is_on_overwatch(),
        )
    });
    let fallen = battle.fallen().map(|unit| {
        let (id, position) = (unit.id(), unit.position());
        (id, position, 0, unit.ammo(), unit.grenades(), 0, false)
    });
    let mut units: Vec<UnitState> = living.chain(fallen).collect();
    units.sort_unstable_by_key(|&(id, ..)| id);
    let obstacles = || battle.grid().obstacles();
    let open_doors = obstacles().filter(|obstacle| obstacle.is_open() == Some(true));
    let team = |team| {
        let known = battle.known(team);
        TeamState {
            sight: known.sight().to_vec(),
            spotted: known.spotted().clone(),
            last_known: known
                .last_known()
                .iter()
                .map(|(&id, &at)| (id, at))
                .collect(),
            last_seen: known
                .last_seen()
                .iter()
                .map(|(&at, &time)| (at, time))
                .collect(),
            occupied: battle.view(team).occupied(),
        }
    };
    State {
        // The Python engine leaves the number as it is when time has run out.
        turn: battle.turn().min(battle.setup().max_turns),
        active: battle.team_moving(),
        units,
        obstacles: obstacles()
            .map(|each| (each.data().id, each.hp()))
            .collect(),
        open_doors: open_doors.map(|door| door.data().id).collect(),
        unsafe_tiles: battle.unsafe_tiles(),
        soldiers: team(TeamId::Soldiers),
        aliens: team(TeamId::Aliens),
    }
}

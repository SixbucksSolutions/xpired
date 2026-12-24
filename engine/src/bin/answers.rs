//! Answers questions about a map or a battle, to compare the sim engine in Rust with the one in
//! Python.
//!
//! It reads one question in JSON from each line and writes one line with the answer. A question
//! that cannot be answered gets an error as its answer, and the program goes on. Programs in
//! `tests` ask the questions, such as `compare_engines.py` about maps and `compare_fights.py` about
//! battles. There is one map and one battle at a time, and they have nothing to do with each other.

use std::borrow::Cow;
use std::collections::BTreeSet;
use std::error::Error;
use std::io::{self, BufRead as _, Write as _};

use serde::{Deserialize, Serialize};
use xpired_engine::battle::Battle;
use xpired_engine::battle::terrain_grid::TerrainGrid;
use xpired_engine::bots::{CAREFUL, HUNTER, next_order, play};
use xpired_engine::choices::{Blast, UnitChoices};
use xpired_engine::events::{BattleSetup, Event, Order, Outcome, TeamId};
use xpired_engine::map_data::{MapData, Position};
use xpired_engine::recordings::{RecordedEvent, Step, read_setup};
use xpired_engine::rules::Rules;
use xpired_engine::scenario::new_battle;
use xpired_engine::seed::Seed;
use xpired_engine::seeded_random::{Purpose, SeededRandom};
use xpired_engine::sight::{Flight, is_open, shattered_by};
use xpired_engine::{paths, sight};

#[derive(Deserialize)]
#[serde(tag = "ask", rename_all = "snake_case", deny_unknown_fields)]
#[expect(
    clippy::large_enum_variant,
    reason = "There is never more than one of them"
)]
enum Question {
    /// What do these pairs of a lowest and a highest number roll, one after the other?
    Rolls {
        seed: Seed,
        purpose: Purpose,
        limits: Vec<(i32, i32)>,
    },
    /// Use this map from now on. The questions down to `Flights` are about it.
    Load {
        map: Box<MapData>,
        rules: Rules,
    },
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
    /// Which glass breaks on the way from the first tile of each pair to the second one? The answer
    /// is null when the way is blocked. Nobody leans around a corner here.
    Flights {
        pairs: Vec<(Position, Position)>,
        arc: bool,
    },
    /// Use this battle from now on. What happened first, and who learned what of it?
    StartBattle {
        #[serde(deserialize_with = "read_setup")]
        setup: BattleSetup,
    },
    Submit {
        order: Order,
        why: String,
    },
    Choices,
    Blast {
        order: Order,
    },
    State,
    BotOrder {
        temper: TemperName,
    },
    /// Let two bots play the battle to its end. What happened from the start on?
    Play,
    NewBattle {
        seed: Seed,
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
/// `untagged` writes only what is inside and not the name of the variant, so `Done(true)` becomes
/// `true`. Whoever asked knows what kind of answer to expect.
///
/// `'loaded` is there because the events of a battle are not copied. An answer points to those in
/// [`Loaded`], so it has to be written before the next question can change them.
enum Answer<'loaded> {
    Done(bool),
    Rolls(Vec<i32>),
    Neighbors(Vec<(Position, u32)>),
    Reach(Vec<(Position, u32, Option<Position>)>),
    Tiles(Vec<Position>),
    Lines(Vec<Vec<(Position, Position)>>),
    Flights(Vec<Option<Vec<u32>>>),
    Learned(Learned<'loaded>),
    Refused { refused: String },
    Choices(Vec<UnitChoices>),
    Blast(Blast),
    State(Box<State>),
    BotOrder { order: Order, why: String },
    Setup(RecordedEvent<'loaded>),
    Error { error: String },
}

#[derive(Serialize)]
struct Learned<'loaded> {
    events: Vec<RecordedEvent<'loaded>>,
    soldiers: Vec<RecordedEvent<'loaded>>,
    aliens: Vec<RecordedEvent<'loaded>>,
}

#[derive(Serialize)]
/// Everything about a battle that both sim engines have to agree on. Every list is in the order of
/// its IDs or positions.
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

/// The ID, position, health, ammunition, grenades left and actions of a unit, and whether it is on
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

#[derive(Default)]
struct Loaded {
    grid: Option<TerrainGrid>,
    battle: Option<Battle>,
    steps: Vec<Step>,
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
        // The other program waits for this answer before it asks again. If the answer stayed in a
        // buffer, both would wait forever.
        output.flush()?;
    }
    Ok(())
}

fn answer<'loaded>(
    loaded: &'loaded mut Loaded,
    line: &str,
) -> Result<Answer<'loaded>, Box<dyn Error>> {
    let question = serde_json::from_str(line)?;
    Ok(match question {
        Question::Rolls {
            seed,
            purpose,
            limits,
        } => {
            let mut random = SeededRandom::new(seed, purpose);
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
        Question::Flights { pairs, arc } => Answer::Flights(broken_on(loaded.grid()?, &pairs, arc)),
        Question::StartBattle { setup } => {
            let (battle, start) = Battle::new(setup)?;
            loaded.battle = Some(battle);
            loaded.steps = vec![(start, String::new())];
            Answer::Learned(learned(&loaded.steps))
        }
        Question::Submit { order, why } => {
            let before = loaded.steps.len();
            match loaded.battle()?.submit(order) {
                Ok(outcome) => {
                    loaded.steps.push((outcome, why));
                    Answer::Learned(learned(loaded.steps.get(before..).unwrap_or_default()))
                }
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
            let steps = play(loaded.battle()?)?;
            loaded.steps.extend(steps);
            Answer::Learned(learned(&loaded.steps))
        }
        Question::NewBattle { seed } => {
            let setup = new_battle(seed).map_err(|error| format!("Seed {seed}: {error}"))?;
            // A `Cow` is either borrowed or owned. The events of a battle are borrowed from
            // `loaded`, but this one was just made here and nobody else keeps it, so the answer has
            // to own it.
            Answer::Setup(RecordedEvent {
                event: Cow::Owned(setup.into()),
                why: "",
            })
        }
    })
}

fn broken_on(
    grid: &TerrainGrid,
    pairs: &[(Position, Position)],
    arc: bool,
) -> Vec<Option<Vec<u32>>> {
    let flight = if arc { Flight::Arc } else { Flight::Line };
    let broken = |&(a, b): &(Position, Position)| {
        is_open(grid, a, b, flight).then(|| shattered_by(grid, a, b, flight))
    };
    pairs.iter().map(broken).collect()
}

fn learned(steps: &[Step]) -> Learned<'_> {
    // `'step` names how long the steps live. The closure `with_reason` returns events that are
    // borrowed from its argument, and for a closure Rust does not work out by itself that they live
    // equally long. The name says so.
    fn all<'step>(
        steps: &'step [Step],
        pick: impl Fn(&'step Outcome) -> &'step [Event],
    ) -> Vec<RecordedEvent<'step>> {
        let with_reason = |(outcome, why): &'step Step| {
            let events = pick(outcome).iter().map(Cow::Borrowed);
            events.map(|event| RecordedEvent { event, why })
        };
        steps.iter().flat_map(with_reason).collect()
    }
    Learned {
        events: all(steps, |outcome| &outcome.events),
        soldiers: all(steps, |outcome| outcome.learned_by(TeamId::Soldiers)),
        aliens: all(steps, |outcome| outcome.learned_by(TeamId::Aliens)),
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
        // When time has run out, the turn here is one more than the last one. The sim engine in
        // Python leaves the number as it is.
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

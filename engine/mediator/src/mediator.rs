//! The [`SimMediator`] herself, and what she answers.

use std::cmp::Reverse;
use std::collections::HashMap;
use std::fs::{self, File};
use std::io::{self, BufReader};
use std::path::{Path, PathBuf};

use serde::Serialize;
use uuid::Uuid;
use xpired_engine::battle::Battle;
use xpired_engine::choices::{Blast, UnitChoices};
use xpired_engine::events::{BattleSetup, Event, Order, TeamId};
use xpired_engine::map_data::Position;
use xpired_engine::scenario::new_battle;
use xpired_engine::seed::Seed;

use crate::crash::{Crash, catch};
use crate::log::{Belonging, Entry, add_to_existing, do_they_belong};
use crate::open_battle::{LOG, OpenBattle, SAVE, Stop, now};
use crate::players::{Player, Players};
use crate::problem::{Problem, ProblemKind};
use crate::replay::{Failure, Progress, replay};
use crate::save_file::{Label, check_file, damaged, read_start};

#[cfg(test)]
mod tests;

const START_FAILED: &str = "The game hit a mistake of its own when it started this battle.";
const PLAYING_ON_FAILED: &str = "The game hit a mistake of its own when it went on with this battle. What was saved is \
     safe.";
const ORDER_FAILED: &str = "This order hit a mistake in the game, and the battle cannot go on from \
                            here. Everything before it is safe. You can load the last save or go \
                            back to the main menu.";
const ORDER_FAILED_UNSAVED: &str = "This order hit a mistake in the game, and the battle cannot go \
                                    on from here. The last try to save it did not work either, so \
                                    only what an older save has is safe. You can load that or go \
                                    back to the main menu.";

/// A battle that was just started or loaded. [`SimMediator::update`] says what a team knows of it.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Opened {
    /// Every later call about this battle needs it. It is also the name of its folder.
    pub battle_id: Uuid,
    /// Whether the battle has ended. One that only bots play always has.
    pub is_over: bool,
    /// What to tell the player apart from the battle, such as that the disk is full. Each is given
    /// out only once.
    pub notices: Vec<String>,
}

/// What a team has learned, and what it can do next. It holds nothing that the team does not know.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct TeamUpdate {
    /// The battle that this is about.
    pub battle_id: Uuid,
    /// What the team learned, in the order in which it happened.
    pub events: Vec<Event>,
    /// How many events the team has learned since the start of the battle, these included.
    ///
    /// Give this number to [`SimMediator::update`] to get only what comes after them.
    pub known: usize,
    /// What each living unit of the team can do now. It is empty while another team moves and when
    /// the battle is over.
    pub choices: Vec<UnitChoices>,
    /// Whether the battle has ended. Its last event says who won.
    pub is_over: bool,
    /// What to tell the player apart from the battle, such as that the disk is full. Each is given
    /// out only once.
    pub notices: Vec<String>,
}

/// One line in the list of saves.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct ListedSave {
    /// What to load. It is the name of the folder that the save is in.
    pub battle_id: Uuid,
    /// What the save says about itself, if that can be read. Only [`SimMediator::check`] and loading
    /// it show whether the save is intact.
    pub label: Option<Label>,
    /// Why it cannot be loaded, as far as its first two lines show. A save from another version of
    /// the game can have a label and a problem.
    pub problem: Option<Problem>,
}

/// What [`SimMediator::check`] says about a save that can be loaded.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub struct CheckedSave {
    /// What the save says about itself.
    pub label: Label,
    /// How many orders it holds, those of all teams together.
    pub orders: usize,
    /// Whether the log in the same folder is about this save. Without a log, nobody can tell.
    pub log: Belonging,
}

/// Runs the turns of every battle, and looks after the saves and the logs.
///
/// A game makes one of her and keeps it. [The first page](crate#how-a-game-uses-her) says which calls
/// a battle takes, and in which order.
///
/// Each battle has a folder with its save and its log, named after its ID. She can have several
/// battles open at the same time.
///
/// She does one thing at a time, and every call returns only when it is done. Whoever has several
/// threads needs a lock around her.
#[derive(Debug)]
#[expect(
    clippy::module_name_repetitions,
    reason = "This is her name everywhere"
)]
pub struct SimMediator {
    /// Has one folder for each battle.
    folder: PathBuf,
    build: String,
    /// A battle that crashed stays in here without its sim engine, until it is closed or loaded
    /// again. Every question about it gets `Stop::Gone`.
    open: HashMap<Uuid, OpenBattle>,
}

impl SimMediator {
    /// Look after the battles in a folder.
    ///
    /// - `folder` is where the folders of the battles are. It does not have to exist yet.
    /// - `build` says which build of the game this is, for whoever reads a log later. Nothing depends
    ///   on it.
    #[must_use]
    pub fn new<Folder, Build>(folder: Folder, build: Build) -> Self
    where
        Folder: Into<PathBuf>,
        Build: Into<String>,
    {
        Self {
            folder: folder.into(),
            build: build.into(),
            open: HashMap::new(),
        }
    }

    /// Start a battle on a new map, and let the bots play until a person has to decide.
    ///
    /// The seed is random, and the answer does not have it, because whoever knows the seed can work
    /// out the map, the enemies and every roll of the dice. The save has it.
    ///
    /// # Errors
    ///
    /// - [`ProblemKind::Mistake`]: A team has no player.
    /// - [`ProblemKind::Crash`]: There is a mistake in the game, or the system has no random numbers.
    ///
    /// A battle that cannot be saved starts anyway, and `notices` says so.
    pub fn start_random(&mut self, players: Players) -> Result<Opened, Problem> {
        let mut bytes = [0; 32];
        getrandom::fill(&mut bytes).map_err(start_failed)?;
        self.start(bytes.into(), players)
    }

    /// Start the battle of a save again from its beginning, as a new battle with an ID of its own.
    ///
    /// Map, units and dice are the same as the first time. The save stays as it is.
    ///
    /// # Errors
    ///
    /// The same as for [`load`](Self::load). The whole save has to be fine, and not only its start.
    pub fn start_again(&mut self, id: Uuid, players: Players) -> Result<Opened, Problem> {
        let start = self.replay_save(id, Some(0))?;
        self.begin(start, players)
    }

    /// Start the battle for a seed, and let the bots play until a person has to decide.
    ///
    /// In one version of the game, the same seed always gives the same map, units and dice.
    ///
    /// # Errors
    ///
    /// The same as for [`start_random`](Self::start_random).
    pub fn start(&mut self, seed: Seed, players: Players) -> Result<Opened, Problem> {
        let setup = catch(move || new_battle(seed)).map_err(start_crashed)?;
        self.start_from(setup.map_err(start_failed)?, players)
    }

    /// Start a battle from its setup, and let the bots play until a person has to decide.
    ///
    /// This is for a map or units that do not come from the map generator, as in a test.
    ///
    /// # Errors
    ///
    /// - [`ProblemKind::Mistake`]: A team has no player, or the setup cannot start a battle, for
    ///   example because two units stand on the same tile. `detail` says what is wrong with it.
    /// - [`ProblemKind::Crash`]: There is a mistake in the game.
    pub fn start_from(&mut self, setup: BattleSetup, players: Players) -> Result<Opened, Problem> {
        let started = catch(move || {
            let (battle, start) = Battle::new(setup).map_err(|error| {
                let message = "This battle cannot start, because its setup makes no sense.";
                Problem::new(ProblemKind::Mistake, message).with_detail(error)
            })?;
            let mut progress = Progress::default();
            progress.add(start).map_err(start_failed)?;
            Ok((battle, progress))
        });
        // Two things can go wrong, so there are two `?`. The first is for a panic that `catch`
        // caught, and the second for a setup that makes no sense.
        self.begin(started.map_err(start_crashed)??, players)
    }

    fn begin(&mut self, started: (Battle, Progress), players: Players) -> Result<Opened, Problem> {
        check_players(&started.0, &players)?;
        let id = Uuid::new_v4();
        let folder = self.folder_of(id);
        // If this does not work, neither do the save and the log, and both say so.
        fs::create_dir_all(&folder).unwrap_or_default();
        let mut open = OpenBattle::new(id, folder, players, started, &self.build);
        let failed = |stop| problem_with(stop, START_FAILED);
        // This save is from before the bots play. If one of them crashes the sim engine, the start
        // of the battle is still there.
        open.save().map_err(failed)?;
        let before = open.ask(|battle| battle.orders().len()).map_err(failed)?;
        open.let_bots_play().map_err(failed)?;
        if open.ask(|battle| battle.orders().len()).map_err(failed)? > before {
            open.save().map_err(failed)?;
        }
        self.take_in(id, open, START_FAILED)
    }

    /// Load the save of a battle, and let the bots play until a person has to decide.
    ///
    /// - `players` says who plays from now on. That can be somebody else than before.
    /// - `orders` is `None` to go on where the save ends. With a number, the battle goes back to where
    ///   it was after that many orders, those of all teams counted together. 0 is its beginning.
    ///
    /// Loading does not change the save. After going back, it keeps the later orders until a person
    /// gives the next one, and then they are gone. Only when bots play every team, the end of the
    /// battle is saved right here, because no order of a person ever would.
    ///
    /// A battle that is open already is replaced. If loading does not work, it stays as it is.
    ///
    /// # Errors
    ///
    /// - [`ProblemKind::Missing`]: There is no such save, or it has fewer orders than `orders`.
    /// - [`ProblemKind::Disk`]: The file is there and cannot be read.
    /// - [`ProblemKind::File`], [`Format`](ProblemKind::Format), [`Setup`](ProblemKind::Setup),
    ///   [`Replay`](ProblemKind::Replay) and [`ReplayChecksum`](ProblemKind::ReplayChecksum): One of
    ///   the five questions about a save has the wrong answer.
    /// - [`ProblemKind::Mistake`]: A team has no player.
    /// - [`ProblemKind::Crash`]: There is a mistake in the game.
    pub fn load(
        &mut self,
        id: Uuid,
        players: Players,
        orders: Option<usize>,
    ) -> Result<Opened, Problem> {
        let loaded = self.replay_save(id, orders)?;
        check_players(&loaded.0, &players)?;
        let has_person = players.values().any(|&player| player == Player::Person);
        let mut open = OpenBattle::new(id, self.folder_of(id), players, loaded, &self.build);
        let failed = |stop| problem_with(stop, PLAYING_ON_FAILED);
        let before = open.ask(|battle| battle.orders().len()).map_err(failed)?;
        open.let_bots_play().map_err(failed)?;
        let after = open.ask(|battle| battle.orders().len()).map_err(failed)?;
        if !has_person && after > before {
            open.save().map_err(failed)?;
        }
        self.take_in(id, open, PLAYING_ON_FAILED)
    }

    fn take_in(
        &mut self,
        id: Uuid,
        mut open: OpenBattle,
        failure: &str,
    ) -> Result<Opened, Problem> {
        let is_over = open.ask(|battle| battle.is_over());
        let opened = Opened {
            battle_id: id,
            is_over: is_over.map_err(|stop| problem_with(stop, failure))?,
            notices: open.take_notices(),
        };
        self.open.insert(id, open);
        Ok(opened)
    }

    /// Carry out an order of a person, let the bots play until a person has to decide, and save the
    /// battle.
    ///
    /// `team` is the team that the person plays. The answer has everything that this team learned
    /// from the order and from what the bots did after it. If the save cannot be written, the battle
    /// goes on, and `notices` says so.
    ///
    /// # Errors
    ///
    /// - [`ProblemKind::Refused`]: The rules do not allow this order now, or it is not the turn of
    ///   this team. Nothing has changed, and `message` says why.
    /// - [`ProblemKind::NotOpen`]: The battle has to be loaded first.
    /// - [`ProblemKind::Mistake`]: No person plays this team.
    /// - [`ProblemKind::Crash`]: There is a mistake in the game, and the battle is closed. The save
    ///   still has everything before this order, unless `message` says that it could not be written.
    ///   After loading it, the battle can go on.
    pub fn order(&mut self, id: Uuid, team: TeamId, order: Order) -> Result<TeamUpdate, Problem> {
        let open = self.find(id, team)?;
        // What the team learns from here on is the answer, also what it learns while the bots play.
        let known = open.known_to(team);
        let given = open.give(team, order, None);
        let done = given
            .and_then(|()| open.let_bots_play())
            .and_then(|()| open.save());
        done.map_err(|stop| {
            let message = if open.is_saved() {
                ORDER_FAILED
            } else {
                ORDER_FAILED_UNSAVED
            };
            problem_with(stop, message)
        })?;
        self.update(id, team, known)
    }

    /// Return what a team knows and can do now. This changes nothing in the battle.
    ///
    /// `known` is how many events the caller has already, and those are left out. With 0, the answer
    /// has all of them, which is what a game needs after starting or loading a battle.
    ///
    /// # Errors
    ///
    /// - [`ProblemKind::NotOpen`]: The battle has to be loaded first.
    /// - [`ProblemKind::Mistake`]: No person plays this team.
    /// - [`ProblemKind::Crash`]: There is a mistake in the game, and the battle is closed.
    pub fn update(&mut self, id: Uuid, team: TeamId, known: usize) -> Result<TeamUpdate, Problem> {
        let open = self.find(id, team)?;
        let asked = open.ask(move |battle| {
            // The sim engine answers for the team that moves. When that is another team, its
            // choices are none of this team's business.
            let is_moving = battle.team_moving() == team;
            let choices = if is_moving {
                battle.choices()
            } else {
                Vec::new()
            };
            (choices, battle.is_over())
        });
        let (choices, is_over) = asked.map_err(|stop| problem_with(stop, PLAYING_ON_FAILED))?;
        Ok(TeamUpdate {
            battle_id: id,
            events: open.learned_since(team, known),
            known: open.known_to(team),
            choices,
            is_over,
            notices: open.take_notices(),
        })
    }

    /// Work out what a grenade would do, as far as the team that throws it knows. Nobody throws it.
    ///
    /// - `unit` is the ID of the unit that would throw its next grenade.
    /// - `at` is the tile where it would explode.
    ///
    /// Somebody whom the team does not see is not in the answer, and would be hurt all the same.
    ///
    /// # Errors
    ///
    /// [`ProblemKind::Refused`] when the throw is not allowed right now, and otherwise the same as
    /// for [`update`](Self::update).
    pub fn preview(
        &mut self,
        id: Uuid,
        team: TeamId,
        unit: u32,
        at: Position,
    ) -> Result<Blast, Problem> {
        let open = self.find(id, team)?;
        let asked = open.ask(move |battle| {
            if battle.team_moving() != team {
                return Err("It is not the turn of this team.".to_owned());
            }
            battle.preview(unit, at).map_err(|error| error.to_string())
        });
        asked
            .and_then(|answer| answer.map_err(Stop::Refused))
            .map_err(|stop| problem_with(stop, PLAYING_ON_FAILED))
    }

    /// Close a battle that nobody plays any more. Its save and its log stay, so it can be loaded
    /// again. If it is not open, nothing happens.
    pub fn close(&mut self, id: Uuid) {
        self.open.remove(&id);
    }

    /// List every save, the newest first. Those whose label cannot be read come last.
    ///
    /// This reads only the first two lines of each file, so it is quick, and a save in the list can
    /// still turn out to be damaged.
    ///
    /// # Errors
    ///
    /// [`ProblemKind::Disk`] when the folder cannot be read. One that does not exist has no saves.
    pub fn saves(&self) -> Result<Vec<ListedSave>, Problem> {
        let entries = match fs::read_dir(&self.folder) {
            Ok(entries) => entries,
            Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(Vec::new()),
            Err(error) => return Err(cannot_read(&error)),
        };
        let mut saves: Vec<ListedSave> = entries
            .filter_map(|entry| battle_in(&entry.ok()?.path()))
            .map(|id| self.describe(id))
            .collect();
        let time = |save: &ListedSave| save.label.map(|label| label.saved_at);
        // A `None` is less than every time. `Reverse` puts the newest first, and `None` last.
        saves.sort_by_key(|save| (Reverse(time(save)), save.battle_id));
        Ok(saves)
    }

    fn describe(&self, battle_id: Uuid) -> ListedSave {
        let start = File::open(self.folder_of(battle_id).join(SAVE))
            .and_then(|file| read_start(BufReader::new(file)));
        let (label, problem) = start.unwrap_or_else(|error| (None, Some(cannot_read(&error))));
        // Somebody may have copied or renamed a folder. Then the label is about another battle, and
        // is not shown.
        let wrong = label.and_then(|label| check_id(battle_id, &label).err());
        ListedSave {
            battle_id,
            label: label.filter(|_| wrong.is_none()),
            problem: problem.or(wrong),
        }
    }

    /// Find out whether a save can be loaded, and compare it with its log. This changes nothing.
    ///
    /// It asks the five questions that [`ProblemKind`] begins with, so it takes as long as loading.
    ///
    /// # Errors
    ///
    /// What is wrong with the save. The kinds are those of [`load`](Self::load), apart from
    /// `Mistake`.
    pub fn check(&self, id: Uuid) -> Result<CheckedSave, Problem> {
        let bytes = self.read(id)?;
        let save = check_file(&bytes)?;
        check_id(id, &save.label)?;
        let (battle, _) = replay(&save, None).map_err(|failure| failure.problem)?;
        let log = fs::read(self.folder_of(id).join(LOG));
        let log = log.map_or(Ok(Belonging::CannotTell), |log| {
            do_they_belong(&bytes, &log)
        });
        Ok(CheckedSave {
            label: save.label,
            orders: battle.orders().len(),
            log: log?,
        })
    }

    /// Return the folder of a battle, which has `save.jsonl` and `log.jsonl`. It may not exist.
    #[must_use]
    pub fn folder_of(&self, id: Uuid) -> PathBuf {
        self.folder.join(id.to_string())
    }

    fn find(&mut self, id: Uuid, team: TeamId) -> Result<&mut OpenBattle, Problem> {
        let open = self.open.get_mut(&id).ok_or_else(not_open)?;
        if open.is_for_person(team) {
            Ok(open)
        } else {
            let message = "No person plays this team.";
            Err(Problem::new(ProblemKind::Mistake, message))
        }
    }

    fn read(&self, id: Uuid) -> Result<Vec<u8>, Problem> {
        fs::read(self.folder_of(id).join(SAVE)).map_err(|error| cannot_read(&error))
    }

    fn replay_save(&self, id: Uuid, orders: Option<usize>) -> Result<(Battle, Progress), Problem> {
        let load = || -> Result<_, Failure> {
            let bytes = self.read(id)?;
            let save = check_file(&bytes)?;
            check_id(id, &save.label)?;
            replay(&save, orders)
        };
        load().map_err(|failure| self.log_failure(id, failure))
    }

    /// Write down why a save did not load, and return what to tell the caller.
    fn log_failure(&self, id: Uuid, Failure { problem, location }: Failure) -> Problem {
        let detail = problem.detail.as_deref().unwrap_or_default();
        let entry = Entry::Failed {
            at: now(),
            message: format!("{} {detail}", problem.message)
                .trim_end()
                .to_owned(),
            location,
        };
        add_to_existing(&self.folder_of(id).join(LOG), &entry);
        problem
    }
}

/// Return the battle that a folder belongs to, or `None` when it is no folder of a battle.
///
/// `try_parse` also accepts an ID in capitals or without its hyphens. Nobody would find such a
/// folder again, because `folder_of` writes the ID in only one way. So the name has to be written
/// like that.
fn battle_in(folder: &Path) -> Option<Uuid> {
    let name = folder.file_name()?.to_str()?;
    let id = Uuid::try_parse(name).ok()?;
    (id.to_string() == name).then_some(id)
}

fn check_id(id: Uuid, label: &Label) -> Result<(), Problem> {
    if label.battle_id == id {
        Ok(())
    } else {
        Err(damaged("It is in the folder of another battle."))
    }
}

fn check_players(battle: &Battle, players: &Players) -> Result<(), Problem> {
    if battle.teams().iter().all(|team| players.contains_key(team)) {
        Ok(())
    } else {
        let message = "A team has no player.";
        Err(Problem::new(ProblemKind::Mistake, message))
    }
}

fn cannot_read(error: &io::Error) -> Problem {
    if error.kind() == io::ErrorKind::NotFound {
        Problem::new(ProblemKind::Missing, "There is no save of this battle.")
    } else {
        Problem::new(ProblemKind::Disk, "The save cannot be read.").with_detail(error)
    }
}

fn not_open() -> Problem {
    let message = "This battle is not open. Load it first.";
    Problem::new(ProblemKind::NotOpen, message)
}

fn start_failed<Detail>(detail: Detail) -> Problem
where
    Detail: ToString,
{
    Problem::new(ProblemKind::Crash, START_FAILED).with_detail(detail)
}

/// Nothing is on the disk yet when a battle cannot start, so there is no log for the location.
fn start_crashed(crash: Crash) -> Problem {
    start_failed(crash.message)
}

/// Say in words for the player what went wrong. `crash_message` is for a crash, and depends on what
/// the player was doing.
fn problem_with(stop: Stop, crash_message: &str) -> Problem {
    match stop {
        Stop::Refused(why) => Problem::new(ProblemKind::Refused, why),
        Stop::Crashed(crash) => {
            Problem::new(ProblemKind::Crash, crash_message).with_detail(crash.message)
        }
        Stop::Gone => not_open(),
    }
}

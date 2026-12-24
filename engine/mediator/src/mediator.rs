//! Whoever wants something from the sim engine asks the `SimMediator`.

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
use crate::replay::{Progress, replay};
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

/// A battle that was just started or loaded. Ask for an update to see what a team knows.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Opened {
    pub battle_id: Uuid,
    pub is_over: bool,
    /// What the player has to know apart from the battle, such as a disk that is full.
    pub notices: Vec<String>,
}

/// What a team has learned, and what it can do next. It holds nothing that the team does not know.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct TeamUpdate {
    pub battle_id: Uuid,
    pub events: Vec<Event>,
    /// How many events the team has learned since the start of the battle, these included.
    pub known: usize,
    /// What each unit can do now. It is empty while another team moves and when the battle is over.
    pub choices: Vec<UnitChoices>,
    pub is_over: bool,
    /// What the player has to know apart from the battle, such as a disk that is full.
    pub notices: Vec<String>,
}

/// One line in the list of saves.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct ListedSave {
    pub battle_id: Uuid,
    /// What the save says about itself. Only loading it shows whether that is true.
    pub label: Option<Label>,
    /// Why it cannot be loaded, as far as its first two lines show.
    pub problem: Option<Problem>,
}

/// What a save that can be loaded holds.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub struct CheckedSave {
    pub label: Label,
    pub orders: usize,
    /// Whether the log of the battle belongs to it. Without a log, nobody can tell.
    pub log: Belonging,
}

/// Runs the turns of every battle, and looks after the saves and the logs.
///
/// Each battle has a folder with its save and its log, named after its ID. Everything that she gives
/// out is plain data, and what a team gets never holds more than that team knows.
///
/// She does one thing at a time. Whoever has several threads needs a lock around her.
#[derive(Debug)]
#[expect(
    clippy::module_name_repetitions,
    reason = "This is her name everywhere"
)]
pub struct SimMediator {
    folder: PathBuf,
    build: String,
    open: HashMap<Uuid, OpenBattle>,
}

impl SimMediator {
    /// Look after the battles in a folder, which does not have to exist yet.
    ///
    /// `build` is what the logs call this build of the game.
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

    /// Start a battle with a random seed, and play until a person has to decide.
    ///
    /// Nobody is told the seed, because whoever knows it knows everything that will happen.
    ///
    /// # Errors
    ///
    /// Returns an error when a team has no player, or when there is a mistake in the game.
    pub fn start_random(&mut self, players: Players) -> Result<Opened, Problem> {
        let mut bytes = [0; 32];
        getrandom::fill(&mut bytes).map_err(start_failed)?;
        self.start(bytes.into(), players)
    }

    /// Start the battle of a save again from its beginning, as a new battle with an ID of its own.
    ///
    /// The save stays as it is.
    ///
    /// # Errors
    ///
    /// Returns an error when the save cannot be loaded, or when a team has no player.
    pub fn start_again(&mut self, id: Uuid, players: Players) -> Result<Opened, Problem> {
        let start = self.replay_save(id, Some(0))?;
        self.begin(start, players)
    }

    /// Start the battle for a seed, and play until a person has to decide.
    ///
    /// # Errors
    ///
    /// Returns an error when a team has no player, or when there is a mistake in the game.
    pub fn start(&mut self, seed: Seed, players: Players) -> Result<Opened, Problem> {
        let setup = catch(move || new_battle(seed)).map_err(start_failed)?;
        self.start_from(setup.map_err(start_failed)?, players)
    }

    /// Start a battle from its setup, and play until a person has to decide.
    ///
    /// # Errors
    ///
    /// Returns an error when the setup makes no sense, when a team has no player, or when there is a
    /// mistake in the game.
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
        self.begin(started.map_err(start_failed)??, players)
    }

    /// Give a new battle its ID, its folder and its first save.
    fn begin(&mut self, started: (Battle, Progress), players: Players) -> Result<Opened, Problem> {
        check_players(&started.0, &players)?;
        let id = Uuid::new_v4();
        let folder = self.folder_of(id);
        // If this does not work, neither do the save and the log, and both say so.
        fs::create_dir_all(&folder).unwrap_or_default();
        let mut open = OpenBattle::new(id, folder, players, started, &self.build);
        let failed = |stop| problem_with(stop, START_FAILED);
        open.save().map_err(failed)?;
        let before = open.ask(|battle| battle.orders().len()).map_err(failed)?;
        open.let_bots_play().map_err(failed)?;
        if open.ask(|battle| battle.orders().len()).map_err(failed)? > before {
            open.save().map_err(failed)?;
        }
        self.take_in(id, open, START_FAILED)
    }

    /// Load the save of a battle, and play until a person has to decide.
    ///
    /// With a number of orders, the battle goes back to where it was after that many. The save keeps
    /// all of its orders until the next order of a person. Only when bots play every team, the end of
    /// the battle is saved here, because no order of a person ever would.
    ///
    /// If this does not work, a battle that is open already stays as it is.
    ///
    /// # Errors
    ///
    /// Returns what is wrong with the save, and what is to blame for that.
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

    /// Carry out an order of a person, let the bots move and save the battle.
    ///
    /// It returns everything that the team learned from that.
    ///
    /// # Errors
    ///
    /// Returns why the order is not allowed, and then nothing has changed. After a crash, the battle
    /// takes no more orders until somebody loads it again.
    pub fn order(&mut self, id: Uuid, team: TeamId, order: Order) -> Result<TeamUpdate, Problem> {
        let open = self.find(id, team)?;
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

    /// Return what a team knows and can do now, without the first `known` events.
    ///
    /// # Errors
    ///
    /// Returns an error when the battle is not open or no person plays the team.
    pub fn update(&mut self, id: Uuid, team: TeamId, known: usize) -> Result<TeamUpdate, Problem> {
        let open = self.find(id, team)?;
        let asked = open.ask(move |battle| {
            // The sim engine answers this for whoever moves, and that can be another team.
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

    /// Work out what a grenade would do, as far as the team that throws it knows.
    ///
    /// # Errors
    ///
    /// Returns why the throw is not allowed right now.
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

    /// Forget a battle that nobody plays any more. Its save and its log stay.
    pub fn close(&mut self, id: Uuid) {
        self.open.remove(&id);
    }

    /// List every save, the newest first. Those that nobody can read come last.
    ///
    /// # Errors
    ///
    /// Returns an error when the folder cannot be read. One that does not exist has no saves.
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
        saves.sort_by_key(|save| (Reverse(time(save)), save.battle_id));
        Ok(saves)
    }

    fn describe(&self, battle_id: Uuid) -> ListedSave {
        let start = File::open(self.folder_of(battle_id).join(SAVE))
            .and_then(|file| read_start(BufReader::new(file)));
        let (label, problem) = start.unwrap_or_else(|error| (None, Some(cannot_read(&error))));
        let wrong = label.and_then(|label| check_id(battle_id, &label).err());
        ListedSave {
            battle_id,
            label: label.filter(|_| wrong.is_none()),
            problem: problem.or(wrong),
        }
    }

    /// Ask the five questions about a save without playing on, and compare it with its log.
    ///
    /// # Errors
    ///
    /// Returns what is wrong with the save, and what is to blame for that.
    pub fn check(&self, id: Uuid) -> Result<CheckedSave, Problem> {
        let bytes = self.read(id)?;
        let save = check_file(&bytes)?;
        check_id(id, &save.label)?;
        let (battle, _) = replay(&save, None)?;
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

    /// Return where the save and the log of a battle are.
    #[must_use]
    pub fn folder_of(&self, id: Uuid) -> PathBuf {
        self.folder.join(id.to_string())
    }

    /// Find an open battle for a team that a person plays.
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

    /// Return the battle of a save as it was after some of its orders, or after all of them.
    fn replay_save(&self, id: Uuid, orders: Option<usize>) -> Result<(Battle, Progress), Problem> {
        let loaded = self.read(id).and_then(|bytes| {
            let save = check_file(&bytes)?;
            check_id(id, &save.label)?;
            replay(&save, orders)
        });
        loaded.inspect_err(|problem| self.log_failure(id, problem))
    }

    fn log_failure(&self, id: Uuid, problem: &Problem) {
        let detail = problem.detail.as_deref().unwrap_or_default();
        let entry = Entry::Failed {
            at: now(),
            message: format!("{} {detail}", problem.message)
                .trim_end()
                .to_owned(),
        };
        add_to_existing(&self.folder_of(id).join(LOG), &entry);
    }
}

/// Return the battle that a folder belongs to, if it is one of ours.
fn battle_in(folder: &Path) -> Option<Uuid> {
    let name = folder.file_name()?.to_str()?;
    let id = Uuid::try_parse(name).ok()?;
    (id.to_string() == name).then_some(id)
}

/// Refuse a save that somebody has put into the folder of another battle.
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

/// Say why a battle does not go on. A crash gets the message that fits to what the player did.
fn problem_with(stop: Stop, crash_message: &str) -> Problem {
    match stop {
        Stop::Refused(why) => Problem::new(ProblemKind::Refused, why),
        Stop::Crashed(Crash(detail)) => {
            Problem::new(ProblemKind::Crash, crash_message).with_detail(detail)
        }
        Stop::Gone => not_open(),
    }
}

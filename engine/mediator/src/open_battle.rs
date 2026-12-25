//! The battle that is being played: its players, its orders, its save and its log. And the
//! [`Candidate`] that it was just before.

use std::fs::{self, File};
use std::io::{self, Write as _};
use std::panic::UnwindSafe;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

use uuid::Uuid;
use xpired_engine::battle::Battle;
use xpired_engine::bots::next_order;
use xpired_engine::events::{Event, Order, TeamId};

use crate::crash::{Crash, catch};
use crate::log::{Entry, Log};
use crate::players::{Player, Players};
use crate::replay::Progress;
use crate::save_file::{Label, write};

pub(crate) const SAVE: &str = "save.jsonl";
pub(crate) const LOG: &str = "log.jsonl";
const UNFINISHED_SAVE: &str = "save.tmp";

/// Why something did not work.
#[derive(Debug)]
pub(crate) enum Stop {
    /// The rules do not allow it. Nothing has changed.
    Refused(String),
    /// There is a mistake in the game. The battle can take no more questions, and whoever gets this
    /// MUST close it.
    Crashed(Crash),
}

/// A battle that is about to start, or one from a save that is being loaded.
///
/// Nobody knows yet whether it will be played. So nothing can happen to it, and it leaves no trace on
/// the disk: it takes no orders, lets no bot play, and writes no save and no log. Only
/// [`OpenBattle::new`] can do something with it, and makes the open battle out of it.
///
/// So this does not compile, because a candidate has no such method:
///
/// ```compile_fail,E0599
/// # #![allow(dead_code)]
/// # #[path = "checksum.rs"] mod checksum;
/// # #[path = "crash.rs"] mod crash;
/// # #[path = "log.rs"] mod log;
/// # #[path = "../src/open_battle.rs"] mod open_battle;
/// # #[path = "players.rs"] mod players;
/// # #[path = "problem.rs"] mod problem;
/// # #[path = "replay.rs"] mod replay;
/// # #[path = "save_file.rs"] mod save_file;
/// # use open_battle::Candidate;
/// # fn main() {}
/// fn play(mut candidate: Candidate) {
///     candidate.let_bots_play();
/// }
/// ```
///
/// Going around that to the battle inside of it does not compile either, because `battle` is private:
///
/// ```compile_fail,E0616
/// # #![allow(dead_code)]
/// # #[path = "checksum.rs"] mod checksum;
/// # #[path = "crash.rs"] mod crash;
/// # #[path = "log.rs"] mod log;
/// # #[path = "../src/open_battle.rs"] mod open_battle;
/// # #[path = "players.rs"] mod players;
/// # #[path = "problem.rs"] mod problem;
/// # #[path = "replay.rs"] mod replay;
/// # #[path = "save_file.rs"] mod save_file;
/// # use open_battle::Candidate;
/// # fn main() {}
/// fn end_turn(mut candidate: Candidate) {
///     candidate.battle.submit(xpired_engine::events::Order::EndTurn {});
/// }
/// ```
///
/// This only looks, and it does compile:
///
/// ```
/// # #![allow(dead_code)]
/// # #[path = "checksum.rs"] mod checksum;
/// # #[path = "crash.rs"] mod crash;
/// # #[path = "log.rs"] mod log;
/// # #[path = "../src/open_battle.rs"] mod open_battle;
/// # #[path = "players.rs"] mod players;
/// # #[path = "problem.rs"] mod problem;
/// # #[path = "replay.rs"] mod replay;
/// # #[path = "save_file.rs"] mod save_file;
/// # use open_battle::Candidate;
/// # fn main() {}
/// fn look(candidate: Candidate) -> usize {
///     candidate.orders()
/// }
/// ```
// An example is a program of its own, and could not import anything private. So lines that the
// documentation hides compile these files once more, as a part of the example. For the compiler, that
// program is in this file, and a file cannot be a part of itself. The detour through `../src` hides
// that they are the same.
//
// The fields MUST stay private to this file. Otherwise, `mediator.rs` could give the battle an order.
#[derive(Debug)]
pub(crate) struct Candidate {
    battle: Battle,
    progress: Progress,
}

impl Candidate {
    pub(crate) const fn new(battle: Battle, progress: Progress) -> Self {
        Self { battle, progress }
    }

    /// Return how many orders it has so far, those of all teams together.
    pub(crate) fn orders(&self) -> usize {
        self.battle.orders().len()
    }

    pub(crate) fn has_player_for_every_team(&self, players: &Players) -> bool {
        let teams = self.battle.teams();
        teams.iter().all(|team| players.contains_key(team))
    }
}

/// The battle in the one slot that the `SimMediator` has.
#[derive(Debug)]
pub(crate) struct OpenBattle {
    id: Uuid,
    folder: PathBuf,
    players: Players,
    /// Is `None` while `ask` works, because that has the battle then, and after a panic.
    battle: Option<Battle>,
    progress: Progress,
    log: Log,
    /// Why the last try to save it did not work. Is `None` when it did.
    not_saved: Option<String>,
    notices: Vec<String>,
}

impl OpenBattle {
    /// From here on, the battle can do everything. Its folder is made if it has none yet.
    pub(crate) fn new(
        id: Uuid,
        folder: PathBuf,
        players: Players,
        Candidate { battle, progress }: Candidate,
        build: &str,
    ) -> Self {
        // If this does not work, neither do the save and the log, and both say so.
        fs::create_dir_all(&folder).unwrap_or_default();
        let mut log = Log::open(&folder.join(LOG), id, &battle);
        log.write(&Entry::Opened {
            at: now(),
            build: build.to_owned(),
            orders: battle.orders().len(),
        });
        Self {
            id,
            folder,
            players,
            battle: Some(battle),
            progress,
            log,
            not_saved: None,
            notices: Vec::new(),
        }
    }

    pub(crate) const fn id(&self) -> Uuid {
        self.id
    }

    /// Write down that somebody asked for a battle with another ID.
    pub(crate) fn log_wrong_battle(&mut self, battle_id: Uuid) {
        let at = now();
        self.log.write(&Entry::WrongBattle { at, battle_id });
    }

    /// Let the sim engine do something with the battle, and lose the battle if it panics.
    ///
    /// The battle is moved out of `self` and back in, because `catch` accepts only work that owns
    /// what it changes. So the closure gets the battle itself, and returns it together with the
    /// answer. After a panic it returns nothing, and nobody can go on with a battle that is half
    /// changed: `self.battle` stays `None`. The last save is still there.
    ///
    /// This copies no map: moving a `Battle` leaves what is on the heap where it is.
    pub(crate) fn ask<Answer, Work>(&mut self, work: Work) -> Result<Answer, Stop>
    where
        Work: FnOnce(&mut Battle) -> Answer + UnwindSafe,
    {
        let taken = self.battle.take();
        #[expect(clippy::expect_used, reason = "Whoever gets a crash closes the battle")]
        let mut taken = taken.expect("Somebody goes on with a battle after a crash.");
        let asked = catch(move || {
            let answer = work(&mut taken);
            (taken, answer)
        });
        let (battle, answer) = asked.map_err(|crash| self.crashed(crash))?;
        self.battle = Some(battle);
        Ok(answer)
    }

    /// Write down why the battle cannot go on.
    fn crashed(&mut self, crash: Crash) -> Stop {
        self.log.write(&Entry::Crashed {
            at: now(),
            message: crash.message.clone(),
            location: crash.location.clone(),
        });
        Stop::Crashed(crash)
    }

    /// Give up the battle because of a mistake that did not panic.
    fn break_off(&mut self, message: String) -> Stop {
        self.crashed(Crash {
            message,
            location: None,
        })
    }

    pub(crate) fn give(
        &mut self,
        team: TeamId,
        order: Order,
        why: Option<String>,
    ) -> Result<(), Stop> {
        // The log gets the order before the sim engine does. If the order makes it panic, the log
        // still says which one it was.
        let number = self.ask(|battle| battle.orders().len())? + 1;
        self.log.write(&Entry::Order {
            number,
            team,
            order: order.clone(),
            why,
        });
        let result = self.ask(move |battle| {
            check_turn(battle, team)?;
            battle.submit(order).map_err(|error| error.to_string())
        })?;
        match result {
            Ok(outcome) => {
                let added = self.progress.add(outcome);
                let events = added.map_err(|error| self.break_off(error.to_string()))?;
                self.log.write(&Entry::Events { number, events });
                Ok(())
            }
            Err(refusal) => {
                self.log.write(&Entry::Refused {
                    number,
                    why: refusal.clone(),
                });
                Err(Stop::Refused(refusal))
            }
        }
    }

    /// Let bots give orders until it is the turn of a person, or the battle is over. Say whether
    /// there was any order.
    pub(crate) fn let_bots_play(&mut self) -> Result<bool, Stop> {
        let mut has_played = false;
        loop {
            // A copy, because the closure cannot borrow from `self` while `ask` changes `self`.
            let players = self.players.clone();
            let next = self.ask(move |battle| {
                let team = battle.team_moving();
                let temper = players.get(&team).and_then(|player| player.temper());
                let temper = temper.filter(|_| !battle.is_over())?;
                Some((team, next_order(&battle.view(team), &temper)))
            })?;
            let Some((team, (order, why))) = next else {
                return Ok(has_played);
            };
            self.give(team, order, Some(why))
                .map_err(|stop| match stop {
                    // An order of a person can be refused, and nothing is wrong. A bot chooses only
                    // from what is allowed, so here it is a mistake in the game.
                    Stop::Refused(refusal) => {
                        self.break_off(format!("A bot broke the rules. {refusal}"))
                    }
                    Stop::Crashed(_) => stop,
                })?;
            has_played = true;
        }
    }

    /// Save the battle. If the disk refuses, that is a notice for the player and no error, because
    /// the battle can go on.
    pub(crate) fn save(&mut self) -> Result<(), Stop> {
        let (battle_id, saved_at) = (self.id, now());
        let (winner, checksum) = (self.progress.winner(), self.progress.replay_checksum());
        let save = self.ask(move |battle| {
            let label = Label {
                battle_id,
                // When time has run out, the number of the turn is one higher than the limit.
                turn: battle.turn().min(battle.setup().max_turns),
                is_over: battle.is_over(),
                winner,
                saved_at,
            };
            write(label, battle.setup(), battle.orders(), checksum)
        })?;
        let save = save.map_err(io::Error::from);
        let written = save.and_then(|text| replace_save(&self.folder, &text));
        self.not_saved = written.err().map(|error| error.to_string());
        if let Some(error) = &self.not_saved {
            let message = format!("The battle could not be saved. {error}");
            self.log.write(&Entry::Failed {
                at: now(),
                message: message.clone(),
                location: None,
            });
            self.notices.push(message);
        }
        Ok(())
    }

    /// Leave the sim engine without dice, so that it panics as soon as it rolls. This plays the
    /// orders so far again without any, so it works only when none of them has rolled.
    #[cfg(test)]
    pub(crate) fn take_dice_away(&mut self) {
        let battle = self.battle.take();
        let again = battle.and_then(|battle| {
            let (mut again, _) = Battle::with_rolls(battle.setup().clone(), Vec::new()).ok()?;
            for order in battle.orders() {
                again.submit(order.clone()).ok()?;
            }
            Some(again)
        });
        self.battle = again;
    }

    /// Return why the last try to save the battle did not work, or `None` when it did.
    pub(crate) fn not_saved(&self) -> Option<&str> {
        self.not_saved.as_deref()
    }

    pub(crate) fn is_for_person(&self, team: TeamId) -> bool {
        self.players.get(&team) == Some(&Player::Person)
    }

    pub(crate) fn known_to(&self, team: TeamId) -> usize {
        self.progress.learned_by(team).len()
    }

    pub(crate) fn learned_by(&self, team: TeamId) -> &[Event] {
        self.progress.learned_by(team)
    }

    pub(crate) fn learned_since(&self, team: TeamId, known: usize) -> Vec<Event> {
        let learned = self.progress.learned_by(team);
        learned.get(known..).unwrap_or_default().to_vec()
    }

    pub(crate) fn take_notices(&mut self) -> Vec<String> {
        self.notices.extend(self.log.take_notice());
        self.notices.split_off(0)
    }
}

/// Refuse what a team wants to do while another one moves.
///
/// A battle that is over passes, whoever asks. The sim engine refuses everything then, and says why.
pub(crate) fn check_turn(battle: &Battle, team: TeamId) -> Result<(), String> {
    if battle.is_over() || battle.team_moving() == team {
        Ok(())
    } else {
        Err("It is not the turn of this team.".to_owned())
    }
}

/// Write a save so that there is a whole one at every moment, even if the program or the computer
/// stops in the middle.
///
/// Writing over the old file would leave half a save then. So the new one goes into a file beside
/// it, and `rename` puts that in the place of the old one in a single step.
fn replace_save(folder: &Path, text: &str) -> io::Result<()> {
    fs::create_dir_all(folder)?;
    let unfinished = folder.join(UNFINISHED_SAVE);
    let mut file = File::create(&unfinished)?;
    file.write_all(text.as_bytes())?;
    // The system keeps what is written in memory for a while. `sync_all` waits until it is on the
    // disk. Otherwise, the new name could get there before the text does.
    file.sync_all()?;
    drop(file);
    fs::rename(unfinished, folder.join(SAVE))
}

/// Return the time in milliseconds since the start of 1970, in UTC.
pub(crate) fn now() -> i64 {
    let since = SystemTime::now().duration_since(UNIX_EPOCH);
    since.map_or(0, |time| i64::try_from(time.as_millis()).unwrap_or(0))
}

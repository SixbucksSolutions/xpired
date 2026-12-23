//! One battle that is being played: its players, its orders, its save and its log.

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

/// Why a battle does not go on as somebody wanted.
#[derive(Debug)]
pub(crate) enum Stop {
    /// The rules do not allow the order. Nothing has changed.
    Refused(String),
    /// The battle was thrown away just now.
    Crashed(Crash),
    /// The battle was thrown away before.
    Gone,
}

#[derive(Debug)]
pub(crate) struct OpenBattle {
    id: Uuid,
    folder: PathBuf,
    players: Players,
    /// Is gone after a crash.
    battle: Option<Battle>,
    progress: Progress,
    log: Log,
    /// Whether the last try to save the battle worked.
    is_saved: bool,
    notices: Vec<String>,
}

impl OpenBattle {
    /// Take over a battle that was just started or loaded.
    pub(crate) fn new(
        id: Uuid,
        folder: PathBuf,
        players: Players,
        (battle, progress): (Battle, Progress),
        build: &str,
    ) -> Self {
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
            is_saved: true,
            notices: Vec::new(),
        }
    }

    /// Ask the sim engine for something. If it panics, the battle is gone.
    pub(crate) fn ask<Answer, Work>(&mut self, work: Work) -> Result<Answer, Stop>
    where
        Work: FnOnce(&mut Battle) -> Answer + UnwindSafe,
    {
        let mut taken = self.battle.take().ok_or(Stop::Gone)?;
        let asked = catch(move || {
            let answer = work(&mut taken);
            (taken, answer)
        });
        let (battle, answer) = asked.map_err(|crash| self.throw_away(crash))?;
        self.battle = Some(battle);
        Ok(answer)
    }

    fn throw_away(&mut self, crash: Crash) -> Stop {
        self.battle = None;
        self.log.write(&Entry::Crashed {
            at: now(),
            message: crash.0.clone(),
        });
        Stop::Crashed(crash)
    }

    /// Carry out an order of a team. The log has it before anything happens.
    pub(crate) fn give(
        &mut self,
        team: TeamId,
        order: Order,
        why: Option<String>,
    ) -> Result<(), Stop> {
        let number = self.ask(|battle| battle.orders().len())? + 1;
        self.log.write(&Entry::Order {
            number,
            team,
            order: order.clone(),
            why,
        });
        let result = self.ask(move |battle| {
            if !battle.is_over() && battle.team_moving() != team {
                return Err("It is not the turn of this team.".to_owned());
            }
            // The sim engine would refuse this too, but its answer says who is alive and their name.
            if let Order::Shoot { target, .. } = order
                && !battle.known(team).spotted().contains(&target)
            {
                return Err("Nobody on this team sees that target.".to_owned());
            }
            battle.submit(order).map_err(|error| error.to_string())
        })?;
        match result {
            Ok(outcome) => {
                let added = self.progress.add(outcome);
                let events = added.map_err(|error| self.throw_away(Crash(error.to_string())))?;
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

    /// Let the bots play until a person has to decide or the battle is over.
    pub(crate) fn let_bots_play(&mut self) -> Result<(), Stop> {
        loop {
            let players = self.players.clone();
            let next = self.ask(move |battle| {
                let team = battle.team_moving();
                let temper = players.get(&team).and_then(|player| player.temper());
                let temper = temper.filter(|_| !battle.is_over())?;
                Some((team, next_order(&battle.view(team), &temper)))
            })?;
            let Some((team, (order, why))) = next else {
                return Ok(());
            };
            self.give(team, order, Some(why))
                .map_err(|stop| match stop {
                    Stop::Refused(refusal) => {
                        self.throw_away(Crash(format!("A bot broke the rules. {refusal}")))
                    }
                    Stop::Crashed(_) | Stop::Gone => stop,
                })?;
        }
    }

    /// Save the battle. If that does not work, the player is told and can play on.
    pub(crate) fn save(&mut self) -> Result<(), Stop> {
        let (battle_id, saved_at) = (self.id, now());
        let (winner, checksum) = (self.progress.winner(), self.progress.replay_checksum());
        let save = self.ask(move |battle| {
            let label = Label {
                battle_id,
                // The number has moved on already when time has run out.
                turn: battle.turn().min(battle.setup().max_turns),
                is_over: battle.is_over(),
                winner,
                saved_at,
            };
            write(label, battle.setup(), battle.orders(), checksum)
        })?;
        let save = save.map_err(io::Error::from);
        let written = save.and_then(|text| replace_save(&self.folder, &text));
        self.is_saved = written.is_ok();
        if let Err(error) = written {
            let message = format!("The battle could not be saved. {error}");
            self.log.write(&Entry::Failed {
                at: now(),
                message: message.clone(),
            });
            self.notices.push(message);
        }
        Ok(())
    }

    /// Leave the sim engine without dice, so that it panics as soon as it needs one.
    ///
    /// This works only as long as no order has rolled any.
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

    /// Say whether the last try to save the battle worked.
    pub(crate) const fn is_saved(&self) -> bool {
        self.is_saved
    }

    /// Say whether a person gives the orders of a team.
    pub(crate) fn is_for_person(&self, team: TeamId) -> bool {
        self.players.get(&team) == Some(&Player::Person)
    }

    /// Return how many events a team learned since the start of the battle.
    pub(crate) fn known_to(&self, team: TeamId) -> usize {
        self.progress.learned_by(team).len()
    }

    /// Return what a team learned, without the first events that it has already.
    pub(crate) fn learned_since(&self, team: TeamId, known: usize) -> Vec<Event> {
        let learned = self.progress.learned_by(team);
        learned.get(known..).unwrap_or_default().to_vec()
    }

    /// Return what the player has to know apart from the battle, each only once.
    pub(crate) fn take_notices(&mut self) -> Vec<String> {
        self.notices.extend(self.log.take_notice());
        self.notices.split_off(0)
    }
}

/// Write a save beside the old one, and let it take the old one's place in one step.
///
/// A crash can then never leave half a save. The bytes are written as they are, so that no system
/// changes the ends of the lines.
fn replace_save(folder: &Path, text: &str) -> io::Result<()> {
    fs::create_dir_all(folder)?;
    let unfinished = folder.join(UNFINISHED_SAVE);
    let mut file = File::create(&unfinished)?;
    file.write_all(text.as_bytes())?;
    // Otherwise the new name could reach the disk before the text does.
    file.sync_all()?;
    drop(file);
    fs::rename(unfinished, folder.join(SAVE))
}

/// Return the time in milliseconds since the start of 1970, in UTC.
pub(crate) fn now() -> i64 {
    let since = SystemTime::now().duration_since(UNIX_EPOCH);
    since.map_or(0, |time| i64::try_from(time.as_millis()).unwrap_or(0))
}

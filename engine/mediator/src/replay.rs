//! Plays the battle of a save again, and keeps what came of a battle so far.
//!
//! `docs/adr/0006-old-saves-keep-working.md` says why a save has the orders, and not how the battle
//! stands.

use std::collections::BTreeMap;

use xpired_engine::battle::Battle;
use xpired_engine::events::{Event, Outcome, TeamId};

use crate::checksum::{Checksum, Hasher};
use crate::crash::{Crash, catch};
use crate::log::CodeLocation;
use crate::open_battle::Candidate;
use crate::problem::{Problem, ProblemKind};
use crate::save_file::{IntactSave, bad_order, bad_setup, json_line};

/// What came of a battle so far. The battle itself does not keep its events, so this does.
#[derive(Clone, Debug, Default)]
pub(crate) struct Progress {
    /// What each team learned since the start.
    learned: BTreeMap<TeamId, Vec<Event>>,
    /// Has seen every event, one in JSON on each line. The `replay_checksum` of a save comes from
    /// it.
    hasher: Hasher,
    winner: Option<TeamId>,
}

impl Progress {
    pub(crate) fn add(&mut self, outcome: Outcome) -> serde_json::Result<Vec<Event>> {
        for event in &outcome.events {
            let line = json_line(event)?;
            self.hasher.add(line.as_bytes());
            if let Event::BattleEnded { winner, .. } = event {
                self.winner = *winner;
            }
        }
        for (team, events) in outcome.learned {
            self.learned.entry(team).or_default().extend(events);
        }
        Ok(outcome.events)
    }

    pub(crate) fn learned_by(&self, team: TeamId) -> &[Event] {
        self.learned.get(&team).map_or(&[], Vec::as_slice)
    }

    pub(crate) fn replay_checksum(&self) -> Checksum {
        self.hasher.checksum()
    }

    pub(crate) const fn winner(&self) -> Option<TeamId> {
        self.winner
    }
}

/// Why a save cannot be loaded.
#[derive(Debug)]
pub(crate) struct Failure {
    /// What the caller gets.
    pub problem: Problem,
    /// Where the sim engine panicked, if it did. Only the log gets this.
    pub location: Option<CodeLocation>,
}

impl From<Problem> for Failure {
    fn from(problem: Problem) -> Self {
        Self {
            problem,
            location: None,
        }
    }
}

impl From<Crash> for Failure {
    fn from(crash: Crash) -> Self {
        let message = "The file of this save is intact, but the game hit a mistake of its own when \
                       it played the battle again.";
        Self {
            problem: Problem::new(ProblemKind::Crash, message).with_detail(crash.message),
            location: crash.location,
        }
    }
}

/// Play the battle of a save again. The answer is the battle as it was after the first `orders` of
/// its orders, or after all of them with `None`.
pub(crate) fn replay(save: &IntactSave<'_>, orders: Option<usize>) -> Result<Candidate, Failure> {
    // The first `?` is for a panic, and the second for a save that is not right.
    Ok(catch(|| replay_all(save, orders))??)
}

fn replay_all(save: &IntactSave<'_>, wanted: Option<usize>) -> Result<Candidate, Problem> {
    let (mut battle, start) = Battle::new(save.read_setup()?).map_err(bad_setup)?;
    let mut progress = Progress::default();
    progress.add(start).map_err(bad_setup)?;
    // All orders are played, also when only the first few are wanted. The checksum covers the whole
    // battle, so only its end shows whether these rules still give the same battle. What was wanted
    // is copied on the way there.
    let mut found = (wanted == Some(0)).then(|| Candidate::new(battle.clone(), progress.clone()));
    for (number, order) in (1..).zip(save.read_orders()) {
        let outcome = battle.submit(order?);
        let outcome = outcome.map_err(|error| bad_order(number, error))?;
        let added = progress.add(outcome);
        added.map_err(|error| bad_order(number, error))?;
        if wanted == Some(number) {
            found = Some(Candidate::new(battle.clone(), progress.clone()));
        }
    }
    if progress.replay_checksum() != save.replay_checksum {
        let message = "The file of this save is intact, but the battle comes out differently in \
                       this version of the game. That is a mistake in the game.";
        let detail = "The replay_checksum is not that of the events.";
        return Err(Problem::new(ProblemKind::ReplayChecksum, message).with_detail(detail));
    }
    if wanted.is_none() {
        return Ok(Candidate::new(battle, progress));
    }
    found.ok_or_else(|| {
        let message = format!("This save has only {} orders.", battle.orders().len());
        Problem::new(ProblemKind::Missing, message)
    })
}

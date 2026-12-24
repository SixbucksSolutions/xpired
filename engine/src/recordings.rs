//! Recordings of battles, as the sim engine in Python writes them: one event in JSON on each line.
//!
//! The first event holds the whole setup, and every order is recorded too, so a recording is enough
//! to run the battle again. `src/xpired/events.py` has the same types. Some events have something
//! in them that the ones here do not: the first one starts with the format, and each order comes with
//! the reason that a bot had for it.
//!
//! What a team learned can be written in the same way, to compare it with the sim engine in Python.
//! It also starts with the format, but nothing here can read it again.

use std::borrow::Cow;

use serde::de::Error as _;
use serde::{Deserialize, Deserializer, Serialize, Serializer};

use crate::events::{BattleSetup, Event, Order, Outcome, TeamBriefing, TeamId, UnitSetup};
use crate::map_data::MapData;
use crate::rules::Rules;
use crate::seed::Seed;

/// The version of the recordings that this sim engine writes, and the only one that it reads.
///
/// `docs/adr/0006-old-saves-keep-working.md` says what we promise about old battles, from version 1.0
/// of the game on.
pub const FORMAT: u32 = 15;

/// What it takes to run a recorded battle again.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Recording {
    pub setup: BattleSetup,
    pub orders: Vec<Order>,
    /// Why each of the orders was given, in the same order. Without a reason, the text is empty.
    pub reasons: Vec<String>,
}

/// What came of an order, and why it was given. For the start of a battle, that text is empty.
pub type Step = (Outcome, String);

/// An event as the sim engine in Python writes it.
#[derive(Clone, Debug)]
pub struct RecordedEvent<'event> {
    pub event: Cow<'event, Event>,
    /// Why somebody gave the order. This is left out when the event is not an order.
    pub why: &'event str,
}

/// The two events that hold more in a recording than in [`Event`]: the format, and why an order was
/// given. Everything else about them is the same.
#[derive(Deserialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
enum Longer {
    BattleStarted {
        /// This comes first in a recording, and fields are read in the order in which they stand
        /// there. So a recording in another format is refused for that, and not for some field that
        /// only the other format has.
        format: Format,
        seed: Seed,
        max_turns: u32,
        rules: Rules,
        map: Box<MapData>,
        units: Vec<UnitSetup>,
    },
    OrderGiven {
        side: TeamId,
        order: Order,
        why: String,
    },
}

/// Holds nothing, and can only be read from the right number. So whoever has read an event with a
/// format in it knows that it is ours.
struct Format;

impl<'de> Deserialize<'de> for Format {
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: Deserializer<'de>,
    {
        let format = u32::deserialize(deserializer)?;
        if format == FORMAT {
            Ok(Self)
        } else {
            let message = format!("This sim engine reads format {FORMAT}, not {format}.");
            Err(D::Error::custom(message))
        }
    }
}

impl From<Longer> for (Event, String) {
    fn from(longer: Longer) -> Self {
        match longer {
            Longer::BattleStarted {
                format: Format,
                seed,
                max_turns,
                rules,
                map,
                units,
            } => {
                let setup = BattleSetup {
                    seed,
                    max_turns,
                    rules,
                    map: *map,
                    units,
                };
                (setup.into(), String::new())
            }
            Longer::OrderGiven { side, order, why } => {
                (Event::OrderGiven { team: side, order }, why)
            }
        }
    }
}

impl Serialize for RecordedEvent<'_> {
    fn serialize<S>(&self, serializer: S) -> Result<S::Ok, S::Error>
    where
        S: Serializer,
    {
        // `flatten` puts the fields of the inner struct right beside the format, and not into an
        // object of their own.
        #[derive(Serialize)]
        #[serde(tag = "type", rename = "battle_started")]
        struct Setup<'event> {
            format: u32,
            #[serde(flatten)]
            setup: &'event BattleSetup,
        }
        #[derive(Serialize)]
        #[serde(tag = "type", rename = "team_briefed")]
        struct Briefing<'event> {
            format: u32,
            #[serde(flatten)]
            briefing: &'event TeamBriefing,
        }
        #[derive(Serialize)]
        #[serde(tag = "type", rename = "order_given")]
        struct Given<'event> {
            side: TeamId,
            order: &'event Order,
            why: &'event str,
        }
        if let Event::BattleStarted(setup) = self.event.as_ref() {
            let format = FORMAT;
            Setup { format, setup }.serialize(serializer)
        } else if let Event::TeamBriefed(briefing) = self.event.as_ref() {
            let format = FORMAT;
            Briefing { format, briefing }.serialize(serializer)
        } else if let Event::OrderGiven { team, order } = self.event.as_ref() {
            let (side, why) = (*team, self.why);
            Given { side, order, why }.serialize(serializer)
        } else {
            self.event.serialize(serializer)
        }
    }
}

/// Read the setup of a battle from its first event. Only
/// [`Battle::new`](crate::battle::Battle::new) finds out whether a battle can start with it.
///
/// # Errors
///
/// Returns an error when it is another event, has another format or does not have the right fields.
pub fn read_setup<'de, D>(deserializer: D) -> Result<BattleSetup, D::Error>
where
    D: Deserializer<'de>,
{
    match Longer::deserialize(deserializer)?.into() {
        (Event::BattleStarted(setup), _) => Ok(*setup),
        _ => Err(D::Error::custom("A battle starts with a setup.")),
    }
}

/// Read one line of a recording: the event, and why it was given if it is an order. Otherwise, that
/// text is empty.
///
/// # Errors
///
/// Returns an error when the line is no event of this format.
pub fn read_event(line: &str) -> serde_json::Result<(Event, String)> {
    // This reads only the type of the event, and skips the rest. That says which of the two enums
    // has to read the whole line.
    #[derive(Deserialize)]
    struct Kind<'line> {
        #[serde(rename = "type", borrow)]
        name: Cow<'line, str>,
    }
    let kind: Kind<'_> = serde_json::from_str(line)?;
    if ["battle_started", "order_given"].contains(&kind.name.as_ref()) {
        serde_json::from_str::<Longer>(line).map(Longer::into)
    } else {
        Ok((serde_json::from_str(line)?, String::new()))
    }
}

/// Read a recording, and return its setup and its orders. One with only a setup has no orders.
///
/// Every line has to be an event, but what happened is not returned.
/// [`Battle::replay`](crate::battle::Battle::replay) works it out again.
///
/// # Errors
///
/// Returns an error when a line is no event of this format, or when the first one is no setup.
pub fn read(recording: &str) -> serde_json::Result<Recording> {
    let mut lines = recording.lines().map(read_event);
    let Some((Event::BattleStarted(setup), _)) = lines.next().transpose()? else {
        let message = "A recording starts with a battle_started event.";
        return Err(serde_json::Error::custom(message));
    };
    let (mut orders, mut reasons) = (Vec::new(), Vec::new());
    for line in lines {
        if let (Event::OrderGiven { order, .. }, why) = line? {
            orders.push(order);
            reasons.push(why);
        }
    }
    Ok(Recording {
        setup: *setup,
        orders,
        reasons,
    })
}

/// Write an event as one line of a recording, with the end of the line. `why` is the reason for an
/// order, and is left out for every other event.
///
/// # Errors
///
/// Returns an error only when there is a mistake in the types of the events.
pub fn write_event(event: &Event, why: &str) -> serde_json::Result<String> {
    let event = Cow::Borrowed(event);
    let mut line = serde_json::to_string(&RecordedEvent { event, why })?;
    line.push('\n');
    Ok(line)
}

/// Write a recording. The first step has to be the start of the battle, and after it comes one for
/// each order.
///
/// # Errors
///
/// Returns an error only when there is a mistake in the types of the events.
pub fn write(steps: &[Step]) -> serde_json::Result<String> {
    let mut recording = String::new();
    for (outcome, why) in steps {
        for event in &outcome.events {
            recording.push_str(&write_event(event, why)?);
        }
    }
    Ok(recording)
}

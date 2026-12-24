//! The recordings of the Python sim engine, one event in JSON on each line.
//!
//! The first event holds the whole setup, and every order is recorded too, so a recording is enough
//! to run the battle again. `src/xpired/events.py` has the same types. Some events have something
//! in them that the ones here do not: the first one starts with the format, and each order comes with
//! the reason that a bot had for it.
//!
//! What a team learned can be written in the same way, to compare it with the Python sim engine. It
//! also starts with the format, and it is no recording that could be read again.

use std::borrow::Cow;

use serde::de::Error as _;
use serde::{Deserialize, Deserializer, Serialize, Serializer};

use crate::events::{BattleSetup, Event, Order, Outcome, TeamBriefing, TeamId, UnitSetup};
use crate::map_data::MapData;
use crate::rules::Rules;
use crate::seed::Seed;

/// The version of the recordings that this sim engine reads and writes.
pub const FORMAT: u32 = 15;

/// What it takes to run a recorded battle again.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Recording {
    pub setup: BattleSetup,
    pub orders: Vec<Order>,
    /// Why each of the orders was given.
    pub reasons: Vec<String>,
}

/// What came of an order, and why it was given. The start of a battle has no reason.
pub type Step = (Outcome, String);

/// An event as the Python sim engine writes it.
#[derive(Clone, Debug)]
pub struct RecordedEvent<'event> {
    pub event: Cow<'event, Event>,
    /// Why somebody gave the order, if the event is one.
    pub why: &'event str,
}

/// The two events that hold more than here.
#[derive(Deserialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
enum Longer {
    BattleStarted {
        /// Comes before the rest, so that nobody is told about a field that another format has.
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

/// The number of the format, which has to be the right one.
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

/// Read the setup of a battle from its first event.
///
/// # Errors
///
/// Returns an error when it is another event, has another format or makes no sense.
pub fn read_setup<'de, D>(deserializer: D) -> Result<BattleSetup, D::Error>
where
    D: Deserializer<'de>,
{
    match Longer::deserialize(deserializer)?.into() {
        (Event::BattleStarted(setup), _) => Ok(*setup),
        _ => Err(D::Error::custom("A battle starts with a setup.")),
    }
}

/// Read one line of a recording: the event, and why it was given if it is an order.
///
/// # Errors
///
/// Returns an error when the line is no event of this format.
pub fn read_event(line: &str) -> serde_json::Result<(Event, String)> {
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

/// Read a recording. One with only a setup is a battle that has yet to start.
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

/// Write an event as one line of a recording.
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

/// Write everything that happened from the start of a battle on.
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

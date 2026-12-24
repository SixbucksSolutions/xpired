//! What a new battle is made of: places, themes, what each letter means, the squads and the rules.
//!
//! All of this is drawn and written in Python. `uv run xpired data` writes it to
//! `engine/data/game.json`, which becomes a part of this library. A Python test fails when that
//! file is out of date.

use std::collections::BTreeMap;
use std::error::Error;
use std::fmt;
use std::sync::LazyLock;

use serde::Deserialize;

use crate::drawing::{Drawing, Way};
use crate::errors::BadMapError;
use crate::events::UnitSetup;
use crate::map_data::TerrainType;
use crate::rules::Rules;

/// Why there is no map or no battle, as a sentence. It is a mistake in the data of the game, or no
/// layout could be played.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GeneratorError(String);

impl GeneratorError {
    #[must_use]
    pub const fn new(message: String) -> Self {
        Self(message)
    }
}

impl fmt::Display for GeneratorError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl Error for GeneratorError {}

impl From<BadMapError> for GeneratorError {
    fn from(error: BadMapError) -> Self {
        Self(error.to_string())
    }
}

/// What a letter on a tile or on an edge stands for. `ObstacleData` explains the fields.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Kind {
    pub name: String,
    pub height: i32,
    pub hp: i32,
    pub toughness: i32,
    pub glass: bool,
    pub starts_open: Option<bool>,
    pub crossable: bool,
    pub cover: i32,
}

/// One floor of a building above the ground floor.
#[derive(Clone, Debug, Deserialize)]
// In JSON, a storey is a list of three drawings without names, because that is how Python writes a
// `NamedTuple`. `serde` reads those three, and `From` below gives them their names.
#[serde(from = "(Drawing, Drawing, Drawing)")]
pub struct Storey {
    /// What stands on it, with edges.
    pub marks: Drawing,
    /// The arrows of its stairs.
    pub relief: Drawing,
    /// What is above it.
    pub roof: Drawing,
}

impl From<(Drawing, Drawing, Drawing)> for Storey {
    fn from((marks, relief, roof): (Drawing, Drawing, Drawing)) -> Self {
        Self {
            marks,
            relief,
            roof,
        }
    }
}

impl Storey {
    #[must_use]
    pub fn turned(&self, way: Way) -> Self {
        Self {
            marks: self.marks.turned(way),
            relief: self.relief.turned_relief(way),
            roof: self.roof.turned(way),
        }
    }
}

/// A finished drawing of a building or a yard. `src/xpired/places/place.py` explains it.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Place {
    pub name: String,
    /// What is above each tile of the ground floor.
    pub roof: Drawing,
    /// What stands on the ground, with edges.
    pub rows: Drawing,
    pub ground: Drawing,
    pub relief: Drawing,
    pub upper: Vec<Storey>,
}

impl Place {
    #[must_use]
    pub fn turned(&self, way: Way) -> Self {
        Self {
            name: self.name.clone(),
            roof: self.roof.turned(way),
            rows: self.rows.turned(way),
            ground: self.ground.turned(way),
            relief: self.relief.turned_relief(way),
            upper: self.upper.iter().map(|storey| storey.turned(way)).collect(),
        }
    }

    /// Check that all drawings of a place show the same number of tiles. One with edges has 2W + 1
    /// columns and 2H + 1 rows for W by H tiles.
    fn check(&self) -> Result<(), GeneratorError> {
        let size = (self.ground.width(), self.ground.height());
        let tiles = [&self.roof, &self.relief]
            .into_iter()
            .chain(self.upper.iter().flat_map(|one| [&one.relief, &one.roof]));
        let edges = [&self.rows]
            .into_iter()
            .chain(self.upper.iter().map(|one| &one.marks));
        let fits = tiles
            .map(|drawing| (drawing.width(), drawing.height()))
            .all(|other| other == size)
            && edges
                .map(|drawing| (drawing.width(), drawing.height()))
                .all(|other| other == (2 * size.0 + 1, 2 * size.1 + 1));
        if fits {
            Ok(())
        } else {
            let name = &self.name;
            Err(GeneratorError(format!(
                "The drawings of {name:?} do not have the same size."
            )))
        }
    }
}

/// Letters to pick from. One that is there twice is twice as likely.
#[derive(Clone, Debug, Deserialize)]
#[serde(from = "String")]
pub struct Letters(pub Vec<char>);

impl From<String> for Letters {
    fn from(text: String) -> Self {
        Self(text.chars().collect())
    }
}

/// The options for one kind of map. `src/xpired/places/theme.py` explains the fields.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Theme {
    /// The keys in [`Game::places`] of the places that a map can be named after. One that is there
    /// twice is twice as likely.
    pub main: Vec<String>,
    /// The keys of the places that can stand around the main one.
    pub others: Vec<String>,
    #[serde(rename = "where")]
    pub location: String,
    pub ground: char,
    pub road: char,
    pub path: char,
    pub clutter: Letters,
    pub streets: bool,
    pub parked: Letters,
    pub more_places: (i32, i32),
    pub fields: (i32, i32),
    pub woods: (i32, i32),
    pub water: i32,
    pub spacing: (i32, i32),
    pub trees: Letters,
    pub crops: Letters,
    pub borders: Letters,
    pub by_stream: String,
    pub by_creek: String,
    pub in_woods: String,
}

impl Theme {
    /// Check that no range has its ends the wrong way around. Nobody could roll in it.
    pub(crate) fn check(&self) -> Result<(), GeneratorError> {
        for (name, (low, high)) in [
            ("more_places", self.more_places),
            ("fields", self.fields),
            ("woods", self.woods),
            ("spacing", self.spacing),
        ] {
            if low > high {
                return Err(GeneratorError(format!(
                    "A theme cannot have from {low} to {high} as its {name}."
                )));
            }
        }
        Ok(())
    }
}

/// The whole file: everything that a new battle can be made of.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Game {
    pub max_turns: u32,
    /// The set of rules that a new battle starts with.
    pub rules: Rules,
    /// Both squads. Where they start depends on the map.
    pub units: Vec<UnitSetup>,
    /// Every kind of ground, in the order in which a map lists them.
    pub terrain: Vec<TerrainType>,
    /// What stands on the edges between tiles.
    pub walls: BTreeMap<char, Kind>,
    /// What stands on tiles.
    pub blocks: BTreeMap<char, Kind>,
    /// The low wall around a flat roof.
    pub parapet: Kind,
    pub themes: Vec<Theme>,
    pub places: BTreeMap<String, Place>,
}

impl Game {
    /// Read the text of the file. Check that the drawings of each place have the same size, that
    /// every place in a theme is there, and that dice can roll in its ranges.
    ///
    /// # Errors
    ///
    /// Returns what is wrong with it.
    pub fn read(text: &str) -> Result<Self, GeneratorError> {
        let data: Self =
            serde_json::from_str(text).map_err(|error| GeneratorError(error.to_string()))?;
        for place in data.places.values() {
            place.check()?;
        }
        for theme in &data.themes {
            theme.check()?;
            for key in theme.main.iter().chain(&theme.others) {
                data.place(key)?;
            }
        }
        Ok(data)
    }

    /// Find a place by its key: its file in `src/xpired/places` and its name, such as `farm/Barn`.
    ///
    /// # Errors
    ///
    /// Returns an error when there is no such place.
    pub fn place(&self, key: &str) -> Result<&Place, GeneratorError> {
        self.places
            .get(key)
            .ok_or_else(|| GeneratorError(format!("There is no drawing of {key:?}.")))
    }

    /// Say whether a letter stands for something that stands on tiles or edges.
    #[must_use]
    pub fn is_solid(&self, letter: char) -> bool {
        self.walls.contains_key(&letter) || self.blocks.contains_key(&letter)
    }
}

/// The data of the game, read once and then kept.
///
/// `include_str!` puts the text of the file into the program when it is compiled, because the sim
/// engine MUST NOT open files (ADR0007). `LazyLock` runs the function when somebody first asks for
/// the data, and keeps what it returned. Everybody after that gets the same `Game`.
static GAME: LazyLock<Result<Game, GeneratorError>> =
    LazyLock::new(|| Game::read(include_str!("../data/game.json")));

/// Return the places, themes, squads and rules of the game.
///
/// # Errors
///
/// Returns what is wrong with the file they come from.
pub fn game() -> Result<&'static Game, GeneratorError> {
    // `GAME` keeps its value, so nobody can take it out. The `Game` is lent, and an error, which is
    // only a short text, is copied.
    GAME.as_ref().map_err(Clone::clone)
}

//! Maps as text drawings, which can be turned around.
//!
//! `src/xpired/drawing.py` explains what a drawing looks like and what every letter means. A
//! drawing of tiles has one letter for each. One with edges has 2W + 1 columns and 2H + 1 rows:
//! tiles are at odd columns and odd rows, and the edges between them are in between.

use serde::Deserialize;

use crate::data::GeneratorError;
use crate::map_data::DIRECTIONS;

/// Where there is no tile at all, or nothing on it.
pub const NOTHING: char = ' ';
/// The letters of slopes that rise to the north, east, south and west, in the order of
/// [`DIRECTIONS`].
pub const ARROWS: [char; 4] = ['^', '>', 'v', '<'];
/// How many ways a drawing can face: four turns, each with a mirrored version.
pub const WAYS: i32 = 8;

/// A tile on the ground, or a place in a drawing: X, then Y. Squares are sorted by X, then Y.
pub type Square = (i32, i32);

/// A rectangle of letters.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq)]
#[serde(try_from = "Vec<String>")]
pub struct Drawing {
    width: i32,
    height: i32,
    /// One row after the other, so the letter at X and Y has the number `y * width + x`.
    letters: Vec<char>,
}

impl TryFrom<Vec<String>> for Drawing {
    type Error = GeneratorError;

    fn try_from(rows: Vec<String>) -> Result<Self, GeneratorError> {
        let size = |count: usize| {
            i32::try_from(count).map_err(|error| GeneratorError::new(format!("A drawing: {error}")))
        };
        let width = rows.first().map_or(0, |row| row.chars().count());
        if rows.iter().any(|row| row.chars().count() != width) {
            return Err(GeneratorError::new(format!(
                "The rows of a drawing are not equally long: {rows:?}."
            )));
        }
        Ok(Self {
            width: size(width)?,
            height: size(rows.len())?,
            letters: rows.iter().flat_map(|row| row.chars()).collect(),
        })
    }
}

impl Drawing {
    /// Make a drawing with the same letter everywhere.
    #[must_use]
    pub fn blank(width: i32, height: i32, letter: char) -> Self {
        let count = usize::try_from(width.max(0)).unwrap_or(0)
            * usize::try_from(height.max(0)).unwrap_or(0);
        Self {
            width: width.max(0),
            height: height.max(0),
            letters: vec![letter; count],
        }
    }

    #[must_use]
    pub const fn width(&self) -> i32 {
        self.width
    }

    #[must_use]
    pub const fn height(&self) -> i32 {
        self.height
    }

    /// Return the letter at a place. There is nothing outside the drawing.
    #[must_use]
    pub fn get(&self, x: i32, y: i32) -> char {
        self.index(x, y)
            .and_then(|index| self.letters.get(index))
            .copied()
            .unwrap_or(NOTHING)
    }

    /// Change the letter at a place. Outside the drawing, this does nothing.
    pub fn set(&mut self, x: i32, y: i32, letter: char) {
        let index = self.index(x, y);
        if let Some(place) = index.and_then(|index| self.letters.get_mut(index)) {
            *place = letter;
        }
    }

    fn index(&self, x: i32, y: i32) -> Option<usize> {
        if (0..self.width).contains(&x) && (0..self.height).contains(&y) {
            usize::try_from(y * self.width + x).ok()
        } else {
            None
        }
    }

    /// List every place in reading order: row by row, and each from left to right.
    pub fn places(&self) -> impl Iterator<Item = Square> + use<> {
        // `use<>` in the type says that the iterator borrows nothing from the drawing, only copies
        // of two numbers. So a loop over the places can change the drawing. Without it, Rust would
        // assume that the iterator still needs `self`.
        let width = self.width;
        (0..self.height).flat_map(move |y| (0..width).map(move |x| (x, y)))
    }

    /// List every letter with its place, in reading order.
    pub fn letters(&self) -> impl Iterator<Item = (Square, char)> {
        self.places().zip(self.letters.iter().copied())
    }

    /// Copy another drawing into this one, blanks included. What does not fit is left out.
    pub fn stamp(&mut self, left: i32, top: i32, other: &Self) {
        for ((x, y), letter) in other.letters() {
            self.set(left + x, top + y, letter);
        }
    }

    #[must_use]
    pub fn turned(&self, way: Way) -> Self {
        let (width, height) = if way.sideways {
            (self.height, self.width)
        } else {
            (self.width, self.height)
        };
        let mut turned = Self::blank(width, height, NOTHING);
        for ((x, y), letter) in self.letters() {
            let (x, y) = if way.sideways { (y, x) } else { (x, y) };
            let x = if way.mirrored { width - 1 - x } else { x };
            let y = if way.flipped { height - 1 - y } else { y };
            turned.set(x, y, letter);
        }
        turned
    }

    /// Turn a relief, whose arrows have to turn with it.
    #[must_use]
    pub fn turned_relief(&self, way: Way) -> Self {
        let mut turned = self.turned(way);
        for letter in &mut turned.letters {
            *letter = way.turn_arrow(*letter);
        }
        turned
    }
}

/// How to turn or mirror a drawing. What is set happens in the order of these fields.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Way {
    /// Rows become columns, and columns become rows.
    pub sideways: bool,
    /// Left becomes right.
    pub mirrored: bool,
    /// Top becomes bottom.
    pub flipped: bool,
}

impl Way {
    /// Return one of the `WAYS`. Number 0 leaves a drawing as it is.
    #[must_use]
    pub const fn numbered(number: i32) -> Self {
        Self {
            // Each of the three answers is one bit of the number, which has the values 4, 2 and 1.
            // Three yes-or-no answers give 2 * 2 * 2 = 8 ways: a sheet of paper has two faces, and
            // each can be turned to four sides. A quarter turn is made of two answers. Clockwise is
            // 5 = 4 + 1:
            //
            //     A B  sideways  A C  mirrored  C A
            //     C D            B D            D B
            sideways: number & 4 != 0,
            mirrored: number & 1 != 0,
            flipped: number & 2 != 0,
        }
    }

    #[expect(
        clippy::expect_used,
        reason = "Turning one of the four directions gives another one of them"
    )]
    fn turn_arrow(self, letter: char) -> char {
        let Some((dx, dy)) = direction_of(letter) else {
            return letter;
        };
        // Swapping and mirroring a direction works as for a place, but around 0: left is -1 and
        // right is 1, so mirroring only changes the sign. Way 5 makes '^', which is (0, -1), first
        // (-1, 0) and then (1, 0), which is '>'.
        let (dx, dy) = if self.sideways { (dy, dx) } else { (dx, dy) };
        let turned = (
            if self.mirrored { -dx } else { dx },
            if self.flipped { -dy } else { dy },
        );
        ARROWS
            .into_iter()
            .find(|&arrow| direction_of(arrow) == Some(turned))
            .expect("A turned arrow points in no direction.")
    }
}

/// Say whether a number is odd. In a drawing with edges, tiles are at odd columns and odd rows.
#[must_use]
pub const fn is_odd(number: i32) -> bool {
    number & 1 == 1
}

/// Return which way an arrow points, as one of the [`DIRECTIONS`], or None for every other letter.
#[must_use]
pub fn direction_of(letter: char) -> Option<(i32, i32)> {
    let number = ARROWS.into_iter().position(|arrow| arrow == letter)?;
    DIRECTIONS.get(number).copied()
}

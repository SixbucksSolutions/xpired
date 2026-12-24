//! Where a battle happens: the ground, and everybody on it.
//!
//! Every unit is alive and on exactly one tile. Only the code in here can move one or take its
//! health, so nothing else can break that.

mod team;
pub mod unit;

use std::collections::{BTreeMap, BTreeSet};

use crate::errors::BadSetupError;
use crate::events::{BattleSetup, TeamId, UNKNOWN_UNIT, UnitSetup};
use crate::map_data::{ObstacleData, Position};
use crate::sight;

use self::team::Team;
use self::unit::{Fallen, Unit};
use super::battlefield_knowledge::BattlefieldKnowledge;
use super::terrain_grid::{PendingCollapse, TerrainGrid};

/// How many tiles fit into one number of a `Tiles`: a `u64` has 64 bits.
const BITS: usize = 64;

#[derive(Clone, Debug)]
pub(super) struct Battlefield {
    grid: TerrainGrid,
    /// In the order in which they take their turns. There are at least two.
    ///
    /// Whatever has an ID is in a `BTreeMap` here and in the rest of the sim engine, because that
    /// always goes from the lowest ID to the highest. A `HashMap` has another order in every run,
    /// and then the same battle would not give the same events. `clippy.toml` forbids it.
    teams: Vec<Team>,
    /// What each unit saw when it last looked around, and where it stood then, by its ID.
    ///
    /// Looking around is most of the work in a battle, and after a step only one unit has moved. So
    /// the others keep what they saw. Whenever the ground changes, all of this is thrown away,
    /// because a wall that is gone can matter to somebody far from it. What a finer way
    /// would save is in `docs/speed.md#worth-another-look`.
    ///
    /// Any answer that is remembered can be out of date, so the sim engine works things out again
    /// wherever it can. `docs/adr/0007-rust-for-the-wave-2-engine.md#what-follows-for-our-code` asks
    /// for that, and for a test that compares what is remembered with a fresh answer.
    views: BTreeMap<u32, (Position, Tiles)>,
}

/// What a building did when it came down. Nobody has been hurt yet.
pub(super) struct Collapse {
    pub rubble: Vec<ObstacleData>,
    pub caused_by: u32,
    pub landings: Vec<Landing>,
    /// Who had a floor or the roof above them.
    pub buried: Vec<u32>,
}

pub(super) struct Landing {
    pub unit: u32,
    pub to: Position,
    /// How far down it was, in the same units as the `height` of a tile.
    pub drop: i32,
}

/// A set of tiles, with one bit for each tile of the map: 1 when the tile is in the set. This is
/// called a bit set or a [bit array](https://en.wikipedia.org/wiki/Bit_array).
///
/// The bits go by the number that a tile has in `TerrainGrid::spots`. With 64 to a word, tile 70 is
/// bit 6 of `words[1]`, because 70 = 1 * 64 + 6. A map with 671 tiles needs 11 words.
///
/// A list of positions would be simpler, but after every step the views of a whole squad are put
/// together, and what comes out has to be in order and without repeats. Sorting such a list was once
/// half of the time with many units. With bits, `add` puts 64 tiles together at once, and nothing has
/// to be sorted: the spots are in the order of their positions already, so reading the bits from the
/// first to the last gives that order. `docs/speed.md#where-the-time-goes` has the story.
///
/// The numbers of the tiles change when a building falls. `Battlefield::views` is thrown away then.
#[derive(Clone, Debug)]
struct Tiles {
    words: Vec<u64>,
}

impl Tiles {
    fn none(grid: &TerrainGrid) -> Self {
        let count = grid.spots().len().div_ceil(BITS);
        Self {
            words: vec![0; count],
        }
    }

    #[expect(
        clippy::indexing_slicing,
        reason = "`none` has made room for every tile of the map"
    )]
    fn insert(&mut self, index: usize) {
        // `1 << 6` is a number with only bit 6 set. `|=` sets that bit in the word and leaves the
        // others.
        self.words[index / BITS] |= 1 << (index % BITS);
    }

    /// Add all the tiles of another set. A bit is 1 afterward if it was 1 in either of them. This is
    /// what `|` does, for all 64 bits of a word at once:
    ///
    /// - One soldier sees the tiles 1 and 2:   `0 1 1 0 0 0`
    /// - Another one sees the tiles 2 and 4:   `0 0 1 0 1 0`
    /// - With `|`, both together see 1, 2, 4:  `0 1 1 0 1 0`
    fn add(&mut self, others: &Self) {
        // `zip` would leave out what one of them has more, without a word.
        assert_eq!(
            self.words.len(),
            others.words.len(),
            "Two sets of tiles are from different maps."
        );
        for (word, other) in self.words.iter_mut().zip(&others.words) {
            *word |= other;
        }
    }

    /// List the positions, in their order.
    fn positions(&self, grid: &TerrainGrid) -> Vec<Position> {
        let mut positions = Vec::new();
        for (spots, &word) in grid.spots().chunks(BITS).zip(&self.words) {
            let seen = spots.iter().enumerate();
            positions.extend(
                // Move the bit of this tile down to place 0, and cut off all others with `& 1`.
                seen.filter(|&(bit, _)| (word >> bit) & 1 == 1)
                    .map(|(_, spot)| spot.position()),
            );
        }
        positions
    }
}

impl Battlefield {
    pub(super) fn new(setup: &BattleSetup) -> Result<Self, BadSetupError> {
        let grid = TerrainGrid::new(&setup.map, setup.rules)?;
        let teams: BTreeSet<TeamId> = setup.units.iter().map(|unit| unit.team).collect();
        if teams.len() < 2 {
            return Err("At least two teams need a unit.".to_owned().into());
        }
        let mut field = Self {
            grid,
            teams: teams.into_iter().map(Team::new).collect(),
            views: BTreeMap::new(),
        };
        for unit in &setup.units {
            field.place(unit)?;
        }
        // When a building falls, everybody in it needs a tile of their own to land on. The ground
        // level never has less room than now, so it is enough to count once: with a tile for every
        // unit, one is always free.
        let is_free = |tile: &Position| tile.level == 0 && field.grid.is_standable(*tile);
        let room = setup.map.tiles.iter().filter(|tile| is_free(&tile.at));
        if !setup.map.structures.is_empty() && room.count() < setup.units.len() {
            let message = "The ground needs room for everybody, in case a building falls.";
            return Err(message.to_owned().into());
        }
        Ok(field)
    }

    fn place(&mut self, setup: &UnitSetup) -> Result<(), BadSetupError> {
        let refuse = |message: String| Err(message.into());
        if setup.id == UNKNOWN_UNIT {
            return refuse(format!("A unit cannot have the ID {UNKNOWN_UNIT}."));
        }
        if !self.grid.is_standable(setup.position) {
            let at: (i32, i32, i32) = setup.position.into();
            return refuse(format!("{} cannot stand at {at:?}.", setup.name));
        }
        if self.team_of(setup.id).is_some() || self.unit_at(setup.position).is_some() {
            return refuse("Every unit needs its own ID and its own tile.".to_owned());
        }
        let unit = Unit::new(setup.clone())?;
        self.team_mut(setup.team).units.insert(setup.id, unit);
        Ok(())
    }

    pub(super) const fn grid(&self) -> &TerrainGrid {
        &self.grid
    }

    pub(super) fn teams(&self) -> Vec<TeamId> {
        self.teams.iter().map(|team| team.id).collect()
    }

    /// Return the team that begins.
    #[expect(
        clippy::expect_used,
        reason = "`new` refuses a battle with fewer than two teams"
    )]
    pub(super) fn first_team(&self) -> TeamId {
        self.teams.first().expect("A battle has no teams.").id
    }

    /// List the teams that a team fights against. For now, that is every other one.
    pub(super) fn enemies_of(&self, team: TeamId) -> impl Iterator<Item = TeamId> {
        let teams = self.teams.iter().map(|other| other.id);
        teams.filter(move |&other| other != team)
    }

    pub(super) fn enemy_units(&self, team: TeamId) -> Vec<&Unit> {
        let enemies = self.enemies_of(team);
        by_id(enemies.flat_map(|enemy| self.units_of(enemy)))
    }

    /// Return the team that has its turn after this one, or `None` after the last one, when a turn
    /// with a new number begins.
    pub(super) fn team_after(&self, team: TeamId) -> Option<TeamId> {
        self.teams.get(self.place_of(team) + 1).map(|next| next.id)
    }

    /// Return the team whose turn ends right before this one has its next. Before the first team,
    /// that is the last one.
    #[expect(
        clippy::indexing_slicing,
        reason = "The remainder is always less than the length of the list"
    )]
    pub(super) fn team_before(&self, team: TeamId) -> TeamId {
        let count = self.teams.len();
        self.teams[(self.place_of(team) + count - 1) % count].id
    }

    /// Return the team that somebody is on, or was on until they died.
    pub(super) fn team_of(&self, unit: u32) -> Option<TeamId> {
        let team = self.teams.iter().find(|team| team.has(unit))?;
        Some(team.id)
    }

    /// Return the team of somebody who has to be in this battle, alive or dead.
    #[expect(
        clippy::panic,
        reason = "Only IDs from the setup get here. An ID from outside goes to `team_of`"
    )]
    pub(super) fn team_with(&self, unit: u32) -> TeamId {
        let Some(team) = self.team_of(unit) else {
            panic!("Unit {unit} is on no team of this battle.")
        };
        team
    }

    pub(super) fn knowledge(&self, team: TeamId) -> &BattlefieldKnowledge {
        &self.team(team).knowledge
    }

    pub(super) fn knowledge_mut(&mut self, team: TeamId) -> &mut BattlefieldKnowledge {
        &mut self.team_mut(team).knowledge
    }

    pub(super) fn units(&self) -> Vec<&Unit> {
        by_id(self.teams.iter().flat_map(|team| team.units.values()))
    }

    pub(super) fn units_of(&self, team: TeamId) -> impl Iterator<Item = &Unit> {
        self.team(team).units.values()
    }

    pub(super) fn fallen(&self) -> impl Iterator<Item = &Fallen> {
        self.teams.iter().flat_map(|team| team.fallen.values())
    }

    pub(super) fn unit(&self, id: u32) -> Option<&Unit> {
        self.teams.iter().find_map(|team| team.units.get(&id))
    }

    /// Return somebody who has to be alive.
    #[expect(
        clippy::panic,
        reason = "Only living units get here. An ID from outside goes to `unit`"
    )]
    pub(super) fn living(&self, id: u32) -> &Unit {
        let Some(unit) = self.unit(id) else {
            panic!("Unit {id} has to be alive here, and is not.")
        };
        unit
    }

    pub(super) fn unit_at(&self, tile: Position) -> Option<&Unit> {
        let mut units = self.teams.iter().flat_map(|team| team.units.values());
        units.find(|unit| unit.position() == tile)
    }

    /// Change somebody who has to be alive.
    #[expect(
        clippy::panic,
        reason = "Only living units get here, because `Battle::check` refuses orders for others"
    )]
    pub(super) fn change<Change>(&mut self, id: u32, change: Change)
    where
        Change: FnOnce(&mut Unit),
    {
        let mut teams = self.teams.iter_mut();
        let Some(unit) = teams.find_map(|team| team.units.get_mut(&id)) else {
            panic!("Unit {id} cannot change, because it is not alive.")
        };
        change(unit);
    }

    pub(super) fn change_all<Change>(&mut self, team: TeamId, change: Change)
    where
        Change: Fn(&mut Unit),
    {
        self.team_mut(team).units.values_mut().for_each(change);
    }

    /// Move a unit, and say whether it could. It stays where it is when nobody can stand on the
    /// tile, or when somebody does.
    pub(super) fn move_unit(&mut self, id: u32, to: Position) -> bool {
        if !self.grid.is_standable(to) || self.unit_at(to).is_some() {
            return false;
        }
        self.change(id, |unit| unit.move_to(to));
        true
    }

    /// Take health from a living unit, and return what it has left. With 0 left, it is one of the
    /// fallen from now on, and `unit` does not find it any more.
    ///
    /// Returns None for somebody who is dead already.
    #[expect(clippy::panic, reason = "Only IDs from the setup get here")]
    pub(super) fn hurt(&mut self, id: u32, amount: i32) -> Option<i32> {
        let Some(team) = self.teams.iter_mut().find(|team| team.has(id)) else {
            panic!("Unit {id} cannot be hurt, because it is not in this battle.")
        };
        let unit = team.units.get_mut(&id)?;
        unit.lose_hp(amount);
        let left = unit.hp();
        if left == 0 {
            team.fallen.insert(id, Fallen::new(unit));
            team.units.remove(&id);
            self.views.remove(&id);
        }
        Some(left)
    }

    /// List every tile that at least one unit of a team sees, in the order of the positions. Only
    /// units that have moved, or whose view was thrown away, look around again.
    #[expect(
        clippy::indexing_slicing,
        reason = "`place_of` returns only places in the list"
    )]
    pub(super) fn seen_by(&mut self, team: TeamId) -> Vec<Position> {
        let mut seen = Tiles::none(&self.grid);
        let place = self.place_of(team);
        for (&id, unit) in &self.teams[place].units {
            let look = || (unit.position(), look_around(&self.grid, unit));
            let (from, tiles) = self.views.entry(id).or_insert_with(look);
            if *from != unit.position() {
                (*from, *tiles) = look();
            }
            seen.add(tiles);
        }
        seen.positions(&self.grid)
    }

    pub(super) fn remembered_view(&self, unit: u32) -> Option<(Position, Vec<Position>)> {
        let (from, tiles) = self.views.get(&unit)?;
        Some((*from, tiles.positions(&self.grid)))
    }

    /// Damage an obstacle that has to be there, and return what it has left.
    #[expect(
        clippy::panic,
        reason = "Whoever calls this has just looked whether it is there"
    )]
    pub(super) fn damage(&mut self, obstacle: u32, amount: i32) -> i32 {
        let Some(left) = self.grid.damage(obstacle, amount) else {
            panic!("Obstacle {obstacle} cannot be damaged, because it is not there.")
        };
        // Something that is damaged and still stands blocks as much as before, so the views stay
        // right.
        if left == 0 {
            self.views.clear();
        }
        left
    }

    /// Open or close a door that has to be there, and say whether it is open now.
    #[expect(
        clippy::panic,
        reason = "`TerrainGrid::can_swing` has said yes, which it does only for a door"
    )]
    pub(super) fn use_door(&mut self, door: u32) -> bool {
        self.views.clear();
        let Some(is_open) = self.grid.use_door(door) else {
            panic!("Obstacle {door} cannot be opened or closed, because it is no door or gone.")
        };
        is_open
    }

    pub(super) fn weaken(&mut self, pending: PendingCollapse) -> Vec<usize> {
        self.grid.weaken(pending)
    }

    /// Bring down a building that is about to collapse, by its number in the map's list, and let
    /// everybody on its upper floors and its roof fall. Nobody loses health here.
    #[expect(
        clippy::panic,
        reason = "Only buildings that are due get here, and each of them only once"
    )]
    pub(super) fn collapse(&mut self, building: usize) -> Collapse {
        let Some(standing) = self.grid.buildings().get(&building) else {
            panic!("Building {building} cannot collapse, because it does not stand.")
        };
        let Some(pending) = standing.pending_collapse() else {
            panic!("Building {building} collapses, and nobody has weakened it.")
        };
        let caused_by = pending.caused_by();
        let tiles: BTreeSet<Position> = standing.structure().tiles.iter().copied().collect();
        // Who is inside, who has a floor above them and how high everybody stands has to be found
        // out first. Afterward, the upper floors are gone from the grid.
        let is_below_something = |at: Position| {
            let mut above = tiles.iter();
            above.any(|tile| (tile.x, tile.y) == (at.x, at.y) && tile.level > at.level)
        };
        let mut inside = self.units();
        inside.retain(|unit| tiles.contains(&unit.position()));
        let buried = inside
            .iter()
            .filter(|unit| is_below_something(unit.position()))
            .map(|unit| unit.id())
            .collect();
        let falling: Vec<(u32, Position, i32)> = inside
            .iter()
            .map(|unit| (unit.id(), unit.position()))
            .filter(|(_, from)| from.level > 0)
            .map(|(unit, from)| (unit, from, self.height_of(from)))
            .collect();

        self.views.clear();
        let Some(rubble) = self.grid.collapse(building) else {
            panic!("Building {building} is gone before it could collapse.")
        };
        let mut landings = Vec::new();
        // One after the other, by ID, and each looks for a tile that is free now. So nobody lands
        // on somebody who fell before them.
        for (unit, from, height) in falling {
            let is_taken = |tile| self.unit_at(tile).is_some();
            let to = landing(&self.grid, from, is_taken);
            assert!(
                self.move_unit(unit, to),
                "Unit {unit} cannot land on the free tile {to:?}."
            );
            let drop = height - self.height_of(to);
            landings.push(Landing { unit, to, drop });
        }
        // A team may remember an enemy on a tile that is gone now. It moves to where somebody would
        // land who is alone there. Where the enemy really landed can depend on others whom the team
        // does not see.
        let grid = &self.grid;
        for team in &mut self.teams {
            team.knowledge.relocate(|tile| {
                if grid.spot(tile).is_some() {
                    tile
                } else {
                    landing(grid, tile, |_| false)
                }
            });
        }
        Collapse {
            rubble,
            caused_by,
            landings,
            buried,
        }
    }

    /// Return how high somebody on this tile stands. There has to be a tile.
    #[expect(clippy::panic, reason = "Every unit is on a tile of the map")]
    fn height_of(&self, tile: Position) -> i32 {
        let Some(spot) = self.grid.spot(tile) else {
            panic!("Somebody is at {tile:?}, where there is no tile.")
        };
        spot.middle()
    }

    #[expect(
        clippy::indexing_slicing,
        reason = "`place_of` returns only places in the list"
    )]
    fn team(&self, id: TeamId) -> &Team {
        &self.teams[self.place_of(id)]
    }

    #[expect(
        clippy::indexing_slicing,
        reason = "`place_of` returns only places in the list"
    )]
    fn team_mut(&mut self, id: TeamId) -> &mut Team {
        let place = self.place_of(id);
        &mut self.teams[place]
    }

    /// Return the place of a team in the list.
    #[expect(
        clippy::panic,
        reason = "Every team of a battle is in the list, and `Battle::known` says that it panics \
                  for others"
    )]
    fn place_of(&self, id: TeamId) -> usize {
        let Some(place) = self.teams.iter().position(|team| team.id == id) else {
            panic!("The team {id:?} is not in this battle.")
        };
        place
    }
}

/// Return where somebody lands who falls when a building collapses.
#[expect(
    clippy::panic,
    reason = "`Battlefield::new` refuses a map with a building and too little room on the ground"
)]
fn landing<Taken>(grid: &TerrainGrid, from: Position, is_taken: Taken) -> Position
where
    Taken: Fn(Position) -> bool,
{
    let Some(to) = grid.landing(from, is_taken) else {
        panic!("Somebody falls from {from:?}, and there is no free tile to land on.")
    };
    to
}

/// Put units of several teams in the order of their IDs. Going through one team after the other
/// would be another order, and wrong wherever the rules go by ID.
fn by_id<'units>(units: impl Iterator<Item = &'units Unit>) -> Vec<&'units Unit> {
    let mut units: Vec<&Unit> = units.collect();
    units.sort_by_key(|unit| unit.id());
    units
}

#[expect(
    clippy::panic,
    reason = "`visible_from` returns only tiles of the same map"
)]
fn look_around(grid: &TerrainGrid, unit: &Unit) -> Tiles {
    let mut tiles = Tiles::none(grid);
    for tile in sight::visible_from(grid, unit.position(), unit.setup().sight) {
        let Some(index) = grid.index_of(tile) else {
            panic!("Unit {} sees {tile:?}, where there is no tile.", unit.id())
        };
        tiles.insert(index);
    }
    tiles
}

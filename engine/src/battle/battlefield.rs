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
use super::terrain_grid::{PendingCollapse, Spot, TerrainGrid};

const BITS: usize = 64;

#[derive(Clone, Debug)]
pub(super) struct Battlefield {
    grid: TerrainGrid,
    teams: Vec<Team>,
    views: BTreeMap<u32, (Position, Tiles)>,
}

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
    pub drop: i32,
}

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

    fn insert(&mut self, index: usize) {
        if let Some(word) = self.words.get_mut(index / BITS) {
            *word |= 1 << (index % BITS);
        }
    }

    fn add(&mut self, others: &Self) {
        for (word, other) in self.words.iter_mut().zip(&others.words) {
            *word |= other;
        }
    }

    fn positions(&self, grid: &TerrainGrid) -> Vec<Position> {
        let mut positions = Vec::new();
        for (spots, &word) in grid.spots().chunks(BITS).zip(&self.words) {
            let seen = spots.iter().enumerate();
            positions.extend(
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

    pub(super) fn first_team(&self) -> TeamId {
        let first = self.teams.first();
        first.map_or(TeamId::Soldiers, |team| team.id)
    }

    pub(super) fn enemies_of(&self, team: TeamId) -> impl Iterator<Item = TeamId> {
        let teams = self.teams.iter().map(|other| other.id);
        teams.filter(move |&other| other != team)
    }

    pub(super) fn enemy_units(&self, team: TeamId) -> Vec<&Unit> {
        let enemies = self.enemies_of(team);
        by_id(enemies.flat_map(|enemy| self.units_of(enemy)))
    }

    pub(super) fn team_after(&self, team: TeamId) -> Option<TeamId> {
        self.teams.get(self.place_of(team) + 1).map(|next| next.id)
    }

    pub(super) fn team_before(&self, team: TeamId) -> TeamId {
        let place = self.place_of(team).checked_sub(1);
        let before = place.map_or_else(|| self.teams.last(), |place| self.teams.get(place));
        before.map_or(team, |before| before.id)
    }

    pub(super) fn team_of(&self, unit: u32) -> Option<TeamId> {
        let team = self.teams.iter().find(|team| team.has(unit))?;
        Some(team.id)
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

    pub(super) fn unit_at(&self, tile: Position) -> Option<&Unit> {
        let mut units = self.teams.iter().flat_map(|team| team.units.values());
        units.find(|unit| unit.position() == tile)
    }

    pub(super) fn change<Change>(&mut self, id: u32, change: Change)
    where
        Change: FnOnce(&mut Unit),
    {
        let mut teams = self.teams.iter_mut();
        if let Some(unit) = teams.find_map(|team| team.units.get_mut(&id)) {
            change(unit);
        }
    }

    pub(super) fn change_all<Change>(&mut self, team: TeamId, change: Change)
    where
        Change: Fn(&mut Unit),
    {
        self.team_mut(team).units.values_mut().for_each(change);
    }

    pub(super) fn move_unit(&mut self, id: u32, to: Position) -> bool {
        if !self.grid.is_standable(to) || self.unit_at(to).is_some() {
            return false;
        }
        self.change(id, |unit| unit.move_to(to));
        true
    }

    pub(super) fn hurt(&mut self, id: u32, amount: i32) -> Option<i32> {
        let mut teams = self.teams.iter_mut();
        let team = teams.find(|team| team.units.contains_key(&id))?;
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

    pub(super) fn seen_by(&mut self, team: TeamId) -> Vec<Position> {
        let mut seen = Tiles::none(&self.grid);
        let teams = self.teams.iter().filter(|each| each.id == team);
        for (&id, unit) in teams.flat_map(|each| &each.units) {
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

    pub(super) fn damage(&mut self, obstacle: u32, amount: i32) -> Option<i32> {
        let left = self.grid.damage(obstacle, amount);
        if left == Some(0) {
            self.views.clear();
        }
        left
    }

    pub(super) fn use_door(&mut self, door: u32) -> Option<bool> {
        self.views.clear();
        self.grid.use_door(door)
    }

    pub(super) fn weaken(&mut self, pending: PendingCollapse) -> Vec<usize> {
        self.grid.weaken(pending)
    }

    pub(super) fn collapse(&mut self, building: usize) -> Option<Collapse> {
        let standing = self.grid.buildings().get(&building)?;
        let caused_by = standing.pending_collapse()?.caused_by();
        let tiles: BTreeSet<Position> = standing.structure().tiles.iter().copied().collect();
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
        let rubble = self.grid.collapse(building)?;
        let mut landings = Vec::new();
        for (unit, from, height) in falling {
            let is_taken = |tile| self.unit_at(tile).is_some();
            if let Some(to) = self.grid.landing(from, is_taken)
                && self.move_unit(unit, to)
            {
                let drop = height - self.height_of(to);
                landings.push(Landing { unit, to, drop });
            }
        }
        let grid = &self.grid;
        for team in &mut self.teams {
            team.knowledge.relocate(|tile| {
                let is_gone = grid.spot(tile).is_none();
                is_gone.then(|| grid.landing(tile, |_| false)).flatten()
            });
        }
        Some(Collapse {
            rubble,
            caused_by,
            landings,
            buried,
        })
    }

    fn height_of(&self, tile: Position) -> i32 {
        self.grid.spot(tile).map_or(0, Spot::middle)
    }

    #[expect(
        clippy::indexing_slicing,
        reason = "Every team of a battle is in the list, and `Battle::known` panics for others"
    )]
    fn team(&self, id: TeamId) -> &Team {
        &self.teams[self.place_of(id)]
    }

    #[expect(
        clippy::indexing_slicing,
        reason = "Every team of a battle is in the list, and `Battle::known` panics for others"
    )]
    fn team_mut(&mut self, id: TeamId) -> &mut Team {
        let place = self.place_of(id);
        &mut self.teams[place]
    }

    fn place_of(&self, id: TeamId) -> usize {
        let place = self.teams.iter().position(|team| team.id == id);
        place.unwrap_or(self.teams.len())
    }
}

fn by_id<'units>(units: impl Iterator<Item = &'units Unit>) -> Vec<&'units Unit> {
    let mut units: Vec<&Unit> = units.collect();
    units.sort_by_key(|unit| unit.id());
    units
}

fn look_around(grid: &TerrainGrid, unit: &Unit) -> Tiles {
    let mut tiles = Tiles::none(grid);
    let visible = sight::visible_from(grid, unit.position(), unit.setup().sight);
    for index in visible.into_iter().filter_map(|tile| grid.index_of(tile)) {
        tiles.insert(index);
    }
    tiles
}

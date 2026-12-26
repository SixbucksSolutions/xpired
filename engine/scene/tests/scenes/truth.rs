//! What one team should see, worked out from the battle itself. A game never gets that.

use std::collections::BTreeMap;

use xpired_engine::battle::Battle;
use xpired_engine::battle::battlefield::unit::Fallen;
use xpired_engine::battle::terrain_grid::{
    Obstacle as RealObstacle, PendingCollapse, Spot, TerrainGrid,
};
use xpired_engine::cover::cover_around;
use xpired_engine::events::{Event, TeamId, UnitSetup};
use xpired_engine::map_data::{DIRECTIONS, Edge, Position};
use xpired_scene::things::{Building, Link, Marker, Obstacle, Place, Scene, Tile, Unit};

/// Return the scene as it should be for a team, apart from two things that `Battle` cannot say: the markers
/// in `whereabouts.unclear`, and which dead enemies the team knows of. Those are in `whereabouts`.
pub(crate) fn scene_of(battle: &Battle, team: TeamId, whereabouts: &Whereabouts) -> Scene {
    Scene {
        tiles: tiles(battle, team),
        obstacles: obstacles(battle, team),
        links: links(battle, team),
        buildings: buildings(battle.grid()),
        units: units(battle, team, whereabouts),
        markers: markers(battle, team, whereabouts),
    }
}

fn middle(grid: &TerrainGrid, at: Position) -> Option<i32> {
    grid.spot(at).map(Spot::middle)
}

fn tiles(battle: &Battle, team: TeamId) -> BTreeMap<Position, Tile> {
    let map = &battle.setup().map;
    let there = map
        .tiles
        .iter()
        .filter(|tile| battle.grid().spot(tile.at).is_some());
    let drawn = there.map(|tile| {
        let mut terrain = map.terrain.iter();
        let terrain = terrain.find(|terrain| terrain.letter == tile.terrain);
        let drawn = Tile {
            at: tile.at,
            terrain: terrain.map_or_else(String::new, |terrain| terrain.name.clone()),
            height: tile.height,
            up: tile.up,
            rise: tile.rise,
            in_view: battle.known(team).sees(tile.at),
        };
        (tile.at, drawn)
    });
    drawn.collect()
}

/// Say for each edge that has a tile beside it whether the team sees one of these tiles. The code that this
/// checks goes from an edge to its tiles, and this goes from each tile to its four edges.
fn edges_in_view(battle: &Battle, team: TeamId) -> BTreeMap<Edge, bool> {
    let mut edges = BTreeMap::new();
    for spot in battle.grid().spots() {
        let sees = battle.known(team).sees(spot.position());
        for (dx, dy) in DIRECTIONS {
            *edges
                .entry(Edge::beside(spot.position(), dx, dy))
                .or_default() |= sees;
        }
    }
    edges
}

/// Say whether an obstacle is in view. It is on its edge, or on the edges of all its tiles, and one of those
/// has a tile in view beside it. Without any tile there, the same edges one level lower count.
fn is_in_view(obstacle: &RealObstacle, edges: &BTreeMap<Edge, bool>) -> bool {
    let data = obstacle.data();
    let around = |&tile| DIRECTIONS.map(|(dx, dy)| Edge::beside(tile, dx, dy));
    let mut on: Vec<Edge> = data
        .tiles
        .iter()
        .flat_map(around)
        .chain(data.edge)
        .collect();
    while !on.is_empty() {
        let beside: Vec<bool> = on
            .iter()
            .filter_map(|edge| edges.get(edge))
            .copied()
            .collect();
        if !beside.is_empty() {
            return beside.contains(&true);
        }
        on.retain(|edge| edge.level > 0);
        for edge in &mut on {
            edge.level -= 1;
        }
    }
    false
}

fn obstacles(battle: &Battle, team: TeamId) -> BTreeMap<u32, Obstacle> {
    let grid = battle.grid();
    let edges = edges_in_view(battle, team);
    let drawn = grid.obstacles().map(|obstacle| {
        let data = obstacle.data();
        let (foot, top) = foot_and_top(grid, obstacle).unwrap_or((0, 0));
        let drawn = Obstacle {
            id: data.id,
            kind: data.kind.clone(),
            hp: obstacle.hp(),
            foot,
            top,
            edge: data.edge,
            tiles: data.tiles.clone(),
            is_open: obstacle.is_open(),
            swings_into: data.swings_into,
            in_view: is_in_view(obstacle, &edges),
        };
        (data.id, drawn)
    });
    drawn.collect()
}

/// Return where an obstacle stands and how high it reaches. That is `None` when the floor under it is gone,
/// which happens only when the map does not list it as a part of the building.
fn foot_and_top(grid: &TerrainGrid, obstacle: &RealObstacle) -> Option<(i32, i32)> {
    let data = obstacle.data();
    let is_pane = data.glass && data.height == 0;
    let height = if is_pane {
        grid.rules().glass_height
    } else {
        data.height
    };
    if let Some(edge) = data.edge {
        let surface = grid.side(edge)?.surface;
        return Some((surface, surface + height));
    }
    let stands_on = data.tiles.iter().filter_map(|&tile| middle(grid, tile));
    let (lowest, highest) = (stands_on.clone().min()?, stands_on.max()?);
    Some((lowest, highest + height))
}

/// List the obstacles that the sim engine has no height for, because their floor is gone.
pub(crate) fn without_floor(battle: &Battle) -> Vec<u32> {
    let obstacles = battle.grid().obstacles();
    let floating = obstacles.filter(|each| foot_and_top(battle.grid(), each).is_none());
    floating.map(|each| each.data().id).collect()
}

/// Return the links of the map that still lead from one tile to another in the sim engine.
fn links(battle: &Battle, team: TeamId) -> BTreeMap<usize, Link> {
    let grid = battle.grid();
    let place = |at| middle(grid, at).map(|height| Place { at, height });
    let links = battle.setup().map.links.iter().enumerate();
    let there = links.filter_map(|(number, link)| {
        let ways = grid.spot(link.a)?.links().iter();
        let mut ends = ways.map(|&(end, _)| grid.numbered(end).position());
        ends.find(|&end| end == link.b)?;
        let drawn = Link {
            number,
            kind: link.kind.clone(),
            a: place(link.a)?,
            b: place(link.b)?,
            in_view: battle.known(team).sees(link.a) || battle.known(team).sees(link.b),
        };
        Some((number, drawn))
    });
    there.collect()
}

fn buildings(grid: &TerrainGrid) -> BTreeMap<usize, Building> {
    let drawn = grid.buildings().iter().map(|(&number, building)| {
        let pending = building.pending_collapse();
        let drawn = Building {
            number,
            name: building.structure().name.clone(),
            tiles: building.structure().tiles.clone(),
            falls_after_turn_of: pending.map(PendingCollapse::falls_after_turn_of),
        };
        (number, drawn)
    });
    drawn.collect()
}

fn units(battle: &Battle, team: TeamId, whereabouts: &Whereabouts) -> BTreeMap<u32, Unit> {
    let spotted = battle.known(team).spotted();
    let draw = |setup: &UnitSetup| {
        let id = setup.id;
        let is_ours = battle.team_of(id) == Some(team);
        let unit = Unit {
            id,
            name: setup.name.clone(),
            team: setup.team,
            at: setup.position,
            height: 0,
            hp: 0,
            full_hp: setup.hp,
            is_dead: false,
            overwatch: false,
            cover: [0; 4],
        };
        if let Some(alive) = battle.unit(id) {
            return (is_ours || spotted.contains(&id)).then(|| Unit {
                at: alive.position(),
                height: middle(battle.grid(), alive.position()).unwrap_or(i32::MIN),
                hp: alive.hp(),
                overwatch: alive.is_on_overwatch(),
                cover: cover_around(battle.grid(), alive.position()),
                ..unit
            });
        }
        let is_known = is_ours || whereabouts.seen_dying.contains(&id);
        let fallen = battle.fallen().find(|fallen| fallen.id() == id)?;
        let lies_on = lies_on(battle.grid(), fallen)?;
        is_known.then(|| Unit {
            at: lies_on.position(),
            height: lies_on.middle(),
            is_dead: true,
            ..unit
        })
    };
    let units = battle.setup().units.iter();
    units.filter_map(draw).map(|unit| (unit.id, unit)).collect()
}

/// Return the highest tile that is still there, from where somebody died on down.
fn lies_on<'grid>(grid: &'grid TerrainGrid, fallen: &Fallen) -> Option<&'grid Spot> {
    let died = fallen.position();
    let levels = (0..=died.level).rev();
    let mut below = levels.filter_map(|level| grid.spot(Position { level, ..died }));
    below.next()
}

fn markers(battle: &Battle, team: TeamId, whereabouts: &Whereabouts) -> BTreeMap<u32, Marker> {
    let known = battle.known(team);
    let from_battle = known.last_known().iter();
    let from_battle = from_battle
        .filter(|(id, _)| !known.spotted().contains(id) && !whereabouts.unclear.contains_key(id));
    let from_events = whereabouts.last_seen.iter();
    let from_events = from_events.filter(|(id, _)| whereabouts.unclear.contains_key(id));
    let drawn = from_battle.chain(from_events).filter_map(|(&unit, &at)| {
        let mut units = battle.setup().units.iter();
        let setup = units.find(|setup| setup.id == unit)?;
        let marker = Marker {
            unit,
            name: setup.name.clone(),
            team: setup.team,
            at,
            height: middle(battle.grid(), at).unwrap_or(i32::MIN),
        };
        Some((unit, marker))
    });
    drawn.collect()
}

/// Why the marker of an enemy can say something else than what the sim engine keeps for the bots.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub(crate) enum Unclear {
    /// It fired from out of view, or met somebody at a door. Bots go by the tile that the team is told then,
    /// and a person is told the same without learning who it was. So an older marker of that enemy stays.
    GaveItselfAway,
    /// It died out of view. The sim engine forgets it, and nobody tells the team.
    DiedUnseen,
}

/// Follows everything that really happened, to know about enemies what [`Battle`] does not say.
#[derive(Debug, Default)]
pub(crate) struct Whereabouts {
    pub unclear: BTreeMap<u32, Unclear>,
    pub seen_dying: Vec<u32>,
    /// Where each enemy really was when it went out of view. A tile is taken out when the team has seen it
    /// since, or when it was in a building that fell.
    pub last_seen: BTreeMap<u32, Position>,
    pub positions: BTreeMap<u32, Position>,
    pub in_view: Vec<u32>,
}

impl Whereabouts {
    pub(crate) fn follow(&mut self, battle: &Battle, me: TeamId, event: &Event) {
        let map = &battle.setup().map;
        match event {
            Event::BattleStarted(setup) => {
                let units = setup.units.iter();
                self.positions = units.map(|unit| (unit.id, unit.position)).collect();
            }
            Event::UnitMoved { unit, to } => {
                self.positions.insert(*unit, *to);
            }
            Event::UnitSpotted { team, unit } if *team == me => {
                self.unclear.remove(unit);
                self.last_seen.remove(unit);
                self.in_view.push(*unit);
            }
            Event::UnitLost { team, unit } if *team == me => {
                self.in_view.retain(|id| id != unit);
                let at = self.positions.get(unit).copied();
                self.last_seen.extend(at.map(|at| (*unit, at)));
            }
            Event::SightChanged { team, gained, .. } if *team == me => {
                let number = |at: &Position| at.x + map.width * (at.y + map.height * at.level);
                self.last_seen.retain(|_, at| {
                    !u32::try_from(number(at)).is_ok_and(|number| gained.contains(&number))
                });
            }
            Event::UnitRevealed { team, unit, .. } if *team == me => {
                self.unclear.insert(*unit, Unclear::GaveItselfAway);
            }
            Event::UnitKilled { unit, .. } if battle.team_of(*unit) != Some(me) => {
                if self.in_view.contains(unit) {
                    self.seen_dying.push(*unit);
                } else {
                    self.unclear.insert(*unit, Unclear::DiedUnseen);
                }
            }
            Event::BuildingCollapsed { building, .. } => {
                let fallen = map.structures.get(*building);
                let tiles = fallen.map_or(&[][..], |structure| &structure.tiles);
                self.last_seen.retain(|_, at| !tiles.contains(at));
            }
            _ => {}
        }
    }
}

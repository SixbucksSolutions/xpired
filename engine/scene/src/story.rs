//! Follows the events of one team, and keeps the scene up to date.
//!
//! The sim engine has applied every rule already. This only writes down what the events say, such as the
//! health that somebody has left.

use std::collections::BTreeMap;
use std::iter;

use xpired_engine::battle::terrain_grid::TerrainGrid;
use xpired_engine::cover::cover_around;
use xpired_engine::events::{Event, TeamBriefing, TeamId, UNKNOWN_UNIT, UnitSetup};
use xpired_engine::map_data::{DIRECTIONS, Edge, MapData, ObstacleData, Position, WEST_EDGE};

use crate::things::{Building, Link, Marker, Obstacle, Place, Scene, Tile, Turn, Unit};

/// The tiles of a scene, by position.
type Tiles = BTreeMap<Position, Tile>;

/// What a team knows so far.
#[derive(Debug, Default)]
pub(crate) struct Story {
    /// Which obstacles and links are in view, and who has cover, is right only after
    /// [`Story::look_at_things`].
    pub scene: Scene,
    pub turn: Option<Turn>,
    /// Is `None` until the team has its briefing, which is its first event.
    pub ground: Option<Ground>,
}

/// What it takes to say how high something is.
#[derive(Debug)]
pub(crate) struct Ground {
    /// The map as it was when the battle started. Only what never changes is taken from here.
    map: MapData,
    /// **Only for floors, heights and cover.** Where a wall stands beside a hole in a floor is a rule
    /// (`docs/rules.md#sight`), and so is what protects somebody (`docs/rules.md#cover`). This knows both.
    /// The events say what breaks, which door moves and what collapses, and all of that happens in here too.
    /// The obstacles to draw are in the scene.
    grid: TerrainGrid,
    glass_height: i32,
}

impl Ground {
    #[expect(
        clippy::panic,
        reason = "The battle has started, so the sim engine has accepted this map"
    )]
    fn new(briefing: &TeamBriefing) -> Self {
        let grid = TerrainGrid::new(&briefing.map, briefing.rules)
            .unwrap_or_else(|error| panic!("The map of a briefing makes no sense: {error}"));
        Self {
            map: briefing.map.clone(),
            grid,
            glass_height: briefing.rules.glass_height,
        }
    }

    /// Return a tile, with how high its middle is, or `None` when there is no such tile.
    fn place(&self, at: Position) -> Option<Place> {
        let height = self.grid.spot(at)?.middle();
        Some(Place { at, height })
    }

    /// The same for a tile that has to be there.
    #[expect(
        clippy::panic,
        reason = "The sim engine puts nobody where no tile is, and accepts no such map"
    )]
    fn standing_place(&self, at: Position) -> Place {
        self.place(at)
            .unwrap_or_else(|| panic!("Something stands at {at:?}, where no tile is."))
    }

    /// Return the tile on which a body comes to rest: its own one, or the next one below when that one is
    /// gone.
    ///
    /// **This is no rule, and only about drawing.** For the rules, whoever died on a floor stays where the
    /// floor was. A picture would show them in the air.
    /// `Story::tile_at` uses it too, for the tile below a wall that stands beside no floor.
    ///
    /// It is `None` when there is nothing below, not even ground. Our own maps have ground everywhere, but
    /// the rules allow a map with a hole in it, and a building over that hole.
    pub(crate) fn resting_place(&self, at: Position) -> Option<Place> {
        let below = self.grid.column(at.x, at.y).iter();
        let mut below = below.filter(|spot| spot.position().level <= at.level);
        self.place(below.next_back()?.position())
    }

    /// Return where an obstacle stands and how high it reaches.
    fn foot_and_top(&self, data: &ObstacleData) -> (i32, i32) {
        // How far up a wall of glass reaches is a number of its own, because it blocks no sight.
        let height = if data.glass && data.height == 0 {
            self.glass_height
        } else {
            data.height
        };
        // Two maps that the rules allow, and that we do not make, have something without a height. It is
        // in nobody's way then, and is drawn at 0. One has a wall between two holes on a level without a
        // single tile that does not slope. The other has a support on an upper floor, which turns into
        // rubble when that floor is gone.
        let on_edge = data.edge.and_then(|edge| self.grid.side(edge));
        let on_edge = on_edge.map(|side| side.surface);
        let on_tiles = data
            .tiles
            .iter()
            .filter_map(|&tile| Some(self.place(tile)?.height));
        let foot = on_edge.or_else(|| on_tiles.clone().min()).unwrap_or(0);
        let highest = on_edge.or_else(|| on_tiles.max()).unwrap_or(0);
        (foot, highest + height)
    }

    /// Correct the height of a wall that stood between two floors, when the higher one has fallen.
    fn settle(&self, obstacle: &mut Obstacle) {
        let side = obstacle.edge.and_then(|edge| self.grid.side(edge));
        if let Some(side) = side {
            obstacle.top += side.surface - obstacle.foot;
            obstacle.foot = side.surface;
        }
    }

    fn obstacle(&self, data: &ObstacleData) -> Obstacle {
        let (foot, top) = self.foot_and_top(data);
        Obstacle {
            id: data.id,
            kind: data.kind.clone(),
            hp: data.hp,
            foot,
            top,
            edge: data.edge,
            tiles: data.tiles.clone(),
            is_open: data.starts_open,
            swings_into: data.swings_into,
            in_view: false,
        }
    }

    #[expect(
        clippy::panic,
        reason = "The sim engine accepts no map with a letter that means nothing"
    )]
    fn terrain(&self, letter: char) -> &str {
        let mut terrain = self.map.terrain.iter();
        let terrain = terrain.find(|terrain| terrain.letter == letter);
        let Some(terrain) = terrain else {
            panic!("No terrain has the letter {letter:?}.")
        };
        &terrain.name
    }

    fn tiles(&self) -> impl Iterator<Item = (Position, Tile)> {
        self.map.tiles.iter().map(|tile| {
            let drawn = Tile {
                at: tile.at,
                terrain: self.terrain(tile.terrain).to_owned(),
                height: tile.height,
                up: tile.up,
                rise: tile.rise,
                in_view: false,
            };
            (tile.at, drawn)
        })
    }

    fn links(&self) -> impl Iterator<Item = (usize, Link)> {
        let links = self.map.links.iter().enumerate();
        links.map(|(number, link)| {
            let drawn = Link {
                number,
                kind: link.kind.clone(),
                a: self.standing_place(link.a),
                b: self.standing_place(link.b),
                in_view: false,
            };
            (number, drawn)
        })
    }

    fn buildings(&self) -> impl Iterator<Item = (usize, Building)> {
        let buildings = self.map.structures.iter().enumerate();
        buildings.map(|(number, structure)| {
            let drawn = Building {
                number,
                name: structure.name.clone(),
                tiles: structure.tiles.clone(),
                falls_after_turn_of: None,
            };
            (number, drawn)
        })
    }

    /// Events have numbers for tiles, which [`Event::SightChanged`] explains. This turns one back into a
    /// position.
    fn position(&self, number: u32) -> Position {
        let [width, height] = [self.map.width, self.map.height].map(i32::unsigned_abs);
        let (row, x) = (number / width, number % width);
        let [x, y, level] = [x, row % height, row / height].map(small);
        Position { x, y, level }
    }

    fn unit(&self, setup: &UnitSetup, hp: i32, overwatch: bool) -> Unit {
        let Place { at, height } = self.standing_place(setup.position);
        Unit {
            id: setup.id,
            name: setup.name.clone(),
            team: setup.team,
            at,
            height,
            hp,
            full_hp: setup.hp,
            is_dead: false,
            overwatch,
            cover: [0; 4],
        }
    }
}

#[expect(
    clippy::expect_used,
    reason = "Every tile that a team sees is on the map, and maps are smaller than that"
)]
fn small(number: u32) -> i32 {
    i32::try_from(number).expect("A tile is outside of every map.")
}

/// Return the two tiles that share an edge. One of them can be missing on the map, or both.
pub(crate) fn sides_of(edge: Edge) -> [Position; 2] {
    let (x, y, level) = (edge.x, edge.y, edge.level);
    let tile = Position { x, y, level };
    let (dx, dy) = if edge.axis == WEST_EDGE {
        (-1, 0)
    } else {
        (0, -1)
    };
    [tile, tile.beside(dx, dy)]
}

/// Say whether an obstacle is drawn as one in view. [`Obstacle::in_view`] has what that means.
fn is_in_view(obstacle: &Obstacle, tiles: &Tiles) -> bool {
    let beside_edge = obstacle.edge.map(sides_of);
    let around_tiles = obstacle.tiles.iter().flat_map(|&tile| {
        let beside = DIRECTIONS.map(|(dx, dy)| tile.beside(dx, dy));
        iter::once(tile).chain(beside)
    });
    let places = around_tiles.chain(beside_edge.into_iter().flatten());
    let highest = places.clone().map(|at| at.level).max().unwrap_or(0);
    let mut from_the_top = (0..=highest).filter_map(|down| {
        let there = places.clone().filter_map(|at| {
            let level = at.level - down;
            tiles.get(&Position { level, ..at })
        });
        // This is `None` on a level without any of the tiles, and then the next one below counts.
        there
            .map(|tile| tile.in_view)
            .reduce(|one, other| one || other)
    });
    from_the_top.next().unwrap_or(false)
}

impl Story {
    /// Return the story after these events, from the start of the battle on.
    pub(crate) fn after(events: &[Event]) -> Self {
        let mut story = Self::default();
        for event in events {
            story.go_on(event);
        }
        story.look_at_things();
        story
    }

    /// Work out which obstacles and links are in view, and what cover everybody has. That follows from the
    /// tiles, the obstacles and where the units are, so it is right after every kind of event, also after a
    /// collapse.
    ///
    /// [`go_on`](Self::go_on) does not do this itself, because a request goes through thousands of events,
    /// and needs it only for those that it answers with.
    pub(crate) fn look_at_things(&mut self) {
        let tiles = &self.scene.tiles;
        for obstacle in self.scene.obstacles.values_mut() {
            obstacle.in_view = is_in_view(obstacle, tiles);
        }
        for link in self.scene.links.values_mut() {
            let ends = [link.a.at, link.b.at];
            let mut ends = ends.iter().filter_map(|at| tiles.get(at));
            link.in_view = ends.any(|tile| tile.in_view);
        }
        if let Some(Ground { grid, .. }) = &self.ground {
            for unit in self.scene.units.values_mut() {
                unit.cover = if unit.is_dead {
                    [0; 4]
                } else {
                    cover_around(grid, unit.at)
                };
            }
        }
    }

    /// Take note of the next event.
    ///
    /// This names every kind of event, and MUST NOT get a `_` for the others. So whoever adds a kind
    /// cannot compile it before they have decided here what it changes.
    pub(crate) fn go_on(&mut self, event: &Event) {
        match event {
            Event::TeamBriefed(briefing) => self.begin(briefing),
            Event::TurnStarted { turn, team } => self.start_turn(*turn, *team),
            Event::UnitMoved { unit, to } => self.move_unit(*unit, *to),
            Event::SightChanged { gained, lost, .. } => {
                self.look(gained, true);
                self.look(lost, false);
                self.forget_empty_tiles();
            }
            Event::EnemySighted {
                unit,
                hp,
                overwatch,
                ..
            } => {
                let seen = self.ground().unit(unit, *hp, *overwatch);
                self.scene.markers.remove(&unit.id);
                self.scene.units.insert(unit.id, seen);
            }
            Event::UnitLost { unit, .. } => self.lose(*unit),
            Event::ShotFired { unit, reaction, .. } => {
                if *reaction && *unit != UNKNOWN_UNIT {
                    self.unit(*unit).overwatch = false;
                }
            }
            Event::ObstacleDamaged {
                obstacle,
                amount,
                hp,
            } => {
                self.obstacle(*obstacle).hp = *hp;
                self.grid().damage(*obstacle, *amount);
                if *hp == 0 {
                    self.scene.obstacles.remove(obstacle);
                }
            }
            Event::DoorUsed { door, is_open, .. } => {
                self.obstacle(*door).is_open = Some(*is_open);
                self.grid().use_door(*door);
            }
            Event::BuildingWeakened { building, team } => {
                self.building(*building).falls_after_turn_of = Some(*team);
            }
            Event::BuildingCollapsed { building, rubble } => self.collapse(*building, rubble),
            Event::UnitDamaged { unit, hp, .. } => self.unit(*unit).hp = *hp,
            Event::UnitKilled { unit, .. } => {
                let dead = self.unit(*unit);
                dead.is_dead = true;
                dead.overwatch = false;
            }
            Event::OverwatchSet { unit } => self.unit(*unit).overwatch = true,
            // These change nothing that anybody can see. Damage and broken walls have events of their
            // own. That an unseen unit is revealed leaves no marker, on purpose
            // (docs/glossary.md#marker).
            Event::OrderGiven { .. }
            | Event::UnitRevealed { .. }
            | Event::GrenadeExploded { .. }
            | Event::DoorBlocked { .. }
            | Event::Reloaded { .. }
            | Event::BattleEnded { .. } => {}
            Event::BattleStarted(_) | Event::UnitSpotted { .. } => refuse(),
        }
    }

    #[expect(
        clippy::panic,
        reason = "The SimMediator gives out the events of a team from its briefing on"
    )]
    const fn ground(&self) -> &Ground {
        let Some(ground) = &self.ground else {
            panic!("A team learned something before its briefing.")
        };
        ground
    }

    #[expect(
        clippy::panic,
        reason = "The SimMediator gives out the events of a team from its briefing on"
    )]
    const fn grid(&mut self) -> &mut TerrainGrid {
        let Some(ground) = &mut self.ground else {
            panic!("Something on the map changed before the briefing.")
        };
        &mut ground.grid
    }

    #[expect(
        clippy::panic,
        reason = "A team is told of a unit by its ID only while it knows the unit"
    )]
    fn unit(&mut self, id: u32) -> &mut Unit {
        let Some(unit) = self.scene.units.get_mut(&id) else {
            panic!("A team learned something about unit {id}, whom it does not see.")
        };
        unit
    }

    #[expect(
        clippy::panic,
        reason = "Everybody knows the map, and learns of everything that breaks"
    )]
    fn obstacle(&mut self, id: u32) -> &mut Obstacle {
        let Some(obstacle) = self.scene.obstacles.get_mut(&id) else {
            panic!("Something happened to obstacle {id}, which is not there.")
        };
        obstacle
    }

    #[expect(
        clippy::panic,
        reason = "Everybody knows the map, and learns of every building that falls"
    )]
    fn building(&mut self, number: usize) -> &mut Building {
        let Some(building) = self.scene.buildings.get_mut(&number) else {
            panic!("Something happened to building {number}, which is not there.")
        };
        building
    }

    fn begin(&mut self, briefing: &TeamBriefing) {
        let ground = Ground::new(briefing);
        let obstacles = briefing.map.obstacles.iter();
        let units = briefing.units.iter();
        self.scene = Scene {
            tiles: ground.tiles().collect(),
            obstacles: obstacles
                .map(|data| (data.id, ground.obstacle(data)))
                .collect(),
            links: ground.links().collect(),
            buildings: ground.buildings().collect(),
            units: units
                .map(|unit| (unit.id, ground.unit(unit, unit.hp, false)))
                .collect(),
            markers: [].into(),
        };
        self.ground = Some(ground);
    }

    fn start_turn(&mut self, number: u32, team: TeamId) {
        self.turn = Some(Turn { number, team });
        let units = self.scene.units.values_mut();
        for unit in units.filter(|unit| unit.team == team) {
            unit.overwatch = false;
        }
    }

    fn move_unit(&mut self, unit: u32, to: Position) {
        let Place { at, height } = self.ground().standing_place(to);
        let unit = self.unit(unit);
        unit.at = at;
        unit.height = height;
    }

    /// Take note which tiles are in view.
    fn look(&mut self, tiles: &[u32], in_view: bool) {
        for &number in tiles {
            let at = self.ground().position(number);
            if let Some(tile) = self.scene.tiles.get_mut(&at) {
                tile.in_view = in_view;
            } else {
                // A floor that has just fallen goes out of view after it is gone.
                assert!(!in_view, "A team sees {at:?}, where no tile is.");
            }
        }
    }

    /// Put a marker in the place of an enemy who is out of view now.
    fn lose(&mut self, id: u32) {
        let unit = self.unit(id).clone();
        self.scene.units.remove(&id);
        let marker = Marker {
            unit: id,
            name: unit.name,
            team: unit.team,
            at: unit.at,
            height: unit.height,
        };
        self.scene.markers.insert(id, marker);
        self.forget_empty_tiles();
    }

    /// An enemy in view has no marker. So when the team sees the tile of a marker, that enemy is not there
    /// any more.
    fn forget_empty_tiles(&mut self) {
        let tiles = &self.scene.tiles;
        self.scene.markers.retain(|_, marker| {
            let tile = tiles.get(&marker.at);
            tile.is_some_and(|tile| !tile.in_view)
        });
    }

    /// Take a building down. Its floors above the ground, its links and its obstacles go, and the event has
    /// the rubble. The markers on its tiles go too, and nobody may tell from that whether somebody died
    /// (`docs/rules.md#what-a-team-knows`).
    #[expect(
        clippy::panic,
        reason = "Everybody knows the map, and a building falls only once"
    )]
    fn collapse(&mut self, number: usize, rubble: &[ObstacleData]) {
        let Self {
            scene,
            ground: Some(ground),
            ..
        } = self
        else {
            panic!("A building collapsed before the briefing.")
        };
        let fallen = scene.buildings.remove(&number);
        let structure = ground.map.structures.get(number);
        let (Some(fallen), Some(structure)) = (fallen, structure) else {
            panic!("Building {number} collapsed, which is not there.")
        };
        for id in &structure.obstacles {
            scene.obstacles.remove(id);
        }
        ground.grid.collapse(number);
        let is_there = |at| ground.grid.spot(at).is_some();
        scene.tiles.retain(|&at, _| is_there(at));
        scene
            .links
            .retain(|_, link| is_there(link.a.at) && is_there(link.b.at));
        let markers = &mut scene.markers;
        markers.retain(|_, marker| !fallen.tiles.contains(&marker.at));
        for obstacle in scene.obstacles.values_mut() {
            ground.settle(obstacle);
        }
        for data in rubble {
            scene.obstacles.insert(data.id, ground.obstacle(data));
        }
        for unit in scene.units.values_mut() {
            // Over a hole in the ground, a body stays where it was.
            if let Some(place) = ground.resting_place(unit.at) {
                (unit.at, unit.height) = (place.at, place.height);
            }
        }
    }
}

/// Stop at an event that no team ever learns. Its text does not say what is in the event, because that can
/// be the seed.
#[expect(
    clippy::panic,
    reason = "The sim engine puts another event in the place of these two"
)]
pub(crate) fn refuse() -> ! {
    panic!("This event gives away more than a team may know.")
}

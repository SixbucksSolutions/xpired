//! Small maps for testing one rule at a time.

use std::thread;

use xpired_engine::battle::Battle;
use xpired_engine::battle::battlefield::unit::{Fallen, Unit};
use xpired_engine::battle::terrain_grid::{Obstacle, TerrainGrid};
use xpired_engine::events::{
    BattleSetup, Event, Grenade, Order, Outcome, ShotResult, TeamId, UnitSetup, Weapon,
};
use xpired_engine::map_data::{
    ANYTHING, EXPLOSIONS, Edge, HIGH, HIGH_COVER, LOW, LOW_COVER, Link, MapData, ObstacleData,
    Position, STOREY, Structure, TerrainType, Tile,
};
use xpired_engine::rules::Rules;
use xpired_engine::seed::Seed;

/// The rules of every test that does not change them.
///
/// New battles may start with others. These stay as they are, so that a change to the balance of the
/// game breaks none of these tests.
pub(crate) const RULES: Rules = Rules {
    version: 3,
    actions_per_turn: 2,
    close_range: 5,
    height_bonus: 20,
    bonus_height: STOREY,
    reaction_percent: 70,
    lowest_chance: 5,
    highest_chance: 95,
    flank_critical_bonus: 50,
    critical_damage: 2,
    low_cover: LOW_COVER,
    high_cover: HIGH_COVER,
    cliff_height: HIGH,
    step_cost: 2,
    diagonal_cost: 3,
    vault_cost: 3,
    easy_step: 2,
    highest_step: LOW,
    eye_height: 6,
    lean_height: HIGH,
    glass_height: HIGH,
    throw_height: 3 * STOREY,
    blast_height: STOREY,
    fall_damage: 2,
    fall_height: STOREY,
    collapse_damage: 3,
    rubble_height: LOW,
    rubble_hp: 6,
    rubble_toughness: EXPLOSIONS,
};

pub(crate) const fn at(x: i32, y: i32) -> Position {
    upstairs(x, y, 0)
}

pub(crate) const fn upstairs(x: i32, y: i32, level: i32) -> Position {
    Position { x, y, level }
}

/// Name the west side (axis 0) or the north side (axis 1) of a tile on the ground.
pub(crate) const fn edge(x: i32, y: i32, axis: usize) -> Edge {
    Edge {
        x,
        y,
        level: 0,
        axis,
    }
}

/// Make flat ground with obstacles. It has grass, mud, water and a roof to choose from.
pub(crate) fn field(width: i32, height: i32, obstacles: Vec<ObstacleData>) -> MapData {
    let terrain = |letter, name: &str, passable, cost| TerrainType {
        letter,
        name: name.to_owned(),
        passable,
        cost,
    };
    MapData {
        name: "Field".to_owned(),
        width,
        height,
        terrain: vec![
            terrain('.', "grass", true, 0),
            terrain('m', "mud", true, 1),
            terrain('~', "water", false, 0),
        ],
        tiles: (0..height)
            .flat_map(|y| (0..width).map(move |x| floor(at(x, y), 0)))
            .collect(),
        obstacles,
        links: Vec::new(),
        structures: Vec::new(),
    }
}

pub(crate) const fn floor(at: Position, height: i32) -> Tile {
    Tile {
        at,
        terrain: '.',
        height,
        up: 0,
        rise: 0,
    }
}

fn obstacle(id: u32, kind: &str, height: i32) -> ObstacleData {
    ObstacleData {
        id,
        kind: kind.to_owned(),
        height,
        crossable: height < HIGH,
        cover: if height < HIGH { LOW_COVER } else { HIGH_COVER },
        hp: 6,
        toughness: ANYTHING,
        glass: false,
        starts_open: None,
        swings_into: None,
        tiles: Vec::new(),
        edge: None,
    }
}

pub(crate) fn wall(id: u32, place: Edge, height: i32) -> ObstacleData {
    ObstacleData {
        edge: Some(place),
        ..obstacle(id, "wall", height)
    }
}

pub(crate) fn a_crate(id: u32, place: Position, height: i32) -> ObstacleData {
    ObstacleData {
        tiles: vec![place],
        ..obstacle(id, "crate", height)
    }
}

/// Change the height of the tiles for which there is another one.
pub(crate) fn raise(mut map: MapData, height: impl Fn(Position) -> i32) -> MapData {
    for tile in &mut map.tiles {
        tile.height += height(tile.at);
    }
    map
}

#[expect(clippy::panic, reason = "A test has to stop when its own map is wrong")]
pub(crate) fn grid(map: &MapData) -> TerrainGrid {
    TerrainGrid::new(map, RULES).unwrap_or_else(|error| panic!("{error}"))
}

/// Put a door on an edge. It swings to the south or east.
pub(crate) fn door(id: u32, place: Edge, is_open: bool) -> ObstacleData {
    ObstacleData {
        kind: "door".to_owned(),
        crossable: true,
        starts_open: Some(is_open),
        swings_into: Some(upstairs(place.x, place.y, place.level)),
        ..wall(id, place, HIGH)
    }
}

/// Put a glass wall on an edge.
pub(crate) fn pane(id: u32, place: Edge) -> ObstacleData {
    ObstacleData {
        kind: "glass wall".to_owned(),
        crossable: false,
        cover: 0,
        hp: 1,
        glass: true,
        ..wall(id, place, 0)
    }
}

/// Make ground with a hut on it, which is 2 by 2 tiles with a roof, a ladder and four supports.
///
/// The hut is at (4, 4) to (5, 5). Its western and eastern walls are supports with the IDs 1 to 4,
/// and it needs 3 of them. The other sides are open. The ladder is on the south side.
pub(crate) fn hut(size: i32) -> MapData {
    let walls = [(4, 4), (4, 5), (6, 4), (6, 5)];
    let supports = (1..).zip(walls);
    let supports = supports.map(|(id, (x, y))| wall(id, edge(x, y, 0), HIGH));
    let mut map = field(size, size, supports.collect());
    let places = [(4, 4), (4, 5), (5, 4), (5, 5)];
    let roof = places.map(|(x, y)| upstairs(x, y, 1));
    map.tiles.extend(roof.map(|tile| floor(tile, 8)));
    map.links = vec![Link {
        a: at(4, 6),
        b: upstairs(4, 5, 1),
        kind: "ladder".to_owned(),
        cost: 4,
    }];
    map.structures = vec![Structure {
        name: "Hut".to_owned(),
        tiles: places
            .map(|(x, y)| at(x, y))
            .into_iter()
            .chain(roof)
            .collect(),
        obstacles: vec![1, 2, 3, 4],
        links: vec![0],
        supports: vec![4, 3, 2, 1],
        needs: 3,
    }];
    map
}

pub(crate) fn rifle() -> Weapon {
    Weapon {
        name: "Rifle".to_owned(),
        aim: 0,
        near: 6,
        far: 0,
        damage_low: 2,
        damage_high: 4,
        critical: 10,
        clip: 4,
        actions: 1,
        reach: 0,
        cover_damage: 2,
        tears: false,
    }
}

pub(crate) fn frag() -> Grenade {
    Grenade {
        name: "frag grenade".to_owned(),
        reach: 7,
        blast: 4,
        damage: 3,
        wall_blast: 2,
        wall_damage: 8,
    }
}

pub(crate) fn soldier(id: u32, position: Position) -> UnitSetup {
    unit(id, TeamId::Soldiers, position)
}

pub(crate) fn alien(id: u32, position: Position) -> UnitSetup {
    unit(id, TeamId::Aliens, position)
}

fn unit(id: u32, team: TeamId, position: Position) -> UnitSetup {
    UnitSetup {
        id,
        name: format!("Unit {id}"),
        team,
        position,
        hp: 5,
        aim: 70,
        sight: 10,
        speed: 12,
        weapon: rifle(),
        grenades: vec![frag()],
    }
}

pub(crate) fn setup(map: MapData, units: Vec<UnitSetup>) -> BattleSetup {
    BattleSetup {
        seed: Seed::from(1),
        max_turns: 10,
        rules: RULES,
        map,
        units,
    }
}

/// A battle in which a test says what the dice roll. All of it has to come up before the end.
///
/// Next to the battle is what came of its start and of every order so far.
pub(crate) struct Fight(pub Battle, pub Vec<Outcome>);

impl Fight {
    pub(crate) fn new(map: MapData, units: Vec<UnitSetup>, rolls: &[i32]) -> Self {
        Self::from_setup(setup(map, units), rolls)
    }

    #[expect(
        clippy::panic,
        reason = "A test has to stop when its own setup is wrong"
    )]
    pub(crate) fn from_setup(setup: BattleSetup, rolls: &[i32]) -> Self {
        let battle = Battle::with_rolls(setup, rolls.to_vec());
        let (battle, start) = battle.unwrap_or_else(|error| panic!("{error}"));
        Self(battle, vec![start])
    }

    /// Give an order that has to be legal, and return what happened.
    #[expect(clippy::panic, reason = "A test has to stop when its order is refused")]
    pub(crate) fn give(&mut self, order: Order) -> Vec<Event> {
        let outcome = self.0.submit(order);
        let outcome = outcome.unwrap_or_else(|error| panic!("{error}"));
        self.1.push(outcome.clone());
        outcome.events
    }

    /// List everything that happened so far.
    pub(crate) fn events(&self) -> Vec<Event> {
        let outcomes = self.1.iter();
        outcomes.flat_map(|each| each.events.clone()).collect()
    }

    /// List everything that a team learned so far.
    pub(crate) fn learned_by(&self, team: TeamId) -> Vec<Event> {
        let outcomes = self.1.iter();
        let learned = outcomes.flat_map(|each| each.learned_by(team));
        learned.cloned().collect()
    }

    pub(crate) fn walk(&mut self, unit: u32, path: &[Position]) -> Vec<Event> {
        let path = path.to_vec();
        self.give(Order::Move { unit, path })
    }

    pub(crate) fn shoot(&mut self, unit: u32, target: u32) -> Vec<Event> {
        self.give(Order::Shoot { unit, target })
    }

    pub(crate) fn throw(&mut self, unit: u32, at: Position) -> Vec<Event> {
        self.give(Order::ThrowGrenade { unit, at })
    }

    pub(crate) fn end_turn(&mut self) -> Vec<Event> {
        self.give(Order::EndTurn {})
    }

    /// Return why an order is refused, after checking that it changed nothing.
    pub(crate) fn refusal(&mut self, order: Order) -> String {
        let before = format!("{:?}", self.0);
        let refused = self.0.submit(order);
        assert_eq!(format!("{:?}", self.0), before);
        refused.map_or_else(|error| error.to_string(), |_| "It is allowed.".to_owned())
    }

    pub(crate) fn hp(&self, unit: u32) -> i32 {
        self.0.unit(unit).map_or(0, Unit::hp)
    }

    /// Return where somebody is, or where they died.
    pub(crate) fn position(&self, unit: u32) -> Option<Position> {
        let mut fallen = self.0.fallen();
        let died = fallen.find(|each| each.id() == unit).map(Fallen::position);
        self.0.unit(unit).map(Unit::position).or(died)
    }

    /// Return what an obstacle can still take, or None when it is gone.
    pub(crate) fn wall_hp(&self, id: u32) -> Option<i32> {
        self.0.grid().obstacle(id).map(Obstacle::hp)
    }
}

impl Drop for Fight {
    fn drop(&mut self) {
        if !thread::panicking() {
            assert_eq!(self.0.rolls_left(), 0, "Some rolls never came up.");
        }
    }
}

/// What a test wants to know about a shot.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct Shot {
    pub unit: u32,
    pub line: (Position, Position),
    pub chance: i32,
    pub cover: i32,
    pub result: ShotResult,
}

/// List the shots among some events.
pub(crate) fn shots(events: &[Event]) -> Vec<Shot> {
    let shot = |event: &Event| {
        if let Event::ShotFired {
            unit,
            start,
            end,
            chance,
            cover,
            result,
            ..
        } = event
        {
            Some(Shot {
                unit: *unit,
                line: (*start, *end),
                chance: *chance,
                cover: *cover,
                result: *result,
            })
        } else {
            None
        }
    };
    events.iter().filter_map(shot).collect()
}

/// Name the kind of each event, to compare their order.
pub(crate) fn names(events: &[Event]) -> Vec<String> {
    let name = |event| {
        let printed = format!("{event:?}");
        let end = printed.find(' ').unwrap_or(printed.len());
        printed.chars().take(end).collect()
    };
    events.iter().map(name).collect()
}

/// List who was hurt in some events, and how much.
pub(crate) fn hurt(events: &[Event]) -> Vec<(u32, i32)> {
    let damage = |event: &Event| {
        let Event::UnitDamaged { unit, amount, .. } = event else {
            return None;
        };
        Some((*unit, *amount))
    };
    events.iter().filter_map(damage).collect()
}

/// List what was damaged in some events, and what it has left.
pub(crate) fn damaged(events: &[Event]) -> Vec<(u32, i32)> {
    let damage = |event: &Event| {
        let Event::ObstacleDamaged { obstacle, hp, .. } = event else {
            return None;
        };
        Some((*obstacle, *hp))
    };
    events.iter().filter_map(damage).collect()
}

/// Leave out which tiles came into view and which went out of it.
pub(crate) fn without_tiles(events: &[Event]) -> Vec<Event> {
    let mut rest = events.to_vec();
    rest.retain(|event| !matches!(event, Event::SightChanged { .. }));
    rest
}

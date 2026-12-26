//! Small maps, units and dice for the tests. This is what to know before reading any of them.
//!
//! **Maps.** X grows to the east and Y to the south. Most tests start with flat ground from `field`
//! and put a few obstacles on it. A wall stands on the edge between two tiles, and `edge` names it.
//!
//! **Heights.** Ground, walls and eyes share one scale, on which a storey is 8 high. Eyes are 6
//! above the ground. So on level ground, people see over a wall that is `LOW` (4) and not over one
//! that is `HIGH` (8).
//!
//! **Units.** On level ground, a unit of `soldier` or `alien` has a chance of 70 percent to hit
//! somebody without cover who is 5 tiles away or more. It sees 10 tiles far, and has 5 hp.
//!
//! **Dice.** They are loaded: each test says what they roll, and `Fight` explains how.
//!
//! Two test programs of the `SimMediator` compile this file too, because one test program cannot
//! import from another. `engine/mediator/tests/battles/main.rs` shows how.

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

/// The rules of every test that does not change them. They are a copy on purpose, and not the rules
/// that new battles start with. Otherwise, every change to the balance of the game would break
/// these tests.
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

/// Name the west side (`axis` 0, `WEST_EDGE`) or the north side (`axis` 1, `NORTH_EDGE`) of a tile
/// on the ground. An edge belongs to two tiles and has one name, so there is none for the other two
/// sides. The east side of (3, 1) is the west side of (4, 1): `edge(4, 1, WEST_EDGE)`.
pub(crate) const fn edge(x: i32, y: i32, axis: usize) -> Edge {
    Edge {
        x,
        y,
        level: 0,
        axis,
    }
}

/// Make flat ground with obstacles. All of it is grass. A test can turn tiles into mud or water
/// with the letters `m` and `~`.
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

/// Make a door that swings into the tile whose west or north side it is on.
pub(crate) fn door(id: u32, place: Edge, is_open: bool) -> ObstacleData {
    ObstacleData {
        kind: "door".to_owned(),
        crossable: true,
        starts_open: Some(is_open),
        swings_into: Some(upstairs(place.x, place.y, place.level)),
        ..wall(id, place, HIGH)
    }
}

/// Make a glass wall. Its height is 0 because that is how far up it blocks sight. How far up a shot
/// breaks it is `glass_height` in the rules.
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

/// Make ground with a hut on it, which is 2 by 2 tiles and has a roof that is 8 high. The north and
/// south sides are open. The hut needs 3 of its 4 supports. So a grenade at (3, 4), which breaks
/// the walls 1 and 2, brings it down.
pub(crate) fn hut(size: i32) -> MapData {
    //        x=4 x=5
    //   y=4  1 .   . 3     1 to 4: the walls, which are also its supports
    //   y=5  2 .   . 4     L: the foot of a ladder to the roof above (4, 5)
    //   y=6    L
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
        // Backward, so that a test can show that this order does not matter.
        supports: vec![4, 3, 2, 1],
        needs: 3,
    }];
    map
}

/// Make a weapon that hits with 6 percent more for every tile that the target is closer than 5
/// (`near`), and never with less because it is far away (`far`).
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

/// Make a grenade that flies 7 tiles far. `blast` and `wall_blast` are squares of a distance:
/// people are hurt up to 2 tiles away (2 × 2 = 4), and obstacles are damaged that touch the middle
/// or one of the 8 tiles around it (1 × 1 + 1 × 1 = 2).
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

/// Start the same battle twice, once as it is and once with the two teams in each other's place. Each
/// comes with the team of the first unit, and that team can give orders now.
///
/// A mistake can be about one team alone, and a test that looks only at the soldiers misses it.
pub(crate) fn from_both_sides(map: &MapData, units: &[UnitSetup]) -> [(TeamId, Fight); 2] {
    let first = units.first().map(|unit| unit.team);
    [false, true].map(|is_swapped| {
        let mut units = units.to_vec();
        for unit in units.iter_mut().filter(|_| is_swapped) {
            unit.team = other_team(unit.team);
        }
        let mut fight = Fight::new(map.clone(), units, &[]);
        let team = if is_swapped {
            first.map(other_team)
        } else {
            first
        };
        let team = team.unwrap_or(TeamId::Soldiers);
        if team != fight.0.team_moving() {
            fight.end_turn();
        }
        (team, fight)
    })
}

pub(crate) fn other_team(team: TeamId) -> TeamId {
    if team == TeamId::Soldiers {
        TeamId::Aliens
    } else {
        TeamId::Soldiers
    }
}

/// A battle in which a test says what the dice roll. Next to the battle is what came of its start
/// and of every order so far.
///
/// The rolls come up in the order in which the rules ask for them. A shot takes up to three: from 1
/// to 100 for a hit, and after a hit from 1 to 100 for a critical one and then the damage, which is
/// 2 to 4 for a rifle. With `[50, 61, 3]`, a shot hits, is not critical and does 3 damage. With
/// `[100]` it does not hit, because no chance is above 95. A shot on overwatch does not roll for a
/// critical hit, and nothing but shots rolls any dice.
///
/// The dice check the test too. A roll that is missing or not possible stops it at once, and one
/// that is left over stops it when the `Fight` is dropped. So `&[]` says that nobody fires.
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

    #[expect(clippy::panic, reason = "A test has to stop when its order is refused")]
    pub(crate) fn give(&mut self, order: Order) -> Vec<Event> {
        let outcome = self.0.submit(order);
        let outcome = outcome.unwrap_or_else(|error| panic!("{error}"));
        self.1.push(outcome.clone());
        outcome.events
    }

    pub(crate) fn events(&self) -> Vec<Event> {
        let outcomes = self.1.iter();
        outcomes.flat_map(|each| each.events.clone()).collect()
    }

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
        // A `Battle` cannot be compared with `==`, but `Debug` prints what is in it, apart from a
        // few secrets such as the seed. The dice are one of those.
        let state = |battle: &Battle| (format!("{battle:?}"), battle.rolls_left());
        let before = state(&self.0);
        let refused = self.0.submit(order);
        assert_eq!(state(&self.0), before);
        refused.map_or_else(|error| error.to_string(), |_| "It is allowed.".to_owned())
    }

    /// Return the health of somebody, which is 0 for the dead. An ID that nobody ever had stops the
    /// test, because it would look like somebody dead.
    pub(crate) fn hp(&self, unit: u32) -> i32 {
        assert!(self.0.team_of(unit).is_some(), "Nobody has the ID {unit}.");
        self.0.unit(unit).map_or(0, Unit::hp)
    }

    /// Return where somebody is, or where they died.
    pub(crate) fn position(&self, unit: u32) -> Option<Position> {
        let mut fallen = self.0.fallen();
        let died = fallen.find(|each| each.id() == unit).map(Fallen::position);
        self.0.unit(unit).map(Unit::position).or(died)
    }

    /// Return the health of an obstacle, or None when it is gone. An ID that was never on the map
    /// stops the test, because it would look like something that broke.
    pub(crate) fn wall_hp(&self, id: u32) -> Option<i32> {
        let mut obstacles = self.0.setup().map.obstacles.iter();
        let was_there = obstacles.any(|obstacle| obstacle.id == id);
        assert!(was_there, "No obstacle has the ID {id}.");
        self.0.grid().obstacle(id).map(Obstacle::hp)
    }
}

impl Drop for Fight {
    fn drop(&mut self) {
        // When an assertion of the test has failed, the `Fight` is dropped too. A second panic at
        // that moment would stop the whole test program, so this one stays quiet.
        if !thread::panicking() {
            assert_eq!(self.0.rolls_left(), 0, "Some rolls never came up.");
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct Shot {
    pub unit: u32,
    pub target: u32,
    pub line: (Position, Position),
    pub chance: i32,
    pub cover: i32,
    pub roll: i32,
    pub result: ShotResult,
}

/// List the shots, as somebody is told who sees the shooter.
pub(crate) fn shots(events: &[Event]) -> Vec<Shot> {
    let shot = |event: &Event| {
        if let Event::ShotFired {
            unit,
            target,
            start,
            end,
            chance: Some(chance),
            cover: Some(cover),
            roll: Some(roll),
            result,
            ..
        } = event
        {
            Some(Shot {
                unit: *unit,
                target: *target,
                line: (*start, *end),
                chance: *chance,
                cover: *cover,
                roll: *roll,
                result: *result,
            })
        } else {
            None
        }
    };
    events.iter().filter_map(shot).collect()
}

/// List the kinds of some events. `Debug` prints `UnitMoved { unit: 1, .. }`, and the name ends at
/// the first space.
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

/// Leave out which tiles came into view and went out of it. That follows almost every step, and
/// most tests are about something else.
pub(crate) fn without_tiles(events: &[Event]) -> Vec<Event> {
    let mut rest = events.to_vec();
    rest.retain(|event| !matches!(event, Event::SightChanged { .. }));
    rest
}

//! Saved battles that notice a rule that changes without a new `FORMAT`.
//!
//! That would be a mistake that nobody can take back: a battle that somebody saved would go another
//! way, or could not be loaded at all. Each file in `tests/recordings` has its own rules and orders,
//! so other weapons, maps or bots change nothing here.

#![expect(
    clippy::panic_in_result_fn,
    clippy::wildcard_enum_match_arm,
    reason = "A test has to stop when something is wrong, and most events do not matter"
)]

use std::collections::BTreeMap;
use std::error::Error;
use std::fs;
use std::path::Path;

use xpired_engine::battle::Battle;
use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::battle::terrain_grid::{Obstacle, Spot};
use xpired_engine::cover::cover_against;
use xpired_engine::events::{EndReason, Event, Order, Outcome, ShotResult};
use xpired_engine::map_data::{EXPLOSIONS, Edge, ObstacleData, Position};
use xpired_engine::recordings::{FORMAT, read, write};
use xpired_engine::sight::sight_lines;

const WHAT_TO_DO: &str = "\
A rule, an event or the layout of a recording has changed. Battles that people have saved would break.
  Was that not on purpose? Then undo it.
  Was it? Then raise FORMAT in src/xpired/events.py, viewer/src/recording.ts and
  engine/src/recordings.rs, and the one of the SimMediator in engine/mediator/src/save_file.rs. Then
  run `uv run python tests/write_saved_battles.py`.
  Does tests/test_recordings.py say something else about this file? Then the two sim engines
  disagree. Stop, and follow \"When they disagree\" in docs/adr/0003-python-engine-as-witness.md.";

/// Read all of them. One is in the folder of the viewer, which uses it too.
fn saved_battles() -> Result<Vec<(String, String)>, Box<dyn Error>> {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"));
    let mut paths = vec![root.join("../viewer/tests/battle.jsonl")];
    for file in fs::read_dir(root.join("tests/recordings"))? {
        paths.push(file?.path());
    }
    paths.sort();
    let read = paths.iter().map(|path| {
        let name = path.file_name().unwrap_or_default().to_string_lossy();
        Ok((name.into_owned(), fs::read_to_string(path)?))
    });
    read.collect()
}

/// Play a saved battle again from its setup and its orders, and compare every event with the line
/// that was saved. This stops at the first difference, because the rest follows from that.
fn check(saved: &str) -> Result<(), String> {
    let recording = read(saved).map_err(|error| {
        if saved.starts_with(&format!(
            "{{\"type\":\"battle_started\",\"format\":{FORMAT},"
        )) {
            format!("It cannot be read: {error}\n{WHAT_TO_DO}")
        } else {
            format!(
                "{error}\nHas FORMAT just gone up? Then run `uv run python \
                 tests/write_saved_battles.py`."
            )
        }
    })?;
    let (mut number, mut lines) = (0_u32, saved.lines());
    // `write` makes the lines for one order as they would be saved today.
    let mut compare = |outcome: Outcome, why: String| {
        let now = write(&[(outcome, why)]).map_err(|error| error.to_string())?;
        for now in now.lines() {
            number += 1;
            let before = lines.next().unwrap_or("Nothing, this was the end.");
            if before != now {
                return Err(format!(
                    "Event {number} is different.\n  Saved: {before:.500}\n  Now:   {now:.500}\n\
                     {WHAT_TO_DO}"
                ));
            }
        }
        Ok(())
    };
    let started = Battle::new(recording.setup);
    let (mut battle, start) = started.map_err(|error| format!("{error}\n{WHAT_TO_DO}"))?;
    compare(start, String::new())?;
    let orders = recording.orders.into_iter().zip(recording.reasons);
    for (place, (order, why)) in (1..).zip(orders) {
        let given = format!("Order {place} is not allowed any more: {order:?}");
        let outcome = battle.submit(order);
        let outcome = outcome.map_err(|error| format!("{given}\n  {error}\n{WHAT_TO_DO}"))?;
        compare(outcome, why)?;
    }
    lines.next().map_or(Ok(()), |line| {
        Err(format!(
            "Event {} does not happen any more.\n  Saved: {line:.500}\n{WHAT_TO_DO}",
            number + 1
        ))
    })
}

#[test]
fn every_saved_battle_goes_exactly_as_it_did() -> Result<(), Box<dyn Error>> {
    let checked = saved_battles()?.into_iter().filter_map(|(name, saved)| {
        let problem = check(&saved).err()?;
        Some(format!("{name}: {problem}"))
    });
    let wrong: Vec<String> = checked.collect();
    assert!(
        wrong.is_empty(),
        "Saved battles that go another way: {}. This is the first:\n\n{}\n",
        wrong.len(),
        wrong[0]
    );
    Ok(())
}

#[test]
fn the_saved_battles_have_everything_that_they_are_for() -> Result<(), Box<dyn Error>> {
    // A rule that no saved battle needs could change without anybody noticing. So this plays them
    // all, and makes a list of what came up. `what_came_up` names everything that has to be there.
    let mut seen = BTreeMap::new();
    for (name, saved) in saved_battles()? {
        let recording = read(&saved).map_err(|error| format!("{name}: {error}"))?;
        let (mut battle, _) = Battle::new(recording.setup)?;
        for order in recording.orders {
            let before = battle.clone();
            let events = battle.submit(order.clone())?.events;
            let played = Played {
                before: &before,
                after: &battle,
                order: &order,
                events: &events,
            };
            for (what, is_there) in played.what_came_up() {
                *seen.entry(what).or_insert(false) |= is_there;
            }
        }
    }
    // Names get into the list only when their kind of order or event comes up at all. Without this
    // number, one that never did would be missing without a word.
    assert_eq!(seen.len(), 52, "Some kind of event never came up.");
    let missing: Vec<_> = seen.iter().filter(|(_, is_there)| !**is_there).collect();
    assert!(
        missing.is_empty(),
        "No saved battle has these any more: {missing:#?}\nAdd one that does, with `uv run python \
         tests/write_saved_battles.py --add FILE`."
    );
    Ok(())
}

struct Played<'battle> {
    before: &'battle Battle,
    after: &'battle Battle,
    order: &'battle Order,
    events: &'battle [Event],
}

/// What the saved battles are for, and whether it came up.
type Found = Vec<(&'static str, bool)>;

impl Played<'_> {
    fn what_came_up(&self) -> Found {
        let mut found = self.by_the_order();
        let mut places: BTreeMap<u32, Position> = self
            .before
            .units()
            .iter()
            .map(|unit| (unit.id(), unit.position()))
            .collect();
        // The tiles of the building that fell last. Whoever dies after that was in it.
        let mut fallen: Option<&[Position]> = None;
        for event in self.events {
            match *event {
                Event::UnitMoved { unit, to } => {
                    let from = places.insert(unit, to).unwrap_or(to);
                    found.extend(self.by_a_step(from, to));
                }
                Event::ShotFired { unit, target, .. } => {
                    found.extend(self.by_a_shot(event, places[&unit], places[&target]));
                }
                Event::DoorUsed {
                    unit,
                    door,
                    is_open,
                } => {
                    let door = self.before.grid().obstacle(door);
                    let into = door.and_then(|door| door.data().swings_into);
                    let is_on_the_way = matches!(self.order, Order::Move { .. });
                    let is_near = into == Some(places[&unit]);
                    found.extend([
                        ("A door that opens on the way", is_on_the_way),
                        ("A door that opens by hand", is_open && !is_on_the_way),
                        ("A door that closes", !is_open),
                        ("A door that swings toward its user", is_near),
                        ("A door that swings away from its user", !is_near),
                    ]);
                }
                Event::BuildingCollapsed { building, .. } => {
                    let is_rubble = matches!(event, Event::BuildingCollapsed { rubble, .. } if !rubble.is_empty());
                    found.push(("A building that leaves rubble", is_rubble));
                    found.push(("Two buildings that fall together", fallen.is_some()));
                    let tiles = &self.before.setup().map.structures[building].tiles;
                    found.extend(self.by_a_collapse(tiles));
                    fallen = Some(tiles);
                }
                Event::UnitKilled { unit, .. } if let Some(tiles) = fallen => {
                    let at = places[&unit];
                    let mut column = tiles.iter().filter(|tile| (tile.x, tile.y) == (at.x, at.y));
                    let is_below = column.any(|tile| tile.level > at.level);
                    found.extend([
                        ("Somebody dead on the ground floor", at.level == 0),
                        ("Somebody dead between two floors", at.level > 0 && is_below),
                        ("Somebody dead on a roof", at.level > 0 && !is_below),
                    ]);
                }
                Event::BattleEnded { winner, reason, .. } => {
                    let is_over = reason == EndReason::Eliminated;
                    found.extend([
                        ("A team that wins", winner.is_some()),
                        ("Both teams dead at once", is_over && winner.is_none()),
                        ("Time that runs out", reason == EndReason::TurnLimit),
                    ]);
                }
                _ => {}
            }
        }
        found
    }

    fn by_the_order(&self) -> Found {
        let grid = self.before.grid();
        let has = |is_it: fn(&Event) -> bool| self.events.iter().any(is_it);
        let is_blocked = has(|event| matches!(event, Event::DoorBlocked { .. }));
        let mut found = vec![
            ("A door that is blocked", is_blocked),
            ("Reloading", matches!(self.order, Order::Reload { .. })),
            (
                "Other numbers in the rules",
                self.before.setup().rules.actions_per_turn != 2,
            ),
        ];
        let hurt: Vec<u32> = self
            .events
            .iter()
            .filter_map(|event| match *event {
                Event::UnitDamaged { unit, .. } => Some(unit),
                _ => None,
            })
            .collect();
        let breaks_glass = self.events.iter().any(|event| match *event {
            Event::ObstacleDamaged { obstacle, .. } => grid
                .obstacle(obstacle)
                .is_some_and(|each| each.data().glass),
            _ => false,
        });
        match self.order {
            Order::Move { unit, path } => {
                let at = self.after.unit(*unit).map(Unit::position);
                let is_held_up = at.is_some_and(|at| Some(&at) != path.last());
                found.push(("Somebody unseen in the way", is_held_up && !is_blocked));
            }
            Order::Shoot { .. } => found.push(("Glass that a shot breaks", breaks_glass)),
            Order::ThrowGrenade { unit, at } => {
                let from = self.before.unit(*unit).map_or(*at, Unit::position);
                let is_on_a_line = !sight_lines(grid, from, *at).is_empty();
                let team = self.before.team_of(*unit);
                let hurts_a_friend = hurt.iter().any(|&each| self.before.team_of(each) == team);
                let breaks_a_building =
                    has(|event| matches!(event, Event::BuildingWeakened { .. }));
                let only_damages =
                    has(|event| matches!(event, Event::ObstacleDamaged { hp: 1.., .. }));
                found.extend([
                    ("Glass that a grenade breaks", breaks_glass),
                    ("A grenade on a line", is_on_a_line),
                    ("A grenade in an arc", !is_on_a_line),
                    ("A grenade that hurts several people", hurt.len() > 1),
                    ("A grenade that hurts its own team", hurts_a_friend),
                    ("Something that a grenade only damages", only_damages),
                    ("A grenade that breaks a building", breaks_a_building),
                ]);
            }
            Order::Overwatch { .. }
            | Order::Reload { .. }
            | Order::UseDoor { .. }
            | Order::EndTurn {} => {}
        }
        found
    }

    /// Say who was in a building right before it fell, and who was only remembered there.
    fn by_a_collapse(&self, tiles: &[Position]) -> Found {
        let teams = self.before.teams().into_iter();
        let known: Vec<_> = teams.map(|team| self.before.known(team)).collect();
        let mut inside = self.before.units();
        inside.retain(|unit| tiles.contains(&unit.position()));
        let is_seen = |unit: &&&Unit| known.iter().any(|each| each.spotted().contains(&unit.id()));
        let seen = inside.iter().filter(is_seen).count();
        let markers = known.iter().flat_map(|each| {
            let last = each.last_known().iter();
            last.filter(|(enemy, tile)| tiles.contains(tile) && !each.spotted().contains(enemy))
        });
        let is_there: Vec<bool> = markers
            .map(|(&enemy, _)| inside.iter().any(|unit| unit.id() == enemy))
            .collect();
        vec![
            ("A death in a building that the enemy sees", seen > 0),
            (
                "A death in a building that no enemy sees",
                seen < inside.len(),
            ),
            (
                "Somebody last known in a building who is there",
                is_there.contains(&true),
            ),
            (
                "Somebody last known in a building who has left",
                is_there.contains(&false),
            ),
        ]
    }

    fn by_a_step(&self, from: Position, to: Position) -> Found {
        // The grid from after the order: a door that opened on the way is not in the way any more.
        let grid = self.after.grid();
        let setup = self.before.setup();
        let (dx, dy) = (to.x - from.x, to.y - from.y);
        let is_level = from.level == to.level;
        let is_straight = is_level && from.distance_squared(to) == 1;
        let side = grid
            .side(Edge::beside(from, dx, dy))
            .filter(|_| is_straight);
        let is_link = |kind| {
            let mut links = setup.map.links.iter();
            links.any(|link| {
                link.kind == kind && [(from, to), (to, from)].contains(&(link.a, link.b))
            })
        };
        let mut tiles = setup.map.tiles.iter();
        let is_slope = tiles.any(|tile| tile.at == to && tile.rise > 0);
        let easy = setup.rules.easy_step;
        vec![
            ("A step onto a slope", is_slope),
            (
                "A step up or down a ledge",
                side.is_some_and(|side| side.step.abs() > easy),
            ),
            (
                "A step onto hard ground",
                grid.spot(to).is_some_and(|spot| spot.cost() > 0),
            ),
            ("A step across a corner", is_level && !is_straight),
            (
                "A step over an obstacle",
                side.is_some_and(|side| side.barrier.is_some()),
            ),
            ("A ladder", is_link("ladder")),
            ("Stairs", is_link("stairs")),
        ]
    }

    fn by_a_shot(&self, shot: &Event, from: Position, to: Position) -> Found {
        let Event::ShotFired {
            start,
            end,
            reaction,
            cover: Some(cover),
            flanked: Some(flanked),
            result,
            ..
        } = *shot
        else {
            unreachable!("Nothing else is a shot, and nothing about this one is hidden.");
        };
        let grid = self.before.grid();
        let height = |tile| grid.spot(tile).map_or(0, Spot::middle);
        let bonus = self.before.setup().rules.bonus_height;
        let owner = cover_against(grid, to, start).owner;
        let owner = owner.and_then(|id| grid.obstacle(id)).map(Obstacle::data);
        let is_by = |is_it: fn(&ObstacleData) -> bool| cover > 0 && owner.is_some_and(is_it);
        let is_torn = owner.is_some_and(|owner| {
            let mut events = self.events.iter();
            events.any(|event| matches!(*event, Event::ObstacleDamaged { obstacle, .. } if obstacle == owner.id))
        });
        let is_stopped = result == ShotResult::Cover;
        vec![
            ("A hit", result == ShotResult::Hit),
            ("A critical hit", result == ShotResult::Critical),
            ("A miss", result == ShotResult::Miss),
            ("A shot that cover stops", is_stopped),
            ("Overwatch that hits", reaction && result == ShotResult::Hit),
            (
                "Overwatch that does not hit",
                reaction && result != ShotResult::Hit,
            ),
            ("A shooter who leans", start != from),
            ("A target that leans", end != to),
            ("A flanked target", flanked),
            ("A shot from higher up", height(from) - height(to) >= bonus),
            ("Cover from the ground", cover > 0 && owner.is_none()),
            (
                "Cover from something on a tile",
                is_by(|owner| !owner.tiles.is_empty()),
            ),
            (
                "Cover from something on an edge",
                is_by(|owner| owner.edge.is_some()),
            ),
            (
                "Cover from a door",
                is_by(|owner| owner.starts_open.is_some()),
            ),
            ("Cover that a shot damages", is_torn),
            (
                "Cover that is too tough for a shot",
                is_stopped && is_by(|owner| owner.toughness >= EXPLOSIONS),
            ),
        ]
    }
}

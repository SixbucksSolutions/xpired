//! Plays many battles, and compares the scene of each team with the battle after every order.

use std::collections::BTreeMap;
use std::error::Error;
use std::thread::{self, ScopedJoinHandle};

use xpired_engine::battle::Battle;
use xpired_engine::events::{BattleSetup, Event, Order, Outcome, TeamId, UNKNOWN_UNIT};
use xpired_engine::map_data::{Edge, Position, WEST_EDGE};
use xpired_scene::showing::{Change, changes_since, scene_after};
use xpired_scene::things::{Link, Scene, Turn};

use crate::Tested;
use crate::battles::{at_random, of_bots, saved};
use crate::positions::{check, enemies, public, standing};
use crate::shown::show;
use crate::truth::{Unclear, Whereabouts, scene_of, without_floor};

const TEAMS: [TeamId; 2] = [TeamId::Soldiers, TeamId::Aliens];
/// How many battles each of the threads plays of both kinds.
const BATTLES: u32 = 20;
const THREADS: u32 = 6;

/// How often something came up.
type Counts = BTreeMap<&'static str, usize>;

fn count(counts: &mut Counts, what: &'static str, often: usize) {
    if often > 0 {
        *counts.entry(what).or_default() += often;
    }
}

/// A game sees a battle only through its events. This follows them as a game does, and asks the battle
/// after every order whether all of it is true.
fn compare(name: &str, setup: &BattleSetup, orders: &[Order], counts: &mut Counts) -> Tested {
    let (_, outcomes) = Battle::replay(setup.clone(), orders.to_vec())?;
    let (mut battle, _) = Battle::new(setup.clone())?;
    let mut games = TEAMS.map(|team| Game::new(team, &outcomes));
    let [one, other] = games.each_ref().map(|game| public(&game.changes));
    assert_eq!(
        one, other,
        "{name}: One team learns more about where it was."
    );
    for (number, outcome) in outcomes.iter().enumerate() {
        if let Some(order) = number.checked_sub(1).and_then(|before| orders.get(before)) {
            battle.submit(order.clone())?;
        }
        for game in &mut games {
            let place = format!("{name}, {:?}, after {number} orders", game.team);
            game.follow(&battle, outcome, &place, counts);
            game.check(&battle, &place, counts);
            // Whoever loads a battle asks for the whole scene, and goes on from there.
            if number % 20 == 7 {
                game.load(&place);
            }
        }
    }
    for game in games {
        assert_eq!(game.known, game.changes.len(), "{name}: Something is left.");
    }
    Ok(())
}

/// The game of one player.
struct Game {
    team: TeamId,
    /// Everything that the team learns until the end of the battle, and what it changes.
    learned: Vec<Event>,
    changes: Vec<Change>,
    /// How many of these were on the screen already.
    known: usize,
    screen: Scene,
    turn: Option<Turn>,
    whereabouts: Whereabouts,
    /// Where every living enemy stood after the last order.
    enemies: Vec<(u32, Position)>,
}

impl Game {
    fn new(team: TeamId, outcomes: &[Outcome]) -> Self {
        let learned = outcomes.iter().flat_map(|each| each.learned_by(team));
        let learned: Vec<Event> = learned.cloned().collect();
        let changes = changes_since(&learned, 0);
        assert_eq!(changes.len(), learned.len(), "One for each event");
        Self {
            team,
            learned,
            changes,
            known: 0,
            screen: Scene::default(),
            turn: None,
            whereabouts: Whereabouts::default(),
            enemies: Vec::new(),
        }
    }

    fn follow(&mut self, battle: &Battle, outcome: &Outcome, place: &str, counts: &mut Counts) {
        for event in &outcome.events {
            self.whereabouts.follow(battle, self.team, event);
        }
        let stood = enemies(battle, self.team, &self.enemies, outcome);
        self.enemies = standing(battle, self.team);
        let new = outcome.learned_by(self.team).len();
        for change in self.changes.iter().skip(self.known).take(new) {
            check(&self.screen, change, &stood, place);
            count_rare(&self.screen, change, self.team, counts);
            show(&mut self.screen, change);
            self.turn = change.turn;
        }
        self.known += new;
    }

    fn check(&self, battle: &Battle, place: &str, counts: &mut Counts) {
        let mut expected = scene_of(battle, self.team, &self.whereabouts);
        // The sim engine has no height for these, so where they hang cannot be wrong.
        for id in without_floor(battle) {
            count(counts, "Obstacles without a floor", 1);
            if let Some(shown) = self.screen.obstacles.get(&id) {
                expected.obstacles.entry(id).and_modify(|there| {
                    (there.foot, there.top) = (shown.foot, shown.top);
                });
            }
        }
        assert_same(&self.screen, &expected, place);
        // When time has run out, the number of the battle is one higher than the last turn.
        let number = battle.turn().min(battle.setup().max_turns);
        let team = battle.team_moving();
        assert_eq!(self.turn, Some(Turn { number, team }), "{place}");
        count_scene(battle, self.team, &expected, &self.whereabouts, counts);
    }

    fn load(&self, place: &str) {
        let (before, _) = self.learned.split_at(self.known);
        let (scene, turn) = scene_after(before);
        assert_same(&scene, &self.screen, place);
        assert_eq!(turn, self.turn, "{place}");
        let later = changes_since(&self.learned, self.known);
        assert_eq!(
            self.changes.get(self.known..),
            Some(later.as_slice()),
            "{place}"
        );
    }
}

/// Compare one kind of thing after the other. All at once, a difference would take thousands of lines.
fn assert_same(screen: &Scene, expected: &Scene, place: &str) {
    let differs = |&(at, tile): &(&_, &_)| expected.tiles.get(at) != Some(tile);
    assert_eq!(screen.tiles.iter().find(differs), None, "{place}");
    assert_eq!(screen.tiles.len(), expected.tiles.len(), "{place}");
    assert_eq!(screen.obstacles, expected.obstacles, "{place}");
    assert_eq!(screen.links, expected.links, "{place}");
    assert_eq!(screen.buildings, expected.buildings, "{place}");
    assert_eq!(screen.units, expected.units, "{place}");
    assert_eq!(screen.markers, expected.markers, "{place}");
}

/// Count what a team learned, right before it is on the screen.
fn count_rare(screen: &Scene, change: &Change, team: TeamId, counts: &mut Counts) {
    let is_ours = |id| screen.units.get(id).is_some_and(|unit| unit.team == team);
    match &change.event {
        Event::BuildingCollapsed { building, rubble } => {
            let tiles = screen.buildings.get(building).map(|there| &there.tiles);
            let markers = screen.markers.values();
            let inside = markers.filter(|marker| tiles.is_some_and(|all| all.contains(&marker.at)));
            count(counts, "Collapses", 1);
            count(
                counts,
                "Collapses with a marker inside",
                usize::from(inside.count() > 0),
            );
            count(counts, "Pieces of rubble", rubble.len());
        }
        Event::ShotFired { unit, .. } => {
            count(
                counts,
                "Shots out of the dark",
                usize::from(*unit == UNKNOWN_UNIT),
            );
        }
        Event::GrenadeExploded { unit, .. } => {
            count(
                counts,
                "Grenades out of the dark",
                usize::from(*unit == UNKNOWN_UNIT),
            );
        }
        Event::DoorBlocked { unit, .. } if is_ours(unit) => {
            count(counts, "Held doors, for whoever pushes", 1);
        }
        Event::DoorBlocked { .. } => count(counts, "Held doors, for the others", 1),
        _ => {}
    }
}

fn count_scene(
    battle: &Battle,
    team: TeamId,
    scene: &Scene,
    whereabouts: &Whereabouts,
    counts: &mut Counts,
) {
    count(counts, "Scenes", 1);
    let is_unclear = |id| whereabouts.unclear.get(id);
    let certain = scene.markers.keys().filter(|id| is_unclear(id).is_none());
    count(
        counts,
        "Markers compared with the sim engine",
        certain.count(),
    );
    for (reason, shown, none) in [
        (
            Unclear::GaveItselfAway,
            "Markers of those who gave themselves away",
            "No marker of those who gave themselves away",
        ),
        (
            Unclear::DiedUnseen,
            "Markers of those who died unseen",
            "No marker of those who died unseen",
        ),
    ] {
        let unclear = whereabouts.unclear.iter();
        for (id, _) in unclear.filter(|&(_, &each)| each == reason) {
            let is_shown = scene.markers.contains_key(id);
            count(counts, if is_shown { shown } else { none }, 1);
        }
    }
    let on_overwatch = scene.units.values().filter(|unit| unit.overwatch);
    let enemies = on_overwatch.filter(|unit| unit.team != team);
    count(counts, "Enemies on overwatch", enemies.count());
    let in_cover = scene.units.values().filter(|unit| unit.cover != [0; 4]);
    count(counts, "Units in cover", in_cover.count());
    let open = scene.obstacles.values();
    let open = open.filter(|each| each.is_open == Some(true));
    count(counts, "Open doors", open.count());
    let edges = scene.obstacles.values().filter_map(|each| each.edge);
    let is_over_a_hole = |edge: &Edge| {
        let (x, y, level) = (edge.x, edge.y, edge.level);
        let tile = Position { x, y, level };
        let west = Position { x: x - 1, ..tile };
        let north = Position { y: y - 1, ..tile };
        let other = if edge.axis == WEST_EDGE { west } else { north };
        ![tile, other].iter().any(|at| scene.tiles.contains_key(at))
    };
    let over_a_hole = edges.filter(is_over_a_hole);
    count(
        counts,
        "Walls beside no tile of their level",
        over_a_hole.count(),
    );
    let is_seen = |link: &&Link| link.in_view;
    count(
        counts,
        "Links in view",
        scene.links.values().filter(is_seen).count(),
    );
    let fallen = battle.fallen();
    let deeper = fallen.filter(|fallen| battle.grid().spot(fallen.position()).is_none());
    count(counts, "Dead whose floor is gone", deeper.count());
}

#[test]
fn a_scene_is_what_is_true_in_every_saved_battle() -> Tested {
    let mut counts = Counts::new();
    for (name, setup, orders) in saved()? {
        compare(&name, &setup, &orders, &mut counts)?;
    }
    // These battles were saved because of what happens in them. If one of them is not in here any more, the
    // comparison no longer looks at that.
    for (what, least) in [
        ("Collapses with a marker inside", 1),
        ("Held doors, for whoever pushes", 1),
        ("Held doors, for the others", 1),
        ("Dead whose floor is gone", 1),
        ("Obstacles without a floor", 1),
        ("Pieces of rubble", 10),
    ] {
        let often = counts.get(what).copied().unwrap_or(0);
        assert!(often >= least, "{what}: {often}. All: {counts:#?}");
    }
    Ok(())
}

/// Compare many battles, in as many threads as there are.
fn compare_many() -> Result<Counts, Box<dyn Error>> {
    let play = |first: u32| -> Result<Counts, String> {
        let play = || -> Result<Counts, Box<dyn Error>> {
            let mut counts = Counts::new();
            for number in 0..BATTLES {
                let seed = first + number * THREADS;
                for (name, setup, orders) in [of_bots(seed)?, at_random(seed)?] {
                    compare(&name, &setup, &orders, &mut counts)?;
                }
            }
            Ok(counts)
        };
        play().map_err(|error| error.to_string())
    };
    let found = thread::scope(|scope| {
        let start = |first| scope.spawn(move || play(first));
        let threads: Vec<_> = (0..THREADS).map(start).collect();
        let found = threads.into_iter().map(ScopedJoinHandle::join);
        found.collect::<Result<Vec<_>, _>>()
    });
    let mut counts = Counts::new();
    for part in found.map_err(|_panic| "A thread has said above what is wrong.")? {
        for (what, often) in part? {
            count(&mut counts, what, often);
        }
    }
    Ok(counts)
}

#[test]
#[expect(
    clippy::print_stdout,
    clippy::use_debug,
    reason = "Whoever runs it with `--nocapture` wants to see how often everything came up"
)]
#[cfg_attr(
    debug_assertions,
    ignore = "It takes minutes without `--release`. `check.py` runs it"
)]
fn a_scene_is_what_is_true_in_many_battles() -> Tested {
    let counts = compare_many()?;
    println!("{counts:#?}");
    // A comparison proves nothing about what never came up.
    for (what, least) in [
        ("Scenes", 40_000),
        ("Collapses", 100),
        ("Collapses with a marker inside", 10),
        ("Pieces of rubble", 500),
        ("Dead whose floor is gone", 100),
        ("Shots out of the dark", 500),
        ("Grenades out of the dark", 100),
        ("Open doors", 1_000),
        ("Units in cover", 10_000),
        ("Walls beside no tile of their level", 1_000),
        ("Links in view", 1_000),
        ("Enemies on overwatch", 100),
        ("Markers compared with the sim engine", 10_000),
        ("Markers of those who gave themselves away", 100),
        ("Markers of those who died unseen", 10),
    ] {
        let often = counts.get(what).copied().unwrap_or(0);
        assert!(often >= least, "{what}: {often}. All: {counts:#?}");
    }
    // On our own maps, a building has everything in its list that stands on its floors.
    assert_eq!(counts.get("Obstacles without a floor"), None);
    Ok(())
}

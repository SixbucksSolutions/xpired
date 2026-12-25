//! What a team is told and can find out by asking, in whole battles.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::Value;
use xpired_engine::battle::Battle;
use xpired_engine::battle::battlefield::unit::{Fallen, Unit};
use xpired_engine::bots::{CAREFUL, HUNTER, next_order};
use xpired_engine::events::{BattleSetup, Event, Order, Outcome, TeamId, UNKNOWN_UNIT};
use xpired_engine::map_data::{HIGH, Position, WEST_EDGE};
use xpired_engine::scenario::new_battle;
use xpired_engine::seed::Seed;

use crate::helpers::{
    Fight, alien, at, door, edge, field, from_both_sides, hut, setup, soldier, wall,
};

fn generated(seed: u32) -> BattleSetup {
    let Ok(setup) = new_battle(Seed::from(seed)) else {
        unreachable!("There is a battle for every seed.");
    };
    setup
}

fn start(setup: BattleSetup) -> (Battle, Outcome) {
    let Ok(started) = Battle::new(setup) else {
        unreachable!("The setup is fine.");
    };
    started
}

fn give(battle: &mut Battle, order: Order) -> Outcome {
    let Ok(outcome) = battle.submit(order) else {
        unreachable!("The order is allowed.");
    };
    outcome
}

fn as_json(event: &Event) -> Value {
    serde_json::to_value(event).unwrap_or_default()
}

/// What somebody knows who hears all the news of a team, and nothing else.
struct Listener {
    team: TeamId,
    own: BTreeSet<u32>,
    /// Where everybody is that the team sees, itself included, and their hp.
    people: BTreeMap<u32, (Position, i32)>,
    /// The numbers of all tiles in view.
    tiles: BTreeSet<u32>,
}

impl Listener {
    /// Check that an event names nobody else, and learn from it.
    fn hear(&mut self, event: &Event) {
        let told = as_json(event);
        for role in ["unit", "target", "by"] {
            let named = told.get(role).and_then(Value::as_u64);
            let named = named.map(|id| u32::try_from(id).unwrap_or(u32::MAX));
            let is_known =
                |id| id == UNKNOWN_UNIT || self.own.contains(&id) || self.people.contains_key(&id);
            assert!(named.is_none_or(is_known), "{:?}: {told}", self.team);
        }
        if let Event::OrderGiven { team, .. }
        | Event::SightChanged { team, .. }
        | Event::EnemySighted { team, .. }
        | Event::UnitLost { team, .. }
        | Event::UnitRevealed { team, .. } = event
        {
            assert_eq!(*team, self.team, "{told}");
        }
        match event {
            Event::TeamBriefed(briefing) => {
                let units = briefing.units.iter();
                self.people = units
                    .map(|each| (each.id, (each.position, each.hp)))
                    .collect();
                self.own = self.people.keys().copied().collect();
            }
            Event::EnemySighted { unit, hp, .. } => {
                self.people.insert(unit.id, (unit.position, *hp));
            }
            Event::UnitMoved { unit, to } => {
                self.people.entry(*unit).and_modify(|known| known.0 = *to);
            }
            Event::UnitDamaged { unit, hp, .. } => {
                self.people.entry(*unit).and_modify(|known| known.1 = *hp);
            }
            Event::UnitLost { unit, .. } | Event::UnitKilled { unit, .. } => {
                self.people.remove(unit);
            }
            Event::SightChanged { gained, lost, .. } => {
                self.tiles.retain(|tile| !lost.contains(tile));
                self.tiles.extend(gained);
            }
            Event::BattleStarted(_) | Event::UnitSpotted { .. } => {
                unreachable!("Nobody is told this: {told}");
            }
            // The names in these were checked above, and everybody may know the rest.
            Event::OrderGiven { .. }
            | Event::TurnStarted { .. }
            | Event::UnitRevealed { .. }
            | Event::ShotFired { .. }
            | Event::GrenadeExploded { .. }
            | Event::ObstacleDamaged { .. }
            | Event::BuildingWeakened { .. }
            | Event::BuildingCollapsed { .. }
            | Event::DoorUsed { .. }
            | Event::DoorBlocked { .. }
            | Event::OverwatchSet { .. }
            | Event::Reloaded { .. }
            | Event::BattleEnded { .. } => {}
        }
    }
}

#[test]
fn the_news_of_a_team_is_exactly_what_it_sees() {
    // The kinds of events that came up with `UNKNOWN_UNIT` in the place of somebody out of view.
    let mut unnamed = BTreeSet::new();
    for seed in 0..5 {
        let (mut battle, mut outcome) = start(generated(seed));
        let mut listeners = [TeamId::Soldiers, TeamId::Aliens].map(|team| Listener {
            team,
            own: BTreeSet::new(),
            people: BTreeMap::new(),
            tiles: BTreeSet::new(),
        });
        loop {
            for listener in &mut listeners {
                for event in outcome.learned_by(listener.team) {
                    listener.hear(event);
                    let told = as_json(event);
                    if told.get("unit") == Some(&UNKNOWN_UNIT.into()) {
                        unnamed.insert(told["type"].to_string());
                    }
                }
                let view = battle.view(listener.team);
                let squad = view.squad().iter();
                let squad = squad.map(|unit| (unit.id(), (unit.position(), unit.hp())));
                let enemies = view.enemies().iter();
                let enemies = enemies.map(|enemy| (enemy.id(), (enemy.position(), enemy.hp())));
                let seen: BTreeMap<_, _> = squad.chain(enemies).collect();
                // What the listener put together from the news has to be what the team sees now. So
                // nothing was left out either.
                assert_eq!(listener.people, seen, "Seed {seed}, {:?}", listener.team);
                let (width, height) = battle.grid().size();
                let number = |tile: &Position| tile.x + width * (tile.y + height * tile.level);
                let sight = battle.known(listener.team).sight().iter().map(number);
                let sight: BTreeSet<_> =
                    sight.filter_map(|tile| u32::try_from(tile).ok()).collect();
                assert_eq!(listener.tiles, sight, "Seed {seed}, {:?}", listener.team);
            }
            if battle.is_over() {
                break;
            }
            let team = battle.team_moving();
            let temper = if team == TeamId::Aliens {
                HUNTER
            } else {
                CAREFUL
            };
            let (order, _) = next_order(&battle.view(team), &temper);
            outcome = give(&mut battle, order);
        }
    }
    let expected = ["door_used", "shot_fired", "unit_revealed"];
    let expected = expected.map(|kind| format!("\"{kind}\""));
    assert!(unnamed.is_superset(&expected.into()), "{unnamed:?}");
}

/// No battle in here has anybody with this ID or a higher one.
const TOO_HIGH_ID: u32 = 20;

/// Ask for everything that whoever commands the team that moves can find out without giving an order.
/// The answers are text.
///
/// - `places` are tiles where somebody hidden could be. They are asked about too.
fn ask_everything(battle: &Battle, places: &BTreeSet<Position>) -> Vec<String> {
    let team = battle.team_moving();
    let view = battle.view(team);
    let mut answers: Vec<String> = [CAREFUL, HUNTER]
        .map(|temper| format!("{:?}", next_order(&view, &temper)))
        .into();
    let units = battle.setup().units.iter();
    assert!(units.map(|unit| unit.id).max() < Some(TOO_HIGH_ID));
    let choices = battle.choices();
    answers.push(format!("{choices:?}"));
    // This leaves out when a tile went out of view. That is counted in events, and those of the
    // other team count too.
    answers.push(format!("{:?} {:?}", view.sight(), view.last_known()));
    let (enemies, starts) = (view.enemies(), view.starts());
    answers.push(format!("{enemies:?} {starts:?} {:?}", view.unsafe_tiles()));
    for unit in view.squad() {
        let (id, here) = (unit.id(), unit.position());
        let mut orders = vec![Order::Overwatch { unit: id }, Order::Reload { unit: id }];
        // This has everybody, dead or alive, and IDs that nobody ever had. It does not come from
        // the setup, because the one of the other battle can have somebody more.
        orders.extend((UNKNOWN_UNIT..TOO_HIGH_ID).map(|target| Order::Shoot { unit: id, target }));
        let doors = battle.grid().doors_beside(here);
        orders.extend(
            doors
                .into_iter()
                .map(|door| Order::UseDoor { unit: id, door }),
        );
        let around = (-1..=1).flat_map(|dx| (-1..=1).map(move |dy| (dx, dy)));
        let steps = around.map(|(dx, dy)| Position {
            x: here.x + dx,
            y: here.y + dy,
            ..here
        });
        for tile in steps.chain(places.iter().copied()) {
            orders.push(Order::Move {
                unit: id,
                path: vec![tile],
            });
            orders.push(Order::ThrowGrenade { unit: id, at: tile });
            answers.push(format!("{:?}", battle.preview(id, tile)));
        }
        answers.extend(
            orders
                .iter()
                .map(|order| format!("{:?}", battle.check(order))),
        );
    }
    // Nobody may order an enemy around, whether there is one or not.
    for unit in battle.setup().units.iter().map(|unit| unit.id) {
        if battle.team_of(unit) != Some(team) {
            let refusal = battle.check(&Order::Overwatch { unit });
            let expected = format!("Unit {unit} cannot take orders now.");
            assert_eq!(refusal.map_err(|error| error.to_string()), Err(expected));
        }
    }
    answers
}

/// Play two battles side by side in which only something hidden differs. As long as the soldiers
/// get the same news in both, all their questions must have the same answers too. Otherwise, the
/// answer tells them something that their team does not know.
///
/// They get the same orders in both. In the first battle the aliens move, and in the second one
/// they wait. Sooner or later, the soldiers see a difference, and this stops. That comes before
/// anybody hidden is close enough to be in the way. Whether a refusal gives those away is in
/// `nobody_finds_out_by_asking_who_is_behind_a_door_or_in_the_dark`.
///
/// It returns how many times the two were compared, and the first news that differ.
fn compare(first: BattleSetup, second: BattleSetup) -> (usize, Option<Event>) {
    let ((mut one, mut news), (mut other, mut same)) = (start(first), start(second));
    for compared in 0.. {
        let (told, expected) = (
            news.learned_by(TeamId::Soldiers),
            same.learned_by(TeamId::Soldiers),
        );
        if told != expected {
            let index = told.iter().zip(expected).position(|(a, b)| a != b);
            return (compared, told.get(index.unwrap_or(expected.len())).cloned());
        }
        if one.is_over() {
            return (compared, None);
        }
        let everybody = one.units().into_iter().chain(other.units());
        let places: BTreeSet<_> = everybody.map(Unit::position).collect();
        assert_eq!(
            ask_everything(&one, &places),
            ask_everything(&other, &places)
        );
        let (order, _) = next_order(&one.view(TeamId::Soldiers), &HUNTER);
        news = give(&mut one, order.clone());
        same = give(&mut other, order);
        while !one.is_over() && one.team_moving() == TeamId::Aliens {
            let (order, _) = next_order(&one.view(TeamId::Aliens), &HUNTER);
            let more = give(&mut one, order);
            // What the soldiers hear of the turn of the aliens is added to the news of their last
            // order.
            let learned = news.learned.entry(TeamId::Soldiers).or_default();
            learned.extend_from_slice(more.learned_by(TeamId::Soldiers));
        }
        if !other.is_over() && other.team_moving() == TeamId::Aliens {
            let more = give(&mut other, Order::EndTurn {});
            let learned = same.learned.entry(TeamId::Soldiers).or_default();
            learned.extend_from_slice(more.learned_by(TeamId::Soldiers));
        }
    }
    unreachable!("A battle ends.");
}

#[test]
fn nobody_finds_out_by_asking_what_their_team_does_not_know() {
    let mut total = 0;
    for seed in 0..8 {
        let first = generated(seed);
        let mut second = first.clone();
        second.seed = Seed::from(seed + 1_000);
        // One alien fewer. The others are all different, and all but one are somewhere else.
        second.units.pop();
        let aliens = second.units.iter_mut();
        let aliens = aliens.filter(|unit| unit.team == TeamId::Aliens);
        let starts = first.units.iter().rev();
        for (unit, other) in aliens.zip(starts) {
            assert_eq!(other.team, TeamId::Aliens);
            unit.position = other.position;
            unit.hp += 3;
            unit.name = "Somebody else".to_owned();
            unit.grenades.clear();
            unit.weapon.clip += 1;
        }
        let (compared, news) = compare(first, second);
        total += compared;
        assert!(
            matches!(
                news,
                Some(
                    Event::EnemySighted { .. }
                        | Event::ShotFired { .. }
                        | Event::DoorUsed { .. }
                        | Event::DoorBlocked { .. }
                        | Event::GrenadeExploded { .. }
                )
            ),
            "Seed {seed}: {news:?}"
        );
    }
    assert!(total > 40, "Only {total} moments compared");
}

#[test]
fn nobody_finds_out_by_asking_who_is_behind_a_door_or_in_the_dark() {
    let hidden = |tile: Position| {
        let walls = [0, 2, 3, 4, 5, 6]
            .map(|y: i32| wall(y.unsigned_abs() + 2, edge(4, y, WEST_EDGE), HIGH));
        let mut obstacles = vec![door(1, edge(4, 1, WEST_EDGE), false)];
        obstacles.extend(walls);
        let mut units = vec![soldier(1, at(3, 1)), soldier(3, at(1, 1)), alien(2, tile)];
        for unit in &mut units {
            unit.sight = 2;
        }
        let (battle, start) = start(setup(field(12, 7, obstacles), units));
        assert!(battle.view(TeamId::Soldiers).enemies().is_empty());
        let places = [at(4, 1), at(2, 4), at(11, 6)].into();
        (
            ask_everything(&battle, &places),
            start.learned_by(TeamId::Soldiers).to_vec(),
        )
    };
    // One is far away, one holds the door, and one stands where a grenade and a walk could go. In
    // all three, the answers and the news have to be the same.
    let away = hidden(at(11, 6));
    assert_eq!(hidden(at(4, 1)), away);
    assert_eq!(hidden(at(2, 4)), away);
}

#[test]
fn a_shot_at_somebody_unseen_is_refused_in_the_same_words_dead_or_alive_or_never_there() {
    // Each soldier has another reason why they could not fire anyway: none, a weapon that needs
    // more actions than anybody has, and one without ammunition. If one of these came first for
    // somebody who is alive, and later for somebody who is dead, it would tell the two apart.
    let mut slow = soldier(3, at(0, 1));
    slow.weapon.actions = 3;
    let mut empty = soldier(5, at(0, 2));
    empty.weapon.clip = 0;
    let mut units = vec![soldier(1, at(0, 0)), slow, empty];
    for unit in &mut units {
        unit.sight = 2;
    }
    // Unit 4 dies from its own grenade, and unit 2 is too far away to be hurt. Nobody has the ID 9.
    let mut doomed = alien(4, at(8, 0));
    doomed.hp = 3;
    units.extend([doomed, alien(2, at(15, 2))]);
    let mut fight = Fight::new(field(16, 3, vec![]), units, &[]);
    let refusals = |fight: &mut Fight, target| {
        [1, 3, 5].map(|unit| fight.refusal(Order::Shoot { unit, target }))
    };
    let expected = [1, 3, 5].map(|_| "The target is not an enemy in view.".to_owned());
    for target in [2, 4, 9, UNKNOWN_UNIT] {
        assert_eq!(refusals(&mut fight, target), expected, "Unit {target}");
    }
    fight.end_turn();
    fight.throw(4, at(8, 0));
    fight.end_turn();
    let dead: Vec<u32> = fight.0.fallen().map(Fallen::id).collect();
    assert_eq!(dead, [4]);
    for target in [2, 4, 9, UNKNOWN_UNIT] {
        assert_eq!(refusals(&mut fight, target), expected, "Unit {target}");
    }
}

#[test]
fn what_somebody_does_out_of_view_is_no_news_and_their_grenade_names_nobody() {
    let mut victim = soldier(1, at(0, 0));
    victim.hp = 3;
    let mut friend = soldier(3, at(0, 5));
    for unit in [&mut victim, &mut friend] {
        unit.sight = 3;
    }
    let mut other = alien(4, at(9, 0));
    // So the aliens see other tiles after its step, which is no news either.
    other.sight = 1;
    let mut thrower = alien(2, at(8, 0));
    thrower.sight = 8;
    let units = vec![victim, friend, thrower, other];
    let mut fight = Fight::new(field(12, 6, vec![]), units, &[]);
    fight.end_turn();
    let before = fight.learned_by(TeamId::Soldiers).len();
    fight.walk(2, &[at(7, 0)]);
    fight.walk(4, &[at(10, 0)]);
    fight.give(Order::Overwatch { unit: 2 });
    fight.end_turn();
    fight.end_turn();
    fight.throw(2, at(0, 0));
    let news = fight.learned_by(TeamId::Soldiers);
    let news: Vec<String> = news
        .iter()
        .skip(before)
        .map(|event| {
            let told = as_json(event);
            format!("{} {} {}", told["type"], told["unit"], told["by"]).replace('"', "")
        })
        .collect();
    assert_eq!(
        news,
        [
            "turn_started null null",
            // Their own order to end the turn
            "order_given null null",
            "turn_started null null",
            "grenade_exploded 0 null",
            "unit_damaged 1 null",
            "unit_killed 1 0",
            "sight_changed null null",
        ]
    );
}

#[test]
fn nobody_finds_out_by_asking_whether_somebody_died_in_a_building() {
    // Unit 3 sees its enemy 9 in the hut and goes away. In one battle that enemy leaves, and in the
    // other one it dies there when the hut collapses. The team of unit 3 notices neither.
    let mut units = [
        soldier(1, at(0, 4)),
        soldier(3, at(5, 11)),
        alien(9, at(5, 5)),
        alien(2, at(11, 0)),
    ];
    for (unit, sight) in units.iter_mut().zip([3, 6]) {
        unit.sight = sight;
    }
    let play = |leaves: bool| {
        from_both_sides(&hut(12), &units).map(|(team, mut fight)| {
            fight.walk(3, &[at(6, 11), at(7, 11), at(8, 11)]);
            fight.throw(1, at(3, 4));
            let known = fight.0.known(team).last_known();
            assert_eq!(known.get(&9), Some(&at(5, 5)));
            fight.end_turn();
            if leaves {
                fight.walk(9, &[at(5, 4), at(5, 3), at(6, 2)]);
            }
            fight.end_turn();
            (team, fight)
        })
    };
    for ((team, alive), (_, dead)) in play(true).into_iter().zip(play(false)) {
        assert_eq!((alive.hp(9), dead.hp(9)), (5, 0));
        assert_eq!(alive.learned_by(team), dead.learned_by(team));
        let places = [at(5, 5), at(6, 2), at(7, 11), at(3, 4)].into();
        let answers = ask_everything(&alive.0, &places);
        assert_eq!(answers, ask_everything(&dead.0, &places), "{team:?}");
    }
}

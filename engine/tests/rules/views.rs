//! What every random battle has to show: views that are right, and news that give nothing away.

use std::collections::BTreeSet;

use serde_json::Value;
use xpired_engine::battle::Battle;
use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::bots::play;
use xpired_engine::events::{BattleSetup, Event, Order, TeamId, UNKNOWN_UNIT};
use xpired_engine::map_data::{HIGH, LOW, NORTH_EDGE, Position, WEST_EDGE};
use xpired_engine::seed::Seed;
use xpired_engine::seeded_random::{Purpose, SeededRandom};
use xpired_engine::sight::visible_from;

use crate::helpers::{alien, at, door, edge, frag, hut, pane, setup, soldier, upstairs, wall};

/// Put doors, glass and walls around the hut, and people who can take a lot.
fn crowded() -> BattleSetup {
    let mut map = hut(12);
    map.obstacles.extend([
        door(10, edge(4, 4, NORTH_EDGE), false),
        door(11, edge(5, 6, NORTH_EDGE), true),
        pane(12, edge(5, 4, NORTH_EDGE)),
        pane(13, edge(8, 5, WEST_EDGE)),
        wall(14, edge(2, 3, NORTH_EDGE), LOW),
        wall(15, edge(3, 7, WEST_EDGE), HIGH),
    ]);
    let mut units = vec![
        soldier(1, at(1, 4)),
        soldier(2, at(4, 7)),
        soldier(3, at(4, 5)),
        alien(4, at(9, 5)),
        alien(5, at(5, 3)),
        alien(6, at(10, 9)),
    ];
    for unit in &mut units {
        unit.hp = 40;
        unit.grenades = vec![frag(); 3];
    }
    setup(map, units)
}

/// Pick a kind of order that the choices of the active team allow, and then one of that kind.
fn pick(battle: &Battle, random: &mut SeededRandom) -> Order {
    let [mut moves, mut shots, mut throws, mut doors] = [const { Vec::new() }; 4];
    for choices in battle.choices() {
        let unit = choices.unit;
        let from = battle.unit(unit).map(Unit::position);
        let steps = choices.steps.iter();
        let near = steps.filter(|step| Some(step.before) == from);
        moves.extend(near.map(|step| Order::Move {
            unit,
            path: vec![step.to],
        }));
        let targets = choices.shots.iter().map(|shot| shot.target);
        shots.extend(targets.map(|target| Order::Shoot { unit, target }));
        let tiles = choices.throws.iter().step_by(9);
        throws.extend(tiles.map(|&at| Order::ThrowGrenade { unit, at }));
        let beside = choices.doors.iter();
        doors.extend(beside.map(|&door| Order::UseDoor { unit, door }));
    }
    let mut kinds = vec![moves, shots, throws, doors, vec![Order::EndTurn {}]];
    kinds.retain(|orders| !orders.is_empty());
    let mut one_of = |count: usize| {
        let last = i32::try_from(count).unwrap_or(1) - 1;
        usize::try_from(random.roll(0, last)).unwrap_or(0)
    };
    let mut orders = kinds.swap_remove(one_of(kinds.len()));
    orders.swap_remove(one_of(orders.len()))
}

#[test]
fn every_remembered_view_is_what_a_fresh_look_shows() {
    // The sim engine remembers what each unit saw from where, and forgets that when the map
    // changes. If it forgot too little, a unit would go on seeing what is no longer true. So after
    // every order, this works out each view from nothing and compares.
    let (mut compared, mut changes) = (0, 0);
    for seed in 0..6 {
        let mut random = SeededRandom::new(Seed::from(seed), Purpose::Map);
        let Ok((mut battle, _)) = Battle::new(crowded()) else {
            unreachable!("The setup is fine.");
        };
        for _ in 0..60 {
            let obstacles = battle.grid().obstacles().count();
            let order = pick(&battle, &mut random);
            assert!(battle.is_over() || battle.submit(order).is_ok());
            changes += usize::from(battle.grid().obstacles().count() < obstacles);
            let mut seen = [BTreeSet::new(), BTreeSet::new()];
            for unit in battle.units() {
                let sight = unit.setup().sight;
                let fresh = |from: Position| visible_from(battle.grid(), from, sight);
                if let Some((from, tiles)) = battle.remembered_view(unit.id()) {
                    assert_eq!(tiles, fresh(from), "Unit {} in battle {seed}", unit.id());
                    compared += 1;
                }
                let [soldiers, aliens] = &mut seen;
                let team = if battle.team_of(unit.id()) == Some(TeamId::Soldiers) {
                    soldiers
                } else {
                    aliens
                };
                team.extend(fresh(unit.position()));
            }
            for (team, tiles) in battle.teams().into_iter().zip(seen) {
                if !battle.is_over() {
                    assert!(tiles.iter().eq(battle.known(team).sight()));
                }
            }
        }
    }
    assert!(
        compared > 1_000 && changes > 20,
        "{compared} views and {changes} changes"
    );
}

/// Who a team is told about, worked out from nothing but what it was told.
struct Reader {
    team: TeamId,
    squad: BTreeSet<u32>,
    in_view: BTreeSet<u32>,
    tiles: BTreeSet<u32>,
}

/// List the numbers of all units that an event names, whatever kind of event it is.
fn named_in(event: &Value) -> Vec<u32> {
    match event {
        Value::Object(fields) => {
            let named = fields.iter().flat_map(|(name, value)| {
                let is_unit = ["unit", "by", "target"].contains(&name.as_str());
                let number = value.as_u64().filter(|_| is_unit);
                let number = number.and_then(|number| u32::try_from(number).ok());
                number.map_or_else(|| named_in(value), |number| vec![number])
            });
            named.collect()
        }
        Value::Array(items) => items.iter().flat_map(named_in).collect(),
        Value::Null | Value::Bool(_) | Value::Number(_) | Value::String(_) => Vec::new(),
    }
}

impl Reader {
    fn new(team: TeamId, setup: &BattleSetup) -> Self {
        let squad = setup.units.iter().filter(|unit| unit.team == team);
        Self {
            team,
            squad: squad.map(|unit| unit.id).collect(),
            in_view: BTreeSet::new(),
            tiles: BTreeSet::new(),
        }
    }

    /// Read what the team was told, and stop at anything that it cannot know.
    fn read(&mut self, news: &[Event], size: (i32, i32)) {
        for (event, next) in news.iter().zip(news.iter().skip(1).map(Some).chain([None])) {
            if let Event::TeamBriefed(briefing) = event {
                assert!(briefing.units.iter().all(|unit| unit.team == self.team));
                continue;
            }
            if let Event::EnemySighted { unit, .. } = event {
                self.in_view.insert(unit.id);
            }
            if let Event::SightChanged { gained, lost, .. } = event {
                self.tiles.extend(gained);
                self.tiles.retain(|tile| !lost.contains(tile));
            }
            assert!(!matches!(event, Event::BattleStarted(_)));
            if let Event::EnemySighted { team, .. }
            | Event::SightChanged { team, .. }
            | Event::OrderGiven { team, .. }
            | Event::UnitSpotted { team, .. }
            | Event::UnitLost { team, .. }
            | Event::UnitRevealed { team, .. } = event
            {
                assert_eq!(*team, self.team, "{event:?}");
            }
            let value = serde_json::to_value(event).unwrap_or_default();
            for unit in named_in(&value) {
                let is_known = self.squad.contains(&unit) || self.in_view.contains(&unit);
                assert!(is_known || unit == UNKNOWN_UNIT, "{event:?}");
            }
            if let &Event::UnitMoved { unit, to } = event
                && self.in_view.contains(&unit)
            {
                // They also watch the step that takes somebody out of view, and none after it. The
                // number is the one that `SightChanged` has for a tile.
                let number = to.x + size.0 * (to.y + size.1 * to.level);
                let is_seen = u32::try_from(number).is_ok_and(|tile| self.tiles.contains(&tile));
                let team = self.team;
                assert!(is_seen || next == Some(&Event::UnitLost { team, unit }));
            }
            if let Event::UnitLost { unit, .. } | Event::UnitKilled { unit, .. } = event {
                self.in_view.remove(unit);
            }
        }
    }
}

#[test]
fn no_news_name_somebody_out_of_view() {
    let mut kinds = BTreeSet::new();
    for seed in 0..12 {
        let mut random = SeededRandom::new(Seed::from(seed), Purpose::Map);
        let mut setup = crowded();
        // Aliens see 10 tiles far, and soldiers only 4, so that much happens out of their view.
        for unit in &mut setup.units {
            if unit.team == TeamId::Soldiers {
                unit.sight = 4;
            }
            unit.hp = 12;
        }
        let mut readers = [TeamId::Soldiers, TeamId::Aliens].map(|team| Reader::new(team, &setup));
        let Ok((mut battle, start)) = Battle::new(setup) else {
            unreachable!("The setup is fine.");
        };
        let mut outcome = start;
        for _ in 0..60 {
            for reader in &mut readers {
                let news = outcome.learned_by(reader.team);
                reader.read(news, battle.grid().size());
                let unseen = news.iter().filter_map(|event| {
                    let value = serde_json::to_value(event).ok()?;
                    let is_unseen = named_in(&value).contains(&UNKNOWN_UNIT);
                    is_unseen.then(|| value.get("type").cloned())?
                });
                kinds.extend(unseen.map(|kind| kind.to_string()));
                assert!(
                    reader
                        .in_view
                        .iter()
                        .eq(battle.known(reader.team).spotted())
                );
            }
            if battle.is_over() {
                break;
            }
            let order = pick(&battle, &mut random);
            let Ok(next) = battle.submit(order) else {
                unreachable!("Every choice is a legal order.");
            };
            outcome = next;
        }
    }
    // All of these came up with somebody unseen in them. The exact news about doors are in
    // `knowledge.rs` and `doors.rs`.
    let expected = [
        "grenade_exploded",
        "shot_fired",
        "unit_killed",
        "unit_revealed",
    ];
    let expected = expected.map(|kind| format!("\"{kind}\""));
    let missing = expected.iter().find(|&kind| !kinds.contains(kind));
    assert_eq!(missing, None);
}

#[test]
fn the_order_in_which_a_setup_lists_things_changes_nothing() {
    let mut setup = crowded();
    let mut second = setup.map.links.first().cloned();
    if let Some(ladder) = &mut second {
        (ladder.a, ladder.b) = (at(5, 6), upstairs(5, 5, 1));
    }
    setup.map.links.extend(second);
    let mut backward = setup.clone();
    backward.map.terrain.reverse();
    backward.map.tiles.reverse();
    backward.map.obstacles.reverse();
    backward.map.links.reverse();
    backward.units.reverse();
    let happened = [setup, backward].map(|setup| {
        let Ok((mut battle, mut start)) = Battle::new(setup) else {
            unreachable!("The setup is fine.");
        };
        // The first event is the setup itself, and a team is told its own part of that first. Both
        // are in the order of the lists, so they have to differ.
        start.events.remove(0);
        for news in start.learned.values_mut() {
            news.remove(0);
        }
        // This makes the hut fall. After it, the bots break glass and destroy a door.
        let throw = Order::ThrowGrenade {
            unit: 1,
            at: at(3, 4),
        };
        let Ok(thrown) = battle.submit(throw) else {
            unreachable!("The throw is allowed.");
        };
        let Ok(steps) = play(&mut battle) else {
            unreachable!("Bots give only orders that are allowed.");
        };
        let steps = steps.into_iter().map(|(outcome, _)| outcome);
        [start, thrown].into_iter().chain(steps).collect::<Vec<_>>()
    });
    let [forward, backward] = happened;
    assert!(forward.len() > 22, "{}", forward.len());
    assert_eq!(forward, backward);
}

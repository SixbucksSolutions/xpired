use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::events::{Event, Order, TeamId, UnitSetup};
use xpired_engine::map_data::{HIGH, LOW, WEST_EDGE};

use crate::helpers::{
    Fight, alien, at, door, edge, field, hut, pane, raise, shots, soldier, upstairs, wall,
};

const fn overwatch(unit: u32) -> Order {
    Order::Overwatch { unit }
}

/// Write down what happened, one line for each event that matters here.
#[expect(
    clippy::wildcard_enum_match_arm,
    reason = "The rest does not matter here"
)]
fn happened(events: &[Event]) -> Vec<String> {
    let line = |event: &Event| match event {
        Event::ShotFired {
            unit,
            reaction,
            result,
            ..
        } => Some(format!("{unit} fires: {result:?}, {reaction}")),
        Event::UnitMoved { unit, to } => Some(format!("{unit} at {}, {}", to.x, to.y)),
        Event::UnitSpotted { unit, .. } => Some(format!("{unit} spotted")),
        Event::UnitDamaged { unit, hp, .. } => Some(format!("{unit} has {hp}")),
        Event::ObstacleDamaged { obstacle, .. } => Some(format!("Obstacle {obstacle} hit")),
        _ => None,
    };
    events.iter().filter_map(line).collect()
}

#[test]
fn a_watcher_fires_once_after_the_first_step_in_view() {
    let mut watcher = soldier(1, at(1, 1));
    watcher.sight = 7;
    // On overwatch, not even this is critical.
    watcher.weapon.critical = 1_000;
    let units = vec![watcher, alien(2, at(10, 1))];
    let glass = pane(4, edge(4, 1, WEST_EDGE));
    // A shot on overwatch has 70 percent of the usual chance: 49 of 70. So 49 just hits. The 2 is
    // the damage, with no roll for a critical hit in between.
    let mut fight = Fight::new(field(12, 3, vec![glass]), units, &[49, 2]);
    fight.give(overwatch(1));
    fight.end_turn();
    let events = fight.walk(2, &[at(9, 1), at(8, 1), at(7, 1)]);
    let expected = [
        "2 at 9, 1",
        "2 at 8, 1",
        "2 spotted",
        "1 fires: Hit, true",
        "Obstacle 4 hit",
        "2 has 3",
        "2 at 7, 1",
    ];
    assert_eq!(happened(&events), expected);
}

#[test]
fn a_shot_on_overwatch_has_70_percent_of_the_chance_before_its_limits() {
    for (aim, height, is_covered, chance) in [
        (70, 0, false, 49),
        // 70 percent of 71 are 49.7, which is rounded down.
        (71, 0, false, 49),
        // Height (+20) and cover (-20) come first, and the limits come last.
        (70, 8, false, 63),
        (70, 0, true, 35),
        (200, 0, false, 95),
        (5, 0, false, 5),
    ] {
        let fence = is_covered.then(|| wall(1, edge(8, 1, WEST_EDGE), LOW));
        let map = field(12, 3, fence.into_iter().collect());
        let hill = raise(map, |tile| if tile.x < 2 { height } else { 0 });
        let mut watcher = soldier(1, at(1, 1));
        watcher.aim = aim;
        let mut fight = Fight::new(hill, vec![watcher, alien(2, at(8, 0))], &[100]);
        fight.give(overwatch(1));
        fight.end_turn();
        let fired = shots(&fight.walk(2, &[at(8, 1)]));
        assert_eq!(fired.first().map(|shot| shot.chance), Some(chance));
    }
}

#[test]
fn watchers_fire_in_the_order_of_their_ids_until_the_target_is_dead() {
    let mut weak = alien(9, at(9, 1));
    weak.hp = 2;
    let units = vec![
        soldier(3, at(1, 0)),
        soldier(1, at(1, 1)),
        soldier(2, at(1, 2)),
        weak,
        alien(8, at(11, 1)),
    ];
    // Unit 1 misses with the 100. Unit 2 hits with the 1 and does 2 damage, which is enough.
    let mut fight = Fight::new(field(12, 3, vec![]), units, &[100, 1, 2]);
    for unit in [3, 2, 1] {
        fight.give(overwatch(unit));
    }
    fight.end_turn();
    let events = fight.walk(9, &[at(8, 1), at(7, 1)]);
    let who: Vec<u32> = shots(&events).iter().map(|shot| shot.unit).collect();
    assert_eq!(who, [1, 2]);
    assert_eq!(fight.position(9), Some(at(8, 1)));
    let watching = fight.0.unit(3).map(Unit::is_on_overwatch);
    assert_eq!(watching, Some(true));
}

#[test]
fn overwatch_ends_when_the_next_turn_of_its_team_starts() {
    let units = vec![soldier(1, at(1, 1)), alien(2, at(9, 1))];
    let mut fight = Fight::new(field(12, 3, vec![]), units, &[]);
    fight.give(overwatch(1));
    let watching = |fight: &Fight| {
        let state = |unit: &Unit| (unit.is_on_overwatch(), unit.actions());
        fight.0.unit(1).map(state)
    };
    assert_eq!(watching(&fight), Some((true, 0)));
    fight.end_turn();
    assert_eq!(watching(&fight), Some((true, 0)));
    fight.end_turn();
    assert_eq!(watching(&fight), Some((false, 2)));
}

#[test]
fn nobody_fires_at_somebody_who_steps_out_of_view() {
    // The alien starts beside the southern end of a wall, and its first step leads behind the wall.
    let ids = (1..).zip(0..5);
    let screen = ids.map(|(id, y)| wall(id, edge(6, y, WEST_EDGE), HIGH));
    let units = vec![soldier(1, at(1, 1)), alien(2, at(6, 5))];
    let mut fight = Fight::new(field(12, 6, screen.collect()), units, &[]);
    assert!(fight.0.known(TeamId::Soldiers).spotted().contains(&2));
    fight.give(overwatch(1));
    fight.end_turn();
    let events = fight.walk(2, &[at(7, 4)]);
    assert!(events.contains(&Event::UnitLost {
        team: TeamId::Soldiers,
        unit: 2
    }));
}

#[test]
fn a_watcher_fires_when_a_door_opens_and_a_dead_unit_does_not_go_through() {
    // The door and two walls hide the alien. Its order is to go through the door, and it dies on
    // the tile in front of it.
    let closed = door(1, edge(6, 1, WEST_EDGE), false);
    let mut obstacles = vec![closed];
    for (id, y) in [(2, 0), (3, 2)] {
        obstacles.push(wall(id, edge(6, y, WEST_EDGE), HIGH));
    }
    let mut weak = alien(2, at(6, 1));
    weak.hp = 1;
    let units = vec![soldier(1, at(1, 1)), weak, alien(3, at(11, 0))];
    let mut fight = Fight::new(field(12, 3, obstacles), units, &[1, 2]);
    fight.give(overwatch(1));
    fight.end_turn();
    let events = fight.walk(2, &[at(5, 1)]);
    // There is no step after the shot.
    let expected = ["2 spotted", "1 spotted", "1 fires: Hit, true", "2 has 0"];
    assert_eq!(happened(&events), expected);
    assert_eq!(fight.position(2), Some(at(6, 1)));
}

#[test]
fn using_a_door_or_throwing_in_view_does_not_set_off_overwatch() {
    // Rows 0 and 2 are open, so the soldier sees both aliens all the time.
    let units = vec![soldier(1, at(1, 1)), alien(2, at(6, 1)), alien(3, at(5, 0))];
    let map = field(12, 3, vec![door(1, edge(6, 1, WEST_EDGE), false)]);
    // No rolls: a shot would stop the test.
    let mut fight = Fight::new(map, units, &[]);
    fight.give(overwatch(1));
    fight.end_turn();
    fight.give(Order::UseDoor { unit: 2, door: 1 });
    fight.throw(3, at(8, 0));
    let spotted = fight.0.known(TeamId::Soldiers).spotted();
    assert_eq!(spotted.iter().collect::<Vec<_>>(), [&2, &3]);
    assert_eq!(fight.0.unit(1).map(Unit::is_on_overwatch), Some(true));
}

#[test]
fn falling_in_view_does_not_set_off_overwatch() {
    let units = vec![
        soldier(1, at(0, 4)),
        soldier(2, at(5, 9)),
        alien(3, upstairs(5, 5, 1)),
    ];
    let mut fight = Fight::new(hut(12), units, &[]);
    fight.throw(1, at(3, 4));
    fight.give(overwatch(2));
    fight.end_turn();
    fight.end_turn();
    assert_eq!(fight.position(3), Some(at(5, 5)));
    assert!(fight.0.known(TeamId::Soldiers).spotted().contains(&3));
}

#[test]
fn a_dead_watcher_does_not_fire() {
    let weak = UnitSetup {
        hp: 3,
        ..soldier(1, at(2, 1))
    };
    // The other soldier sees the alien too, so nothing but the death of the first keeps them from
    // firing.
    let units = vec![
        weak,
        soldier(2, at(0, 2)),
        alien(3, at(7, 1)),
        alien(4, at(9, 1)),
    ];
    let mut fight = Fight::new(field(12, 3, vec![]), units, &[]);
    fight.give(overwatch(1));
    fight.end_turn();
    fight.throw(3, at(2, 1));
    assert_eq!(fight.hp(1), 0);
    fight.walk(4, &[at(8, 1)]);
}

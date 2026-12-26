//! Where each event happens, and that this gives nobody away.

use xpired_engine::battle::Battle;
use xpired_engine::events::{Event, Order, Outcome, TeamId};
use xpired_engine::map_data::{HIGH, LOW, NORTH_EDGE, Position, WEST_EDGE};
use xpired_scene::showing::{Change, changes_since};
use xpired_scene::things::Scene;

use crate::helpers::{
    Fight, a_crate, alien, at, door, edge, field, from_both_sides, hut, other_team, soldier,
    upstairs, wall,
};

/// Say whether everybody learns of this and where it is, whoever did it.
fn is_public(event: &Event) -> bool {
    matches!(
        event,
        Event::ObstacleDamaged { .. }
            | Event::BuildingWeakened { .. }
            | Event::BuildingCollapsed { .. }
            | Event::DoorUsed { .. }
            | Event::DoorBlocked { .. }
    )
}

/// Return the positions of everything public. An enemy can stand on one of those by chance. So they have to be
/// the same for a team that sees that enemy and for one that does not.
pub(crate) fn public(changes: &[Change]) -> Vec<&[Position]> {
    let public = changes.iter().filter(|change| is_public(&change.event));
    public.map(|change| change.r#where.as_slice()).collect()
}

/// List every tile on which an enemy stood during an order, for all who are still alive after it. `before` has
/// where they stood when it was given.
pub(crate) fn enemies(
    battle: &Battle,
    team: TeamId,
    before: &[(u32, Position)],
    outcome: &Outcome,
) -> Vec<(u32, Position)> {
    let moves = outcome.events.iter().filter_map(|event| match event {
        Event::UnitMoved { unit, to } => Some((*unit, *to)),
        _ => None,
    });
    let all = before.iter().copied().chain(moves);
    let is_enemy = |&(id, _): &(u32, Position)| {
        battle
            .units()
            .iter()
            .any(|unit| unit.id() == id && battle.team_of(id) != Some(team))
    };
    all.filter(is_enemy).chain(standing(battle, team)).collect()
}

/// List where every living enemy stands.
pub(crate) fn standing(battle: &Battle, team: TeamId) -> Vec<(u32, Position)> {
    let units = battle.units();
    let enemies = units
        .iter()
        .filter(|unit| battle.team_of(unit.id()) != Some(team));
    enemies.map(|unit| (unit.id(), unit.position())).collect()
}

/// Check the positions of one change. `screen` is what the team sees before it, and `enemies` is the truth.
pub(crate) fn check(screen: &Scene, change: &Change, enemies: &[(u32, Position)], place: &str) {
    let (event, positions) = (&change.event, &change.r#where);
    let is_nowhere = matches!(
        event,
        Event::TeamBriefed(_)
            | Event::TurnStarted { .. }
            | Event::OrderGiven { .. }
            | Event::SightChanged { .. }
            | Event::BattleEnded { .. }
    );
    assert_eq!(positions.is_empty(), is_nowhere, "{place}: {change:?}");
    let is_pair = matches!(
        event,
        Event::ShotFired { .. } | Event::GrenadeExploded { .. }
    );
    assert!(positions.len() <= 1 + usize::from(is_pair), "{place}");
    let mut there = positions.iter().map(|at| screen.tiles.contains_key(at));
    assert!(there.all(|there| there), "{place}: No tile for {event:?}");
    if is_public(event) {
        return;
    }
    for (id, at) in enemies {
        if positions.contains(at) && !screen.units.contains_key(id) {
            let told = serde_json::to_string(event).unwrap_or_default();
            let at = format!("[{},{},{}]", at.x, at.y, at.level);
            assert!(told.contains(&at), "{place}: {at} gives {id} away. {told}");
        }
    }
}

/// Return the positions of every event of one kind, as a team is told.
fn places(fight: &Fight, team: TeamId, is_it: fn(&Event) -> bool) -> Vec<Vec<Position>> {
    let changes = changes_since(&fight.learned_by(team), 0).into_iter();
    let those = changes.filter(|change| is_it(&change.event));
    those.map(|change| change.r#where).collect()
}

const fn is_shot(event: &Event) -> bool {
    matches!(event, Event::ShotFired { .. })
}

const fn is_grenade(event: &Event) -> bool {
    matches!(event, Event::GrenadeExploded { .. })
}

#[test]
fn a_shot_is_from_the_shooter_to_the_target_and_out_of_the_dark_from_the_last_tile_out_of_view() {
    // Unit 1 stands behind a high wall and leans out to the north. Unit 2 sees only 3 tiles far in the second
    // battle. The first of those that it does not see is (3, 0).
    let map = field(9, 2, vec![wall(1, edge(1, 1, WEST_EDGE), HIGH)]);
    for (sight, first) in [(10, at(0, 1)), (3, at(3, 0))] {
        let mut target = alien(2, at(7, 1));
        target.sight = sight;
        let units = vec![soldier(1, at(0, 1)), target];
        let mut fight = Fight::new(map.clone(), units, &[100]);
        let events = fight.shoot(1, 2);
        let mut starts = events.iter().filter_map(|event| match event {
            Event::ShotFired { start, .. } => Some(*start),
            _ => None,
        });
        assert_eq!(starts.next(), Some(at(0, 0)), "It has to lean.");
        let of = |team| places(&fight, team, is_shot);
        assert_eq!(of(TeamId::Soldiers), [[at(0, 1), at(7, 1)]]);
        assert_eq!(of(TeamId::Aliens), [[first, at(7, 1)]], "Sight {sight}");
        // Who sees unit 1 needs no event for this.
        let is_revealed = |event: &Event| matches!(event, Event::UnitRevealed { .. });
        let revealed = places(&fight, TeamId::Aliens, is_revealed).concat();
        let expected: &[_] = if sight == 3 { &[first] } else { &[] };
        assert_eq!(revealed, expected);
    }
}

#[test]
fn a_grenade_is_from_whoever_throws_it_only_when_the_team_sees_them() {
    for (sight, expected) in [(10, vec![at(0, 0), at(4, 0)]), (3, vec![at(4, 0)])] {
        let mut other = alien(2, at(7, 0));
        other.sight = sight;
        let units = [soldier(1, at(0, 0)), other];
        for (team, mut fight) in from_both_sides(&field(9, 1, vec![]), &units) {
            fight.throw(1, at(4, 0));
            let of = |team| places(&fight, team, is_grenade);
            assert_eq!(of(team), [[at(0, 0), at(4, 0)]]);
            assert_eq!(of(other_team(team)), [expected.as_slice()], "Sight {sight}");
        }
    }
}

#[test]
fn a_grenade_at_the_own_feet_has_one_position() {
    let units = vec![soldier(1, at(0, 0)), alien(2, at(7, 0))];
    let mut fight = Fight::new(field(9, 1, vec![]), units, &[]);
    fight.throw(1, at(0, 0));
    assert_eq!(places(&fight, TeamId::Aliens, is_grenade), [[at(0, 0)]]);
}

#[test]
fn whoever_dies_does_so_where_they_stood() {
    let mut target = alien(2, at(4, 0));
    target.hp = 4;
    let units = vec![soldier(1, at(0, 0)), target];
    let mut fight = Fight::new(field(8, 1, vec![]), units, &[1, 100, 4]);
    fight.shoot(1, 2);
    for team in [TeamId::Soldiers, TeamId::Aliens] {
        let is_hurt = |event: &Event| matches!(event, Event::UnitDamaged { .. });
        assert_eq!(places(&fight, team, is_hurt), [[at(4, 0)]]);
        let is_dead = |event: &Event| matches!(event, Event::UnitKilled { .. });
        assert_eq!(places(&fight, team, is_dead), [[at(4, 0)]]);
    }
}

#[test]
fn whoever_goes_out_of_view_does_so_where_they_were_last_seen() {
    // Unit 2 sees only 4 tiles far, and unit 1 goes on after it is out of view.
    let mut other = alien(2, at(0, 0));
    other.sight = 4;
    let units = [soldier(1, at(3, 0)), other];
    for (team, mut fight) in from_both_sides(&field(9, 1, vec![]), &units) {
        fight.walk(1, &[at(4, 0), at(5, 0), at(6, 0), at(7, 0)]);
        let is_lost = |event: &Event| matches!(event, Event::UnitLost { .. });
        let lost = places(&fight, other_team(team), is_lost);
        assert_eq!(lost, [[at(5, 0)]], "{team:?}");
        let is_seen = |event: &Event| matches!(event, Event::EnemySighted { .. });
        let seen = places(&fight, other_team(team), is_seen);
        assert_eq!(seen, [[at(3, 0)]], "{team:?}");
        let is_step = |event: &Event| matches!(event, Event::UnitMoved { .. });
        let steps = places(&fight, team, is_step);
        assert_eq!(steps, [4, 5, 6, 7].map(|x| [at(x, 0)]), "{team:?}");
    }
}

#[test]
fn a_door_is_where_it_is_whoever_uses_it() {
    let obstacles = vec![
        door(1, edge(4, 1, WEST_EDGE), false),
        wall(2, edge(4, 0, WEST_EDGE), HIGH),
        wall(3, edge(4, 2, WEST_EDGE), HIGH),
    ];
    // Until the door is open, neither team sees the other one.
    let units = [soldier(1, at(3, 1)), alien(2, at(7, 1))];
    for (team, mut fight) in from_both_sides(&field(8, 3, obstacles), &units) {
        fight.give(Order::UseDoor { unit: 1, door: 1 });
        for team in [team, other_team(team)] {
            let is_door = |event: &Event| matches!(event, Event::DoorUsed { .. });
            assert_eq!(places(&fight, team, is_door), [[at(4, 1)]], "{team:?}");
        }
    }
}

#[test]
fn a_building_is_about_to_collapse_and_collapses_in_its_middle_on_the_ground() {
    // A shed of three tiles joins the hut in the west. So all of it is an L, and (3, 5) is nearest to the rest.
    let mut map = hut(12);
    for building in &mut map.structures {
        building.tiles.reverse();
        building.tiles.extend([at(3, 5), at(2, 5), at(1, 5)]);
    }
    let units = vec![soldier(1, at(0, 4)), alien(2, at(11, 11))];
    let mut fight = Fight::new(map, units, &[]);
    fight.throw(1, at(3, 4));
    fight.end_turn();
    fight.end_turn();
    let is_building = |event: &Event| {
        matches!(
            event,
            Event::BuildingWeakened { .. } | Event::BuildingCollapsed { .. }
        )
    };
    for team in [TeamId::Soldiers, TeamId::Aliens] {
        assert_eq!(places(&fight, team, is_building), [[at(3, 5)], [at(3, 5)]]);
    }
}

#[test]
fn an_obstacle_is_on_a_tile_that_is_there() {
    // A wall at the eastern end of the map, one at its southern end, a railing with a floor only in the west,
    // one beside no floor at all, and a crate.
    let mut map = hut(12);
    let railing = |id, x| {
        let mut railing = wall(id, edge(x, 4, WEST_EDGE), LOW);
        railing.edge = railing.edge.map(|mut edge| {
            edge.level = 1;
            edge
        });
        railing
    };
    map.obstacles.extend([
        wall(11, edge(12, 3, WEST_EDGE), HIGH),
        wall(12, edge(3, 12, NORTH_EDGE), HIGH),
        railing(13, 6),
        railing(14, 9),
        a_crate(15, at(8, 8), LOW),
    ]);
    let units = vec![soldier(1, at(0, 4)), alien(2, at(11, 11))];
    let mut learned = Fight::new(map, units, &[]).learned_by(TeamId::Soldiers);
    let known = learned.len();
    learned.extend((11..=15).map(|obstacle| Event::ObstacleDamaged {
        obstacle,
        amount: 1,
        hp: 1,
    }));
    let changes = changes_since(&learned, known).into_iter();
    let positions: Vec<_> = changes.flat_map(|change| change.r#where).collect();
    let expected = [at(11, 3), at(3, 11), upstairs(5, 4, 1), at(9, 4), at(8, 8)];
    assert_eq!(positions, expected);
}

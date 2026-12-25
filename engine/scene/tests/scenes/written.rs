//! Small battles for what the comparison cannot say: the words, and what a team must not find out.

use xpired_engine::events::{Event, Order, TeamId};
use xpired_engine::map_data::{
    Edge, HIGH, HIGH_COVER, LOW, LOW_COVER, NORTH_EDGE, Position, STOREY, WEST_EDGE,
};
use xpired_scene::showing::{Change, changes_since, scene_after};
use xpired_scene::things::{Scene, Unit};

use crate::helpers::{
    Fight, a_crate, alien, at, door, edge, field, floor, from_both_sides, hut, other_team, pane,
    raise, soldier, upstairs, wall,
};

const MARKER_LINE: [&str; 2] = [
    " An alien was last seen in there. It may have died.",
    " A soldier was last seen in there. They may have died.",
];

fn scene(fight: &Fight, team: TeamId) -> Scene {
    scene_after(&fight.learned_by(team)).0
}

/// Return the change of the collapse.
fn collapse(fight: &Fight, team: TeamId) -> Option<Change> {
    let changes = changes_since(&fight.learned_by(team), 0);
    let mut changes = changes.into_iter();
    changes.find(|change| matches!(change.event, Event::BuildingCollapsed { .. }))
}

/// Unit 3 sees its enemies in the hut and goes away. Then the hut falls. In one battle, unit 9 leaves first,
/// and in the other one it dies in there. The team of unit 3 notices neither.
fn unseen_collapse(inside: &[Position], leaves: bool) -> [(TeamId, Fight); 2] {
    let mut units = vec![soldier(1, at(0, 4)), soldier(3, at(5, 11))];
    units.push(alien(2, at(11, 0)));
    units.extend((9..).zip(inside).map(|(id, &tile)| alien(id, tile)));
    for (unit, sight) in units.iter_mut().zip([3, 6]) {
        unit.sight = sight;
    }
    from_both_sides(&hut(12), &units).map(|(team, mut fight)| {
        fight.walk(3, &[at(6, 11), at(7, 11), at(8, 11)]);
        fight.throw(1, at(3, 4));
        assert_eq!(scene(&fight, team).markers.len(), inside.len(), "{team:?}");
        fight.end_turn();
        if leaves {
            fight.walk(9, &[at(5, 4), at(5, 3), at(6, 2)]);
        }
        fight.end_turn();
        (team, fight)
    })
}

#[test]
fn a_collapse_says_the_same_about_a_marker_whether_or_not_somebody_died() {
    let alive = unseen_collapse(&[at(5, 5)], true);
    let dead = unseen_collapse(&[at(5, 5)], false);
    for (((team, alive), (_, dead)), marker) in alive.iter().zip(&dead).zip(MARKER_LINE) {
        assert_eq!((alive.hp(9), dead.hp(9)), (5, 0));
        let all = changes_since(&alive.learned_by(*team), 0);
        assert_eq!(all, changes_since(&dead.learned_by(*team), 0));
        let change = collapse(dead, *team);
        let text = change.as_ref().and_then(|change| change.text.clone());
        assert_eq!(text, Some(format!("Collapsed: Hut.{marker}")));
        assert_eq!(change.map(|change| change.gone.markers), Some(vec![9]));
        assert!(scene(dead, *team).markers.is_empty());
        assert_eq!(scene(dead, *team).units.keys().max(), Some(&3), "{team:?}");
    }
}

#[test]
fn a_collapse_counts_every_marker_and_the_roof_too() {
    // Only the roof first, and then the roof and the ground floor.
    let roof = upstairs(5, 5, 1);
    for ((team, fight), marker) in unseen_collapse(&[roof], false).iter().zip(MARKER_LINE) {
        let text = collapse(fight, *team).and_then(|change| change.text);
        assert_eq!(text, Some(format!("Collapsed: Hut.{marker}")));
    }
    let both = unseen_collapse(&[roof, at(5, 5)], false);
    for ((team, fight), enemies) in both.iter().zip(["aliens", "soldiers"]) {
        let text = collapse(fight, *team).and_then(|change| change.text);
        let marker = format!(" 2 {enemies} were last seen in there. They may have died.");
        assert_eq!(text, Some(format!("Collapsed: Hut.{marker}")));
    }
}

#[test]
fn a_collapse_without_a_marker_says_nothing_about_anybody() {
    // The soldiers see one alien die in there, and nobody saw the other one.
    let units = vec![
        soldier(1, at(0, 4)),
        alien(2, at(11, 11)),
        alien(9, upstairs(4, 4, 1)),
    ];
    let mut fight = Fight::new(hut(12), units, &[]);
    fight.throw(1, at(3, 4));
    fight.end_turn();
    fight.end_turn();
    let text = collapse(&fight, TeamId::Aliens).and_then(|change| change.text);
    assert_eq!(text.as_deref(), Some("Collapsed: Hut."));
}

#[test]
fn whoever_dies_on_a_roof_that_falls_lies_on_the_ground() {
    let roof = upstairs(4, 4, 1);
    let units = vec![soldier(1, at(0, 4)), alien(2, at(11, 11)), alien(9, roof)];
    let ground = raise(hut(12), |_| 3);
    let mut fight = Fight::new(ground, units, &[]);
    fight.throw(1, at(3, 4));
    let place = |fight: &Fight| {
        let scene = scene(fight, TeamId::Aliens);
        let unit = scene.units.get(&9);
        unit.map(|unit| (unit.at, unit.height, unit.is_dead))
    };
    assert_eq!(place(&fight), Some((roof, STOREY + 3, false)));
    fight.end_turn();
    fight.end_turn();
    assert_eq!(place(&fight), Some((at(4, 4), 3, true)));
}

#[test]
fn a_body_stays_where_it_was_when_there_is_not_even_ground_below() {
    let roof = upstairs(4, 4, 1);
    let mut map = hut(12);
    let hole = at(4, 4);
    map.tiles.retain(|tile| tile.at != hole);
    for building in &mut map.structures {
        building.tiles.retain(|&tile| tile != hole);
    }
    let units = vec![soldier(1, at(0, 4)), alien(2, at(11, 11)), alien(9, roof)];
    let mut fight = Fight::new(map, units, &[]);
    fight.throw(1, at(3, 4));
    fight.end_turn();
    fight.end_turn();
    let scene = scene(&fight, TeamId::Aliens);
    let unit = scene.units.get(&9);
    let place = unit.map(|unit| (unit.at, unit.height, unit.is_dead));
    assert_eq!(place, Some((roof, STOREY, true)));
}

#[test]
fn a_shot_out_of_the_dark_leaves_no_marker_and_names_nobody() {
    // The alien sees 10 tiles far, and the soldier only 3.
    let mut blind = soldier(1, at(0, 0));
    blind.sight = 3;
    let units = vec![blind, alien(2, at(8, 0))];
    let mut fight = Fight::new(field(12, 1, vec![]), units, &[100]);
    fight.end_turn();
    let known = fight.learned_by(TeamId::Soldiers).len();
    fight.shoot(2, 1);
    let changes = changes_since(&fight.learned_by(TeamId::Soldiers), known);
    let texts: Vec<_> = changes
        .iter()
        .map(|change| change.text.as_deref())
        .collect();
    assert_eq!(
        texts,
        [
            Some("Somebody out of view fires at Unit 1 and misses."),
            Some("Somebody out of view has given away where they are."),
        ]
    );
    let scene = scene(&fight, TeamId::Soldiers);
    assert!(scene.markers.is_empty());
    assert!(scene.units.keys().eq(&[1]));
}

#[test]
fn both_sides_of_a_held_door_read_what_they_know() {
    let obstacles = vec![
        door(1, edge(4, 1, WEST_EDGE), false),
        wall(2, edge(4, 0, WEST_EDGE), HIGH),
        wall(3, edge(4, 2, WEST_EDGE), HIGH),
    ];
    let units = [soldier(1, at(3, 1)), alien(9, at(4, 1))];
    for (team, mut fight) in from_both_sides(&field(8, 3, obstacles), &units) {
        fight.walk(1, &[at(4, 1)]);
        let blocked = |team| {
            let changes = changes_since(&fight.learned_by(team), 0);
            let mut texts = changes.into_iter().filter_map(|change| change.text);
            texts.find(|text| text.contains("door"))
        };
        for other in fight.0.teams() {
            let who = if other == team {
                "Unit 1"
            } else {
                "Somebody out of view"
            };
            let text = format!("{who} cannot open the door. Something is in its way.");
            assert_eq!(blocked(other), Some(text), "{team:?}");
            assert!(scene(&fight, other).markers.is_empty());
        }
    }
}

#[test]
fn obstacles_stand_on_the_higher_side_and_glass_reaches_as_far_as_a_shot_breaks_it() {
    // The eastern half is 2 higher.
    let mut fence = wall(4, edge(5, 1, NORTH_EDGE), 0);
    "wire fence".clone_into(&mut fence.kind);
    let mut truck = a_crate(5, at(3, 2), HIGH);
    truck.tiles.push(at(4, 2));
    let obstacles = vec![
        wall(1, edge(4, 0, WEST_EDGE), HIGH),
        a_crate(2, at(1, 0), 4),
        pane(3, edge(6, 0, WEST_EDGE)),
        fence,
        truck,
    ];
    let map = raise(
        field(8, 3, obstacles),
        |tile| if tile.x > 3 { 2 } else { 0 },
    );
    let units = vec![soldier(1, at(0, 0)), alien(2, at(7, 0))];
    let scene = scene(&Fight::new(map, units, &[]), TeamId::Soldiers);
    let heights = scene.obstacles.values().map(|each| (each.foot, each.top));
    let heights: Vec<_> = heights.collect();
    // The truck begins at its lower tile, so there is no gap below it, and is 8 high above the other one.
    assert_eq!(heights, [(2, 10), (0, 4), (2, 10), (2, 2), (0, 10)]);
}

#[test]
fn a_wall_that_two_roofs_share_comes_down_to_the_one_that_is_left() {
    // The hut has a roof at 8. Beside it is a platform on level 1 that is only 6 high and belongs to nobody,
    // and a railing stands between the two.
    let mut map = hut(12);
    map.tiles.push(floor(upstairs(6, 4, 1), 6));
    let mut railing = wall(9, edge(6, 4, WEST_EDGE), 4);
    railing.edge = railing.edge.map(|edge| Edge { level: 1, ..edge });
    map.obstacles.push(railing);
    let units = vec![soldier(1, at(0, 4)), alien(2, at(11, 11))];
    let mut fight = Fight::new(map, units, &[]);
    fight.throw(1, at(3, 4));
    let railing = |fight: &Fight| {
        let scene = scene(fight, TeamId::Soldiers);
        scene.obstacles.get(&9).map(|there| (there.foot, there.top))
    };
    assert_eq!(railing(&fight), Some((8, 12)));
    fight.give(Order::EndTurn {});
    fight.give(Order::EndTurn {});
    assert_eq!(railing(&fight), Some((6, 10)));
}

/// Return the units that the first event of this kind changes for a team, as they were right before it and
/// as they are after it.
fn changed_units(fight: &Fight, team: TeamId, is_it: fn(&Event) -> bool) -> [Vec<Unit>; 2] {
    let learned = fight.learned_by(team);
    let number = learned.iter().take_while(|event| !is_it(event)).count();
    let (before, _) = scene_after(&learned[..number]);
    let changed = &changes_since(&learned, number)[0].changed.units;
    let old = changed.keys().map(|id| before.units[id].clone());
    [old.collect(), changed.values().cloned().collect()]
}

#[test]
fn whoever_is_behind_a_crate_has_no_cover_when_it_breaks() {
    // The grenade reaches the crate, and not the unit behind it.
    let map = field(8, 1, vec![a_crate(1, at(5, 0), LOW)]);
    let units = [soldier(1, at(0, 0)), alien(2, at(6, 0))];
    for (team, mut fight) in from_both_sides(&map, &units) {
        fight.throw(1, at(3, 0));
        assert_eq!((fight.wall_hp(1), fight.hp(2)), (None, 5));
        for team in [team, other_team(team)] {
            let is_it = |event: &Event| matches!(event, Event::ObstacleDamaged { .. });
            let [mut units, after] = changed_units(&fight, team, is_it);
            assert_eq!((units.len(), units[0].id), (1, 2), "{team:?}");
            assert_eq!(units[0].cover, [0, 0, 0, LOW_COVER]);
            units[0].cover = [0; 4];
            assert_eq!(units, after, "Nothing else is different.");
        }
    }
}

#[test]
fn whoever_stands_beside_a_door_has_no_cover_when_somebody_unseen_opens_it() {
    let obstacles = vec![
        door(1, edge(4, 1, WEST_EDGE), false),
        wall(2, edge(4, 0, WEST_EDGE), HIGH),
        wall(3, edge(4, 2, WEST_EDGE), HIGH),
    ];
    let units = [soldier(1, at(4, 1)), alien(2, at(3, 1))];
    for (team, mut fight) in from_both_sides(&field(8, 3, obstacles), &units) {
        fight.give(Order::UseDoor { unit: 1, door: 1 });
        let is_it = |event: &Event| matches!(event, Event::DoorUsed { .. });
        // Each team sees only its own unit until the door is open.
        let [mut units, after] = changed_units(&fight, other_team(team), is_it);
        assert_eq!((units.len(), units[0].id), (1, 2), "{team:?}");
        assert_eq!(units[0].cover, [0, HIGH_COVER, 0, 0]);
        units[0].cover = [0; 4];
        assert_eq!(units, after, "Nothing else is different.");
    }
}

#[test]
fn the_dead_have_no_cover() {
    // The shot hits, is not critical and takes 4 of the 4 health. The crate is still there.
    let mut target = alien(2, at(4, 0));
    target.hp = 4;
    let map = field(8, 1, vec![a_crate(1, at(5, 0), LOW)]);
    let mut fight = Fight::new(map, vec![soldier(1, at(0, 0)), target], &[1, 100, 4]);
    let cover = |fight: &Fight| {
        let unit = &scene(fight, TeamId::Aliens).units[&2];
        (unit.is_dead, unit.cover)
    };
    assert_eq!(cover(&fight), (false, [0, LOW_COVER, 0, 0]));
    fight.shoot(1, 2);
    assert_eq!(cover(&fight), (true, [0; 4]));
}

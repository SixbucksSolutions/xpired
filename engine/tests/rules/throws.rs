//! Where a grenade can fly, and what it breaks on its way.

use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::battle::terrain_grid::TerrainGrid;
use xpired_engine::bots::{HUNTER, next_order};
use xpired_engine::events::{Event, Grenade, Order, TeamId};
use xpired_engine::explosions::can_throw;
use xpired_engine::map_data::{Edge, HIGH, LOW, MapData, ObstacleData, STOREY, WEST_EDGE};

use crate::helpers::{
    Fight, a_crate, alien, at, edge, field, floor, frag, grid, pane, raise, soldier, upstairs, wall,
};

/// Something too high to throw over.
const TOWER: i32 = 3 * STOREY + 1;

const SOLID: &str = "Something solid is in the way of a throw to that tile.";

const fn throw(x: i32, y: i32) -> Order {
    Order::ThrowGrenade {
        unit: 1,
        at: at(x, y),
    }
}

/// Put a wall between two columns, in every row of a map that is 3 tiles high.
fn front(first_id: u32, x: i32, height: i32) -> Vec<ObstacleData> {
    let rows = (0..3).zip(first_id..);
    rows.map(|(y, id)| wall(id, edge(x, y, WEST_EDGE), height))
        .collect()
}

/// Put a ceiling over a whole map.
fn with_ceiling(mut map: MapData) -> MapData {
    let above = map
        .tiles
        .iter()
        .map(|tile| floor(upstairs(tile.at.x, tile.at.y, 1), STOREY));
    let above: Vec<_> = above.collect();
    map.tiles.extend(above);
    map
}

/// List what broke, each with its damage, and check that it broke before the grenade exploded.
fn broken_on_the_way(events: &[Event]) -> Vec<(u32, i32)> {
    let way = events
        .iter()
        .take_while(|event| !matches!(event, Event::GrenadeExploded { .. }));
    way.filter_map(|event| {
        let Event::ObstacleDamaged {
            obstacle,
            amount,
            hp: 0,
        } = event
        else {
            return None;
        };
        Some((*obstacle, *amount))
    })
    .collect()
}

#[test]
fn an_arc_goes_straight_up_to_a_point_above_its_middle_and_straight_down_again() {
    // For each edge on the way, the highest wall that a grenade gets past. Eyes are 6 above the
    // ground, and the middle of the way is 24 above the higher of the two tiles.
    let even = |tile: i32| if tile == 8 { 8 } else { 0 };
    for (hill, to, expected) in [
        (0, 8, vec![9, 15, 21, 21, 15, 9]),
        // With an odd distance, the highest point is right above an edge.
        (0, 7, vec![9, 16, 24, 16, 9]),
        // The last wall stands on the hill, which is 8 high.
        (8, 8, vec![10, 19, 27, 29, 23, 9]),
    ] {
        let highest = |x: i32| {
            let clears = |height: &i32| {
                let map = field(10, 1, vec![wall(1, edge(x, 0, WEST_EDGE), *height)]);
                let map = grid(&raise(map, |tile| if hill > 0 { even(tile.x) } else { 0 }));
                let there = can_throw(&map, at(2, 0), at(to, 0));
                assert_eq!(there, can_throw(&map, at(to, 0), at(2, 0)));
                there
            };
            (0..40).take_while(clears).last()
        };
        let found: Vec<_> = (3..=to).filter_map(highest).collect();
        assert_eq!(found, expected, "To column {to} on a hill of {hill}");
    }
}

/// Put a solid house on a row of tiles, with walls and floors up to its roof.
fn with_house(depth: i32, storeys: i32, has_low_wall: bool) -> TerrainGrid {
    let sides = [7, 7 + depth];
    let mut map = field(24, 1, vec![]);
    let mut add = |x, level, height| {
        let place = Edge {
            level,
            ..edge(x, 0, WEST_EDGE)
        };
        let id = map.obstacles.len().try_into().unwrap_or_default();
        map.obstacles.push(wall(id, place, height));
    };
    for x in sides {
        for level in 0..storeys {
            add(x, level, HIGH);
        }
        if has_low_wall {
            add(x, storeys, LOW);
        }
    }
    for level in 1..=storeys {
        let above = (7..7 + depth).map(|x| floor(upstairs(x, 0, level), STOREY * level));
        map.tiles.extend(above);
    }
    grid(&map)
}

#[test]
fn a_grenade_flies_over_a_low_house_and_not_over_a_deep_or_a_high_one() {
    let reach = frag().reach;
    for (storeys, has_low_wall, deepest) in [
        (1, false, 6),
        (1, true, 4),
        (2, false, 2),
        // The rules say none, but a house that is 1 deep is narrow enough.
        (2, true, 1),
        (3, false, 0),
    ] {
        let gets_over = |&depth: &i32| {
            let house = with_house(depth, storeys, has_low_wall);
            let ways = (0..7).flat_map(|x| (7 + depth..24).map(move |to| (x, to)));
            let mut near = ways.filter(|(x, to)| to - x <= reach.try_into().unwrap_or(0));
            near.any(|(x, to)| can_throw(&house, at(x, 0), at(to, 0)))
        };
        let found: Vec<i32> = (1..9).filter(gets_over).collect();
        let expected: Vec<i32> = (1..=deepest).collect();
        assert_eq!(
            found, expected,
            "{storeys} floors, low wall: {has_low_wall}"
        );
    }
}

#[test]
fn a_ceiling_stops_an_arc_and_not_a_line() {
    let mut map = field(9, 1, vec![]);
    map.tiles
        .extend((0..3).map(|x| floor(upstairs(x, 0, 1), 8)));
    assert!(can_throw(&grid(&map), at(1, 0), at(7, 0)));
    map.obstacles.push(wall(1, edge(4, 0, WEST_EDGE), HIGH));
    assert!(!can_throw(&grid(&map), at(1, 0), at(7, 0)));

    // A ceiling over the thrower alone is no problem when the arc gets out below it.
    let mut porch = field(9, 1, vec![wall(1, edge(4, 0, WEST_EDGE), HIGH)]);
    porch.tiles.push(floor(upstairs(1, 0, 1), 10));
    assert!(can_throw(&grid(&porch), at(1, 0), at(7, 0)));
}

#[test]
fn a_grenade_goes_along_any_line_of_sight_or_in_an_arc_from_the_own_tile() {
    let tower = |x| a_crate(1, at(x, 1), TOWER);
    let with_front = |mut obstacles: Vec<ObstacleData>| {
        obstacles.extend(front(10, 6, HIGH));
        obstacles
    };
    for (name, obstacles, expected) in [
        ("The thrower leans out", vec![tower(4)], "It is allowed."),
        ("The other end leans out", vec![tower(7)], "It is allowed."),
        ("An arc over a wall", with_front(vec![]), "It is allowed."),
        // From the tile that the thrower leans into, an arc would get over the wall.
        ("No arc after leaning", with_front(vec![tower(4)]), SOLID),
        ("Nothing gets through", front(10, 6, TOWER), SOLID),
    ] {
        // Somebody else sees the tile, and has nothing left to do. One grenade would kill the alien
        // and hurt no friend.
        let mut weak = alien(3, at(8, 1));
        weak.hp = 1;
        let units = vec![soldier(1, at(3, 1)), soldier(2, at(11, 1)), weak];
        let mut fight = Fight::new(field(12, 3, obstacles), units, &[]);
        let answer = fight.0.check(&throw(8, 1));
        let answer =
            answer.map_or_else(|error| error.to_string(), |()| "It is allowed.".to_owned());
        assert_eq!(answer, expected, "{name}");
        // A player is offered the same, and a bot asks for nothing that is refused.
        fight.give(Order::Overwatch { unit: 2 });
        let choices = fight.0.choices();
        let mut throws = choices.iter().filter(|unit| unit.unit == 1);
        let is_offered = throws.any(|unit| unit.throws.contains(&at(8, 1)));
        assert_eq!(is_offered, expected != SOLID, "{name}");
        let (order, _) = next_order(&fight.0.view(TeamId::Soldiers), &HUNTER);
        assert_eq!(fight.0.check(&order), Ok(()), "{name}");
    }
}

#[test]
fn a_throw_is_refused_with_the_first_reason_against_it() {
    let mut empty = soldier(3, at(0, 0));
    empty.grenades.clear();
    let units = vec![soldier(1, at(1, 1)), empty, alien(2, at(11, 1))];
    let map = with_ceiling(field(12, 3, front(2, 4, HIGH)));
    let mut fight = Fight::new(map.clone(), units.clone(), &[]);
    let none = Order::ThrowGrenade {
        unit: 3,
        at: at(11, 0),
    };
    assert_eq!(fight.refusal(none), "Unit 3 has no grenades.");
    let too_far = "That tile is too far to throw to.";
    let unseen = "Nobody on this side can see that tile.";
    // A tile is 7 away at most, counted in a straight line.
    assert_eq!(fight.refusal(throw(9, 1)), too_far);
    assert_eq!(fight.refusal(throw(8, 2)), too_far);
    assert_eq!(fight.refusal(throw(8, 1)), unseen);

    let mut spotter = units;
    spotter.push(soldier(4, at(7, 0)));
    let mut seen = Fight::new(map, spotter, &[]);
    assert_eq!(seen.refusal(throw(8, 1)), SOLID);
}

#[test]
fn a_grenade_takes_the_first_way_without_glass_or_else_the_first_of_all() {
    // A wall behind the thrower lets them lean out to the north and to the south. The panes are
    // right in front of them, with the IDs 10, 11 and 12 from north to south.
    let with_panes = |rows: &[i32], more: Option<ObstacleData>| {
        let glass = rows.iter().zip([10, 11, 12]);
        let glass = glass.map(|(&y, id)| pane(id, edge(4, y, WEST_EDGE)));
        let behind = wall(1, edge(3, 1, WEST_EDGE), HIGH);
        field(12, 3, glass.chain([behind]).chain(more).collect())
    };
    let everywhere = [0, 1, 2];
    let second = Some(pane(13, edge(5, 1, WEST_EDGE)));
    let in_the_middle = Some(wall(2, edge(6, 1, WEST_EDGE), HIGH));
    // On ground that is 2 higher, the panes reach up into the arc.
    let raised = raise(with_panes(&everywhere, in_the_middle), |tile| {
        if tile.x == 4 { 2 } else { 0 }
    });
    for (name, map, expected) in [
        ("Over it", with_panes(&everywhere, None), vec![]),
        ("Around it", with_ceiling(with_panes(&[0, 1], None)), vec![]),
        // The straight line comes first, whatever is on it.
        (
            "No way",
            with_ceiling(with_panes(&everywhere, second)),
            vec![11, 13],
        ),
        // Then somebody leans out, and the arc comes last.
        ("Not straight", raised, vec![10]),
    ] {
        let units = vec![soldier(1, at(3, 1)), alien(2, at(9, 1))];
        let mut fight = Fight::new(map, units, &[]);
        let events = fight.throw(1, at(8, 1));
        let broken: Vec<u32> = broken_on_the_way(&events)
            .iter()
            .map(|each| each.0)
            .collect();
        assert_eq!(broken, expected, "{name}");
    }
}

#[test]
fn glass_on_the_way_breaks_in_its_order_before_the_grenade_explodes() {
    let mut thick = pane(20, edge(4, 0, WEST_EDGE));
    thick.hp = 30;
    // The blast reaches the last one, which is gone by then.
    let panes = vec![
        pane(5, edge(8, 0, WEST_EDGE)),
        pane(10, edge(5, 0, WEST_EDGE)),
        thick,
    ];
    let units = vec![soldier(1, at(2, 0)), alien(2, at(9, 0))];
    let mut fight = Fight::new(with_ceiling(field(12, 1, panes)), units, &[]);
    let events = fight.throw(1, at(8, 0));
    assert_eq!(broken_on_the_way(&events), [(20, 30), (10, 30), (5, 30)]);
    let damage = |event: &&Event| matches!(event, Event::ObstacleDamaged { .. });
    assert_eq!(events.iter().filter(damage).count(), 3);
    assert_eq!(fight.hp(2), 2);
}

#[test]
fn a_throw_uses_up_all_actions_and_the_first_grenade() {
    let mut thrower = soldier(1, at(1, 1));
    let weak = frag();
    thrower.grenades.insert(0, Grenade { damage: 1, ..weak });
    let units = vec![thrower, alien(2, at(6, 1)), alien(3, at(11, 1))];
    let mut fight = Fight::new(field(12, 3, vec![]), units, &[]);
    assert_eq!(fight.0.unit(1).map(Unit::actions), Some(2));
    fight.throw(1, at(6, 1));
    assert_eq!(fight.hp(2), 4);
    assert_eq!(fight.0.unit(1).map(Unit::actions), Some(0));
    fight.end_turn();
    fight.end_turn();
    fight.throw(1, at(6, 1));
    assert_eq!(fight.hp(2), 1);
    assert_eq!(fight.0.unit(1).map(|unit| unit.grenades().len()), Some(0));
}

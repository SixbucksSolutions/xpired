//! Where a bot looks for an enemy that nobody has seen.

use super::*;

#[test]
fn it_starts_straight_across_the_map_from_where_the_team_started() {
    // The two started around (3, 2), so the enemy should be around (16, 17).
    let near = |id, tile| {
        let mut unit = soldier(id, tile);
        unit.sight = 3;
        unit
    };
    let units = vec![near(1, at(2, 2)), near(2, at(5, 3)), alien(9, at(19, 0))];
    let fight = Fight::new(field(20, 20, vec![]), units, &[]);
    assert_eq!(
        fight.0.view(TeamId::Soldiers).starts(),
        [at(2, 2), at(5, 3)]
    );
    let (order, why) = ask(&fight, HUNTER);
    assert_eq!(why, "Searching for the enemy");
    // 12 pays for four diagonal steps.
    assert_eq!(end_of(&order), Some(at(6, 6)));
}

#[test]
fn it_goes_on_to_the_next_place_that_nobody_has_seen() {
    // They started around (10, 12). A teammate sees the place across, (9, 7), and the middle.
    let mut scout = soldier(2, at(10, 6));
    scout.sight = 5;
    let mut other = soldier(1, at(10, 18));
    other.sight = 3;
    let units = vec![other, scout, alien(9, at(19, 0))];
    let fight = Fight::new(field(20, 20, vec![]), units, &[]);
    // Next is the northwest corner. Of three tiles that are equally near, the first one wins.
    let (order, why) = ask(&fight, HUNTER);
    assert_eq!(why, "Searching for the enemy");
    assert_eq!(end_of(&order), Some(at(6, 14)));
}

#[test]
fn it_stays_when_there_is_no_way_to_the_goal() {
    // The usual places are all outside of this map, or on the other side of the wall.
    let units = vec![soldier(1, at(0, 0)), alien(2, at(2, 0))];
    let map = field(3, 1, vec![wall(1, edge(1, 0, WEST_EDGE), HIGH)]);
    let fight = Fight::new(map, units, &[]);
    let (order, why) = ask(&fight, HUNTER);
    assert_eq!(order, Order::Overwatch { unit: 1 });
    assert_eq!(why, "Holding this position");
}

#[test]
fn it_works_when_nobody_can_stand_on_the_ground() {
    let mut map = field(6, 1, vec![wall(1, edge(3, 0, WEST_EDGE), HIGH)]);
    for tile in &mut map.tiles {
        tile.terrain = '~';
    }
    for obstacle in &mut map.obstacles {
        if let Some(place) = &mut obstacle.edge {
            place.level = 1;
        }
    }
    map.tiles
        .extend((0..6).map(|x| floor(upstairs(x, 0, 1), 8)));
    let units = vec![soldier(1, upstairs(0, 0, 1)), alien(2, upstairs(5, 0, 1))];
    let fight = Fight::new(map, units, &[]);
    assert_eq!(ask(&fight, HUNTER).1, "Holding this position");
}

#[test]
fn it_finds_somebody_who_hides_on_a_roof() {
    for temper in [CAREFUL, HUNTER] {
        let mut hidden = unarmed(alien(9, upstairs(5, 4, 1)));
        hidden.hp = 1;
        let hunters = vec![soldier(1, at(1, 9)), soldier(2, at(3, 9)), hidden];
        let mut long = setup(hut(12), hunters);
        long.max_turns = 20;
        let Ok((mut battle, _)) = Battle::new(long) else {
            unreachable!("The setup is fine.");
        };
        let mut events = Vec::new();
        while !battle.is_over() {
            let team = battle.team_moving();
            let order = if team == TeamId::Soldiers {
                next_order(&battle.view(team), &temper).0
            } else {
                Order::EndTurn {}
            };
            let Ok(outcome) = battle.submit(order) else {
                unreachable!("Bots only give orders that are allowed.");
            };
            events.extend(outcome.events);
        }
        let killed = Event::UnitKilled { unit: 9, by: 1 };
        let other = Event::UnitKilled { unit: 9, by: 2 };
        assert!(events.contains(&killed) || events.contains(&other));
    }
}

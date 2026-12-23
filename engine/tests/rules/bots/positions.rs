//! When a bot moves to a tile that is better to fight from.

use super::*;

/// Put two low walls at the same distance from a soldier, who can get behind both.
fn two_walls() -> MapData {
    let walls = [2, 4_i32].map(|y| wall(y.unsigned_abs(), edge(3, y, WEST_EDGE), LOW));
    field(12, 7, walls.to_vec())
}

fn between_the_walls(change: impl Fn(UnitSetup) -> UnitSetup) -> Fight {
    let mut shooter = unarmed(soldier(1, at(1, 3)));
    shooter.speed = 4;
    let units = vec![change(shooter), unarmed(alien(2, at(9, 3)))];
    Fight::new(two_walls(), units, &[])
}

#[test]
fn of_two_equally_good_tiles_the_first_by_position_wins() {
    let fight = between_the_walls(|unit| unit);
    let (order, why) = ask(&fight, CAREFUL);
    assert_eq!(end_of(&order), Some(at(2, 2)));
    assert_eq!(why, "Better position, 70% shot from there");
}

#[test]
fn a_better_tile_has_to_be_worth_the_way() {
    // Without cover it is 70 - 56. Behind the wall it is 70 - 40, which is 16 more.
    let fight = between_the_walls(|unit| unit);
    for (move_gain, moves) in [(16, true), (17, false)] {
        let temper = Temper {
            move_gain,
            ..CAREFUL
        };
        assert_eq!(end_of(&ask(&fight, temper).0).is_some(), moves);
    }
    // Whoever cares less about danger gains only 8.
    assert_eq!(end_of(&ask(&fight, HUNTER).0), None);
}

#[test]
fn a_sniper_with_a_shot_takes_it() {
    let fight = between_the_walls(sniper);
    assert_eq!(ask(&fight, CAREFUL).1, "Best shot available, 70%");
}

#[test]
fn a_sniper_without_a_shot_moves_only_when_somebody_can_fire_at_it() {
    // A teammate sees the alien, which is too far away from the sniper.
    for (sight, stays) in [(10, true), (16, false)] {
        let mut enemy = unarmed(alien(9, at(15, 3)));
        enemy.sight = sight;
        let units = vec![
            sniper(soldier(1, at(1, 3))),
            unarmed(soldier(2, at(7, 0))),
            enemy,
        ];
        let mut fight = Fight::new(field(17, 7, vec![]), units, &[]);
        fight.give(Order::Overwatch { unit: 2 });
        let (order, why) = ask(&fight, HUNTER);
        assert_eq!(why == "No good shot, waiting for one", stays, "{order:?}");
    }
}

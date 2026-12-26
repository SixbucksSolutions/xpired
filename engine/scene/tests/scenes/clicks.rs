//! What a click means. That the rules allow each of these orders is checked with the random battles, in
//! which every order comes from a click.

use xpired_engine::events::{Order, TeamId};
use xpired_engine::map_data::{HIGH, LOW, WEST_EDGE};
use xpired_scene::click::{Target, order_for};
use xpired_scene::showing::scene_after;

use crate::helpers::{Fight, a_crate, alien, at, door, edge, field, soldier};

/// Click on something for unit 1.
fn click(fight: &Fight, on: Target, throwing: bool) -> Option<Order> {
    let (scene, _) = scene_after(&fight.learned_by(TeamId::Soldiers));
    let choices = fight.0.choices();
    let choices = choices.iter().find(|choices| choices.unit == 1)?;
    order_for(&scene, choices, on, throwing)
}

/// Unit 1 stands beside a door and sees unit 9. Unit 3 is a friend, and a crate is at (0, 2).
fn fight(rolls: &[i32]) -> Fight {
    let obstacles = vec![
        door(5, edge(1, 1, WEST_EDGE), false),
        door(6, edge(4, 1, WEST_EDGE), false),
        a_crate(7, at(0, 2), HIGH),
    ];
    let mut units = vec![
        soldier(1, at(1, 1)),
        soldier(3, at(1, 3)),
        alien(9, at(6, 3)),
    ];
    units.push(alien(10, at(11, 0)));
    Fight::new(field(12, 5, obstacles), units, rolls)
}

#[test]
fn a_click_on_a_tile_walks_there_or_shoots_whoever_is_in_view_on_it() {
    let fight = fight(&[]);
    let path = vec![at(2, 1), at(3, 1)];
    let walk = Order::Move { unit: 1, path };
    assert_eq!(click(&fight, Target::Tile(at(3, 1)), false), Some(walk));
    let shoot = Order::Shoot { unit: 1, target: 9 };
    let on_the_tile = click(&fight, Target::Tile(at(6, 3)), false);
    assert_eq!(on_the_tile, Some(shoot.clone()));
    assert_eq!(click(&fight, Target::Unit(9), false), Some(shoot));
}

#[test]
fn a_click_on_a_door_uses_it_when_it_is_beside_the_unit() {
    let fight = fight(&[]);
    let order = Order::UseDoor { unit: 1, door: 5 };
    assert_eq!(click(&fight, Target::Obstacle(5), false), Some(order));
    assert_eq!(click(&fight, Target::Obstacle(6), false), None);
}

#[test]
fn a_throw_goes_to_the_tile_or_to_the_tile_of_a_unit() {
    let fight = fight(&[]);
    let throw = |at| Some(Order::ThrowGrenade { unit: 1, at });
    let tile = at(3, 1);
    assert_eq!(click(&fight, Target::Tile(tile), true), throw(tile));
    assert_eq!(click(&fight, Target::Unit(9), true), throw(at(6, 3)));
    // It flies 7 tiles far.
    assert_eq!(click(&fight, Target::Tile(at(9, 1)), true), None);
    assert_eq!(click(&fight, Target::Obstacle(5), true), None);
    assert_eq!(click(&fight, Target::Unit(77), true), None);
}

#[test]
fn a_throw_at_something_goes_to_the_first_of_its_tiles_that_the_unit_can_hit() {
    // Of the two tiles of the long one, only the second is not more than 7 tiles away.
    let mut long = a_crate(8, at(8, 2), LOW);
    long.tiles.push(at(7, 2));
    let obstacles = vec![a_crate(5, at(3, 1), LOW), a_crate(6, at(1, 3), HIGH), long];
    let units = vec![soldier(1, at(1, 1)), alien(9, at(6, 3))];
    let fight = Fight::new(field(12, 5, obstacles), units, &[]);
    let throw = |at| Some(Order::ThrowGrenade { unit: 1, at });
    assert_eq!(click(&fight, Target::Obstacle(5), true), throw(at(3, 1)));
    assert_eq!(click(&fight, Target::Obstacle(8), true), throw(at(7, 2)));
    // Unit 1 does not see the tile under a high one.
    assert_eq!(click(&fight, Target::Obstacle(6), true), None);
    assert_eq!(click(&fight, Target::Obstacle(77), true), None);
}

#[test]
fn some_clicks_mean_nothing() {
    let fight = fight(&[]);
    for on in [
        // Its own tile, a friend and the tile of that friend, a crate and the tile of that crate.
        Target::Tile(at(1, 1)),
        Target::Unit(1),
        Target::Unit(3),
        Target::Tile(at(1, 3)),
        Target::Obstacle(7),
        Target::Tile(at(0, 2)),
        // Nothing is there at all.
        Target::Tile(at(50, 50)),
        Target::Unit(77),
        Target::Obstacle(77),
    ] {
        assert_eq!(click(&fight, on, false), None, "{on:?}");
    }
}

#[test]
fn somebody_can_walk_onto_the_tile_of_the_dead() {
    // The shot hits, is not critical, and takes 3 of 3.
    let mut units = vec![
        soldier(1, at(1, 0)),
        soldier(3, at(0, 0)),
        alien(9, at(4, 0)),
    ];
    units.push(alien(10, at(11, 0)));
    for unit in units.iter_mut().filter(|unit| unit.id == 9) {
        unit.hp = 3;
    }
    let mut fight = Fight::new(field(12, 1, vec![]), units, &[1, 100, 3]);
    fight.shoot(3, 9);
    let order = click(&fight, Target::Tile(at(4, 0)), false);
    let path = vec![at(2, 0), at(3, 0), at(4, 0)];
    assert_eq!(order, Some(Order::Move { unit: 1, path }));
}

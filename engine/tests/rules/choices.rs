//! What a player is offered, and what it gives away.

use xpired_engine::events::{Event, Order, ShotResult};
use xpired_engine::map_data::{HIGH, LOW, ObstacleData, WEST_EDGE};

use crate::helpers::{Fight, alien, at, door, edge, field, shots, soldier, wall};

fn closed_front() -> Vec<ObstacleData> {
    vec![
        wall(2, edge(4, 0, WEST_EDGE), HIGH),
        door(1, edge(4, 1, WEST_EDGE), false),
        wall(3, edge(4, 2, WEST_EDGE), HIGH),
    ]
}

#[test]
fn steps_say_what_they_cost_and_what_cover_is_left_after_opening_a_door() {
    let units = vec![soldier(1, at(3, 1)), alien(2, at(7, 1))];
    let fight = Fight::new(field(8, 3, closed_front()), units, &[]);
    let choices = fight.0.choices();
    let step = |to| {
        let mut steps = choices.iter().flat_map(|unit| &unit.steps);
        steps.find(|step| step.to == to).copied()
    };
    let through = step(at(4, 1));
    assert_eq!(
        through.map(|step| (step.before, step.cost)),
        Some((at(3, 1), 3))
    );
    // The door it came through stays open.
    assert_eq!(through.map(|step| step.cover), Some([0; 4]));
    assert_eq!(step(at(3, 0)).map(|step| step.cover), Some([0, 40, 0, 0]));
    assert_eq!(step(at(3, 1)), None);
}

#[test]
fn choices_and_previews_do_not_tell_that_somebody_unseen_is_there() {
    let units = vec![soldier(1, at(3, 1)), alien(2, at(4, 1))];
    let hidden = Fight::new(field(8, 3, closed_front()), units, &[]);
    let units = vec![soldier(1, at(3, 1)), alien(2, at(7, 1))];
    let away = Fight::new(field(8, 3, closed_front()), units, &[]);
    assert_eq!(hidden.0.choices(), away.0.choices());
    assert_eq!(hidden.0.preview(1, at(2, 1)), away.0.preview(1, at(2, 1)));
}

#[test]
fn the_chance_that_is_offered_is_the_one_a_shot_has() {
    let map = field(12, 3, vec![wall(1, edge(8, 1, WEST_EDGE), LOW)]);
    let units = vec![soldier(1, at(1, 1)), alien(2, at(8, 1)), alien(3, at(6, 0))];
    let mut fight = Fight::new(map, units, &[100]);
    let choices = fight.0.choices();
    let offered: Vec<_> = choices
        .iter()
        .flat_map(|unit| &unit.shots)
        .map(|shot| (shot.target, shot.chance, shot.critical, shot.flanked))
        .collect();
    assert_eq!(offered, [(2, 50, 10, false), (3, 70, 60, true)]);
    let shot = shots(&fight.shoot(1, 2)).first().copied();
    assert_eq!(
        shot.map(|shot| (shot.chance, shot.result)),
        Some((50, ShotResult::Miss))
    );
    let after = fight.0.choices();
    assert!(
        after
            .iter()
            .all(|unit| unit.steps.is_empty() && unit.throws.is_empty())
    );
}

#[test]
fn every_choice_is_a_legal_order() {
    let units = vec![
        soldier(1, at(3, 1)),
        soldier(4, at(2, 2)),
        alien(2, at(7, 1)),
    ];
    let mut fight = Fight::new(field(8, 3, closed_front()), units, &[]);
    for unit in fight.0.choices() {
        let id = unit.unit;
        for tile in unit.throws {
            assert_eq!(
                fight.0.check(&Order::ThrowGrenade { unit: id, at: tile }),
                Ok(())
            );
        }
        for door in unit.doors {
            assert_eq!(fight.0.check(&Order::UseDoor { unit: id, door }), Ok(()));
        }
        let first = unit
            .steps
            .iter()
            .filter(|step| Some(step.before) == fight.position(id));
        for step in first {
            let order = Order::Move {
                unit: id,
                path: vec![step.to],
            };
            assert_eq!(fight.0.check(&order), Ok(()));
        }
        assert!(unit.overwatch && !unit.reload);
    }
    fight.end_turn();
}

#[test]
fn a_preview_is_what_the_explosion_does() {
    // The wall in front of the first alien would break. The one in front of the second would not.
    let mut thick = wall(2, edge(7, 1, WEST_EDGE), HIGH);
    thick.hp = 9;
    let map = field(12, 3, vec![wall(1, edge(5, 1, WEST_EDGE), HIGH), thick]);
    let units = vec![
        soldier(1, at(1, 1)),
        soldier(4, at(6, 0)),
        alien(2, at(4, 1)),
        alien(3, at(7, 1)),
    ];
    let mut fight = Fight::new(map, units, &[]);
    let preview = fight.0.preview(1, at(5, 1));
    let before = [1, 2, 3, 4].map(|unit| fight.hp(unit));
    let events = fight.throw(1, at(5, 1));
    let hurt = [1, 2, 3, 4].into_iter().zip(before);
    let hurt: Vec<u32> = hurt
        .filter(|&(unit, hp)| fight.hp(unit) < hp)
        .map(|(unit, _)| unit)
        .collect();
    let tiles = events.iter().find_map(|event| {
        let Event::GrenadeExploded { tiles, .. } = event else {
            return None;
        };
        Some(tiles.clone())
    });
    assert_eq!(preview.as_ref().map(|blast| &blast.units), Ok(&hurt));
    assert_eq!(preview.map(|blast| Some(blast.tiles)), Ok(tiles));
    assert_eq!(hurt, [2, 4]);
}

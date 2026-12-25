//! What must never get in here, because no team learns it.

use xpired_engine::events::{Event, TeamId};
use xpired_scene::showing::{changes_since, scene_after};

use crate::helpers::{alien, at, field, setup, soldier};

#[test]
#[should_panic(expected = "This event gives away more than a team may know.")]
fn the_whole_setup_is_refused() {
    let units = vec![soldier(1, at(0, 0)), alien(2, at(7, 0))];
    drop(scene_after(&[setup(field(8, 1, vec![]), units).into()]));
}

#[test]
#[should_panic(expected = "This event gives away more than a team may know.")]
fn an_enemy_is_never_only_an_id() {
    let spotted = Event::UnitSpotted {
        team: TeamId::Soldiers,
        unit: 2,
    };
    drop(changes_since(&[spotted], 0));
}

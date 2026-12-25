//! What must never get in here. It stops loudly, and does not go on with a guess.

use xpired_engine::events::{Event, TeamId};
use xpired_scene::showing::{changes_since, scene_after};

use crate::helpers::{Fight, alien, at, field, setup, soldier};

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

/// Return the briefing of a team, and then an event that cannot be about its battle.
fn briefing_and(event: Event) -> Vec<Event> {
    let units = vec![soldier(1, at(0, 0)), alien(2, at(7, 0))];
    let mut learned = Fight::new(field(8, 1, vec![]), units, &[]).learned_by(TeamId::Soldiers);
    learned.truncate(1);
    learned.push(event);
    learned
}

fn after_the_briefing(event: Event) {
    drop(changes_since(&briefing_and(event), 0));
}

/// A whole scene needs no texts, so here the texts cannot be what notices the mistake.
#[test]
#[should_panic(expected = "Building 5 collapsed, which is not there.")]
fn a_scene_does_not_go_on_after_a_building_that_is_not_there() {
    let collapsed = Event::BuildingCollapsed {
        building: 5,
        rubble: Vec::new(),
    };
    drop(scene_after(&briefing_and(collapsed)));
}

#[test]
#[should_panic(expected = "An event names unit 77, whom the team does not see.")]
fn a_mistake_does_not_look_like_somebody_out_of_view() {
    after_the_briefing(Event::Reloaded { unit: 77 });
}

#[test]
#[should_panic(expected = "An event names building 5, which is not there.")]
fn a_building_that_is_not_there_cannot_collapse() {
    after_the_briefing(Event::BuildingCollapsed {
        building: 5,
        rubble: Vec::new(),
    });
}

#[test]
#[should_panic(expected = "An event names obstacle 5, which is not there.")]
fn an_obstacle_that_is_not_there_cannot_break() {
    after_the_briefing(Event::ObstacleDamaged {
        obstacle: 5,
        amount: 1,
        hp: 0,
    });
}

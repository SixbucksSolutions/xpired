//! The scene after some events, and what each event changes in it.
//!
//! Nothing here knows what an event means. It compares the scene before and after, so an event of a new
//! kind needs no code here, and none can be forgotten.

use std::collections::BTreeMap;

use serde::Serialize;
use xpired_engine::events::Event;
use xpired_engine::map_data::Position;

use crate::story::Story;
use crate::things::{Scene, Turn};

/// One event, with what it changes.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Change {
    pub event: Event,
    /// What to tell the player, or `None` when there is nothing worth telling.
    pub text: Option<String>,
    /// Whose turn it is after this event.
    pub turn: Option<Turn>,
    /// Whatever is new or different after this event. Each thing is there as a whole, and takes the place
    /// of the one before.
    pub changed: Scene,
    pub gone: Gone,
}

/// What is not in the scene any more. These are the keys of the maps in [`Scene`].
#[derive(Clone, Debug, Default, Eq, PartialEq, Serialize)]
pub struct Gone {
    pub tiles: Vec<Position>,
    pub obstacles: Vec<u32>,
    pub links: Vec<usize>,
    pub buildings: Vec<usize>,
    pub units: Vec<u32>,
    pub markers: Vec<u32>,
}

/// Return everything that there is to draw after these events, and whose turn it is.
///
/// `learned` is what one team has learned, from the start of the battle on. Before the first event, the
/// scene is empty, and it is nobody's turn.
///
/// # Panics
///
/// Panics when these are not the events of one team from the start of a battle on.
#[must_use]
pub fn scene_after(learned: &[Event]) -> (Scene, Option<Turn>) {
    let mut story = Story::default();
    for event in learned {
        story.go_on(event);
    }
    (story.scene, story.turn)
}

/// Return one [`Change`] for each event after the first `known` ones, in their order. If there are no more
/// events than that, the list is empty.
///
/// Whoever shows the scene after `known` events and puts in one change after the other gets the scene
/// after all of them.
///
/// # Panics
///
/// The same as for [`scene_after`].
#[must_use]
pub fn changes_since(learned: &[Event], known: usize) -> Vec<Change> {
    let (before, after) = learned.split_at(known.min(learned.len()));
    let mut story = Story::default();
    for event in before {
        story.go_on(event);
    }
    changes_of(story, after)
}

/// Go on with a story, and say what each event changes.
fn changes_of(mut story: Story, events: &[Event]) -> Vec<Change> {
    // `shown` is what somebody has on the screen who follows the changes. After each event it catches up
    // with the story. A copy of the whole scene for each event would take longer.
    let mut shown = story.scene.clone();
    let changes = events.iter().map(|event| {
        let text = story.text_for(event);
        story.go_on(event);
        let (changed, gone) = catch_up(&mut shown, &story.scene);
        Change {
            event: event.clone(),
            text,
            turn: story.turn,
            changed,
            gone,
        }
    });
    changes.collect()
}

fn catch_up(shown: &mut Scene, now: &Scene) -> (Scene, Gone) {
    let (tiles, gone_tiles) = compare(&mut shown.tiles, &now.tiles);
    let (obstacles, gone_obstacles) = compare(&mut shown.obstacles, &now.obstacles);
    let (links, gone_links) = compare(&mut shown.links, &now.links);
    let (buildings, gone_buildings) = compare(&mut shown.buildings, &now.buildings);
    let (units, gone_units) = compare(&mut shown.units, &now.units);
    let (markers, gone_markers) = compare(&mut shown.markers, &now.markers);
    let changed = Scene {
        tiles,
        obstacles,
        links,
        buildings,
        units,
        markers,
    };
    let gone = Gone {
        tiles: gone_tiles,
        obstacles: gone_obstacles,
        links: gone_links,
        buildings: gone_buildings,
        units: gone_units,
        markers: gone_markers,
    };
    (changed, gone)
}

/// Make `shown` the same as `now`, and return what was new or different, and what is gone.
fn compare<Key, Thing>(
    shown: &mut BTreeMap<Key, Thing>,
    now: &BTreeMap<Key, Thing>,
) -> (BTreeMap<Key, Thing>, Vec<Key>)
where
    Key: Copy + Ord,
    Thing: Clone + PartialEq,
{
    let is_new = |&(key, thing): &(&Key, &Thing)| shown.get(key) != Some(thing);
    let changed: BTreeMap<Key, Thing> = now
        .iter()
        .filter(is_new)
        .map(|(&key, thing)| (key, thing.clone()))
        .collect();
    let gone: Vec<Key> = shown
        .keys()
        .filter(|key| !now.contains_key(key))
        .copied()
        .collect();
    for key in &gone {
        shown.remove(key);
    }
    shown.extend(changed.iter().map(|(&key, thing)| (key, thing.clone())));
    (changed, gone)
}

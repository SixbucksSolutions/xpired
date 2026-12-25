//! What a game has on its screen when it follows the changes, as the header of the Adapter tells it to.

use std::collections::BTreeMap;

use xpired_scene::changes::Change;
use xpired_scene::things::Scene;

/// Put everything in its place that a change has, and take away what is gone. Whatever is gone has to have
/// been there, and whatever is changed has to be new or different.
pub(crate) fn show(screen: &mut Scene, change: &Change) {
    let (changed, gone) = (&change.changed, &change.gone);
    put(&mut screen.tiles, &changed.tiles, &gone.tiles);
    put(&mut screen.obstacles, &changed.obstacles, &gone.obstacles);
    put(&mut screen.links, &changed.links, &gone.links);
    put(&mut screen.buildings, &changed.buildings, &gone.buildings);
    put(&mut screen.units, &changed.units, &gone.units);
    put(&mut screen.markers, &changed.markers, &gone.markers);
}

fn put<Key, Thing>(screen: &mut BTreeMap<Key, Thing>, changed: &BTreeMap<Key, Thing>, gone: &[Key])
where
    Key: Copy + Ord,
    Thing: Clone + PartialEq,
{
    for key in gone {
        assert!(screen.remove(key).is_some(), "It was not there.");
    }
    for (&key, thing) in changed {
        let before = screen.insert(key, thing.clone());
        assert!(before.as_ref() != Some(thing), "Nothing about it changed.");
    }
}

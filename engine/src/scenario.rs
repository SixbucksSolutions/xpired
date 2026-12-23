//! Who fights: the squads, on a different map for every seed.

use crate::data::{Game, GeneratorError, game};
use crate::events::{BattleStarted, FORMAT, Side};
use crate::rules::Rules;
use crate::terrain::generate;

/// Return the set of rules that a new battle starts with.
///
/// # Errors
///
/// Returns an error only when there is a mistake in the data of the game.
pub fn usual_rules() -> Result<Rules, GeneratorError> {
    Ok(game()?.rules)
}

/// Set up the battle for a seed. The same seed always gives the same one.
///
/// # Errors
///
/// Returns an error only when there is a mistake in the data of the game.
pub fn new_battle(seed: u32) -> Result<BattleStarted, GeneratorError> {
    battle_from(game()?, seed)
}

/// Set up a battle with other places, themes or squads than the usual ones.
///
/// # Errors
///
/// Returns what is wrong with the data.
pub fn battle_from(data: &Game, seed: u32) -> Result<BattleStarted, GeneratorError> {
    let terrain = generate(data, seed)?;
    let mut soldiers = terrain.soldiers.into_iter();
    let mut aliens = terrain.aliens.into_iter();
    let mut units = data.units.clone();
    for unit in &mut units {
        let start = match unit.side {
            Side::Soldiers => soldiers.next(),
            Side::Aliens => aliens.next(),
        };
        unit.position = start
            .ok_or_else(|| GeneratorError::new(format!("{} has no place to start.", unit.name)))?;
    }
    if soldiers.chain(aliens).next().is_some() {
        return Err(GeneratorError::new(
            "Somebody is missing from a squad.".to_owned(),
        ));
    }
    Ok(BattleStarted {
        format: FORMAT,
        seed,
        max_turns: data.max_turns,
        rules: data.rules,
        map: terrain.map,
        units,
    })
}

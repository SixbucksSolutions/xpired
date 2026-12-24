//! Makes the setup of a new battle: the usual squads, on a map for its seed.

use crate::data::{Game, GeneratorError, game};
use crate::events::{BattleSetup, TeamId};
use crate::rules::Rules;
use crate::seed::Seed;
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
pub fn new_battle(seed: Seed) -> Result<BattleSetup, GeneratorError> {
    battle_from(game()?, seed)
}

/// Set up a battle with other places, themes or squads than the usual ones.
///
/// # Errors
///
/// Returns what is wrong with the data, such as a place that cannot be drawn, or squads that do not
/// have as many units as the map has starts.
pub fn battle_from(data: &Game, seed: Seed) -> Result<BattleSetup, GeneratorError> {
    let terrain = generate(data, seed)?;
    let mut soldiers = terrain.soldiers.into_iter();
    let mut aliens = terrain.aliens.into_iter();
    // The data has a position for each unit, but it means nothing. Each squad gets its starting
    // tiles in the order of its units.
    let mut units = data.units.clone();
    for unit in &mut units {
        let start = match unit.team {
            TeamId::Soldiers => soldiers.next(),
            TeamId::Aliens => aliens.next(),
            #[cfg(test)]
            TeamId::Others => None,
        };
        unit.position = start
            .ok_or_else(|| GeneratorError::new(format!("{} has no place to start.", unit.name)))?;
    }
    // A starting tile that is left over means that a squad has too few units.
    if soldiers.chain(aliens).next().is_some() {
        return Err(GeneratorError::new(
            "Somebody is missing from a squad.".to_owned(),
        ));
    }
    Ok(BattleSetup {
        seed,
        max_turns: data.max_turns,
        rules: data.rules,
        map: terrain.map,
        units,
    })
}

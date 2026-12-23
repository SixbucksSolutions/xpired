//! What breaks, what falls down and who gets hurt.

use std::collections::BTreeSet;

use super::terrain_grid::{Obstacle, PendingCollapse, Spot};
use crate::events::{EndReason, Event, TeamId};
use crate::map_data::{Position, UNBREAKABLE};

use super::Battle;
use super::unit::Unit;

/// What damage did to one obstacle.
pub(super) struct Damage {
    obstacle: u32,
    amount: i32,
    hp: i32,
}

impl Battle {
    /// Damage every obstacle that is still there and no tougher than what `breaks` can break.
    ///
    /// Nobody is told of it before `report`.
    pub(super) fn damage(&mut self, obstacles: &[u32], amount: i32, breaks: i32) -> Vec<Damage> {
        let mut damage = Vec::new();
        for &obstacle in obstacles {
            let there = self.grid().obstacle(obstacle);
            if there.is_some_and(|there| there.data().toughness <= breaks)
                && let Some(hp) = self.field.damage(obstacle, amount)
            {
                damage.push(Damage {
                    obstacle,
                    amount,
                    hp,
                });
            }
        }
        damage
    }

    /// Record what was damaged, and what follows when something is gone.
    pub(super) fn report(&mut self, damage: Vec<Damage>, by: u32) {
        let is_something_gone = damage.iter().any(|each| each.hp == 0);
        for each in damage {
            self.record(Event::ObstacleDamaged {
                obstacle: each.obstacle,
                amount: each.amount,
                hp: each.hp,
            });
        }
        if is_something_gone {
            self.refresh_sight();
            self.warn_of_collapse(by);
        }
    }

    /// Break all glass that a shot or a grenade went through, whatever it could still take.
    ///
    /// All of it takes as much damage as the strongest pane needs.
    pub(super) fn shatter(&mut self, panes: &[u32], by: u32) {
        let there = panes.iter().filter_map(|&pane| self.grid().obstacle(pane));
        let enough = there.map(Obstacle::hp).max().unwrap_or(0);
        let damage = self.damage(panes, enough, UNBREAKABLE);
        self.report(damage, by);
    }

    fn warn_of_collapse(&mut self, by: u32) {
        let team = self.who(by).team().other();
        let pending = PendingCollapse::new(team, by);
        for building in self.field.weaken(pending) {
            self.record(Event::BuildingWeakened { building, team });
        }
    }

    /// Bring down what the other team broke, now that the active team had a turn to get out.
    pub(super) fn collapse_buildings(&mut self) {
        let falling: Vec<(usize, u32)> = self
            .grid()
            .buildings()
            .iter()
            .filter_map(|(&number, building)| Some((number, building.pending_collapse()?)))
            .filter(|(_, pending)| pending.falls_after_turn_of() == self.team_moving)
            .map(|(number, pending)| (number, pending.caused_by()))
            .collect();
        for &(building, by) in &falling {
            self.collapse(building, by);
        }
        if !falling.is_empty() {
            self.after_losses();
        }
    }

    /// Bring down one building. People on its upper floors fall, and then those who had a floor or
    /// a roof above them are hurt by it.
    fn collapse(&mut self, building: usize, by: u32) {
        let Some(standing) = self.grid().buildings().get(&building) else {
            return;
        };
        let tiles: BTreeSet<Position> = standing.structure().tiles.iter().copied().collect();
        let is_below_something = |at: Position| {
            let mut above = tiles.iter();
            above.any(|tile| (tile.x, tile.y) == (at.x, at.y) && tile.level > at.level)
        };
        let inside = || {
            self.units()
                .filter(|unit| unit.is_alive() && tiles.contains(&unit.position()))
        };
        let buried: Vec<u32> = inside()
            .filter(|unit| is_below_something(unit.position()))
            .map(Unit::id)
            .collect();
        let falling: Vec<(u32, i32)> = inside()
            .filter(|unit| unit.position().level > 0)
            .map(|unit| (unit.id(), self.height_of(unit.position())))
            .collect();
        let Some(rubble) = self.field.collapse(building) else {
            return;
        };
        self.record(Event::BuildingCollapsed { building, rubble });
        self.look_for_the_fallen();
        self.fall(&falling, by);
        for unit in buried {
            if self.who(unit).is_alive() {
                self.hurt(unit, self.grid().rules().collapse_damage, by);
            }
        }
    }

    /// Move what both teams remember of people on tiles that are gone.
    ///
    /// Both know that whoever they last saw up there is not up there any more. They look where
    /// somebody would land if nobody else were around.
    fn look_for_the_fallen(&mut self) {
        let grid = self.field.grid();
        for team in TeamId::BOTH {
            self.known.of_mut(team).relocate(|tile| {
                let is_gone = grid.spot(tile).is_none();
                is_gone.then(|| grid.landing(tile, |_| false)).flatten()
            });
        }
    }

    /// Drop units whose tiles are gone, each from a height, to the surface below.
    ///
    /// They all land before anybody looks around, because nobody can see from a tile that is gone.
    fn fall(&mut self, falling: &[(u32, i32)], by: u32) {
        let living = self.units().filter(|unit| unit.is_alive());
        let mut taken: BTreeSet<Position> = living.map(Unit::position).collect();
        for &(unit, _) in falling {
            let from = self.who(unit).position();
            // The setup of the battle made sure that there is room on the ground.
            if let Some(tile) = self.grid().landing(from, |tile| taken.contains(&tile)) {
                self.change(unit, |unit| unit.move_to(tile));
                taken.insert(tile);
            }
        }
        self.refresh_sight();
        let rules = *self.grid().rules();
        for &(unit, height) in falling {
            let to = self.who(unit).position();
            self.record(Event::UnitMoved { unit, to });
            let drop = height - self.height_of(to);
            let damage = rules.fall_damage * drop / rules.fall_height;
            if damage > 0 {
                self.hurt(unit, damage, by);
            }
        }
    }

    fn height_of(&self, tile: Position) -> i32 {
        self.grid().spot(tile).map_or(0, Spot::middle)
    }

    /// Take health from a unit. Once it is dead, both teams forget where it was.
    pub(super) fn hurt(&mut self, unit: u32, amount: i32, by: u32) {
        self.change(unit, |unit| unit.lose_hp(amount));
        let hp = self.who(unit).hp();
        self.record(Event::UnitDamaged { unit, amount, hp });
        if hp == 0 {
            self.record(Event::UnitKilled { unit, by });
            for team in TeamId::BOTH {
                self.known.of_mut(team).forget(unit);
            }
        }
    }

    /// End the battle if a team has nobody left. Otherwise, see what the dead no longer see.
    pub(super) fn after_losses(&mut self) {
        let [soldiers, aliens] = TeamId::BOTH.map(|team| self.living(team).next().is_some());
        let winner = match (soldiers, aliens) {
            (true, true) => {
                self.refresh_sight();
                return;
            }
            (true, false) => Some(TeamId::Soldiers),
            (false, true) => Some(TeamId::Aliens),
            (false, false) => None,
        };
        self.end(winner, EndReason::Eliminated);
    }
}

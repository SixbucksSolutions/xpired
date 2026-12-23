//! What breaks, what falls down and who gets hurt.

use super::terrain_grid::{Building, Obstacle, PendingCollapse};
use crate::events::{EndReason, Event};
use crate::map_data::UNBREAKABLE;

use super::battlefield::Landing;
use super::referee::Referee;

/// What damage did to one obstacle.
pub(super) struct Damage {
    obstacle: u32,
    amount: i32,
    hp: i32,
}

impl Referee<'_> {
    /// Damage every obstacle that is still there and no tougher than what `breaks` can break.
    ///
    /// Nobody is told of it before `report`.
    pub(super) fn damage(&mut self, obstacles: &[u32], amount: i32, breaks: i32) -> Vec<Damage> {
        let mut damage = Vec::new();
        for &obstacle in obstacles {
            let there = self.battle.grid().obstacle(obstacle);
            if there.is_some_and(|there| there.data().toughness <= breaks)
                && let Some(hp) = self.battle.state.battlefield.damage(obstacle, amount)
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
        let there = panes
            .iter()
            .filter_map(|&pane| self.battle.grid().obstacle(pane));
        let enough = there.map(Obstacle::hp).max().unwrap_or(0);
        let damage = self.damage(panes, enough, UNBREAKABLE);
        self.report(damage, by);
    }

    fn warn_of_collapse(&mut self, by: u32) {
        let battlefield = &mut self.battle.state.battlefield;
        let Some(cause) = battlefield.team_of(by) else {
            return;
        };
        // Everybody else has a turn to get out before the team that did it has its next.
        let team = battlefield.team_before(cause);
        for building in battlefield.weaken(PendingCollapse::new(team, by)) {
            self.record(Event::BuildingWeakened { building, team });
        }
    }

    /// Bring down what was waiting for the end of this turn.
    pub(super) fn collapse_buildings(&mut self) {
        let is_due = |building: &Building| {
            let pending = building.pending_collapse();
            pending
                .is_some_and(|pending| pending.falls_after_turn_of() == self.battle.team_moving())
        };
        let buildings = self.battle.grid().buildings().iter();
        let falling: Vec<usize> = buildings
            .filter(|(_, building)| is_due(building))
            .map(|(&number, _)| number)
            .collect();
        for &building in &falling {
            self.collapse(building);
        }
        if !falling.is_empty() {
            self.after_losses();
        }
    }

    /// Bring down one building. People on its upper floors fall, and then those who had a floor or
    /// a roof above them are hurt by it.
    fn collapse(&mut self, building: usize) {
        let Some(collapse) = self.battle.state.battlefield.collapse(building) else {
            return;
        };
        let (rubble, by) = (collapse.rubble, collapse.caused_by);
        self.record(Event::BuildingCollapsed { building, rubble });
        self.refresh_sight();
        let rules = *self.battle.grid().rules();
        for Landing { unit, to, drop } in collapse.landings {
            self.record(Event::UnitMoved { unit, to });
            let damage = rules.fall_damage * drop / rules.fall_height;
            if damage > 0 {
                self.hurt(unit, damage, by);
            }
        }
        for unit in collapse.buried {
            self.hurt(unit, rules.collapse_damage, by);
        }
    }

    /// Take health from a unit, unless it is dead already. Once it dies, its enemies forget where it
    /// was.
    pub(super) fn hurt(&mut self, unit: u32, amount: i32, by: u32) {
        let Some(hp) = self.battle.state.battlefield.hurt(unit, amount) else {
            return;
        };
        self.record(Event::UnitDamaged { unit, amount, hp });
        if hp == 0 {
            self.record(Event::UnitKilled { unit, by });
            for enemy in self.enemies_of(unit) {
                self.battle
                    .state
                    .battlefield
                    .knowledge_mut(enemy)
                    .forget(unit);
            }
        }
    }

    /// End the battle if fewer than two teams have somebody left. Otherwise, see what the dead no
    /// longer see.
    pub(super) fn after_losses(&mut self) {
        if let [_, _, ..] = self.battle.teams_left().as_slice() {
            self.refresh_sight();
        } else {
            let winner = self.battle.teams_left().first().copied();
            self.end(winner, EndReason::Eliminated);
        }
    }
}

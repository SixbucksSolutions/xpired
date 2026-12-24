//! What breaks, what falls down and who gets hurt.
//!
//! The rules are in `docs/rules.md#explosions` and `docs/rules.md#buildings-that-collapse`.

use crate::events::{EndReason, Event};
use crate::map_data::UNBREAKABLE;

use super::battlefield::Landing;
use super::referee::Referee;
use super::terrain_grid::{Building, Obstacle, PendingCollapse};

/// What one obstacle has lost. It has happened, but no event says so yet.
pub(super) struct Damage {
    obstacle: u32,
    amount: i32,
    hp: i32,
}

impl Referee<'_> {
    /// Take `amount` from each of these obstacles, if its toughness is at most `breaks`.
    ///
    /// This records nothing. `report` does that, and is apart from this because the event for a
    /// grenade has to come between the two.
    pub(super) fn damage(&mut self, obstacles: &[u32], amount: i32, breaks: i32) -> Vec<Damage> {
        let mut damage = Vec::new();
        for &obstacle in obstacles {
            // It can be gone already. When somebody hides behind glass, the shot shatters it on its
            // way, before it could damage it as cover.
            let there = self.battle.grid().obstacle(obstacle);
            if there.is_some_and(|there| there.data().toughness <= breaks)
                && let Some(hp) = self.battlefield().damage(obstacle, amount)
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

    /// Record the damage. If something is gone, the teams look around, and then buildings that have
    /// lost too many supports are about to collapse.
    ///
    /// - `by` is the unit that did it.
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

    /// Break glass walls, however strong they are. Each one takes what the strongest of them has
    /// left, so all of them break, and every event has the same amount.
    pub(super) fn shatter(&mut self, panes: &[u32], by: u32) {
        let there = panes
            .iter()
            .filter_map(|&pane| self.battle.grid().obstacle(pane));
        let enough = there.map(Obstacle::hp).max().unwrap_or(0);
        let damage = self.damage(panes, enough, UNBREAKABLE);
        self.report(damage, by);
    }

    /// Find the buildings that have just lost too many supports, and tell everybody when they fall.
    fn warn_of_collapse(&mut self, by: u32) {
        let battlefield = self.battlefield();
        let Some(cause) = battlefield.team_of(by) else {
            return;
        };
        // The building falls when the turn of this team ends. It is the last one to move before the
        // team that did it moves again. When the soldiers did it, that is the end of the aliens'
        // next turn.
        let team = battlefield.team_before(cause);
        for building in battlefield.weaken(PendingCollapse::new(team, by)) {
            self.record(Event::BuildingWeakened { building, team });
        }
    }

    /// Bring down what is due at the end of this turn, in the order of the map's list. Whether
    /// anybody won is asked only when all of them are down.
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

    fn collapse(&mut self, building: usize) {
        let Some(collapse) = self.battlefield().collapse(building) else {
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
        // Somebody who fell from the floor below the roof is hit a second time here. Whoever died
        // from the fall is left out, because `hurt` does nothing for the dead.
        for unit in collapse.buried {
            self.hurt(unit, rules.collapse_damage, by);
        }
    }

    /// Take health from a living unit, and record that. For a dead one, nothing happens.
    pub(super) fn hurt(&mut self, unit: u32, amount: i32, by: u32) {
        let Some(hp) = self.battlefield().hurt(unit, amount) else {
            return;
        };
        self.record(Event::UnitDamaged { unit, amount, hp });
        if hp == 0 {
            self.record(Event::UnitKilled { unit, by });
            // Only now, after both events. Until here the dead unit counts as spotted, and that is
            // how the enemies who saw it learn that it was hurt and died.
            for enemy in self.enemies_of(unit) {
                self.battlefield().knowledge_mut(enemy).forget(unit);
            }
        }
    }

    /// End the battle if fewer than two teams are left, and otherwise look around. If nobody is
    /// left at all, `left` is empty and nobody wins.
    pub(super) fn after_losses(&mut self) {
        let left = self.battle.teams_left();
        if left.len() < 2 {
            self.end(left.first().copied(), EndReason::Eliminated);
        } else {
            self.refresh_sight();
        }
    }
}

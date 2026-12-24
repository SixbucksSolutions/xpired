//! Carries out orders, runs the turns and writes down what happens.
//!
//! The rules are in `docs/rules.md#turns` and `docs/rules.md#the-order-of-events`.

use crate::events::{EndReason, Event, Order, Outcome, TeamId};

use super::Battle;
use super::battlefield::Battlefield;
use super::battlefield::unit::Unit;

/// Works on one order, or on the start of a battle. It borrows the battle for that long, and
/// collects what happens in `outcome`.
///
/// Its methods are in three more files: `actions`, `losses` and `senses`. They call each other,
/// because one thing leads to the next. This is how far a single step can go:
///
/// - The unit steps, and all teams look around (`walk`, `refresh_sight`).
/// - An enemy on overwatch fires (`survives_overwatch`, `fire`).
/// - The shot breaks glass or cover. All teams look around again, and a building that has too few
///   supports left is marked, but still stands (`shatter`, `report`, `warn_of_collapse`).
/// - The target is hurt. If it dies, the move is over, and perhaps the battle (`hurt`,
///   `after_losses`).
///
/// It cannot go around in circles: a shot sets off no other shot, and a building falls only at the
/// end of a turn (`end_turn`, `collapse_buildings`).
pub(super) struct Referee<'battle> {
    pub battle: &'battle mut Battle,
    pub outcome: Outcome,
}

impl<'battle> Referee<'battle> {
    pub(super) fn new(battle: &'battle mut Battle) -> Self {
        Self {
            battle,
            outcome: Outcome::default(),
        }
    }

    pub(super) fn start(mut self) -> Outcome {
        self.record(self.battle.setup.clone().into());
        self.start_turn();
        self.refresh_sight();
        self.outcome
    }

    /// Carry out an order. `Battle::check` MUST have allowed it, because nothing here looks again.
    pub(super) fn follow(mut self, order: Order) -> Outcome {
        self.battle.orders.push(order.clone());
        self.record(Event::OrderGiven {
            team: self.battle.team_moving(),
            order: order.clone(),
        });
        self.carry_out(order);
        self.outcome
    }

    pub(super) const fn battlefield(&mut self) -> &mut Battlefield {
        &mut self.battle.state.battlefield
    }

    fn start_turn(&mut self) {
        let team = self.battle.team_moving();
        self.record(Event::TurnStarted {
            turn: self.battle.turn(),
            team,
        });
        let actions = self.battle.grid().rules().actions_per_turn;
        let battlefield = self.battlefield();
        battlefield.change_all(team, |unit| unit.start_turn(actions));
    }

    /// End the turn of the team that moves, and start the next one.
    ///
    /// Buildings fall while it still counts as this team's turn, because each one waits for the end
    /// of a certain team's turn. The battle can end with that. It can also end because this was the
    /// last team in the last turn.
    pub(super) fn end_turn(&mut self) {
        let team = self.battle.team_moving();
        let battlefield = self.battlefield();
        battlefield.change_all(team, Unit::use_all_actions);
        let (next, first) = (battlefield.team_after(team), battlefield.first_team());
        self.collapse_buildings();
        if self.battle.is_over() {
            return;
        }
        if next.is_none() {
            // This makes the number higher than the limit after the last turn, and that is how
            // `is_over` knows that time has run out.
            self.battle.state.turn.number += 1;
            if self.battle.is_over() {
                self.end(None, EndReason::TurnLimit);
                return;
            }
        }
        self.battle.state.turn.team_moving = next.unwrap_or(first);
        self.start_turn();
    }

    pub(super) fn end(&mut self, winner: Option<TeamId>, reason: EndReason) {
        self.record(Event::BattleEnded {
            winner,
            reason,
            // Without `min`, this would be one too high when time has run out.
            turn: self.battle.turn().min(self.battle.setup.max_turns),
        });
    }
}

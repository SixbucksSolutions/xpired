//! Carries out orders, runs the turns and writes down what happens.

use crate::events::{EndReason, Event, Order, Outcome, TeamId};

use super::Battle;
use super::battlefield::Battlefield;
use super::battlefield::unit::Unit;

/// Whoever changes a battle, and writes down everything that comes of one order or of the start.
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

    /// Begin the first turn, and return everything that happened.
    pub(super) fn start(mut self) -> Outcome {
        self.record(self.battle.setup.clone().into());
        self.start_turn();
        self.refresh_sight();
        self.outcome
    }

    /// Carry out a legal order, and return everything that happened.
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
            // The number has moved on already when time has run out.
            turn: self.battle.turn().min(self.battle.setup.max_turns),
        });
    }
}

//! Which orders the rules allow.
//!
//! A refusal tells a team nothing that it does not know, unless it is about a shot. Then it says
//! whether an enemy is alive, and can name them, even when nobody on the team sees them. The
//! `SimMediator` refuses such a shot before it gets here.
//!
//! Somebody unseen who is in the way stops a move or a door only when it is tried.

use crate::errors::IllegalOrderError;
use crate::events::Order;
use crate::explosions::can_throw;
use crate::map_data::Position;
use crate::paths;
use crate::shots::has_shot;

use super::Battle;
use super::battlefield::unit::Unit;

type Answer = Result<(), IllegalOrderError>;

/// Return an error with this message unless something is fine. The message is a closure, so that
/// nobody puts the text together for an order that is allowed. With `?` behind it, a list of these
/// reads like the list of rules, and the first one that is broken is the answer.
fn demand<Message>(is_fine: bool, message: Message) -> Answer
where
    Message: FnOnce() -> String,
{
    if is_fine {
        Ok(())
    } else {
        Err(message().into())
    }
}

impl Battle {
    /// Say whether the team that moves may give an order now. This changes nothing.
    ///
    /// # Errors
    ///
    /// Returns why the rules do not allow it. If there are several reasons, it is only the first
    /// one.
    pub fn check(&self, order: &Order) -> Answer {
        demand(!self.is_over(), || "The battle is over.".to_owned())?;
        // A move is apart from the others, because `match *order` below copies what is in an order.
        // A path is a `Vec`, which cannot be copied like that.
        if let Order::Move { unit, path } = order {
            return self.check_path(self.ready_unit(*unit)?, path);
        }
        match *order {
            Order::Shoot { unit, target } => self.check_shot(self.ready_unit(unit)?, target),
            Order::ThrowGrenade { unit, at } => self.check_throw(self.ready_unit(unit)?, at),
            Order::Overwatch { unit } => check_weapon(self.ready_unit(unit)?),
            Order::Reload { unit } => check_reload(self.ready_unit(unit)?),
            Order::UseDoor { unit, door } => self.check_door(self.ready_unit(unit)?, door),
            Order::Move { .. } | Order::EndTurn {} => Ok(()),
        }
    }

    /// Say whether a unit could hit another one now, apart from its actions and its ammunition: its
    /// team sees the target, and there is a line to it within reach. Shots on overwatch ask this
    /// too.
    pub(super) fn can_target(&self, unit: u32, target: u32) -> bool {
        let is_in_view = |team| self.known(team).spotted().contains(&target);
        let (Some(shooter), Some(enemy)) = (self.unit(unit), self.unit(target)) else {
            return false;
        };
        self.team_of(unit).is_some_and(is_in_view)
            && has_shot(
                self.grid(),
                shooter.shooter(),
                shooter.position(),
                enemy.position(),
            )
    }

    /// Return a unit that may take an order. An enemy, somebody dead and an ID that nobody has all
    /// get the same answer, so it gives nothing away.
    fn ready_unit(&self, id: u32) -> Result<&Unit, IllegalOrderError> {
        let unit = self
            .unit(id)
            .filter(|_| self.team_of(id) == Some(self.team_moving()))
            .ok_or_else(|| format!("Unit {id} cannot take orders now."))?;
        demand(unit.actions() > 0, || {
            format!("{} has no actions left.", unit.setup().name)
        })?;
        Ok(unit)
    }

    fn check_path(&self, unit: &Unit, path: &[Position]) -> Answer {
        demand(!path.is_empty(), || {
            "A move needs at least one step.".to_owned()
        })?;
        // Only those whom the team sees. If somebody else is in the way, the order is allowed, and
        // the move ends there.
        let occupied = self.view(self.team_moving()).occupied();
        let mut total = 0_u64;
        let mut tile = unit.position();
        for &step in path {
            let (_, cost) = paths::neighbors(self.grid(), tile)
                .into_iter()
                .find(|&(neighbor, _)| neighbor == step)
                .ok_or_else(|| format!("There is no way from {} to {}.", show(tile), show(step)))?;
            demand(!occupied.contains(&step), || {
                format!("Somebody is standing at {}.", show(step))
            })?;
            total += u64::from(cost);
            tile = step;
        }
        let limit = unit.setup().speed;
        demand(total <= limit.into(), || {
            format!("That path costs {total}, but the limit is {limit}.")
        })
    }

    fn check_shot(&self, unit: &Unit, target: u32) -> Answer {
        let mut enemies = self.state.battlefield.enemies_of(self.team_moving());
        let is_enemy = |team| enemies.any(|enemy| enemy == team);
        let enemy = self
            .unit(target)
            .filter(|_| self.team_of(target).is_some_and(is_enemy))
            .ok_or_else(|| format!("Unit {target} is not a living enemy."))?;
        check_weapon(unit)?;
        demand(self.can_target(unit.id(), target), || {
            let (name, other) = (&unit.setup().name, &enemy.setup().name);
            format!("{name} has no shot at {other}.")
        })
    }

    fn check_throw(&self, unit: &Unit, at: Position) -> Answer {
        let grenade = unit
            .grenades()
            .first()
            .ok_or_else(|| format!("{} has no grenades.", unit.setup().name))?;
        let reach = u64::from(grenade.reach).pow(2);
        demand(unit.position().distance_squared(at) <= reach, || {
            "That tile is too far to throw to.".to_owned()
        })?;
        demand(self.known(self.team_moving()).sees(at), || {
            "Nobody on this side can see that tile.".to_owned()
        })?;
        // Every team knows the whole map, so this reason gives nothing away.
        demand(can_throw(self.grid(), unit.position(), at), || {
            "Something solid is in the way of a throw to that tile.".to_owned()
        })
    }

    fn check_door(&self, unit: &Unit, door: u32) -> Answer {
        let name = &unit.setup().name;
        let beside = self.grid().doors_beside(unit.position());
        let obstacle = self
            .grid()
            .obstacle(door)
            .filter(|_| beside.contains(&door))
            .ok_or_else(|| format!("{name} is not beside a door with the ID {door}."))?;
        demand(
            self.view(self.team_moving()).can_use_door(unit, door),
            || {
                let kind = &obstacle.data().kind;
                format!("The {kind} cannot move, because something is in its way.")
            },
        )
    }
}

fn check_weapon(unit: &Unit) -> Answer {
    let (name, needed) = (&unit.setup().name, unit.setup().weapon.actions);
    demand(unit.actions() >= needed, || {
        format!("{name} needs {needed} actions to fire.")
    })?;
    demand(unit.ammo() > 0, || format!("{name} is out of ammunition."))
}

fn check_reload(unit: &Unit) -> Answer {
    demand(unit.ammo() != unit.setup().weapon.clip, || {
        format!("{} is already loaded.", unit.setup().name)
    })
}

/// Write a position as the sim engine in Python does, because both have to give the same reasons.
fn show(tile: Position) -> String {
    let Position { x, y, level } = tile;
    format!("({x}, {y}, {level})")
}

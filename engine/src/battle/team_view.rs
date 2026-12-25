//! What one team knows of a battle, which is all that a bot gets.
//!
//! It would be less code to give a bot the whole `Battle` and to ask it not to peek. As it is, a bot
//! that peeks does not compile. See
//! `docs/adr/0007-rust-for-the-wave-2-engine.md#what-follows-for-our-code`.

use std::collections::{BTreeMap, BTreeSet};
use std::fmt;

use crate::events::{BattleSetup, TeamId, UnitSetup, Weapon};
use crate::map_data::Position;
use crate::shots::Shooter;

use super::battlefield::Battlefield;
use super::battlefield::unit::Unit;
use super::battlefield_knowledge::BattlefieldKnowledge;
use super::terrain_grid::TerrainGrid;

/// An enemy in view. How many shots and grenades it has left is not to be seen, so nothing here says
/// it.
#[derive(Clone, Copy)]
pub struct Enemy<'battle> {
    // This is private, and nothing hands it out. That is all that keeps a bot from asking how many
    // shots an enemy has left: the methods below are the only way in. The compiler enforces it.
    unit: &'battle Unit,
}

impl<'battle> Enemy<'battle> {
    #[must_use]
    pub const fn id(self) -> u32 {
        self.unit.id()
    }

    #[must_use]
    pub const fn position(self) -> Position {
        self.unit.position()
    }

    /// Return the health that it has left.
    #[must_use]
    pub const fn hp(self) -> i32 {
        self.unit.hp()
    }

    #[must_use]
    pub const fn is_on_overwatch(self) -> bool {
        self.unit.is_on_overwatch()
    }

    #[must_use]
    pub const fn weapon(self) -> &'battle Weapon {
        &self.unit.setup().weapon
    }

    /// Return what it takes to work out the odds of a shot by this enemy.
    #[must_use]
    pub const fn shooter(self) -> Shooter<'battle> {
        self.unit.shooter()
    }
}

/// This shows only what the methods give, so that printing an enemy gives nothing away.
impl fmt::Debug for Enemy<'_> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("Enemy")
            .field("id", &self.id())
            .field("position", &self.position())
            .field("hp", &self.hp())
            .field("is_on_overwatch", &self.is_on_overwatch())
            .field("shooter", &self.shooter())
            .finish_non_exhaustive()
    }
}

/// Everything that one team can base a decision on.
///
/// A bot gets this and nothing else. It holds the team's own units and the enemies in view, and
/// nothing in it leads to anybody else. All teams know the map and which buildings are about to
/// fall. This does not compile, because `unit` is private and would tell how many shots an enemy has
/// left:
///
/// ```compile_fail,E0616
/// fn peek(view: &xpired_engine::battle::team_view::TeamView<'_>) -> usize {
///     view.enemies()[0].unit.ammo() as usize
/// }
/// ```
///
/// This is the same with something that everybody can see, and it does compile:
///
/// ```
/// fn look(view: &xpired_engine::battle::team_view::TeamView<'_>) -> i32 {
///     view.enemies()[0].hp()
/// }
/// ```
///
/// Where the team last knew of enemies is a list of tiles, without IDs. When somebody fires from the
/// dark, everybody learns from which tile, and nobody learns who it was. So this does not compile:
///
/// ```compile_fail,E0308
/// # use xpired_engine::battle::team_view::TeamView;
/// # use xpired_engine::map_data::Position;
/// fn who_fired(view: &TeamView<'_>, from: Position) -> Option<u32> {
///     let mut known = view.last_known().iter();
///     known.find_map(|&(id, tile)| (tile == from).then_some(id))
/// }
/// ```
///
/// This is the same without the ID, and it does compile:
///
/// ```
/// # use xpired_engine::battle::team_view::TeamView;
/// # use xpired_engine::map_data::Position;
/// fn did_somebody_fire(view: &TeamView<'_>, from: Position) -> bool {
///     let mut known = view.last_known().iter();
///     known.any(|&tile| tile == from)
/// }
/// ```
#[derive(Clone)]
pub struct TeamView<'battle> {
    // `'battle` says that a view borrows from the battle. As long as somebody holds one, the
    // compiler lets nobody change the battle, so a view can never be out of date. It also has no
    // way to the `Battle` or the `Battlefield`, which know about everybody.
    team: TeamId,
    turn: u32,
    grid: &'battle TerrainGrid,
    // This is private, and nothing hands it out, because it has the ID of whoever fired from the
    // dark.
    knowledge: &'battle BattlefieldKnowledge,
    last_known: BTreeSet<Position>,
    squad: Vec<&'battle Unit>,
    enemies: Vec<Enemy<'battle>>,
    unsafe_tiles: BTreeSet<Position>,
    // These are copies and not borrowed from the setup, which has the starts of the enemies too.
    starts: Vec<Position>,
}

/// This shows only what the methods give, and leaves out the map, which is long.
impl fmt::Debug for TeamView<'_> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("TeamView")
            .field("team", &self.team)
            .field("turn", &self.turn)
            .field("sight", &self.sight())
            .field("last_known", &self.last_known)
            .field("last_seen", &self.last_seen())
            .field("squad", &self.squad)
            .field("enemies", &self.enemies)
            .field("unsafe_tiles", &self.unsafe_tiles)
            .field("starts", &self.starts)
            .finish_non_exhaustive()
    }
}

impl<'battle> TeamView<'battle> {
    pub(super) fn new(
        team: TeamId,
        turn: u32,
        battlefield: &'battle Battlefield,
        setup: &BattleSetup,
    ) -> Self {
        let knowledge = battlefield.knowledge(team);
        let in_view = knowledge.spotted().iter();
        let mut own: Vec<&UnitSetup> = setup.units.iter().collect();
        own.retain(|unit| unit.team == team);
        own.sort_by_key(|unit| unit.id);
        Self {
            team,
            turn,
            grid: battlefield.grid(),
            knowledge,
            last_known: knowledge.last_known().values().copied().collect(),
            squad: battlefield.units_of(team).collect(),
            enemies: in_view
                .map(|&enemy| Enemy {
                    unit: battlefield.living(enemy),
                })
                .collect(),
            unsafe_tiles: battlefield.grid().unsafe_tiles(),
            starts: own.iter().map(|unit| unit.position).collect(),
        }
    }

    #[must_use]
    pub const fn team(&self) -> TeamId {
        self.team
    }

    #[must_use]
    pub const fn turn(&self) -> u32 {
        self.turn
    }

    /// Return the map as it is now. It does not say who stands where.
    #[must_use]
    pub const fn grid(&self) -> &'battle TerrainGrid {
        self.grid
    }

    /// List the tiles that the team sees now, in the order of their positions.
    #[must_use]
    pub fn sight(&self) -> &'battle [Position] {
        self.knowledge.sight()
    }

    /// Say whether the team sees a tile now.
    #[must_use]
    pub fn sees(&self, tile: Position) -> bool {
        self.knowledge.sees(tile)
    }

    /// Return when each tile went out of view, as [`BattlefieldKnowledge::last_seen`] does.
    #[must_use]
    pub const fn last_seen(&self) -> &'battle BTreeMap<Position, usize> {
        self.knowledge.last_seen()
    }

    /// Return where the team knows or believes living enemies to be, also those in view. See
    /// [`BattlefieldKnowledge::last_known`].
    ///
    /// It does not say who is where, because the team may not know that.
    #[must_use]
    pub const fn last_known(&self) -> &BTreeSet<Position> {
        &self.last_known
    }

    /// List the team's own living units, in the order of their IDs.
    #[must_use]
    pub fn squad(&self) -> &[&'battle Unit] {
        &self.squad
    }

    /// List the enemies in view, in the order of their IDs.
    #[must_use]
    pub fn enemies(&self) -> &[Enemy<'battle>] {
        &self.enemies
    }

    /// Return the tiles of every building that is about to collapse, also those on its roof.
    #[must_use]
    pub const fn unsafe_tiles(&self) -> &BTreeSet<Position> {
        &self.unsafe_tiles
    }

    /// List where the team's own units started, also those who are dead by now, in the
    /// order of their IDs.
    #[must_use]
    pub fn starts(&self) -> &[Position] {
        &self.starts
    }

    /// Return the tiles where the team knows that somebody is standing.
    #[must_use]
    pub fn occupied(&self) -> BTreeSet<Position> {
        let own = self.squad.iter().map(|unit| unit.position());
        own.chain(self.enemies.iter().map(|enemy| enemy.position()))
            .collect()
    }

    /// Say whether the team knows of nothing in the way of a door beside one of its units.
    ///
    /// The unit itself is never in the way.
    #[must_use]
    pub fn can_use_door(&self, unit: &Unit, door: u32) -> bool {
        let occupied = self.occupied();
        let is_taken = |tile| tile != unit.position() && occupied.contains(&tile);
        self.grid.can_swing(door, is_taken)
    }
}

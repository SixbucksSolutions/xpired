//! Somebody who fights.

use crate::errors::BadSetupError;
use crate::events::{Grenade, UnitSetup};
use crate::map_data::Position;
use crate::rules::{HIGHEST_CHANCE, HIGHEST_HP};
use crate::shots::Shooter;

/// In tiles. This is far beyond any sight that we want, and finding out what somebody sees takes
/// long beyond it.
const FARTHEST_SIGHT: u32 = 100;

/// Somebody alive, as they are now. Only the battle can change them.
#[derive(Clone, Debug)]
pub struct Unit {
    setup: UnitSetup,
    position: Position,
    hp: i32,
    ammo: u32,
    /// How many of its grenades it has thrown. It throws them in the order of the list.
    thrown: usize,
    actions: u32,
    is_on_overwatch: bool,
}

impl Unit {
    pub(super) fn new(setup: UnitSetup) -> Result<Self, BadSetupError> {
        check_unit(&setup)?;
        Ok(Self {
            position: setup.position,
            hp: setup.hp,
            ammo: setup.weapon.clip,
            thrown: 0,
            actions: 0,
            is_on_overwatch: false,
            setup,
        })
    }

    /// Return what it was when the battle started. Its position and health there do not change.
    #[must_use]
    pub const fn setup(&self) -> &UnitSetup {
        &self.setup
    }

    #[must_use]
    pub const fn id(&self) -> u32 {
        self.setup.id
    }

    /// Return the tile where it stands now.
    #[must_use]
    pub const fn position(&self) -> Position {
        self.position
    }

    /// Return the health that it has left, which is at least 1.
    #[must_use]
    pub const fn hp(&self) -> i32 {
        self.hp
    }

    /// Return how many shots are left in its weapon.
    #[must_use]
    pub const fn ammo(&self) -> u32 {
        self.ammo
    }

    /// List the grenades that it still carries. It throws the first one next.
    #[must_use]
    #[expect(
        clippy::indexing_slicing,
        reason = "Nobody throws more grenades than they carry"
    )]
    pub fn grenades(&self) -> &[Grenade] {
        &self.setup.grenades[self.thrown..]
    }

    /// Return how many actions it has left in this turn. While another team moves, it has none.
    #[must_use]
    pub const fn actions(&self) -> u32 {
        self.actions
    }

    #[must_use]
    pub const fn is_on_overwatch(&self) -> bool {
        self.is_on_overwatch
    }

    /// Say whether it has a shot loaded and enough actions left for its weapon. That does not mean
    /// that there is anybody to shoot at.
    #[must_use]
    pub const fn can_fire(&self) -> bool {
        self.ammo > 0 && self.actions >= self.setup.weapon.actions
    }

    /// Return what it takes to work out the odds of a shot by this unit.
    #[must_use]
    pub const fn shooter(&self) -> Shooter<'_> {
        Shooter {
            aim: self.setup.aim,
            sight: self.setup.sight,
            weapon: &self.setup.weapon,
        }
    }

    // `pub(in crate::battle)` opens a method to the rules in `battle` and to nobody else, so that
    // bots and everybody outside can only look at a unit. The three that are `pub(super)` are for
    // `Battlefield` alone, because more depends on them: a unit needs a tile that is allowed, and
    // somebody without health has to be moved to the fallen.
    pub(in crate::battle) const fn start_turn(&mut self, actions: u32) {
        self.actions = actions;
        self.is_on_overwatch = false;
    }

    #[expect(
        clippy::expect_used,
        reason = "`Battle::check` refuses orders for somebody without actions"
    )]
    pub(in crate::battle) const fn use_one_action(&mut self) {
        let left = self.actions.checked_sub(1);
        self.actions = left.expect("A unit without any actions left uses one.");
    }

    pub(in crate::battle) const fn use_all_actions(&mut self) {
        self.actions = 0;
    }

    pub(super) const fn move_to(&mut self, tile: Position) {
        self.position = tile;
    }

    pub(in crate::battle) const fn go_on_overwatch(&mut self) {
        self.is_on_overwatch = true;
    }

    pub(in crate::battle) const fn end_overwatch(&mut self) {
        self.is_on_overwatch = false;
    }

    #[expect(
        clippy::expect_used,
        reason = "`Battle::check` refuses a shot and overwatch with an empty weapon"
    )]
    pub(in crate::battle) const fn use_one_shot(&mut self) {
        let left = self.ammo.checked_sub(1);
        self.ammo = left.expect("A unit fires with an empty weapon.");
    }

    pub(in crate::battle) const fn reload(&mut self) {
        self.ammo = self.setup.weapon.clip;
    }

    pub(in crate::battle) const fn use_one_grenade(&mut self) {
        self.thrown += 1;
    }

    pub(super) fn lose_hp(&mut self, amount: i32) {
        self.hp = (self.hp - amount).max(0);
    }
}

/// Somebody who died, as they were then.
#[derive(Clone, Copy, Debug)]
pub struct Fallen {
    id: u32,
    position: Position,
    ammo: u32,
    grenades: usize,
}

impl Fallen {
    pub(super) fn new(unit: &Unit) -> Self {
        Self {
            id: unit.id(),
            position: unit.position,
            ammo: unit.ammo,
            grenades: unit.grenades().len(),
        }
    }

    #[must_use]
    pub const fn id(&self) -> u32 {
        self.id
    }

    /// Return where it happened. That tile can be gone by now.
    #[must_use]
    pub const fn position(&self) -> Position {
        self.position
    }

    /// Return how many shots were left in their weapon.
    #[must_use]
    pub const fn ammo(&self) -> u32 {
        self.ammo
    }

    /// Return how many grenades they still had.
    #[must_use]
    pub const fn grenades(&self) -> usize {
        self.grenades
    }
}

/// Refuse a unit that has a number outside its limits.
///
/// The first number that is wrong is the one in the error. `damage_high` comes before `damage_low`,
/// whose limit it is.
fn check_unit(unit: &UnitSetup) -> Result<(), BadSetupError> {
    let weapon = &unit.weapon;
    let chances = -HIGHEST_CHANCE..=HIGHEST_CHANCE;
    let any_damage = 0..=HIGHEST_HP;
    let of_the_unit = [
        ("hp", unit.hp, 1..=HIGHEST_HP),
        ("aim", unit.aim, chances.clone()),
        ("aim of its weapon", weapon.aim, chances.clone()),
        ("near of its weapon", weapon.near, chances.clone()),
        ("far of its weapon", weapon.far, chances.clone()),
        ("critical of its weapon", weapon.critical, chances),
        ("damage_high", weapon.damage_high, any_damage.clone()),
        ("damage_low", weapon.damage_low, 0..=weapon.damage_high),
        ("cover_damage", weapon.cover_damage, any_damage.clone()),
    ];
    let of_its_grenades = unit.grenades.iter().flat_map(|grenade| {
        [
            ("damage of a grenade", grenade.damage, any_damage.clone()),
            (
                "wall_damage of a grenade",
                grenade.wall_damage,
                any_damage.clone(),
            ),
        ]
    });
    if unit.sight > FARTHEST_SIGHT {
        return Err(format!("{} cannot have {} as its sight.", unit.name, unit.sight).into());
    }
    for (name, value, allowed) in of_the_unit.into_iter().chain(of_its_grenades) {
        if !allowed.contains(&value) {
            return Err(format!("{} cannot have {value} as its {name}.", unit.name).into());
        }
    }
    Ok(())
}

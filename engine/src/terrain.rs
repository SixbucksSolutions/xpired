//! Builds the map for a seed.
//!
//! The outdoors comes from the dice and the buildings are drawn by hand. `src/xpired/terrain.py`
//! has the same rules. Both sim engines have to roll the dice for the same questions in the same
//! order, so a roll MUST move in both of them or not at all, even where the map would look just as
//! good.

use std::collections::{BTreeMap, BTreeSet};
use std::fmt;
use std::iter::successors;

use crate::battle::terrain_grid::{Spot, TerrainGrid};
use crate::cover::cover_around;
use crate::data::{Game, GeneratorError, Place, Storey, Theme};
use crate::drawing::{Drawing, NOTHING, Square, WAYS, Way};
use crate::land::{Area, CROPS, Land, Site, WATER, cheapest_way, pick, shuffled};
use crate::map_data::{DIRECTIONS, MapData, Position};
use crate::paths::{Stop, reach};
use crate::seed::Seed;
use crate::seeded_random::{Purpose, SeededRandom};
use crate::to_map::{Building, DITCH, LEVEL, Plan, tiles_marked, to_map};

const FORD: char = ':';
const CREEK: char = ';';

/// How many rows at the top and at the bottom are kept free of buildings, streams and creeks. A
/// street or a canal can cross them.
const START_DEPTH: i32 = 4;
const SOLDIERS: usize = 4;
const ALIENS: usize = 5;
const SOLDIER: char = 'S';
const ALIEN: char = 'A';
const LOW_WALL: char = 's';

/// Nobody should see an enemy before the first move, and aliens see 11 tiles.
const SAFE_DISTANCE: i32 = 13;
/// The way to the enemy may cost this many times as much as a straight walk.
const LONGEST_DETOUR: u32 = 2;
/// How far a unit on its way to the enemy may be from cover, in movement points.
const NEAR_COVER: u32 = 6;

/// On a map without streets, buildings with at most this many tiles between them are close.
const NEIGHBORS: i32 = 4;
/// How many places to try when there may be no room for one.
const TRIES: usize = 5;
/// How often the first building after the main place is picked only from those with several floors,
/// in percent.
const TALL: i32 = 35;
/// At most one layout in ten is thrown away, so this many in a row means a drawing is broken.
const MOST_LAYOUTS: u32 = 50;
/// How often something is parked on an empty tile of a street, in percent. Next to something else
/// that stands on a tile, it is left out.
const PARKED: i32 = 14;
/// What each tile under a street adds to the price of a way for water. The tile itself costs 1 to
/// 9, like all others.
const UNDER_STREET: i32 = 20;
/// How many footbridges cross a canal that takes the place of a street, if there is room.
const BRIDGES: i32 = 3;

/// A map, and the tiles where each squad starts. They are listed row by row.
#[derive(Clone, Debug)]
pub struct Terrain {
    pub map: MapData,
    pub soldiers: Vec<Position>,
    pub aliens: Vec<Position>,
}

/// Return the map for a seed. The same seed always gives the same map.
///
/// # Errors
///
/// Returns an error when there is a mistake in a drawing, or when 50 layouts in a row cannot be
/// played. The error does not name the seed, because a player may see the error. Whoever tries many
/// seeds has to add the seed.
pub fn generate(data: &Game, seed: Seed) -> Result<Terrain, GeneratorError> {
    let mut random = SeededRandom::new(seed, Purpose::Map);
    let theme = pick(&mut random, &data.themes)?;
    let mut last = None;
    for _ in 0..MOST_LAYOUTS {
        let terrain = lay_out(data, theme, &mut random)?;
        last = problem_with(data, &terrain)?;
        if last.is_none() {
            return Ok(terrain);
        }
    }
    let why = last.map_or_else(String::new, |problem| problem.to_string());
    Err(GeneratorError::new(format!(
        "There is no map that can be played: {why}."
    )))
}

fn lay_out(
    data: &Game,
    theme: &Theme,
    random: &mut SeededRandom,
) -> Result<Terrain, GeneratorError> {
    let way = Way::numbered(random.roll(0, WAYS - 1));
    let (long, short) = (random.roll(24, 27), random.roll(20, 22));
    // A finished map is always wider than it is tall, because screens are.
    let size = if way.sideways {
        (short, long)
    } else {
        (long, short)
    };
    let mut land = Land::new(data, theme, random, size);
    add_main_place(&mut land)?;
    if theme.streets {
        add_streets(&mut land)?;
    }
    place_squads(&mut land)?;
    add_buildings(&mut land)?;
    let water = add_water(&mut land);
    add_roads(&mut land);
    dig_ditches(&mut land);
    for _ in 0..land.random.roll(theme.fields.0, theme.fields.1) {
        add_field(&mut land)?;
    }
    let woods = land.random.roll(theme.woods.0, theme.woods.1);
    for _ in 0..woods {
        add_woods(&mut land)?;
    }
    park(&mut land)?;
    scatter(&mut land)?;
    fill_pockets(&mut land)?;

    let special = if water.is_empty() && woods > 1 {
        &theme.in_woods
    } else {
        water
    };
    let location = if special.is_empty() {
        &theme.location
    } else {
        special
    };
    let main = land.sites.first().map_or("", |site| &site.place.name);
    let plan = Plan {
        name: format!("{main} {location}"),
        ground: land.ground.turned(way),
        relief: land.relief.turned_relief(way),
        marks: land.marks.turned(way),
        buildings: buildings(&land, way),
    };
    let starts = |mark| {
        tiles_marked(&plan.marks, mark)
            .map(|(x, y)| Position { x, y, level: 0 })
            .collect()
    };
    Ok(Terrain {
        map: to_map(data, &plan)?,
        soldiers: starts(SOLDIER),
        aliens: starts(ALIEN),
    })
}

// Places

/// A place that faces one way, and every area where it fits.
struct Fit<'data> {
    key: &'data str,
    place: Place,
    areas: Vec<Area>,
}

impl<'data> Fit<'data> {
    /// Turn a place in a random way, and list where it fits then, row by row.
    fn find(land: &mut Land<'data>, key: &'data str) -> Result<Self, GeneratorError> {
        let way = Way::numbered(land.random.roll(0, WAYS - 1));
        let place = land.data.place(key)?.turned(way);
        let (wide, tall) = (place.ground.width(), place.ground.height());
        let fits = |area: &Area| {
            land.sites.iter().all(|other| area.gap(other.area) > 1)
                && land.streets.iter().all(|&street| area.gap(street) >= 0)
        };
        let areas = (START_DEPTH..=land.height() - START_DEPTH - tall)
            .flat_map(|top| (1..land.width() - wide).map(move |left| (left, top)))
            .map(|(left, top)| Area {
                left,
                top,
                right: left + wide - 1,
                bottom: top + tall - 1,
            })
            .filter(fits)
            .collect();
        Ok(Self { key, place, areas })
    }

    /// Build the place in one of these areas.
    fn build(self, land: &mut Land<'data>, areas: &[Area]) -> Result<(), GeneratorError> {
        let area = *pick(land.random, areas)?;
        land.build(Site {
            key: self.key,
            place: self.place,
            area,
        });
        Ok(())
    }
}

/// Build the place that the map is named after, in the third of all areas nearest to the middle.
///
/// Areas that are equally near stay in the order row by row.
fn add_main_place(land: &mut Land<'_>) -> Result<(), GeneratorError> {
    let key = pick(land.random, &land.theme.main)?;
    let fit = Fit::find(land, key)?;
    let middle = (land.width() / 2, land.height() / 2);
    let mut areas = fit.areas.clone();
    areas.sort_by_key(|area| {
        let center = (
            i32::midpoint(area.left, area.right),
            i32::midpoint(area.top, area.bottom),
        );
        distance_squared(center, middle)
    });
    areas.truncate((areas.len() / 3).max(1));
    fit.build(land, &areas)
}

fn add_buildings(land: &mut Land<'_>) -> Result<(), GeneratorError> {
    let theme = land.theme;
    let is_tall = land.chance(TALL);
    for number in 0..land.random.roll(theme.more_places.0, theme.more_places.1) {
        let mut unused: Vec<&str> = Vec::new();
        let mut unused_tall: Vec<&str> = Vec::new();
        for key in &theme.others {
            if land.sites.iter().all(|site| site.key != key) {
                unused.push(key);
                if !land.data.place(key)?.upper.is_empty() {
                    unused_tall.push(key);
                }
            }
        }
        // A tall one comes first, while there is still room for it. If none of those that are tried
        // fits, the map gets no other places at all.
        if is_tall && number == 0 && !unused_tall.is_empty() {
            unused = unused_tall;
        }
        let Some(fit) = first_that_fits(land, unused)? else {
            return Ok(());
        };
        // Most buildings stand along a street or close to another one, like the parts of a farm.
        let areas_near = if land.chance(65) {
            let (others, near): (Vec<Area>, i32) = if land.streets.is_empty() {
                (land.sites.iter().map(|site| site.area).collect(), NEIGHBORS)
            } else {
                (land.streets.clone(), 1)
            };
            let is_near = |area: &Area| others.iter().any(|&other| area.gap(other) <= near);
            fit.areas.iter().copied().filter(is_near).collect()
        } else {
            Vec::new()
        };
        let areas = if areas_near.is_empty() {
            fit.areas.clone()
        } else {
            areas_near
        };
        fit.build(land, &areas)?;
    }
    Ok(())
}

/// Try a few places in a random order, because big ones often have no room left. Return None when
/// none of these fits.
fn first_that_fits<'data>(
    land: &mut Land<'data>,
    keys: Vec<&'data str>,
) -> Result<Option<Fit<'data>>, GeneratorError> {
    for key in shuffled(land.random, keys).into_iter().take(TRIES) {
        let fit = Fit::find(land, key)?;
        if !fit.areas.is_empty() {
            return Ok(Some(fit));
        }
    }
    Ok(None)
}

/// Return every building, turned like the finished map. A place without a roof is not one.
fn buildings(land: &Land<'_>, way: Way) -> Vec<Building> {
    let (width, height) = (land.width(), land.height());
    land.sites
        .iter()
        .filter(|site| !site.covered().is_empty())
        .map(|site| {
            let (left, top) = (site.area.left, site.area.top);
            // Put a drawing of one building on an empty one of the whole map.
            let spread = |drawing: &Drawing| {
                let mut whole = Drawing::blank(width, height, NOTHING);
                whole.stamp(left, top, drawing);
                whole
            };
            let spread_edges = |drawing: &Drawing| {
                let mut whole = Drawing::blank(2 * width + 1, 2 * height + 1, NOTHING);
                whole.stamp(2 * left, 2 * top, drawing);
                whole
            };
            let upper = site.place.upper.iter().map(|storey| {
                let whole = Storey {
                    marks: spread_edges(&storey.marks),
                    relief: spread(&storey.relief),
                    roof: spread(&storey.roof),
                };
                whole.turned(way)
            });
            Building {
                name: site.place.name.clone(),
                roof: spread(&site.place.roof).turned(way),
                upper: upper.collect(),
            }
        })
        .collect()
}

// Streets and squads

/// Lay a straight street past the main place, and sometimes another one across it.
///
/// Each street is two tiles wide and has pavement on both sides.
fn add_streets(land: &mut Land<'_>) -> Result<(), GeneratorError> {
    let theme = land.theme;
    let (width, height) = (land.width(), land.height());
    let Some(main) = land.sites.first().map(|site| site.area) else {
        return Ok(());
    };
    let across: Vec<Area> = [main.top - 4, main.bottom + 1]
        .into_iter()
        .filter(|first| (START_DEPTH - 2..=height - START_DEPTH - 2).contains(first))
        .map(|first| Area {
            left: 0,
            top: first,
            right: width - 1,
            bottom: first + 3,
        })
        .collect();
    let down: Vec<Area> = [main.left - 4, main.right + 1]
        .into_iter()
        .filter(|first| (0..=width - 4).contains(first))
        .map(|first| Area {
            left: first,
            top: 0,
            right: first + 3,
            bottom: height - 1,
        })
        .collect();
    let mut ways = vec![across, down];
    ways.retain(|options| !options.is_empty());
    if ways.len() > 1 && land.chance(50) {
        ways = vec![pick(land.random, &ways)?.clone()];
    }
    for options in &ways {
        let street = *pick(land.random, options)?;
        land.streets.push(street);
    }
    let streets = land.streets.clone();
    for tile in streets.iter().flat_map(|street| street.tiles()) {
        land.pave(tile, theme.path);
    }
    let lanes: Vec<Area> = streets.into_iter().map(lane_of).collect();
    for tile in lanes.iter().flat_map(|lane| lane.tiles()) {
        land.pave(tile, theme.road);
        land.kept.insert(tile);
    }
    if theme.road == WATER {
        for &lane in &lanes {
            let others: Vec<Area> = lanes.iter().copied().filter(|&each| each != lane).collect();
            add_bridges(land, lane, &others)?;
        }
    }
    Ok(())
}

/// Say whether a street runs from left to right.
const fn is_flat(street: Area) -> bool {
    street.right - street.left > street.bottom - street.top
}

/// Return a street without its pavement.
const fn lane_of(street: Area) -> Area {
    if is_flat(street) {
        Area {
            top: street.top + 1,
            bottom: street.bottom - 1,
            ..street
        }
    } else {
        Area {
            left: street.left + 1,
            right: street.right - 1,
            ..street
        }
    }
}

/// Lay footbridges with a low wall on both sides over a canal, away from other canals.
fn add_bridges(land: &mut Land<'_>, canal: Area, others: &[Area]) -> Result<(), GeneratorError> {
    let (length, sides) = if is_flat(canal) {
        (canal.right + 1, [(-1, 0), (1, 0)])
    } else {
        (canal.bottom + 1, [(0, -1), (0, 1)])
    };
    let part = length / BRIDGES;
    for number in 0..BRIDGES {
        let bridges: Vec<Area> = (number * part + 1..(number + 1) * part - 1)
            .map(|at| {
                if is_flat(canal) {
                    Area {
                        left: at,
                        right: at,
                        ..canal
                    }
                } else {
                    Area {
                        top: at,
                        bottom: at,
                        ..canal
                    }
                }
            })
            .filter(|bridge| others.iter().all(|&other| bridge.gap(other) > 0))
            .collect();
        // Nothing is rolled where there is no room for one.
        if bridges.is_empty() {
            continue;
        }
        for tile in pick(land.random, &bridges)?.tiles() {
            land.pave(tile, land.theme.path);
            for side in sides {
                land.put_beside(tile, side, LOW_WALL);
            }
        }
    }
    Ok(())
}

/// Give both squads starting tiles, on opposite sides of the map.
fn place_squads(land: &mut Land<'_>) -> Result<(), GeneratorError> {
    for (mark, count, spread) in [(SOLDIER, 4, 2), (ALIEN, 5, 3)] {
        let room = land.width() - 2 - spread * (count - 1);
        let left = 1 + land.random.roll(0, (room - 1).max(0));
        for number in 0..count {
            let depth = land.random.roll(1, 2);
            let y = if mark == ALIEN {
                depth
            } else {
                land.height() - 1 - depth
            };
            let wanted = left + number * spread;
            // Of two that are equally near, the left one counts.
            let x = (0..land.width())
                .filter(|&x| land.ground_at((x, y)) != WATER && land.mark_at((x, y)) == NOTHING)
                .min_by_key(|x| (x - wanted).abs())
                .ok_or_else(|| {
                    GeneratorError::new("There is no dry tile to start from.".to_owned())
                })?;
            land.put((x, y), mark);
            land.kept.insert((x, y));
        }
    }
    Ok(())
}

// Water and roads

/// Add a stream or a creek to some maps, and return what the name of the map says about it. That is
/// empty when there is no water.
fn add_water<'data>(land: &mut Land<'data>) -> &'data str {
    let theme = land.theme;
    if !land.chance(theme.water) {
        return "";
    }
    let is_stream = match (theme.by_stream.is_empty(), theme.by_creek.is_empty()) {
        (false, true) => true,
        (true, false) => false,
        // Nobody rolls for this when there is only one kind.
        _ => land.chance(50),
    };
    let (name, is_there) = if is_stream {
        (&theme.by_stream, add_stream(land))
    } else {
        (&theme.by_creek, add_creek(land))
    };
    if is_there { name } else { "" }
}

/// Find a way for water from one side of the map to the other, around the buildings.
///
/// It may go under a street. The street then stays as it is, like a bridge.
fn winding_way(land: &mut Land<'_>) -> Vec<Square> {
    let rows = START_DEPTH..land.height() - START_DEPTH - 1;
    let start = (0, land.random.roll(rows.start, rows.end - 1));
    let right = land.width() - 1;
    let ends = rows.clone().map(|y| (right, y)).collect();
    let prices = land.roughness();
    let way = cheapest_way(&prices, &[start], &ends, |tile| {
        if land.is_on_street(tile) {
            Some(UNDER_STREET)
        } else {
            (rows.contains(&tile.1) && !land.kept.contains(&tile)).then_some(0)
        }
    });
    let hidden = way.iter().filter(|&&tile| land.is_on_street(tile)).count();
    // A way with more than a third of its tiles under streets is not worth having.
    if 3 * hidden <= way.len() {
        way
    } else {
        Vec::new()
    }
}

/// Run a trickle over the land, and say whether there was room for it.
fn add_creek(land: &mut Land<'_>) -> bool {
    let way = winding_way(land);
    for &tile in &way {
        if !land.is_on_street(tile) {
            land.pave(tile, CREEK);
        }
    }
    !way.is_empty()
}

/// Run a stream that nobody can wade through, with places to cross it.
fn add_stream(land: &mut Land<'_>) -> bool {
    let way = winding_way(land);
    let mut wet = BTreeSet::new();
    for tile in way.iter().flat_map(|&(x, y)| [(x, y), (x, y + 1)]) {
        if !land.kept.contains(&tile) && !land.is_on_street(tile) {
            land.pave(tile, WATER);
            wet.insert(tile);
        }
    }
    // This is rolled even when there is no stream.
    let crossings = land.random.roll(2, 3);
    if way.is_empty() {
        return false;
    }
    let part = land.width() / crossings;
    for number in 0..crossings {
        let left = number * part + land.random.roll(1, part - 3);
        for &(x, y) in wet.iter().filter(|(x, _)| (left..=left + 1).contains(x)) {
            land.pave((x, y), FORD);
            land.kept.extend([(x, y - 1), (x, y), (x, y + 1)]);
        }
    }
    true
}

/// Lower the bed of a creek, except where a road or a path crosses it on a culvert.
fn dig_ditches(land: &mut Land<'_>) {
    for (x, y) in land.tiles() {
        if land.ground_at((x, y)) == CREEK {
            land.relief.set(x, y, DITCH);
        }
    }
}

/// Make sure a road crosses the map, and lead a path to it from every house.
fn add_roads(land: &mut Land<'_>) {
    let (road, path) = (land.theme.road, land.theme.path);
    let (width, height) = (land.width(), land.height());
    if land.streets.is_empty() {
        let (first_row, last_row) = (START_DEPTH - 1, height - START_DEPTH);
        let (start, end) = if land.chance(50) {
            let start = (0, land.random.roll(first_row, last_row));
            (start, (width - 1, land.random.roll(first_row, last_row)))
        } else {
            let start = (land.random.roll(2, width - 3), 0);
            (start, (land.random.roll(2, width - 3), height - 1))
        };
        lead_way(land, &[start], &BTreeSet::from([end]), road);
    }
    for number in 0..land.sites.len() {
        let roads = land
            .tiles()
            .filter(|&tile| land.ground_at(tile) == road)
            .collect();
        let doorsteps = land
            .sites
            .get(number)
            .map_or_else(Vec::new, |site| doorsteps(land, site));
        lead_way(land, &doorsteps, &roads, path);
    }
}

/// Lay a road or a path around the buildings. It winds unless the map has streets.
///
/// A way that winds rolls for its prices even when there is nowhere to start, such as for a place
/// without a roof.
fn lead_way(land: &mut Land<'_>, starts: &[Square], ends: &BTreeSet<Square>, surface: char) {
    let prices = if land.streets.is_empty() {
        land.roughness()
    } else {
        land.even_ground()
    };
    let way = cheapest_way(&prices, starts, ends, |tile| {
        let is_built = land.sites.iter().any(|site| site.area.contains(tile));
        (!is_built).then(|| match land.ground_at(tile) {
            FORD => 5,
            CREEK => 15,
            WATER => 40,
            _ => 0,
        })
    });
    for &tile in &way {
        if land.ground_at(tile) != land.theme.road {
            land.pave(tile, surface);
        }
    }
    land.kept.extend(way);
}

/// Return the tiles right outside the doors and gaps of a building.
fn doorsteps(land: &Land<'_>, site: &Site<'_>) -> Vec<Square> {
    let covered = site.covered();
    let mut steps = Vec::new();
    for &tile in &covered {
        for side in DIRECTIONS {
            let beside = (tile.0 + side.0, tile.1 + side.1);
            let mark = land.mark_beside(tile, side);
            let is_door = || {
                let kind = land.data.walls.get(&mark);
                kind.is_some_and(|kind| kind.starts_open.is_some())
            };
            if !covered.contains(&beside) && (mark == NOTHING || is_door()) {
                steps.push(beside);
            }
        }
    }
    steps
}

// What grows and stands around

/// Plant a field, with something such as a hedge or a stone wall around most of it.
fn add_field(land: &mut Land<'_>) -> Result<(), GeneratorError> {
    let (wide, tall) = (land.random.roll(5, 9), land.random.roll(4, 7));
    let left = land.random.roll(0, land.width() - wide);
    let top = land.random.roll(1, land.height() - tall - 1);
    let field = Area {
        left,
        top,
        right: left + wide - 1,
        bottom: top + tall - 1,
    };
    // Which side gets a hedge is rolled column by column.
    let planted: BTreeSet<Square> = field
        .tiles()
        .filter(|&tile| land.is_free(tile) && land.ground_at(tile) == land.theme.ground)
        .collect();
    if planted.len() * 10 < field.tiles().count() * 7 {
        return Ok(());
    }
    for &tile in &planted {
        land.pave(tile, CROPS);
    }
    let border = land.pick(&land.theme.borders.0)?;
    for &tile in &planted {
        for side in DIRECTIONS {
            let beside = (tile.0 + side.0, tile.1 + side.1);
            if !field.contains(beside) && land.is_free(beside) && land.chance(80) {
                land.put_beside(tile, side, border);
            }
        }
    }
    Ok(())
}

/// Grow trees that stand closer together near the middle of the woods.
fn add_woods(land: &mut Land<'_>) -> Result<(), GeneratorError> {
    let x = land.random.roll(1, land.width() - 2);
    let y = land.random.roll(3, land.height() - 4);
    let size = land.random.roll(3, 5);
    for tile in land.tiles() {
        let distance = distance_squared((x, y), tile).isqrt();
        if distance <= size && land.is_free(tile) && land.chance(48 - 8 * distance) {
            let tree = land.pick(&land.theme.trees.0)?;
            land.put(tile, tree);
        }
    }
    Ok(())
}

/// Leave cars and other things on the streets, never next to something else, not even diagonally.
fn park(land: &mut Land<'_>) -> Result<(), GeneratorError> {
    let theme = land.theme;
    if theme.parked.0.is_empty() {
        return Ok(());
    }
    // A floor can be made of the same thing as the street.
    let indoors: BTreeSet<Square> = land.sites.iter().flat_map(Site::covered).collect();
    // Without streets nothing is parked, but the shuffling is rolled all the same.
    let is_street = !land.streets.is_empty();
    for (x, y) in shuffled(land.random, land.tiles().collect()) {
        let has_room = is_street
            && land.relief.get(x, y) == LEVEL
            && land.ground_at((x, y)) == theme.road
            && !indoors.contains(&(x, y))
            && land.mark_at((x, y)) == NOTHING;
        if has_room && land.chance(PARKED) {
            let around = Area {
                left: x,
                top: y,
                right: x,
                bottom: y,
            }
            .grown(1);
            let is_taken = |tile| land.data.blocks.contains_key(&land.mark_at(tile));
            if !around.tiles().any(is_taken) {
                let thing = land.pick(&theme.parked.0)?;
                land.put((x, y), thing);
            }
        }
    }
    Ok(())
}

/// Put something to hide behind wherever there is nothing nearby.
fn scatter(land: &mut Land<'_>) -> Result<(), GeneratorError> {
    let theme = land.theme;
    let spacing = land.random.roll(theme.spacing.0, theme.spacing.1);
    for (x, y) in shuffled(land.random, land.tiles().collect()) {
        if !land.is_free((x, y)) || has_cover_nearby(land, (x, y), spacing) {
            continue;
        }
        let things = if land.ground_at((x, y)) == CROPS {
            &theme.crops
        } else {
            &theme.clutter
        };
        let thing = land.pick(&things.0)?;
        land.put((x, y), thing);
    }
    Ok(())
}

/// Say whether anything stands up to a distance from a tile, or the ground changes height there.
///
/// Somebody can hide behind a change in height by getting below it.
fn has_cover_nearby(land: &Land<'_>, (x, y): Square, distance: i32) -> bool {
    let around = Area {
        left: x,
        top: y,
        right: x,
        bottom: y,
    };
    let height = land.relief.get(x, y);
    let is_even = around
        .grown(distance)
        .tiles()
        .filter(|&tile| land.is_inside(tile))
        .all(|(column, row)| land.relief.get(column, row) == height);
    let marks = Area {
        left: 2 * (x - distance),
        top: 2 * (y - distance),
        right: 2 * (x + distance) + 2,
        bottom: 2 * (y + distance) + 2,
    };
    let is_solid = |(column, row)| {
        let mark = land.marks.get(column, row);
        mark != NOTHING && land.data.is_solid(mark)
    };
    !is_even || marks.tiles().any(is_solid)
}

/// Fill tiles nobody can reach, such as a gap in the middle of a thicket.
fn fill_pockets(land: &mut Land<'_>) -> Result<(), GeneratorError> {
    let is_open = |tile| {
        land.is_inside(tile)
            && land.ground_at(tile) != WATER
            && !land.data.blocks.contains_key(&land.mark_at(tile))
    };
    let mut queue: Vec<Square> = tiles_marked(&land.marks, SOLDIER).take(1).collect();
    let mut reached: BTreeSet<Square> = queue.iter().copied().collect();
    while let Some(tile) = queue.pop() {
        for side in DIRECTIONS {
            let beside = (tile.0 + side.0, tile.1 + side.1);
            let wall = land.data.walls.get(&land.mark_beside(tile, side));
            let is_blocked = wall.is_some_and(|wall| !wall.crossable);
            if !is_blocked && is_open(beside) && reached.insert(beside) {
                queue.push(beside);
            }
        }
    }
    for tile in land.tiles() {
        if !reached.contains(&tile) && land.is_free(tile) {
            let thing = land.pick(&land.theme.clutter.0)?;
            land.put(tile, thing);
        }
    }
    Ok(())
}

// Whether a map can be played

/// Why the generator throws a map away. `docs/rules.md` has the limits, under "Maps".
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Problem {
    /// A squad has more or fewer starting tiles than it needs.
    NoPlaceToStart,
    /// A soldier starts too close to an alien.
    TooClose,
    /// People can stand on a tile that the soldiers cannot get to.
    OutOfReach,
    /// The way from squad to squad costs too much, compared to a straight walk.
    TooLong,
    /// Somewhere on that way, no tile with cover is near.
    NoCover,
}

impl fmt::Display for Problem {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::NoPlaceToStart => "somebody has no place to start",
            Self::TooClose => "the squads start too close together",
            Self::OutOfReach => "part of the map cannot be reached",
            Self::TooLong => "the way to the enemy is too long",
            Self::NoCover => "there is no cover along the way",
        })
    }
}

/// Say why a map cannot be used, or return None when it can. Of several problems, the one listed
/// first in [`Problem`] is returned.
///
/// # Errors
///
/// Returns an error when the map contradicts itself.
pub fn problem_with(data: &Game, terrain: &Terrain) -> Result<Option<Problem>, GeneratorError> {
    let Terrain {
        map,
        soldiers,
        aliens,
    } = terrain;
    let grid = TerrainGrid::new(map, data.rules)?;
    // The way between the middle units of both squads stands for the ways of all of them.
    let (Some(&start), Some(&end), SOLDIERS, ALIENS) = (
        soldiers.get(SOLDIERS / 2),
        aliens.get(ALIENS / 2),
        soldiers.len(),
        aliens.len(),
    ) else {
        return Ok(Some(Problem::NoPlaceToStart));
    };
    let square = |at: Position| (at.x, at.y);
    let is_close = |&soldier: &Position| {
        aliens.iter().any(|&alien| {
            distance_squared(square(soldier), square(alien)) < SAFE_DISTANCE * SAFE_DISTANCE
        })
    };
    if soldiers.iter().any(is_close) {
        return Ok(Some(Problem::TooClose));
    }
    let stops: BTreeMap<Position, Stop> = reach(&grid, start, None, &[])
        .into_iter()
        .map(|stop| (stop.tile, stop))
        .collect();
    let is_missed = |spot: &Spot| spot.is_standable() && !stops.contains_key(&spot.position());
    let Some(last) = stops.get(&end) else {
        return Ok(Some(Problem::OutOfReach));
    };
    if grid.spots().iter().any(is_missed) {
        return Ok(Some(Problem::OutOfReach));
    }
    let straight = 2 * distance_squared(square(start), square(end))
        .unsigned_abs()
        .isqrt();
    if last.cost > straight * LONGEST_DETOUR {
        return Ok(Some(Problem::TooLong));
    }
    let mut way = successors(Some(last), |stop| stops.get(&stop.previous?));
    let is_exposed = |stop: &Stop| {
        let near = reach(&grid, stop.tile, Some(NEAR_COVER), &[]);
        !near.iter().any(|other| {
            cover_around(&grid, other.tile)
                .iter()
                .any(|&cover| cover > 0)
        })
    };
    Ok(way.any(is_exposed).then_some(Problem::NoCover))
}

const fn distance_squared(a: Square, b: Square) -> i32 {
    (a.0 - b.0).pow(2) + (a.1 - b.1).pow(2)
}

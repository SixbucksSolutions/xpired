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

// Letters of the ground. All of them are explained in `src/xpired/drawing.py`.
const FORD: char = ':';
const CREEK: char = ';';

/// How many rows at the top and at the bottom are for the squads. No building, stream or creek goes
/// there, but a road, a street or a canal can.
const START_DEPTH: i32 = 4;
const SOLDIERS: usize = 4;
const ALIENS: usize = 5;
// What stands on a tile or an edge. S and A mark where a squad starts, and `to_map` skips them.
const SOLDIER: char = 'S';
const ALIEN: char = 'A';
const LOW_WALL: char = 's';

// When a map can be played, for `problem_with`. The rules are in `docs/rules.md#maps`.

/// In tiles. Aliens see 11 tiles, so nobody sees an enemy before the first move.
const SAFE_DISTANCE: i32 = 13;
/// How many times as much as a straight walk the way to the enemy may cost.
const LONGEST_DETOUR: u32 = 2;
/// In movement points. A step straight ahead costs 2.
const NEAR_COVER: u32 = 6;

// How the land is laid out.

/// How many tiles can be between two buildings that count as close, on a map without streets.
const NEIGHBORS: i32 = 4;
/// How many places to try before giving up, when there may be no room for one.
const TRIES: usize = 5;
/// How often the first building after the main place has to have upper floors, if the theme has
/// such a place, in percent.
const TALL: i32 = 35;
/// Few layouts are thrown away: about 2 of 100, and 8 of 100 in the worst theme, the spruce forest.
/// So 50 in a row mean that something is broken, such as a drawing, and an error is better than a
/// loop that never ends.
const MOST_LAYOUTS: u32 = 50;
/// How often something is parked on an empty tile of a street, in percent.
const PARKED: i32 = 14;
/// What water pays for each tile under a street, on top of the 1 to 9 that every tile costs.
const UNDER_STREET: i32 = 20;
/// How many footbridges cross a canal, if there is room.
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
/// Returns an error when there is a mistake in a drawing or a theme, or when 50 layouts in a row
/// cannot be played. The error does not name the seed, because a player may see the error. Whoever
/// tries many seeds has to add the seed.
pub fn generate(data: &Game, seed: Seed) -> Result<Terrain, GeneratorError> {
    let mut random = SeededRandom::new(seed, Purpose::Map);
    let theme = pick(&mut random, &data.themes)?;
    theme.check()?;
    let mut last = None;
    // `random` is not started again, so the next layout gets the next numbers and comes out
    // different. The kind of map stays, because it was rolled only once.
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

/// Lay out one map, good or bad. `problem_with` judges it afterwards.
///
/// The land is a set of drawings, which are grids of letters, and every step below writes more
/// letters into them. The steps go from large to small, and each keeps away from what is there:
///
/// 1. Roll how the map is turned at the end, and its size.
/// 2. Build the main place, which gives the map its name, near the middle.
/// 3. In a town, lay one or two straight streets beside it.
/// 4. Mark where the squads start: soldiers at the bottom, aliens at the top.
/// 5. Build a few more places where there is room.
/// 6. Run a stream or a creek from left to right.
/// 7. Without streets, lead a road across the map. Then lead a path from every building to it.
/// 8. Dig ditches, plant fields, grow woods, park cars, scatter cover and fill holes.
/// 9. Turn all drawings and make a map of them.
///
/// All rolls come from one row of random numbers. One roll more or less, or two that change places,
/// gives every later question another number, and so another map. The sim engine in Python has to
/// make the same map (ADR0003). So the comments below say in which order things are rolled, and
/// where something is rolled that nobody needs.
fn lay_out(
    data: &Game,
    theme: &Theme,
    random: &mut SeededRandom,
) -> Result<Terrain, GeneratorError> {
    let way = Way::numbered(random.roll(0, WAYS - 1));
    let (long, short) = (random.roll(24, 27), random.roll(20, 22));
    // A finished map is always wider than it is tall, because screens are. A sideways turn swaps
    // both, so such a map is laid out tall.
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
    // Water comes before the roads, which then look for a cheap place to cross it. A road that
    // crosses a creek replaces its letter, so no ditch is dug there.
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
    let main = &land.main_site().place.name;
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

/// A place that is already turned, and every area where it could stand.
///
/// Listing all areas first takes one roll to choose one, and finds room whenever there is any.
/// Trying random spots until one is free would do neither.
struct Fit<'data> {
    key: &'data str,
    place: Place,
    areas: Vec<Area>,
}

impl<'data> Fit<'data> {
    /// Turn a place in a random way, and list where it fits then, row by row.
    ///
    /// The way is rolled even when it fits nowhere.
    fn find(land: &mut Land<'data>, key: &'data str) -> Result<Self, GeneratorError> {
        let way = Way::numbered(land.random.roll(0, WAYS - 1));
        let place = land.data.place(key)?.turned(way);
        let (wide, tall) = (place.ground.width(), place.ground.height());
        // Two tiles stay free between two places, so that people can walk through. A place can
        // touch the pavement of a street.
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

/// Build the place that the map is named after, in one of the third of all areas nearest to the
/// middle.
///
/// The order of the rolls is: which place, how it is turned, and where it stands. The sorting keeps
/// areas that are equally near in the order row by row. That decides which of them are still in the
/// nearest third, and which one a roll means.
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

/// Build more places around the main one, each of them at most once on a map.
///
/// The rolls are: whether the first one has to be tall, and how many places there are. Then for
/// each place: the ones of [`first_that_fits`], whether it has to stand near something, and where.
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
        // fits, the map gets no more places at all, not even low ones.
        if is_tall && number == 0 && !unused_tall.is_empty() {
            unused = unused_tall;
        }
        let Some(fit) = first_that_fits(land, unused)? else {
            return Ok(());
        };
        // Most buildings stand along a street or close to another one, like the parts of a farm. If
        // there is no such area, any other one will do.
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

/// Try a few places in a random order, because big ones often have no room left.
///
/// The whole list is shuffled first. Then each place that is tried rolls how it is turned.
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
///
/// Each drawing is first copied into an empty one as large as the map. Turning that also moves the
/// building to its new place, so nobody has to work out where it goes.
fn buildings(land: &Land<'_>, way: Way) -> Vec<Building> {
    let (width, height) = (land.width(), land.height());
    land.sites
        .iter()
        .filter(|site| !site.covered().is_empty())
        .map(|site| {
            let (left, top) = (site.area.left, site.area.top);
            let spread = |drawing: &Drawing| {
                let mut whole = Drawing::blank(width, height, NOTHING);
                whole.stamp(left, top, drawing);
                whole
            };
            let spread_edges = |drawing: &Drawing| {
                let mut whole = Drawing::blank(2 * width + 1, 2 * height + 1, NOTHING);
                // A tile takes two columns and two rows in a drawing with edges.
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

/// Lay a straight street past the main place, and sometimes another one across it.
///
/// A street is an [`Area`] four tiles wide: two for cars, with pavement on both sides. In some
/// towns the road is water, and then the two in the middle are a canal.
///
/// `across` has the streets from left to right that fit: right above the main place and right below
/// it. `down` has those from top to bottom, on its left and on its right. When both have some, a
/// roll says whether to use only one of them, and another one which. Then each roll picks a street.
fn add_streets(land: &mut Land<'_>) -> Result<(), GeneratorError> {
    let theme = land.theme;
    let (width, height) = (land.width(), land.height());
    let main = land.main_site().area;
    let across: Vec<Area> = [main.top - 4, main.bottom + 1]
        .into_iter()
        // Its first row. This keeps the outermost two rows on both sides free.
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
        // Nothing is scattered or planted here. `park` puts things on it all the same.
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

/// Lay footbridges over a canal, one tile wide, with a low wall on both sides.
///
/// The canal is cut into three equal parts, and each gets one bridge. That spreads them out, and
/// takes one roll for each. A bridge never stands on the first or the last tile of a part, so two
/// of them are never side by side. There is none where another canal crosses this one, or right
/// beside it.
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

/// Give both squads starting tiles: first the 4 soldiers in a row at the bottom, 2 columns apart,
/// and then the 5 aliens at the top, 3 columns apart.
///
/// For each squad, the first roll says where its row starts. Then one roll for each unit says
/// whether it stands 1 or 2 tiles from the edge of the map.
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
            // A canal may be where the unit should stand. It then gets the nearest free tile in the
            // same row, and the left one of two that are equally near.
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

/// Add a stream or a creek to some maps, and return what the name of the map says about it. That is
/// empty when there is no water.
///
/// Nobody can walk through a stream. A creek is a ditch that people can walk through.
fn add_water<'data>(land: &mut Land<'data>) -> &'data str {
    let theme = land.theme;
    if !land.chance(theme.water) {
        return "";
    }
    let is_stream = match (theme.by_stream.is_empty(), theme.by_creek.is_empty()) {
        (false, true) => true,
        (true, false) => false,
        // This is rolled only when the theme has both or none.
        _ => land.chance(50),
    };
    let (name, is_there) = if is_stream {
        (&theme.by_stream, add_stream(land))
    } else {
        (&theme.by_creek, add_creek(land))
    };
    if is_there { name } else { "" }
}

/// Find a way for water from the left side of the map to the right one, around the buildings.
///
/// Every tile gets a random price, and [`cheapest_way`] goes around the expensive ones. That makes
/// the water wind. The way may go under a street, which then stays as it is, like a bridge. This
/// costs extra, so that the water does not follow the street.
///
/// The rolls are: the row where it starts, and then the prices of all tiles.
fn winding_way(land: &mut Land<'_>) -> Vec<Square> {
    // One row less at the bottom, because a stream also fills the tile below each tile of its way.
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
    // With more than a third of it under streets, there is no water at all. Multiplying by 3 avoids
    // a division, which would round.
    if 3 * hidden <= way.len() {
        way
    } else {
        Vec::new()
    }
}

/// Run a creek over the land, and say whether there was room for it.
fn add_creek(land: &mut Land<'_>) -> bool {
    let way = winding_way(land);
    for &tile in &way {
        if !land.is_on_street(tile) {
            land.pave(tile, CREEK);
        }
    }
    !way.is_empty()
}

/// Run a stream that is two tiles wide, with 2 or 3 fords where people can cross it. Say whether
/// there was room for it.
///
/// The map is cut into that many parts from left to right, and each gets a ford two columns wide. A
/// roll says in which column of the part it starts.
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
            // A ford is no use when something stands in front of it.
            land.kept.extend([(x, y - 1), (x, y), (x, y + 1)]);
        }
    }
    true
}

/// Lower the ground of a creek, except where a road or a path has replaced it.
fn dig_ditches(land: &mut Land<'_>) {
    for (x, y) in land.tiles() {
        if land.ground_at((x, y)) == CREEK {
            land.relief.set(x, y, DITCH);
        }
    }
}

/// Lead a road across a map without streets. Then lead a path from every building to the tile of a
/// road that is cheapest to get to.
///
/// For the road, the rolls are: whether it goes from left to right, where it starts, where it ends,
/// and the prices of [`lead_way`]. After that, each place rolls only for prices, in the order in
/// which the places were built.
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
    // Roads and paths move no walls, so the doorsteps stay the same.
    let sites = land.sites.iter();
    let all_doorsteps: Vec<_> = sites.map(|site| doorsteps(land, site)).collect();
    for doorsteps in all_doorsteps {
        let roads = land
            .tiles()
            .filter(|&tile| land.ground_at(tile) == road)
            .collect();
        lead_way(land, &doorsteps, &roads, path);
    }
}

/// Lay a road or a path around the buildings, on the cheapest way from any start to any end.
///
/// Without streets, every tile gets a random price, which makes the way wind. In a town, all cost
/// the same, so it is short and nothing is rolled.
///
/// The prices are rolled even when there is nowhere to start, such as for a place without a roof.
fn lead_way(land: &mut Land<'_>, starts: &[Square], ends: &BTreeSet<Square>, surface: char) {
    let prices = if land.streets.is_empty() {
        land.roughness()
    } else {
        land.even_ground()
    };
    let way = cheapest_way(&prices, starts, ends, |tile| {
        let is_built = land.sites.iter().any(|site| site.area.contains(tile));
        // What crossing water costs on top of the price of a tile. So a way takes a ford when one
        // is near, and lays a bridge over a stream only when the way around costs much more.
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

/// Return the tiles outside a building that are right in front of a door or an open side.
///
/// They come tile by tile, by X and then Y, and the sides of each in the order of [`DIRECTIONS`].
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

/// Plant a field, with something such as a hedge or a stone wall around most of it.
///
/// The rolls are: width, height, left side, top, and what is around it. Then each side of a planted
/// tile on the border of the field gets it with a chance of 80 percent, if the tile beyond is free.
/// When less than 70 percent of the tiles are free, there is no field, and only the first four are
/// rolled.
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
    // The set is in order of X and then Y, so the border below is rolled column by column. Almost
    // everything else goes row by row.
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

/// Grow trees around a middle, and fewer of them farther out.
///
/// The rolls are: X and Y of the middle, and the radius. Then every free tile in reach, row by row,
/// rolls whether something grows there, and if so, what. The chance is 48 percent in the middle and
/// 8 less for each tile away from it, so 8 percent at the largest radius of 5.
fn add_woods(land: &mut Land<'_>) -> Result<(), GeneratorError> {
    let x = land.random.roll(1, land.width() - 2);
    let y = land.random.roll(3, land.height() - 4);
    let size = land.random.roll(3, 5);
    for tile in land.tiles() {
        // The distance as the crow flies, rounded down.
        let distance = distance_squared((x, y), tile).isqrt();
        if distance <= size && land.is_free(tile) && land.chance(48 - 8 * distance) {
            let tree = land.pick(&land.theme.trees.0)?;
            land.put(tile, tree);
        }
    }
    Ok(())
}

/// Leave cars and other things on the streets, never next to something else that stands on a tile,
/// not even diagonally.
///
/// The rolls are: the order of all tiles, then for each tile with room whether something is parked
/// there, and if nothing is in the way, what.
fn park(land: &mut Land<'_>) -> Result<(), GeneratorError> {
    let theme = land.theme;
    if theme.parked.0.is_empty() {
        return Ok(());
    }
    // The floor of a building can have the same letter as the street.
    let indoors: BTreeSet<Square> = land.sites.iter().flat_map(Site::covered).collect();
    // Without streets nothing is parked, but the order of the tiles is rolled all the same.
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
///
/// The tiles come in a random order, and each free one gets a thing unless something solid is
/// within `spacing` tiles. At the end, no free tile is farther than that from something solid or
/// from a change in height. Row by row it would work too, but on open ground the things would stand
/// in straight lines.
///
/// The rolls are: the spacing for the whole map, the order of all tiles, and what each thing is.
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

/// Say whether a square around a tile has anything solid in it or on its border, or ground of
/// another height. Somebody can hide behind a change in height by getting below it.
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
    // The same square in a drawing with edges, where tile X is in column 2X + 1. It goes from the
    // left edge of its first tile, 2X, to the right edge of its last one, 2X + 2.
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

/// Fill tiles that nobody can get to, such as a gap in the middle of a thicket.
///
/// This is a [flood fill]: start on one tile, go to all its open neighbors, then to theirs, until
/// there is nothing new. `reached` has every tile seen so far, and `queue` those whose neighbors
/// are still to be looked at. Whatever is not in `reached` at the end is cut off.
///
/// [flood fill]: https://en.wikipedia.org/wiki/Flood_fill
///
/// It starts from a soldier, and ignores heights and diagonal steps. `problem_with` checks later
/// with the real rules of movement. Each tile that is filled rolls for what goes there, row by row.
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

/// Why the generator throws a map away. The limits are in `docs/rules.md#maps`.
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
#[expect(
    clippy::indexing_slicing,
    reason = "`reach` also lists every tile on the way to one that it lists"
)]
pub fn problem_with(data: &Game, terrain: &Terrain) -> Result<Option<Problem>, GeneratorError> {
    let Terrain {
        map,
        soldiers,
        aliens,
    } = terrain;
    let grid = TerrainGrid::new(map, data.rules)?;
    // One unit stands for each squad: the third soldier and the third alien, row by row. After a
    // sideways turn, a squad stands in a column, and that is the one in its middle. Otherwise a
    // squad stands in two rows, and it can be any of them.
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
    // Every tile that somebody can walk to from `start`, with the cost and the tile before it.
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
    // A step costs 2 movement points.
    let straight = 2 * distance_squared(square(start), square(end))
        .unsigned_abs()
        .isqrt();
    if last.cost > straight * LONGEST_DETOUR {
        return Ok(Some(Problem::TooLong));
    }
    // Each stop knows only the one before it, so this walks from the alien back to the soldier.
    let mut way = successors(Some(last), |stop| Some(&stops[&stop.previous?]));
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

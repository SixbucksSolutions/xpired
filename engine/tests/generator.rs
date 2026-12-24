//! The map generator on small drawings that a person can check.
//!
//! `tests/compare_maps.py` compares whole maps with the Python engine.
#![expect(
    clippy::panic_in_result_fn,
    reason = "A test may stop either way: at a wrong answer, or at an error it did not expect"
)]

use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;

use xpired_engine::battle::terrain_grid::TerrainGrid;
use xpired_engine::cover::cover_around;
use xpired_engine::data::{Game, GeneratorError, Storey, game};
use xpired_engine::drawing::{Drawing, Square, WAYS, Way};
use xpired_engine::map_data::{
    Edge, MapData, NORTH_EDGE, ObstacleData, Position, Structure, WEST_EDGE,
};
use xpired_engine::paths::neighbors;
use xpired_engine::scenario::battle_from;
use xpired_engine::seed::Seed;
use xpired_engine::sight::visible_from;
use xpired_engine::terrain::{Problem, Terrain, problem_with};
use xpired_engine::to_map::{Building, LEVEL, Plan, tiles_marked, to_map};

type Outcome = Result<(), Box<dyn Error>>;

fn draw(rows: &[&str]) -> Result<Drawing, GeneratorError> {
    let rows: Vec<String> = rows.iter().map(|&row| row.to_owned()).collect();
    rows.try_into()
}

const fn at(x: i32, y: i32, level: i32) -> Position {
    Position { x, y, level }
}

/// Plan a map of level ground without buildings.
fn plan(ground: &[&str], marks: &[&str]) -> Result<Plan, GeneratorError> {
    let ground = draw(ground)?;
    Ok(Plan {
        name: "Test".to_owned(),
        relief: Drawing::blank(ground.width(), ground.height(), LEVEL),
        ground,
        marks: draw(marks)?,
        buildings: Vec::new(),
    })
}

/// Plan a map of nothing but level ground.
fn field(width: i32, height: i32) -> Plan {
    Plan {
        name: "Field".to_owned(),
        ground: Drawing::blank(width, height, '.'),
        relief: Drawing::blank(width, height, LEVEL),
        marks: Drawing::blank(2 * width + 1, 2 * height + 1, ' '),
        buildings: Vec::new(),
    }
}

/// Return the message of an error, or nothing when there was none.
fn message<T, E>(result: Result<T, E>) -> String
where
    E: ToString,
{
    result
        .err()
        .map_or_else(String::new, |error| error.to_string())
}

// Drawings

#[test]
fn a_drawing_turns_in_eight_ways() -> Outcome {
    let drawing = draw(&["abc", "def"])?;
    let expected: [&[&str]; 8] = [
        &["abc", "def"],
        &["cba", "fed"],
        &["def", "abc"],
        &["fed", "cba"],
        &["ad", "be", "cf"],
        &["da", "eb", "fc"],
        &["cf", "be", "ad"],
        &["fc", "eb", "da"],
    ];
    for (way, rows) in (0..WAYS).zip(expected) {
        assert_eq!(drawing.turned(Way::numbered(way)), draw(rows)?, "Way {way}");
    }
    Ok(())
}

#[test]
fn arrows_turn_with_their_relief() -> Outcome {
    // The slope goes up to the east, from the letter 1 to the letter 2.
    let relief = draw(&["1>2"])?;
    let expected: [&[&str]; 8] = [
        &["1>2"],
        &["2<1"],
        &["1>2"],
        &["2<1"],
        &["1", "v", "2"],
        &["1", "v", "2"],
        &["2", "^", "1"],
        &["2", "^", "1"],
    ];
    for (way, rows) in (0..WAYS).zip(expected) {
        let turned = relief.turned_relief(Way::numbered(way));
        assert_eq!(turned, draw(rows)?, "Way {way}");
    }
    Ok(())
}

// From drawings to a map

fn edges(map: &MapData, kind: &str) -> Vec<Edge> {
    let those = map.obstacles.iter().filter(|each| each.kind == kind);
    those.filter_map(|each| each.edge).collect()
}

#[test]
fn a_drawing_becomes_a_map() -> Outcome {
    let mut shed = plan(
        &["._", ".~"],
        &[
            "   - ", //
            " Lw  ", "     ", " h   ", "     ",
        ],
    )?;
    shed.buildings.push(Building {
        name: "Shed".to_owned(),
        roof: draw(&[" ^", "  "])?,
        upper: Vec::new(),
    });
    let map = to_map(game()?, &shed)?;
    let tiles: Vec<_> = map
        .tiles
        .iter()
        .map(|tile| (tile.at, tile.terrain, tile.height))
        .collect();
    let expected = [
        (at(0, 0, 0), '.', 0),
        (at(1, 0, 0), '_', 0),
        (at(0, 1, 0), '.', 0),
        (at(1, 1, 0), '~', 0),
        (at(1, 0, 1), '^', 8),
    ];
    assert_eq!(tiles, expected);
    let letters: String = map.terrain.iter().map(|kind| kind.letter).collect();
    assert_eq!(letters, "._~^");
    let window = Edge {
        x: 1,
        y: 0,
        level: 0,
        axis: WEST_EDGE,
    };
    let wall = Edge {
        x: 1,
        y: 0,
        level: 0,
        axis: NORTH_EDGE,
    };
    assert_eq!(edges(&map, "wall"), [wall]);
    assert_eq!(edges(&map, "window"), [window]);
    // The roof has no neighbors, so there is a low wall on each side: north, east, south and west.
    let tile = at(1, 0, 1);
    let sides = [(0, -1), (1, 0), (0, 1), (-1, 0)].map(|(dx, dy)| Edge::beside(tile, dx, dy));
    assert_eq!(edges(&map, "parapet"), sides);
    let kinds: Vec<_> = map
        .obstacles
        .iter()
        .map(|each| (each.id, each.kind.as_str()))
        .collect();
    let numbered = [
        (1, "wall"),
        (2, "window"),
        (3, "hay bale"),
        (4, "parapet"),
        (5, "parapet"),
        (6, "parapet"),
        (7, "parapet"),
    ];
    assert_eq!(kinds, numbered);
    let ladders: Vec<_> = map
        .links
        .iter()
        .map(|link| (link.a, link.b, link.cost))
        .collect();
    assert_eq!(ladders, [(at(0, 0, 0), at(1, 0, 1), 4)]);
    let [building] = map.structures.as_slice() else {
        return Err("There is one building.".into());
    };
    assert_eq!(building.tiles, [at(1, 0, 0), at(1, 0, 1)]);
    assert_eq!(building.obstacles, [1, 2, 4, 5, 6, 7]);
    assert_eq!(building.links, [0]);
    // Two supports are too few for a building that can collapse.
    assert_eq!(
        (building.supports.as_slice(), building.needs),
        ([1, 2].as_slice(), 0)
    );
    Ok(())
}

#[test]
fn a_joined_thing_gets_its_number_at_its_first_tile() -> Outcome {
    let marks = [
        "       ", //
        " b c b ", "   .   ", " c.c b ", "       ",
    ];
    let map = to_map(game()?, &plan(&["...", "..."], &marks)?)?;
    let found: Vec<_> = map
        .obstacles
        .iter()
        .map(|each| (each.kind.as_str(), &each.tiles))
        .collect();
    let crates = vec![at(1, 0, 0), at(0, 1, 0), at(1, 1, 0)];
    let bushes = [at(0, 0, 0), at(2, 0, 0), at(2, 1, 0)].map(|tile| vec![tile]);
    let [first, second, third] = &bushes;
    assert_eq!(
        found,
        [
            ("bush", first),
            ("crate", &crates),
            ("bush", second),
            ("bush", third)
        ]
    );
    Ok(())
}

/// Plan a house with two floors. The stairs go up to the east from its first tile.
fn house() -> Result<Plan, GeneratorError> {
    let mut house = plan(
        &["_//_"],
        &[
            "+-+-+-+-+", //
            "|       |",
            "+-+-+-+-+",
        ],
    )?;
    house.relief = draw(&["+>>+"])?;
    house.buildings.push(Building {
        name: "House".to_owned(),
        roof: draw(&["_OO_"])?,
        upper: vec![Storey {
            marks: house.marks.clone(),
            relief: draw(&["++++"])?,
            roof: draw(&["^^^^"])?,
        }],
    });
    Ok(house)
}

#[test]
fn stairs_climb_to_the_floor_above() -> Outcome {
    let map = to_map(game()?, &house()?)?;
    let stairs = map.tiles.iter().filter(|tile| tile.terrain == '/');
    let surfaces: Vec<_> = stairs
        .map(|tile| (tile.at.x, tile.height, tile.up, tile.rise))
        .collect();
    assert_eq!(surfaces, [(1, 0, 1, 4), (2, 4, 1, 4)]);
    let links: Vec<_> = map
        .links
        .iter()
        .map(|link| (link.a, link.b, link.cost))
        .collect();
    assert_eq!(links, [(at(2, 0, 0), at(3, 0, 1), 2)]);
    // Ten walls on the ground carry it. It falls when fewer than half of them are left.
    let needs: Vec<_> = map
        .structures
        .iter()
        .map(|each| (each.supports.len(), each.needs))
        .collect();
    assert_eq!(needs, [(10, 5)]);
    Ok(())
}

#[test]
fn a_roof_has_no_low_wall_where_stairs_come_up_or_a_wall_stands() -> Outcome {
    let mut terrace = house()?;
    for building in &mut terrace.buildings {
        // The stairs lead out to a roof, which has a railing to the east.
        building.roof = draw(&["_OO^"])?;
        for storey in &mut building.upper {
            storey.marks = draw(&["         ", "        i", "         "])?;
            storey.roof = draw(&["^   "])?;
        }
    }
    let map = to_map(game()?, &terrace)?;
    let around = |tile, sides: &[(i32, i32)]| -> Vec<Edge> {
        let beside = |&(dx, dy): &(i32, i32)| Edge::beside(tile, dx, dy);
        sides.iter().map(beside).collect()
    };
    let mut expected = around(at(0, 0, 2), &[(0, -1), (1, 0), (0, 1), (-1, 0)]);
    expected.extend(around(at(3, 0, 1), &[(0, -1), (0, 1)]));
    assert_eq!(edges(&map, "parapet"), expected);
    Ok(())
}

#[test]
fn a_door_swings_into_the_smaller_room() -> Outcome {
    // Everything between the first and the last wall is indoors.
    for (marks, expected) in [
        // Both rooms have one tile, so the door swings to the east.
        (["  | ( |  ", "         "], 2),
        // Outdoors is larger than any room.
        (["  ( | |  ", "         "], 1),
        (["  | | (  ", "         "], 2),
        (["  | (   |  ", "           "], 1),
        (["  |   ( |  ", "           "], 3),
        // A railing and an open door end a room too.
        (["  |   ( i   |  ", "               "], 3),
        (["  |   ( )   |  ", "               "], 3),
        // Both sides belong to one room, which goes on in the second row.
        (["  |   (     |  ", "  |         |  "], 3),
    ] {
        let blank = " ".repeat(marks[0].len());
        let mut hall = field(i32::try_from(blank.len() / 2)?, 2);
        hall.marks = draw(&[&blank, marks[0], &blank, marks[1], &blank])?;
        let mut roof = Drawing::blank(hall.ground.width(), 2, ' ');
        let last = roof.width() - 1;
        for (x, y) in roof.places() {
            if x > 0 && x < last && (y == 0 || marks[1].contains('|')) {
                roof.set(x, y, '^');
            }
        }
        // Lying on its side, the door swings to the south instead of the east.
        for (number, into) in [(0, at(expected, 0, 0)), (4, at(0, expected, 0))] {
            let way = Way::numbered(number);
            let turned = Plan {
                name: "Hall".to_owned(),
                ground: hall.ground.turned(way),
                relief: hall.relief.turned(way),
                marks: hall.marks.turned(way),
                buildings: vec![Building {
                    name: "Hall".to_owned(),
                    roof: roof.turned(way),
                    upper: Vec::new(),
                }],
            };
            let map = to_map(game()?, &turned)?;
            let door = map
                .obstacles
                .iter()
                .find(|each| each.starts_open == Some(false));
            assert_eq!(
                door.and_then(|door| door.swings_into),
                Some(into),
                "{marks:?}"
            );
        }
    }
    Ok(())
}

#[test]
fn a_slope_shares_the_way_up_between_its_tiles() -> Outcome {
    let mut hill = field(6, 1);
    hill.relief = draw(&["->>>8+"])?;
    let map = to_map(game()?, &hill)?;
    let surfaces: Vec<_> = map
        .tiles
        .iter()
        .map(|tile| (tile.height, tile.rise))
        .collect();
    assert_eq!(surfaces, [(-4, 0), (-4, 4), (0, 4), (4, 4), (8, 0), (0, 0)]);
    Ok(())
}

/// Put things on some of eight tiles under one roof, or north of them, and return the building.
fn hall(letter: char, count: i32) -> Result<Structure, Box<dyn Error>> {
    let mut hall = field(8, 2);
    let mut roof = Drawing::blank(8, 2, ' ');
    let row = if game()?.walls.contains_key(&letter) {
        2
    } else {
        3
    };
    for x in 0..8 {
        roof.set(x, 1, '^');
        if x < count {
            hall.marks.set(2 * x + 1, row, letter);
        }
    }
    hall.buildings.push(Building {
        name: "Hall".to_owned(),
        roof,
        upper: Vec::new(),
    });
    let mut buildings = to_map(game()?, &hall)?.structures;
    buildings
        .pop()
        .ok_or_else(|| "There is one building.".into())
}

#[test]
fn what_only_an_explosion_breaks_carries_a_building_unless_it_is_low_or_opens() -> Outcome {
    let pillar = 'I';
    let statue = 'M';
    for wall in ['-', '|', 'w', 's', 'y', '#', pillar, statue] {
        assert_eq!(hall(wall, 5)?.supports, [1, 2, 3, 4, 5], "{wall}");
    }
    let (hedge, paper, bars, glass, doors) = ('e', '/', ']', 'g', ['(', ')', '}', '<']);
    let (altar, a_crate, boulder, stone) = ('a', 'c', 'k', '!');
    let others = [hedge, paper, bars, glass, altar, a_crate, boulder, stone];
    for other in others.into_iter().chain(doors) {
        let building = hall(other, 5)?;
        assert_eq!((building.supports.len(), building.needs), (0, 0), "{other}");
        assert!(building.obstacles.contains(&5), "{other}");
    }
    let needs = [3, 4, 5, 6, 7].map(|count| hall('-', count).map(|hall| hall.needs).ok());
    assert_eq!(needs, [Some(0), Some(2), Some(3), Some(3), Some(4)]);
    Ok(())
}

#[test]
fn a_wall_of_nothing_but_glass_gives_no_cover() -> Outcome {
    let data = game()?;
    let mut everything = field(100, 2);
    for (x, &wall) in (0..).zip(data.walls.keys()) {
        everything.marks.set(2 * x + 1, 2, wall);
    }
    for (x, &block) in (0..).zip(data.blocks.keys()) {
        everything.marks.set(2 * x + 1, 1, block);
    }
    let map = to_map(data, &everything)?;
    assert_eq!(map.obstacles.len(), data.walls.len() + data.blocks.len());
    let glass = |each: &&ObstacleData| each.glass && each.height == 0;
    let covers: Vec<i32> = map
        .obstacles
        .iter()
        .filter(glass)
        .map(|each| each.cover)
        .collect();
    assert!(!covers.is_empty() && covers.iter().all(|&cover| cover == 0));
    // Everything that can be drawn is something that a battle can start with.
    TerrainGrid::new(&map, data.rules)?;
    Ok(())
}

#[test]
fn buildings_that_touch_stay_apart() -> Outcome {
    // A stable and a house with two floors share a wall. Hay and a fence are outside.
    let mut plan = plan(
        &["......", ".oo__.", "......"],
        &[
            "             ",
            "             ",
            "   - - - w   ",
            " L|h  |  d|hf",
            "   - - - -   ",
            "             ",
            "             ",
        ],
    )?;
    let roof = |row: &str| draw(&["      ", row, "      "]);
    let blank = Drawing::blank(6, 3, LEVEL);
    let above = Storey {
        marks: Drawing::blank(13, 7, ' '),
        relief: blank,
        roof: roof("   ^^ ")?,
    };
    for (name, first, upper) in [
        ("House", "   __ ", vec![above]),
        ("Stable", " ^^   ", Vec::new()),
    ] {
        plan.buildings.push(Building {
            name: name.to_owned(),
            roof: roof(first)?,
            upper,
        });
    }
    let map = to_map(game()?, &plan)?;
    let [house, stable] = map.structures.as_slice() else {
        return Err("There are two buildings.".into());
    };
    let kinds = |building: &Structure| -> Vec<String> {
        let own = |each: &&ObstacleData| building.obstacles.contains(&each.id);
        let parts = map.obstacles.iter().filter(own);
        let mut kinds: Vec<String> = parts.map(|each| each.kind.clone()).collect();
        kinds.sort_unstable();
        kinds.dedup_by(|next, first| next == first && next == "parapet");
        kinds
    };
    // The wall that they share belongs to the first one in the list.
    let of_the_house = [
        "parapet", "table", "wall", "wall", "wall", "wall", "wall", "window",
    ];
    assert_eq!(kinds(house), of_the_house);
    assert_eq!(
        kinds(stable),
        [
            "hay bale", "parapet", "wall", "wall", "wall", "wall", "wall"
        ]
    );
    let tiles = |level| [at(3, 1, level), at(4, 1, level)];
    assert_eq!(house.tiles, [tiles(0), tiles(1), tiles(2)].concat());
    assert_eq!(
        stable.tiles,
        [at(1, 1, 0), at(2, 1, 0), at(1, 1, 1), at(2, 1, 1)]
    );
    assert_eq!(
        (house.links.as_slice(), stable.links.as_slice()),
        ([].as_slice(), [0].as_slice())
    );
    // The same map is always saved as the same text.
    assert!(
        map.tiles
            .is_sorted_by_key(|tile| (tile.at.level, tile.at.y, tile.at.x))
    );
    Ok(())
}

/// Say for every tile where people get from there, what they see and what protects them.
type Play = BTreeMap<Position, (BTreeSet<(Position, u32)>, BTreeSet<Position>, Vec<i32>)>;

/// Describe how a map plays, with every position moved to another one.
fn play_of(plan: &Plan, moved: impl Fn(Position) -> Position) -> Result<Play, Box<dyn Error>> {
    let map = to_map(game()?, plan)?;
    let grid = TerrainGrid::new(&map, game()?.rules)?;
    let open = grid.spots().iter().filter(|spot| spot.is_standable());
    let tiles = open.map(|spot| {
        let tile = spot.position();
        let steps = neighbors(&grid, tile);
        let seen = visible_from(&grid, tile, 9);
        let mut cover = cover_around(&grid, tile).to_vec();
        cover.sort_unstable();
        let steps = steps.into_iter().map(|(at, cost)| (moved(at), cost));
        let seen = seen.into_iter().map(&moved);
        (moved(tile), (steps.collect(), seen.collect(), cover))
    });
    Ok(tiles.collect())
}

#[test]
fn a_map_plays_the_same_whichever_way_it_is_turned() -> Outcome {
    // A house with two floors and a door, a hill with a cliff, a bus, water and a wire fence.
    let mut whole = plan(
        &["........", "._//_...", "........", "......~.", "........"],
        &[
            "                 ",
            "             c   ",
            "   - - - -   .   ",
            "  (       w  c   ",
            "   - -   -       ",
            "                 ",
            "               * ",
            " f         b     ",
            "         |       ",
            "    |          i ",
            "     -           ",
        ],
    )?;
    whole.relief = draw(&["++++++++", "++>>++++", "++++++++", "+>>8+++-", "+++++++-"])?;
    whole.buildings.push(Building {
        name: "House".to_owned(),
        roof: draw(&["        ", " _OO_   ", "        ", "        ", "        "])?,
        upper: vec![Storey {
            marks: Drawing::blank(17, 11, ' '),
            relief: Drawing::blank(8, 5, LEVEL),
            roof: draw(&["        ", " ^^^^   ", "        ", "        ", "        "])?,
        }],
    });
    // Give every tile a letter of its own, to find it again after the turn.
    let letters: String = ('!'..).take(40).collect();
    let rows: Vec<String> = (0..5)
        .map(|y| letters.chars().skip(8 * y).take(8).collect())
        .collect();
    let numbered = Drawing::try_from(rows)?;
    let plain = play_of(&whole, |tile| tile)?;
    for number in 0..WAYS {
        let way = Way::numbered(number);
        let buildings = whole.buildings.iter().map(|each| Building {
            name: each.name.clone(),
            roof: each.roof.turned(way),
            upper: each.upper.iter().map(|storey| storey.turned(way)).collect(),
        });
        let turned = Plan {
            name: whole.name.clone(),
            ground: whole.ground.turned(way),
            relief: whole.relief.turned_relief(way),
            marks: whole.marks.turned(way),
            buildings: buildings.collect(),
        };
        let labels: BTreeMap<Square, char> = numbered.turned(way).letters().collect();
        let places: BTreeMap<char, Square> = numbered
            .letters()
            .map(|(place, letter)| (letter, place))
            .collect();
        let back = |tile: Position| {
            let letter = labels.get(&(tile.x, tile.y));
            let place = letter.and_then(|letter| places.get(letter));
            place.map_or(tile, |&(x, y)| Position { x, y, ..tile })
        };
        assert!(play_of(&turned, back)? == plain, "Way {number}");
    }
    Ok(())
}

#[test]
fn a_thing_on_several_tiles_plays_like_several_things_side_by_side() -> Outcome {
    for shape in [
        vec!["c.c.c"],
        vec!["c  ", ".  ", "c.c"],
        vec!["c.c.c", ".   .", "c   c", ".   .", "c.c.c"],
    ] {
        let mut joined = field(7, 7);
        joined.marks.stamp(5, 5, &draw(&shape)?);
        let mut apart = joined.clone();
        for (x, y) in joined.marks.places() {
            if joined.marks.get(x, y) == '.' {
                apart.marks.set(x, y, ' ');
            }
        }
        assert_eq!(to_map(game()?, &joined)?.obstacles.len(), 1);
        assert!(to_map(game()?, &apart)?.obstacles.len() > 2);
        assert!(
            play_of(&joined, |tile| tile)? == play_of(&apart, |tile| tile)?,
            "{shape:?}"
        );
    }
    Ok(())
}

#[test]
fn a_drawing_that_makes_no_sense_is_an_error() -> Outcome {
    let data = game()?;
    for (relief, expected) in [
        ("+>4>", "does not run between two level tiles"),
        ("+>>4", ""),
        ("+>>>", "does not run between two level tiles"),
        ("+>>3", "cannot rise evenly from 0 to 3"),
        ("+>>2", "cannot rise evenly from 0 to 2"),
        ("4>>+", "cannot rise evenly from 4 to 0"),
        ("+?++", "height that means nothing"),
    ] {
        let mut slope = field(4, 1);
        slope.relief = draw(&[relief])?;
        let found = message(to_map(data, &slope));
        assert!(found.contains(expected), "{relief}: {found}");
        assert_eq!(found.is_empty(), expected.is_empty(), "{relief}: {found}");
    }
    for marks in [" c.b ", " c.  ", ".c   "] {
        let wrong = plan(&[".."], &["     ", marks, "     "])?;
        assert!(message(to_map(data, &wrong)).contains("does not join one thing"));
    }
    let below = plan(&[".", "."], &["   ", " c ", " . ", " b ", "   "])?;
    assert!(message(to_map(data, &below)).contains("does not join one thing"));
    let ladder = plan(&[".."], &["     ", " L   ", "     "])?;
    assert!(message(to_map(data, &ladder)).contains("has no roof beside it"));
    let mut unknown = field(1, 1);
    unknown.ground = draw(&["?"])?;
    let map = to_map(data, &unknown)?;
    let terrain = Terrain {
        map,
        soldiers: Vec::new(),
        aliens: Vec::new(),
    };
    assert!(message(problem_with(data, &terrain)).contains("unknown terrain"));
    Ok(())
}

#[test]
fn stairs_that_lead_nowhere_are_an_error() -> Outcome {
    let data = game()?;
    for (above, expected) in [
        ("___^", "have no hole above"),
        ("_OOO", "lead nowhere"),
        // Nobody can stand on a steep roof.
        ("_OOA", "lead nowhere"),
        ("_OO^", ""),
    ] {
        let mut wrong = house()?;
        for building in &mut wrong.buildings {
            building.roof = draw(&[above])?;
            building.upper.clear();
        }
        let found = message(to_map(data, &wrong));
        assert!(found.contains(expected), "{above}: {found}");
        assert_eq!(found.is_empty(), expected.is_empty(), "{above}: {found}");
    }
    let mut single = house()?;
    single.ground = draw(&["_/__"])?;
    assert!(message(to_map(data, &single)).contains("are not two tiles long"));
    let mut on_roof = house()?;
    for building in &mut on_roof.buildings {
        building.upper.clear();
        building.roof = draw(&["_//_"])?;
    }
    assert!(message(to_map(data, &on_roof)).contains("are on a roof"));
    Ok(())
}

// Which maps can be played

/// Plan level ground with one letter for each tile, where `~` is water and a dot is grass.
fn land(rows: &[&str]) -> Result<Plan, GeneratorError> {
    let letters = draw(rows)?;
    let mut plan = field(letters.width(), letters.height());
    for ((x, y), letter) in letters.letters() {
        match letter {
            '~' => plan.ground.set(x, y, letter),
            '.' => {}
            _ => plan.marks.set(2 * x + 1, 2 * y + 1, letter),
        }
    }
    Ok(plan)
}

/// Judge a plan on which S and A are the tiles where the soldiers and the aliens start.
fn judged(plan: &Plan) -> Result<Option<Problem>, GeneratorError> {
    let starts = |mark| tiles_marked(&plan.marks, mark).map(|(x, y)| at(x, y, 0));
    let terrain = Terrain {
        map: to_map(game()?, plan)?,
        soldiers: starts('S').collect(),
        aliens: starts('A').collect(),
    };
    problem_with(game()?, &terrain)
}

#[test]
fn a_map_is_thrown_away_when_it_would_play_badly() -> Outcome {
    let cases = [
        (
            None,
            vec![
                // The squads are 13 tiles apart.
                "
SSSS............AAAAA
....b......b......b..",
                // 12 tiles across and 5 down are 13.
                "
SSSS................
....b...............
.........b..........
....................
..............b.....
...............AAAAA",
                // The way costs 64, and a straight one 32.
                "
SSSS.t....t.....AAAAA
.....t.t..t....b.....
.....t.t..t..........
.....t.t..t..........
.....t.t..t..........
.......t.............",
                // Cover is 6 movement points away.
                "
SSSS............AAAAA
~~~~~b~~~~~~b~~~~~~b~",
            ],
        ),
        (
            Some(Problem::TooClose),
            vec![
                // 12 tiles are too few.
                "
SSSS...........AAAAA
....b......b......b.",
                // 12 tiles across and 4 down are less.
                "
SSSS................
....b...............
.........b..........
..............b.....
...............AAAAA",
            ],
        ),
        (
            Some(Problem::NoPlaceToStart),
            vec![
                // A soldier is missing.
                "
SSS.............AAAAA
....b......b......b..",
                // An alien is missing.
                "
SSSS............AAAA.
....b......b......b..",
            ],
        ),
        (
            Some(Problem::OutOfReach),
            vec![
                // The squads cannot get to each other.
                "
SSSS.....t......AAAAA
....b....t.b......b..",
                // Nobody gets to the last tile.
                "
SSSS............AAAAA
....b......b......b..
...................tt
...................t.",
            ],
        ),
        (
            Some(Problem::TooLong),
            vec![
                // The way costs 65.
                "
SSSS.t...t......AAAAA
.....t.t.t.....b.....
.....t.t.t...........
.....t.t.t...........
.....t.t.t...........
.......t.............",
            ],
        ),
        (
            Some(Problem::NoCover),
            vec![
                // In the middle, cover is 7 movement points away.
                "
SSSS............AAAAA
.....b.......b......b",
                // There is cover only near the squads.
                "
SSSS............AAAAA
....b.............b..",
            ],
        ),
    ];
    for (expected, drawings) in cases {
        for drawing in drawings {
            let rows: Vec<&str> = drawing.trim_start().lines().collect();
            assert_eq!(judged(&land(&rows)?)?, expected, "{drawing}");
        }
    }
    Ok(())
}

#[test]
fn a_roof_that_nobody_gets_to_is_out_of_reach() -> Outcome {
    let mut hut = land(&["SSSS............AAAAA", "....b......b......b.."])?;
    let mut roof = Drawing::blank(21, 2, ' ');
    roof.set(8, 1, '^');
    hut.buildings.push(Building {
        name: "Hut".to_owned(),
        roof,
        upper: Vec::new(),
    });
    assert_eq!(judged(&hut)?, Some(Problem::OutOfReach));
    // A ladder in the tile to the left of it leads up.
    hut.marks.set(15, 3, 'L');
    assert_eq!(judged(&hut)?, None);
    Ok(())
}

#[test]
fn nobody_sees_as_far_as_the_squads_start_apart() -> Outcome {
    // The map that is thrown away for less is above.
    let mut units = game()?.units.iter();
    assert!(units.all(|unit| unit.sight < 13));
    Ok(())
}

// The data of the game

/// Change the data of the game, and return what is wrong with a battle after that.
fn after(change: impl FnOnce(&mut Game)) -> Result<String, GeneratorError> {
    let mut data = game()?.clone();
    change(&mut data);
    Ok(message(battle_from(&data, Seed::from(1))))
}

#[test]
fn a_mistake_in_the_data_is_an_error() -> Outcome {
    let text = include_str!("../data/game.json");
    assert_eq!(message(Game::read(text)), "");
    assert_ne!(message(Game::read("{}")), "");
    let missing = text.replacen("\"farm/Barn\":", "\"farm/Shed two\":", 1);
    assert!(message(Game::read(&missing)).contains("no drawing of \"farm/Barn\""));
    let short = text.replacen("\"name\":\"Barn\",", "\"name\":\"Barn\",\"x\":1,", 1);
    assert!(message(Game::read(&short)).contains("unknown field"));

    assert_eq!(after(|_| ())?, "");
    assert!(after(|data| data.themes.clear())?.contains("nothing to pick from"));
    assert!(after(|data| data.places.clear())?.contains("no drawing of"));
    assert!(after(|data| data.units.truncate(8))?.contains("missing from a squad"));
    let no_clutter = |data: &mut Game| {
        for theme in &mut data.themes {
            theme.clutter.0.clear();
        }
    };
    assert!(after(no_clutter)?.contains("nothing to pick from"));
    Ok(())
}

#[test]
fn a_theme_without_a_map_that_can_be_played_is_an_error() -> Outcome {
    let nothing_protects = |data: &mut Game| {
        // The second theme is a town, which has no ditches.
        data.themes = data.themes.iter().skip(1).take(1).cloned().collect();
        for kind in data.walls.values_mut().chain(data.blocks.values_mut()) {
            kind.cover = 0;
        }
    };
    // It does not name the seed, because a player can get to see this.
    let expected = "There is no map that can be played: there is no cover along the way.";
    assert_eq!(after(nothing_protects)?, expected);
    let flooded = |data: &mut Game| {
        for theme in &mut data.themes {
            theme.ground = '~';
        }
    };
    assert!(after(flooded)?.contains("no dry tile"));
    Ok(())
}

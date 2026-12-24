//! The map generator on small drawings that a person can check.
//!
//! `tests/compare_maps.py` compares whole maps with the Python engine.
#![expect(
    clippy::panic_in_result_fn,
    reason = "A test may stop either way: at a wrong answer, or at an error it did not expect"
)]

use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;

use xpired_engine::data::{Game, GeneratorError, Storey, game};
use xpired_engine::drawing::{Drawing, Square, WAYS, Way};
use xpired_engine::land::{Area, cheapest_way, pick, shuffled};
use xpired_engine::map_data::{Edge, MapData, NORTH_EDGE, Position, WEST_EDGE};
use xpired_engine::scenario::{battle_from, new_battle, usual_rules};
use xpired_engine::seed::Seed;
use xpired_engine::seeded_random::{Purpose, SeededRandom};
use xpired_engine::terrain::{Problem, Terrain, problem_with};
use xpired_engine::to_map::{Building, LEVEL, Plan, to_map};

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

#[test]
fn the_rows_of_a_drawing_are_equally_long() {
    assert!(message(draw(&["ab", "c"])).contains("equally long"));
}

#[test]
fn there_is_nothing_outside_a_drawing() -> Outcome {
    let mut drawing = draw(&["ab", "cd"])?;
    for (x, y) in [(-1, 0), (0, -1), (2, 0), (0, 2)] {
        assert_eq!(drawing.get(x, y), ' ');
        drawing.set(x, y, '!');
    }
    assert_eq!(drawing, draw(&["ab", "cd"])?);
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
fn walls_windows_and_pillars_on_the_ground_floor_carry_a_building() -> Outcome {
    // From the northwest: a wall, a window, paper, bars, a trellis, mud and a door. Inside are a
    // pillar, shelves and an altar.
    let marks = [
        "         ",
        "         ",
        "   - w / ",
        "  ]I x  :",
        "   # - - ",
        "  |a    |",
        "   - ( - ",
        "         ",
        "         ",
    ];
    let mut hall = plan(&["...."; 4], &marks)?;
    hall.buildings.push(Building {
        name: "Hall".to_owned(),
        roof: draw(&["    ", " ^^^", " ^^^", "    "])?,
        upper: Vec::new(),
    });
    let map = to_map(game()?, &hall)?;
    let [built] = map.structures.as_slice() else {
        return Err("There is one building.".into());
    };
    let kinds = |ids: &[u32]| -> Vec<&str> {
        let parts = map.obstacles.iter().filter(|each| ids.contains(&each.id));
        let mut kinds: Vec<&str> = parts.map(|part| part.kind.as_str()).collect();
        kinds.sort_unstable();
        kinds
    };
    let mut expected = vec!["mud wall", "pillar"];
    expected.extend(["wall"; 7]);
    expected.push("window");
    assert_eq!(kinds(&built.supports), expected);
    assert_eq!(built.needs, 5);
    let all = kinds(&built.obstacles);
    for other in [
        "altar",
        "iron bars",
        "paper wall",
        "parapet",
        "shelves",
        "trellis",
        "wooden door",
    ] {
        assert!(all.contains(&other), "{other}");
    }
    Ok(())
}

#[test]
fn a_building_needs_half_of_its_supports_unless_it_has_fewer_than_four() -> Outcome {
    for (south, expected) in [("   /   ", (3, 0)), ("   -   ", (4, 2))] {
        let marks = [
            "       ", "       ", "   -   ", "  | |  ", south, "       ", "       ",
        ];
        let mut tent = plan(&["..."; 3], &marks)?;
        tent.buildings.push(Building {
            name: "Tent".to_owned(),
            roof: draw(&["   ", " ^ ", "   "])?,
            upper: Vec::new(),
        });
        let map = to_map(game()?, &tent)?;
        let needs = map
            .structures
            .iter()
            .map(|each| (each.supports.len(), each.needs));
        assert_eq!(needs.collect::<Vec<_>>(), [expected]);
    }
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
    // Ten walls on the ground carry it. It falls when fewer than half of them are left, and takes the
    // walls upstairs along.
    let [built] = map.structures.as_slice() else {
        return Err("There is one building.".into());
    };
    assert_eq!((built.supports.len(), built.needs), (10, 5));
    let parts: Vec<u32> = map.obstacles.iter().map(|part| part.id).collect();
    assert_eq!(built.obstacles, parts);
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
    // Everything but the first and the last tile is indoors.
    for (marks, expected) in [
        // Both rooms have one tile, so the door swings to the east.
        ("  | ( |  ", Some(at(2, 0, 0))),
        ("  ( | |  ", Some(at(1, 0, 0))),
        ("  | | (  ", Some(at(2, 0, 0))),
        ("  | (   |  ", Some(at(1, 0, 0))),
        ("  |   ( |  ", Some(at(3, 0, 0))),
    ] {
        let blank = " ".repeat(marks.len());
        let indoors = "^".repeat(marks.len() / 2 - 2);
        let mut hall = plan(&[&".".repeat(marks.len() / 2)], &[&blank, marks, &blank])?;
        hall.buildings.push(Building {
            name: "Hall".to_owned(),
            roof: draw(&[&format!(" {indoors} ")])?,
            upper: Vec::new(),
        });
        let map = to_map(game()?, &hall)?;
        let door = map.obstacles.iter().find(|each| each.starts_open.is_some());
        let swings_into = door.and_then(|door| door.swings_into);
        assert_eq!(swings_into, expected, "{marks:?}");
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

// Laying out a map

#[test]
fn the_gap_between_two_areas_counts_the_tiles_between_them() {
    let area = Area {
        left: 3,
        top: 3,
        right: 5,
        bottom: 4,
    };
    let moved = |dx, dy| Area {
        left: 3 + dx,
        top: 3 + dy,
        right: 5 + dx,
        bottom: 4 + dy,
    };
    assert_eq!(area.gap(moved(3, 0)), 0);
    assert_eq!(area.gap(moved(-5, 0)), 2);
    assert_eq!(area.gap(moved(4, 5)), 3);
    assert!(area.gap(moved(2, 1)) < 0);
}

/// Say what each tile of a rectangle costs.
fn prices(rows: &[&[i32]]) -> BTreeMap<Square, i32> {
    (0..)
        .zip(rows)
        .flat_map(|(y, row)| (0..).zip(*row).map(move |(x, &price)| ((x, y), price)))
        .collect()
}

#[test]
fn the_cheapest_way_goes_around_what_is_hard() {
    let ground = prices(&[&[1, 9, 1], &[1, 9, 1], &[1, 1, 1]]);
    let ends = BTreeSet::from([(2, 0)]);
    let way = cheapest_way(&ground, &[(0, 0)], &ends, |_| Some(0));
    let around = [(2, 0), (2, 1), (2, 2), (1, 2), (0, 2), (0, 1), (0, 0)];
    assert_eq!(way, around);
    let short = cheapest_way(&ground, &[(0, 0)], &ends, |tile| {
        (tile != (1, 2)).then_some(0)
    });
    assert_eq!(short, [(2, 0), (1, 0), (0, 0)]);
    let closed = cheapest_way(&ground, &[(0, 0)], &ends, |tile| (tile.0 != 1).then_some(0));
    assert_eq!(closed, []);
    let nowhere = cheapest_way(&ground, &[(0, 0)], &ends, |tile| {
        (tile != (0, 0)).then_some(0)
    });
    assert_eq!(nowhere, []);
}

#[test]
fn equally_cheap_ways_are_told_apart_by_their_tiles() {
    let even = prices(&[&[5, 5, 5], &[5, 5, 5], &[5, 5, 5]]);
    // Both ways to the corner cost the same. The tile before it with the lower X wins.
    let corner = BTreeSet::from([(1, 1)]);
    let way = cheapest_way(&even, &[(0, 0)], &corner, |_| Some(0));
    assert_eq!(way, [(1, 1), (0, 1), (0, 0)]);
    // Two ends are equally far. X counts before Y.
    let ends = BTreeSet::from([(2, 1), (1, 2)]);
    let first = cheapest_way(&even, &[(1, 1)], &ends, |_| Some(0));
    assert_eq!(first, [(1, 2), (1, 1)]);
    // Two starts are equally far. The one with the lower X wins, wherever it is in the list.
    let middle = BTreeSet::from([(1, 1)]);
    let start = cheapest_way(&even, &[(2, 1), (1, 0), (0, 1)], &middle, |_| Some(0));
    assert_eq!(start, [(1, 1), (0, 1)]);
}

#[test]
fn picking_and_shuffling_follow_the_dice() -> Outcome {
    let (mut random, mut same) = (
        SeededRandom::new(Seed::from(7), Purpose::Map),
        SeededRandom::new(Seed::from(7), Purpose::Map),
    );
    let letters = ['a', 'b', 'c', 'd', 'e'];
    let number = usize::try_from(same.roll(0, 4))?;
    assert_eq!(pick(&mut random, &letters).ok(), letters.get(number));
    assert!(message(pick::<char>(&mut random, &[])).contains("nothing to pick from"));
    // Even nothing takes a roll.
    same.roll(0, 0);
    let mixed = shuffled(&mut random, letters.to_vec());
    let mut expected = letters;
    for last in [4, 3, 2, 1] {
        expected.swap(usize::try_from(last)?, usize::try_from(same.roll(0, last))?);
    }
    assert_eq!(mixed, expected);
    assert_eq!(random.roll(1, 1_000_000), same.roll(1, 1_000_000));
    Ok(())
}

#[test]
fn nothing_is_parked_on_a_floor_made_like_the_street() -> Outcome {
    let mut data = game()?.clone();
    // The second theme is a town. Its only main place is a garage with a floor of asphalt.
    data.themes = data.themes.iter().skip(1).take(1).cloned().collect();
    for theme in &mut data.themes {
        theme.main = vec!["public/Fire station".to_owned()];
        theme.parked = "9".to_owned().into();
    }
    for place in data.places.values_mut() {
        for (x, y) in place.ground.places() {
            if place.ground.get(x, y) == '_' {
                place.ground.set(x, y, '+');
            }
        }
    }
    for seed in 0..20 {
        let map = battle_from(&data, Seed::from(seed))?.map;
        let inside: BTreeSet<u32> = map
            .structures
            .iter()
            .flat_map(|each| each.obstacles.iter().copied())
            .collect();
        let scooters = map.obstacles.iter().filter(|each| each.kind == "scooter");
        let numbers: Vec<u32> = scooters.map(|each| each.id).collect();
        assert!(!numbers.is_empty(), "Seed {seed}");
        assert!(numbers.iter().all(|id| !inside.contains(id)), "Seed {seed}");
    }
    Ok(())
}

// Maps that are thrown away

/// Put four soldiers at the bottom of a map and five aliens at the top.
fn with_squads(plan: &Plan) -> Result<Terrain, GeneratorError> {
    let bottom = plan.ground.height() - 1;
    Ok(Terrain {
        map: to_map(game()?, plan)?,
        soldiers: (0..4).map(|x| at(x, bottom, 0)).collect(),
        aliens: (0..5).map(|x| at(x, 0, 0)).collect(),
    })
}

/// Plan a field with a row of the same thing every few tiles, except in one column.
fn rows_of(mark: char, height: i32, gaps: &[(i32, i32)]) -> Plan {
    let mut plan = field(12, height);
    for &(y, gap) in gaps {
        for x in (0..12).filter(|&x| x != gap) {
            plan.marks.set(2 * x + 1, 2 * y + 1, mark);
        }
    }
    plan
}

#[test]
fn a_map_is_thrown_away_when_it_would_play_badly() -> Outcome {
    let data = game()?;
    let bushes = [(3, 1), (7, 1), (11, 1), (14, 1)];
    let mut without_soldier = with_squads(&rows_of('b', 17, &bushes))?;
    without_soldier.soldiers.pop();
    let mut without_alien = with_squads(&rows_of('b', 17, &bushes))?;
    without_alien.aliens.pop();
    for (name, terrain, expected) in [
        ("Bushes", with_squads(&rows_of('b', 17, &bushes))?, None),
        ("No soldier", without_soldier, Some(Problem::NoPlaceToStart)),
        ("No alien", without_alien, Some(Problem::NoPlaceToStart)),
        // The squads are 13 tiles apart, and then 12.
        ("Far enough", with_squads(&rows_of('b', 14, &bushes))?, None),
        (
            "Too close",
            with_squads(&rows_of('b', 13, &bushes))?,
            Some(Problem::TooClose),
        ),
        // The row of trees has no gap.
        (
            "Closed",
            with_squads(&rows_of('t', 17, &[(8, -1)]))?,
            Some(Problem::OutOfReach),
        ),
        // The way goes from the left to the right and back.
        (
            "Long way",
            with_squads(&rows_of('t', 17, &[(4, 11), (8, 0), (12, 11)]))?,
            Some(Problem::TooLong),
        ),
        (
            "Empty",
            with_squads(&field(12, 17))?,
            Some(Problem::NoCover),
        ),
        // There is cover near both squads, and none on the way.
        (
            "Empty middle",
            with_squads(&rows_of('b', 24, &[(3, 1), (20, 1)]))?,
            Some(Problem::NoCover),
        ),
    ] {
        assert_eq!(problem_with(data, &terrain)?, expected, "{name}");
    }
    Ok(())
}

// The data of the game

#[test]
fn a_new_battle_starts_with_the_usual_rules() -> Outcome {
    let setup = new_battle(Seed::from(1))?;
    assert_eq!(setup.rules, usual_rules()?);
    let starts: BTreeSet<Position> = setup.units.iter().map(|unit| unit.position).collect();
    assert_eq!(
        (setup.seed, setup.units.len(), starts.len()),
        (Seed::from(1), 9, 9)
    );
    assert_eq!(new_battle(Seed::from(1))?, setup);
    Ok(())
}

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

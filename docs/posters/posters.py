# /// script
# requires-python = ">=3.15"
# dependencies = ["reportlab", "tzdata"]
# ///
"""Draws the posters about the sim engine in Rust, 14 by 8.5 inches, for a printer without color.

`uv run --script docs/posters/posters.py` writes a new PDF into the current folder. Its name has the
time in UTC, and every page has the day in US/Eastern. Places are in points and count from the top
left corner.
"""

from datetime import UTC, datetime
from math import atan2, cos, pi, sin
from zoneinfo import ZoneInfo

from reportlab.pdfgen import canvas

W, H = 14 * 72, 8.5 * 72
REGULAR, BOLD, ITALIC, MONO = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Courier"
NOW = datetime.now(UTC)
DAY = NOW.astimezone(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
# How thick the border of each kind of box is, and how light it is inside. 0 is black, and 1 is
# white.
KINDS = {
    "holds": (0.9, 1),
    "fixed": (2.6, 1),
    "state": (0.9, 0.87),
    "grows": (0.9, 1),
    "computed": (1.1, 1),
}

c = canvas.Canvas(f"xpired-posters_{NOW:%Y-%m-%d_%H%MZ}.pdf", pagesize=(W, H))
c.setTitle("Xpired: the battle and its save")
c.setAuthor("Xpired")


def width_of(words: str, font: str, size: float) -> float:
    return c.stringWidth(words, font, size)


def demand(is_fine: bool, words: object) -> None:  # noqa: FBT001 - It reads like an assert
    if not is_fine:
        message = f"There is no room for this: {words}"
        raise ValueError(message)


def text(
    x: float, y: float, words: str, size: float = 11, font: str = REGULAR, anchor: str = "m"
) -> None:
    """Write a line whose middle is at y. The anchor is its middle, its left or its right.

    ReportLab counts y from the bottom of a page, and we count from the top. That is why everything
    here says `H - y`. A letter stands on its y, so it has to go down by about a third of its size
    to have its middle there.
    """
    c.setFillGray(0)
    c.setFont(font, size)
    write = {"m": c.drawCentredString, "l": c.drawString, "r": c.drawRightString}[anchor]
    write(x, H - y - size * 0.35, words)


def put(
    x: float, y: float, words: str, size: float = 11, font: str = REGULAR, room: float = W
) -> None:
    """Write a line from left to right that has to fit into the room it has."""
    demand(width_of(words, font, size) <= room, words)
    text(x, y, words, size, font, "l")


def box(x: float, y: float, w: float, h: float, kind: str = "holds") -> None:
    border, gray = KINDS[kind]
    c.setStrokeGray(0)
    c.setFillGray(gray)
    c.setLineWidth(border)
    if kind == "computed":
        c.setDash(4, 3)
    c.roundRect(x, H - y - h, w, h, 4, stroke=1, fill=1)
    c.setDash()
    # Slanted lines along the left side, to look different without any color. They start and end
    # outside of the box, and the clip path cuts off whatever is not in a strip 12 wide.
    if kind == "grows":
        c.saveState()
        edge = c.beginPath()
        edge.rect(x, H - y - h, 12, h)
        c.clipPath(edge, stroke=0)
        for down in range(-12, int(h) + 12, 5):
            c.line(x, H - y - down, x + 12, H - y - down + 12)
        c.restoreState()
        c.line(x + 12, H - y, x + 12, H - y - h)


def labelled(
    x: float,
    y: float,
    w: float,
    h: float,
    kind: str,
    title: str,
    *lines: str,
    size: float = 13,
    sub: float = 11,
    gap: float = 15,
) -> None:
    """Draw a box with a title and lines in its middle, each `gap` below the one before."""
    box(x, y, w, h, kind)
    hatch = 12 if kind == "grows" else 0
    middle = x + (w + hatch) / 2
    top = y + h / 2 - gap * len(lines) / 2
    demand(width_of(title, BOLD, size) <= w - hatch - 6, title)
    text(middle, top, title, size, BOLD)
    for number, line in enumerate(lines, 1):
        demand(width_of(line, REGULAR, sub) <= w - hatch - 6, line)
        text(middle, top + gap * number + 1, line, sub)


def arrow(x1: float, y1: float, x2: float, y2: float, *, back: bool = False) -> None:
    """Draw an arrow. A dashed one shows what comes back."""
    # The angle at which the arrow points. The two corners behind its tip are 0.4 radians to the
    # left and right of the way back.
    way = atan2(y2 - y1, x2 - x1)
    c.setStrokeGray(0)
    c.setFillGray(0)
    c.setLineWidth(1.3)
    if back:
        c.setDash(5, 3)
    c.line(x1, H - y1, x2 - 6 * cos(way), H - (y2 - 6 * sin(way)))
    c.setDash()
    point = c.beginPath()
    point.moveTo(x2, H - y2)
    for side in (pi - 0.4, pi + 0.4):
        point.lineTo(x2 + 9 * cos(way + side), H - (y2 + 9 * sin(way + side)))
    point.close()
    c.drawPath(point, stroke=0, fill=1)


def legend(y: float, *entries: tuple[str, str]) -> float:
    """Say what the kinds of boxes mean, and return where the next thing can go."""
    x = 28.0
    for kind, words in entries:
        box(x, y, 26, 15, kind)
        text(x + 33, y + 7.5, words, 11, REGULAR, "l")
        x += 63 + width_of(words, REGULAR, 11)
    return x


def for_people(x: float, y: float = 571.5) -> None:
    text(x, y, "Italics", 11, ITALIC, "l")
    after = x + width_of("Italics", ITALIC, 11) + 5
    text(after, y, "Only for people. No rule reads it", 11, REGULAR, "l")


def header(title: str, note: str = "The sim engine and the SimMediator in Rust") -> None:
    text(28, 38, title, 19, BOLD, "l")
    text(980, 38, f"{note}  |  {DAY}", 11, REGULAR, "r")


# Page 1
header("Xpired: what a Battle is made of")
box(28, 58, 952, 490)
text(42, 73, "Battle", 15, BOLD, "l")
labelled(
    42,
    88,
    190,
    196,
    "fixed",
    "BattleSetup",
    "seed",
    "rules",
    "max_turns",
    "map at the start",
    "units at the start",
    size=15,
    sub=12,
    gap=20,
)
labelled(
    42,
    298,
    190,
    236,
    "grows",
    "Orders so far",
    "Every order since the start",
    "",
    "Replaying them gives",
    "every event again",
    "",
    "A save holds the setup",
    "and these. See page 3",
    size=15,
    sub=12,
    gap=20,
)
box(246, 88, 720, 446)
text(260, 103, "BattleState", 15, BOLD, "l")
labelled(
    258,
    120,
    170,
    84,
    "state",
    "SeededRandom",
    "Decides hits and damage",
    "Starts from the seed",
    size=14,
    sub=12,
    gap=19,
)
labelled(258, 212, 170, 76, "state", "Turn", "number", "team_moving", size=14, sub=12, gap=19)
labelled(258, 296, 170, 56, "state", "event_count", "Dates the last view", size=14, sub=12, gap=19)
labelled(
    258,
    360,
    170,
    160,
    "computed",
    "Computed, not stored",
    "Who is on a tile",
    "Is the battle over",
    "What a bot may see",
    "All events",
    "",
    "Kept, only for speed:",
    "What is in view now",
    size=13,
    sub=12,
    gap=18,
)
box(440, 100, 514, 422)
text(454, 114, "Battlefield", 15, BOLD, "l")
box(452, 126, 300, 384)
text(602, 140, "Team (2..*), secret", 14, BOLD)
text(602, 156, "Squad, aliens, maybe others", 11.5)
labelled(464, 168, 130, 44, "fixed", "Team ID", size=14)
labelled(606, 168, 134, 44, "state", "Fallen (0..*)", "Who, and where", size=13, sub=11.5)
box(464, 222, 276, 146)
text(602, 235, "BattlefieldKnowledge", 14, BOLD)
labelled(
    476,
    246,
    252,
    56,
    "state",
    "FogOfWar",
    "In view now, kept for speed",
    "Last time in view",
    size=14,
    sub=11.5,
    gap=16,
)
labelled(
    476,
    308,
    252,
    50,
    "state",
    "AdversaryLastKnownPositions",
    "Which enemy, on which tile",
    size=14,
    sub=11.5,
    gap=17,
)
arrow(602, 358, 602, 404)
text(611, 387, "0..*, on another team", 11, REGULAR, "l")
labelled(
    464,
    404,
    276,
    94,
    "state",
    "Unit (0..*)",
    "Position: x, y, level",
    "Health, ammo, grenades left",
    "Actions left, on overwatch or not",
    size=15,
    sub=12,
    gap=19,
)
box(812, 126, 130, 384)
text(877, 140, "TerrainGrid", 14, BOLD)
text(877, 155, "Public", 11.5)
labelled(
    822, 162, 110, 50, "state", "Obstacle", "Health, is it open,", "is it rubble", sub=11, gap=14
)
labelled(822, 216, 110, 50, "state", "Building", "Supports", "Pending collapse", sub=11, gap=14)
labelled(
    822,
    270,
    110,
    192,
    "fixed",
    "Tile",
    "Ground, height",
    "",
    "Gone when its",
    "building falls",
    size=15,
    sub=12,
    gap=19,
)
labelled(822, 467, 110, 36, "fixed", "Ladder, stairs", "Gone with it too", sub=11, gap=14)
for x, y, s in [(728, 282, "0..*"), (728, 333, "0..*"), (740, 451, "1..1")]:
    arrow(x, y, 822, y)
    text(782, y - 9, s, 12, BOLD)
x = legend(
    561,
    ("fixed", "Never changes"),
    ("state", "Changes during play"),
    ("grows", "Grows with every order"),
    ("computed", "Worked out when asked"),
    ("holds", "Holds other things"),
)
text(980, 568.5, "Arrow: refers to", 11, REGULAR, "r")
c.showPage()

# Page 2
header("Xpired: who calls whom")


def call(x1: float, x2: float, y: float, words: str, middle: float | None = None) -> None:
    """Draw a call to the right, or what comes back to the left."""
    arrow(x1, y, x2, y, back=x2 < x1)
    text(middle or (x1 + x2) / 2, y - 10, words)


box(28, 56, 466, 492)
text(42, 70, "Getting a Battle", 15, BOLD, "l")
labelled(
    42,
    90,
    112,
    444,
    "holds",
    "SimMediator",
    "For a UI,",
    "the bots",
    "or a test",
    "",
    "Reads a save,",
    "its checksum first",
    size=14,
    sub=12,
    gap=18,
)
labelled(
    310,
    90,
    172,
    124,
    "fixed",
    "new_battle",
    "Makes the map,",
    "places the teams",
    size=14,
    sub=12,
    gap=18,
)
labelled(
    310,
    250,
    172,
    124,
    "state",
    "Battle::new",
    "Checks the setup",
    "Builds the BattleState",
    size=14,
    sub=12,
    gap=18,
)
labelled(
    310,
    410,
    172,
    124,
    "state",
    "Battle::submit",
    "Carries out one order,",
    "just as in play",
    size=14,
    sub=12,
    gap=18,
)
call(154, 310, 128, "Seed")
call(310, 154, 182, "BattleSetup")
call(154, 310, 288, "A BattleSetup, new or saved")
call(310, 154, 342, "Battle, on turn 1")
call(154, 310, 448, "For a save: each order")
call(310, 154, 502, "Battle, where it was saved")
box(514, 56, 466, 492)
text(528, 70, "Every order", 15, BOLD, "l")
labelled(
    528,
    90,
    112,
    444,
    "holds",
    "SimMediator",
    "A person or a",
    "bot picks",
    "the order",
    "",
    "Repeats until",
    "the battle",
    "is over",
    size=14,
    sub=12,
    gap=18,
)
box(782, 90, 186, 444)
text(794, 104, "Battle", 14, BOLD, "l")
labelled(
    794,
    118,
    162,
    104,
    "computed",
    "view, choices",
    "A TeamView for a bot,",
    "choices for a person",
    size=14,
    sub=12,
    gap=18,
)
labelled(794, 256, 162, 104, "holds", "submit: check", "Only reads", size=14, sub=12, gap=18)
labelled(
    794,
    416,
    162,
    104,
    "state",
    "submit: carry out",
    "Changes the",
    "BattleState",
    size=14,
    sub=12,
    gap=18,
)
call(640, 794, 148, "What can this team do?", 711)
call(794, 640, 196, "Only what it knows", 711)
call(640, 794, 286, "Order", 711)
call(794, 640, 334, "Refused, no change", 711)
arrow(875, 360, 875, 416)
text(884, 388, "Allowed", 11, REGULAR, "l")
call(794, 640, 468, "All events, each team's", 711)
arrow(28, 568, 58, 568)
text(65, 568, "Call", 11, REGULAR, "l")
arrow(110, 568, 140, 568, back=True)
text(147, 568, "What comes back", 11, REGULAR, "l")
text(980, 568, "The boxes have the same styles as on page 1", 11, REGULAR, "r")
c.showPage()


def fields_in(x: float, y: float, w: float, fields: str) -> float:
    """List fields from left to right in lines of a width, and return where the last line is.

    One that starts with a star is only for people.
    """
    at = x
    *others, last = fields.split("; ")
    for field in [*(f"{other}," for other in others), last]:
        font = ITALIC if field.startswith("*") else REGULAR
        name = field.lstrip("*")
        length = width_of(name, font, 10)
        demand(length <= w, name)
        if at + length > x + w:
            at, y = x, y + 12.5
        text(at, y, name, 10, font, "l")
        at += length + 4
    return y


def block(x: float, y: float, w: float, h: float, title: str, fields: str) -> None:
    box(x, y, w, h)
    text(x + 7, y + 11, title, 11.5, BOLD, "l")
    demand(fields_in(x + 7, y + 25, w - 14, fields) + 6 <= y + h, title)


# Page 3
header("Xpired: everything a save game holds")
labelled(
    28,
    58,
    170,
    62,
    "fixed",
    "Format",
    "First in the file. Decides",
    "which sim engine opens it",
    size=14,
    sub=11,
    gap=15,
)
labelled(
    206,
    58,
    384,
    62,
    "computed",
    "Label",
    "Battle ID (UUIDv4), turn, is it over, who won, when it was saved",
    "Names the battle and fills the list of saves. No rule reads it",
    size=14,
    sub=11,
    gap=15,
)
labelled(
    598,
    58,
    186,
    62,
    "computed",
    "replay_checksum",
    "SHA2-256 of the events, which",
    "are NOT in the file. See below",
    size=14,
    sub=11,
    gap=15,
)
labelled(
    792,
    58,
    188,
    62,
    "computed",
    "file_checksum, last",
    "SHA2-256 of every byte before",
    "it: is the file intact?",
    size=14,
    sub=11,
    gap=15,
)
box(28, 132, 716, 346, "fixed")
text(42, 147, "BattleSetup", 15, BOLD, "l")
box(40, 162, 208, 304)
text(47, 174, "Rules (28 numbers)", 11.5, BOLD, "l")
rules = [
    "actions_per_turn",
    "close_range",
    "height_bonus",
    "bonus_height",
    "reaction_percent",
    "lowest_chance",
    "highest_chance",
    "flank_critical_bonus",
    "critical_damage",
    "low_cover",
    "high_cover",
    "cliff_height",
    "step_cost",
    "diagonal_cost",
    "vault_cost",
    "easy_step",
    "highest_step",
    "eye_height",
    "lean_height",
    "glass_height",
    "throw_height",
    "blast_height",
    "fall_damage",
    "fall_height",
    "collapse_damage",
    "rubble_height",
    "rubble_hp",
    "rubble_toughness",
]
for i, name in enumerate(rules):
    text(47 + 103 * (i // 14), 192 + 18 * (i % 14), name, 9.6, REGULAR, "l")
text(47, 452, "version", 10, ITALIC, "l")
block(258, 162, 138, 38, "Seed", "seed")
block(406, 162, 138, 38, "Turn limit", "max_turns")
box(258, 208, 286, 258)
text(265, 220, "Map", 13, BOLD, "l")
fields_in(300, 220, 220, "*name; width; height")
block(265, 232, 272, 34, "Kind of ground", "letter; *name; passable; cost")
block(265, 270, 272, 34, "Tile", "x; y; level; letter; height; up; rise")
block(
    265,
    308,
    272,
    60,
    "Obstacle (wall, door, car ...)",
    (
        "id; *kind; height; crossable; cover; hp; toughness; glass; starts_open; "
        "swings_into; tiles or edge"
    ),
)
block(265, 372, 272, 34, "Ladder or stairs", "both ends; *kind; cost")
block(
    265,
    410,
    272,
    50,
    "Building",
    "*name; tiles; obstacles; links; supports; how many supports it needs",
)
box(554, 162, 178, 304)
text(561, 174, "Unit, on every team", 13, BOLD, "l")
fields_in(561, 190, 164, "id; *name; team; position; hp; aim; sight; speed")
block(
    561,
    222,
    164,
    112,
    "Weapon",
    (
        "*name; aim; near; far; damage_low; damage_high; critical; clip; actions; "
        "reach; cover_damage; tears"
    ),
)
block(561, 342, 164, 76, "Grenade (0..*)", "*name; reach; blast; damage; wall_blast; wall_damage")
box(756, 132, 224, 346, "grows")
text(778, 147, "Orders, in sequence", 15, BOLD, "l")
for i, (name, fields) in enumerate(
    [
        ("move", "unit, path"),
        ("shoot", "unit, target"),
        ("throw_grenade", "unit, at"),
        ("overwatch", "unit"),
        ("reload", "unit"),
        ("use_door", "unit, door"),
        ("end_turn", ""),
    ]
):
    text(778, 182 + 30 * i, name, 12, BOLD, "l")
    text(880, 182 + 30 * i, fields, 12, REGULAR, "l")
text(778, 418, "Every team's, the bots' too.", 11, REGULAR, "l")
text(778, 434, "Bots can then change without", 11, REGULAR, "l")
text(778, 450, "breaking a save.", 11, REGULAR, "l")
box(28, 484, 952, 80)
for i, (what, meaning) in enumerate(
    [
        (
            "Order or event?",
            (
                "An order is what somebody told a unit to do. An event is what happened then. "
                "Only the orders are saved"
            ),
        ),
        (
            "replay_checksum:",
            (
                "the sim engine that loads a save makes the events again. If their hash is not "
                "this one, it is not acting right"
            ),
        ),
        (
            "Replaying gives back:",
            (
                "every event, health, positions, damage, fog of war, whose turn it is, and "
                "where the random numbers are"
            ),
        ),
        (
            "Left out:",
            "which team gave an order, and why a bot gave it",
        ),
        ("Has to go in once players can choose:", "who plays which team, and how hard the bot is"),
    ]
):
    line = 495 + 14.5 * i
    text(40, line, what, 11, BOLD, "l")
    after = 46 + width_of(what, BOLD, 11)
    put(after, line, meaning, 11, REGULAR, 974 - after)
x = legend(
    570,
    ("fixed", "Never changes"),
    ("grows", "Grows with every order"),
    ("computed", "No battle needs it, kept for a reason"),
)
for_people(x, 577.5)
c.showPage()

# Page 4
header("Xpired: the type of every field in a save", "Types and names of the Rust code")


def table(x: float, y: float, title: str, fields: str) -> float:
    """List fields with their types, and return where the next table can go."""
    rows = [field.rsplit(":", 1) for field in fields.split()]
    w, h = 182, 21 + 12.9 * len(rows)
    box(x, y, w, h)
    text(x + 6, y + 10, title, 11.5, BOLD, "l")
    for number, (field, kind) in enumerate(rows):
        font = ITALIC if field.startswith("*") else REGULAR
        name = field.lstrip("*")
        demand(width_of(name, font, 9.8) + width_of(kind, MONO, 9) < w - 14, field)
        line = y + 24 + 12.9 * number
        text(x + 6, line, name, 9.8, font, "l")
        text(x + w - 6, line, kind, 9, MONO, "r")
    return y + h + 7


def column(x: float, *tables: tuple[str, str]) -> float:
    y = 58.0
    for title, fields in tables:
        y = table(x, y, title, fields)
    demand(y <= 560, x)
    return y


column(
    28,
    (
        "Save",
        (
            "format:u32 label:Label seed:Seed max_turns:u32 rules:Rules map:MapData "
            "units:Vec<UnitSetup> orders:Vec<Order> replay_checksum:Checksum "
            "file_checksum:Checksum"
        ),
    ),
    (
        "Label",
        "*battle_id:Uuid *turn:u32 *is_over:bool *winner:Option<TeamId> *saved_at:i64",
    ),
    (
        "MapData",
        (
            "*name:String width:i32 height:i32 terrain:Vec<TerrainType> tiles:Vec<Tile> "
            "obstacles:Vec<ObstacleData> links:Vec<Link> structures:Vec<Structure>"
        ),
    ),
    ("Position", "x:i32 y:i32 level:i32"),
    ("Checksum", "algo:sha2-256 value:[u8;32]"),
)
whole = {"version", "actions_per_turn", "step_cost", "diagonal_cost", "vault_cost"}
column(
    220,
    (
        "Rules",
        " ".join(
            ("*" if n == "version" else "") + n + (":u32" if n in whole else ":i32")
            for n in ["version", *rules]
        ),
    ),
    ("Edge", "x:i32 y:i32 level:i32 axis:usize"),
)
column(
    412,
    (
        "ObstacleData",
        (
            "id:u32 *kind:String height:i32 crossable:bool cover:i32 hp:i32 toughness:i32 "
            "glass:bool starts_open:Option<bool> swings_into:Option<Position> "
            "tiles:Vec<Position> edge:Option<Edge>"
        ),
    ),
    ("Tile", "at:Position terrain:char height:i32 up:usize rise:i32"),
    ("TerrainType", "letter:char *name:String passable:bool cost:u32"),
    ("Link (ladder or stairs)", "a:Position b:Position *kind:String cost:u32"),
)
column(
    604,
    (
        "UnitSetup",
        (
            "id:u32 *name:String team:TeamId position:Position hp:i32 aim:i32 sight:u32 "
            "speed:u32 weapon:Weapon grenades:Vec<Grenade>"
        ),
    ),
    (
        "Weapon",
        (
            "*name:String aim:i32 near:i32 far:i32 damage_low:i32 damage_high:i32 "
            "critical:i32 clip:u32 actions:u32 reach:u32 cover_damage:i32 tears:bool"
        ),
    ),
    ("Grenade", "*name:String reach:u32 blast:u32 damage:i32 wall_blast:u32 wall_damage:i32"),
)
y = column(
    796,
    (
        "Order (one of these)",
        (
            "Move.unit:u32 Move.path:Vec<Position> Shoot.unit:u32 Shoot.target:u32 "
            "ThrowGrenade.unit:u32 ThrowGrenade.at:Position Overwatch.unit:u32 "
            "Reload.unit:u32 UseDoor.unit:u32 UseDoor.door:u32 EndTurn:nothing"
        ),
    ),
    (
        "Structure (building)",
        (
            "*name:String tiles:Vec<Position> obstacles:Vec<u32> links:Vec<usize> "
            "supports:Vec<u32> needs:usize"
        ),
    ),
    ("TeamId", "Soldiers:variant Aliens:variant"),
)
box(796, y, 184, 552 - y)
for i, line in enumerate(
    [
        'A save calls team "side".',
        "A Seed is a whole number below",
        "2^256. In the JSON, it is text.",
        "battle_id is a UUIDv4. saved_at is",
        "in milliseconds since 1970, UTC.",
        "",
        "usize is as wide as the computer.",
        "Before 1.0, up, axis, links and",
        "needs should get a fixed width.",
        "",
        "Vec<T> is std::vector<T>.",
        "Option<T> is std::optional<T>.",
    ]
):
    text(803, y + 13 + 13 * i, line, 10.3, REGULAR, "l")
for_people(28)
c.showPage()

# Page 5
header("Xpired: what lives around a save", "Built in Rust, apart from the bug report (#82)")
box(28, 58, 560, 300)
put(42, 74, "One folder for each battle, named after its ID (UUIDv4)", 14, BOLD)
labelled(
    42,
    90,
    160,
    254,
    "holds",
    "Save (1)",
    "Everything on page 3",
    "",
    "It has all orders from",
    "the start, so going back",
    "replays only the first",
    "ones. No second save",
    "is needed for that.",
    size=15,
    sub=11.5,
    gap=18,
)
box(216, 90, 358, 254, "grows")
put(238, 107, "Log (1)", 15, BOLD)
for i, (when, what) in enumerate(
    [
        ("At the top", "battle ID, SHA2-256 of the setup"),
        ("On every start", "or load: the time, the build, how many orders"),
        ("Before an order", "its number and team, and the order itself"),
        ("After it", "its events, or why it was refused"),
        ("From a bot", "why it gave the order"),
        ("Any time", "errors, crashes, failed loads"),
    ]
):
    put(238, 136 + 29 * i, when, 11.5, BOLD, 92)
    put(332, 136 + 29 * i, what, 11, REGULAR, 236)
put(238, 326, "Every line is written out at once.", 11, ITALIC)
arrow(588, 214, 722, 214)
text(655, 184, "The button shows", 11.5)
text(655, 199, "what it will send", 11.5)
box(722, 58, 258, 300)
text(851, 74, "Bug report, one file", 14, BOLD)
labelled(
    736,
    90,
    230,
    52,
    "fixed",
    "Its own ID",
    "UUIDv7, so reports sort by time",
    size=13,
    sub=11,
    gap=16,
)
labelled(
    736, 152, 230, 52, "holds", "One save", "Replays the battle exactly", size=13, sub=11, gap=16
)
labelled(
    736,
    214,
    230,
    52,
    "grows",
    "The log of that battle",
    "What a replay cannot tell us",
    size=13,
    sub=11,
    gap=16,
)
text(851, 292, "Never in it", 11.5, BOLD)
text(851, 309, "An ID of the player or the computer,", 11)
text(851, 324, "or anything else that is personal", 11)
box(28, 372, 952, 176)
put(42, 389, "Do a save and a log belong together?", 14, BOLD)
put(
    42,
    410,
    (
        "The battle ID and the checksum of the setup have to match. Then read the log from "
        "the top and keep a list: an order adds one, and a load cuts the"
    ),
    11.5,
    REGULAR,
    924,
)
put(
    42,
    426,
    (
        "list to the length of that save. If the list is ever equal to the orders in "
        "the save, they belong together. For example:"
    ),
    11.5,
    REGULAR,
    924,
)
x = 42
for i, (w, a, b) in enumerate(
    [
        (200, "50 orders", "The list has 50"),
        (200, "Load a save with 30", "The list is cut to 30"),
        (200, "10 new orders", "The list has 40"),
        (216, "One more, and a crash", "The list has 41, a save has 40"),
    ]
):
    labelled(x, 446, w, 48, "holds", a, b, size=12.5, sub=11, gap=16)
    if i < 3:
        arrow(x + w, 470, x + w + 36, 470)
    x += w + 36
put(
    42,
    514,
    (
        "The saves with 50, 30 and 40 orders all match, also after going back and "
        "after the crash. A save of another battle does not."
    ),
    11.5,
    REGULAR,
    924,
)
put(
    42,
    532,
    (
        "The SimMediator writes the log. The sim engine opens no files, and no battle "
        "needs its log to load."
    ),
    11.5,
    BOLD,
    924,
)
x = legend(
    561, ("fixed", "Never changes"), ("grows", "Grows during play"), ("holds", "Holds other things")
)
c.showPage()

# Page 6
header("Xpired: a save file, line by line")
box(28, 58, 952, 306)
lines = [
    ("1", '{"format":16}', "Which sim engine opens it"),
    (
        "2",
        '{"label":{"battle_id":"...","turn":4,"is_over":false,"winner":null,"saved_at":...}}',
        "For the list of saves",
    ),
    (
        "3",
        '{"battle_setup":{"seed":"3","max_turns":20,"rules":{...},"map":{...},"units":[...]}}',
        "How the battle started",
    ),
    (
        "4",
        '{"order":{"type":"move","unit":2,"path":[[2,5,0],[3,6,0],[4,6,0]]}}',
        "One line for each order",
    ),
    ("5", '{"order":{"type":"overwatch","unit":2}}', ""),
    ("...", "", ""),
    (
        "n - 1",
        '{"replay_checksum":{"algo":"sha2-256","value":"..."}}',
        "Is the sim engine acting right?",
    ),
    ("n", '{"file_checksum":{"algo":"sha2-256","value":"..."}}', "Is the file intact?"),
]
for i, (n, code, what) in enumerate(lines):
    y = 82 + 34 * i
    if n == "n":
        c.setLineWidth(0.9)
        c.setDash(4, 3)
        c.line(42, H - (y - 17), 966, H - (y - 17))
        c.setDash()
    text(84, y, n, 11.5, BOLD, "r")
    put(98, y, code, 11.4, MONO, 610)
    put(720, y, what, 12, REGULAR, 210)
arrow(954, 292, 954, 72)
box(28, 376, 560, 172)
put(42, 393, "Rules for the file", 14, BOLD)
for i, line in enumerate(
    [
        "Every line is one JSON object in UTF-8 and ends with a single line feed, on Windows too.",
        "file_checksum is the SHA2-256 of every byte in the lines above it.",
        (
            "replay_checksum is that of the events, which are NOT in the file. A replay "
            "makes them again."
        ),
        "A reader refuses every other algo, and every field that it does not know.",
        "The list of saves reads only the first two lines.",
        "format goes up when the layout, the events or the logic of a rule changes.",
    ]
):
    put(42, 415 + 16.5 * i, line, 11.5, REGULAR, 540)
put(42, 516, "Check one by hand. Both have to be the same:", 11.5, BOLD)
put(42, 533, "head -n -1 save.jsonl | sha256sum     tail -1 save.jsonl", 11, MONO, 540)
box(600, 376, 380, 172)
put(614, 393, "Loading asks five questions, in this order", 14, BOLD, 360)
for i, (w, q) in enumerate(
    [
        ("File checksum", "Is the file intact?"),
        ("Format", "Can this sim engine open it?"),
        ("Setup", "Does it make sense?"),
        ("Replay", "Is every order allowed?"),
        ("Replay checksum", "Did it come out the same?"),
    ]
):
    put(614, 420 + 25 * i, f"{i + 1}.  {w}", 12.5, BOLD)
    put(744, 420 + 25 * i, q, 12.5, REGULAR, 240)
text(28, 571.5, "The arrow shows what file_checksum covers", 11, REGULAR, "l")
c.showPage()

# Page 7
header("Xpired: who is who", "Built in Rust, apart from the Adapters. The browser waits for #74")
box(28, 58, 400, 230)
text(42, 74, "UI subsystem, can be swapped", 14, BOLD, "l")
for y, name, wire in [
    (92, "Browser page", "HTTP and JSON"),
    (188, "Unreal Engine 5", "C++ shim and FFI"),
]:
    labelled(
        42,
        y,
        164,
        84,
        "holds",
        name,
        "Shows the battle,",
        "takes the clicks",
        size=14,
        sub=12,
        gap=18,
    )
    labelled(254, y, 160, 84, "holds", "Adapter", wire, size=14, sub=12, gap=18)
    arrow(206, y + 34, 254, y + 34)
    arrow(254, y + 52, 206, y + 52, back=True)
box(28, 300, 400, 90)
text(42, 316, "No UI at all", 14, BOLD, "l")
labelled(
    42,
    330,
    180,
    52,
    "holds",
    "Bots",
    "She asks them for each order",
    "Ship inside SimEngine",
    size=13,
    sub=11,
    gap=15,
)
labelled(
    234, 330, 180, 50, "holds", "Tests", "Ask for whatever they need", size=13, sub=11.5, gap=16
)
labelled(
    530,
    58,
    172,
    332,
    "state",
    "SimMediator",
    "If you want something",
    "from the sim, you go",
    "through her",
    "",
    "Runs the turns",
    "Saves, loads and logs",
    "Makes the battle ID",
    "From 1.0 on, picks the",
    "sim engine for old saves",
    size=17,
    sub=12.5,
    gap=22,
)
labelled(
    806,
    58,
    174,
    332,
    "fixed",
    "SimEngine",
    "Decides what happened",
    "",
    "Battle is its front door:",
    "submit and view",
    "",
    "Opens no files",
    "Reads no clock",
    "Knows no UI",
    "Same input, same result",
    size=17,
    sub=12.5,
    gap=22,
)
for y, answer in [(126, "Team's events"), (222, "Team's events"), (346, "TeamView")]:
    call(414, 530, y, "Orders", 479)
    call(530, 414, y + 24, answer, 479)
for y in (150, 246):
    text(479, y + 11, "and choices")
call(702, 806, 206, "Orders")
call(806, 702, 230, "All events,")
text(754, 241, "each team's,")
text(754, 254, "choices, TeamView")
labelled(530, 434, 172, 60, "grows", "Disk", "Saves and logs", size=14, sub=12, gap=18)
arrow(616, 390, 616, 434)
box(28, 406, 478, 142)
text(42, 423, "If you know Design Patterns", 14, BOLD, "l")
for i, (part, pattern) in enumerate(
    [
        ("SimMediator", "Mediator. She also looks after the saves and the logs"),
        ("SimEngine", "Functional Core, and all around it is the Imperative Shell"),
        ("Battle", "Facade"),
        ("Browser and C++ layers", "Adapter"),
        ("Order", "Command"),
    ]
):
    put(42, 446 + 21 * i, part, 12, BOLD, 140)
    put(186, 446 + 21 * i, pattern, 12, REGULAR, 312)
box(726, 406, 254, 142)
text(740, 423, "Say it right", 14, BOLD, "l")
for i, line in enumerate(
    [
        "The word engine never stands alone.",
        "Ours is the sim engine.",
        "",
        "UE5 is a UI subsystem to us. It is told",
        "what happened, and shows it.",
    ]
):
    put(740, 446 + 19 * i, line, 12, REGULAR, 234)
text(28, 571.5, "A dashed arrow shows what comes back", 11, REGULAR, "l")
c.showPage()
c.save()

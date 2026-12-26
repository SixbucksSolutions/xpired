// How a program in C++ plays battles of Xpired. This is all that it needs. It does not need any Rust.
//
// The rules of the game are in a library. In it is the `SimMediator`, whom we call "she": she starts battles,
// carries out orders, lets the bots play, saves and loads. You talk to her in JSON, with one function for
// everything: `xpired_ask`. The other three functions are there to make her and to clean up.
//
// `engine/adapter/tests/cpp/game.cpp` is a small program that does all of this.
// `docs/architecture.md#how-a-program-in-c-calls-her` says how to get the library into a game.
//
// MUST and MUST NOT are meant as in BCP 14 (https://www.rfc-editor.org/bcp/bcp14).
//
// CONTENTS
//
//   1. The four functions
//   2. How to play a battle
//   3. Every request, with an example
//   4. Every order, with an example
//   5. What can go wrong
//   6. How to draw a battle: the things in a scene, the texts, and what a click means

#pragma once

// ---------------------------------------------------------------------------------------------------------
// 1. THE FOUR FUNCTIONS
//
// WHO FREES WHAT. The library and your program have memory managers of their own, and neither can free what
// comes from the other. So everything goes back to where it came from:
//
//   - A text that you get from `xpired_new` or `xpired_ask` is yours until you give it back with
//     `xpired_free_text`. You MUST NOT use `free`, `delete` or `FMemory::Free` on it. If you never give it back,
//     nothing breaks, but its memory is lost until the program ends. The first `update` of a battle has
//     about 75 KB.
//   - A text that you pass in stays yours. The library has read it when the function returns, and keeps nothing.
//
// TEXT is UTF-8 and ends with a zero byte, in both directions. In Unreal, `TCHAR_TO_UTF8` and `UTF8_TO_TCHAR`
// convert it.
//
// WHAT IS NOTICED. A null pointer, bytes that are not UTF-8, and text that is no JSON or not what is expected:
// each of these is an ordinary answer with a problem in it, and nothing else happens.
//
// WHAT NOBODY CAN NOTICE. After these, anything can happen, from a wrong answer to a crash of your program:
//
//   - You use an Adapter after `xpired_free`, or give it back twice.
//   - You use a text after `xpired_free_text`, or give it back twice.
//   - You pass a pointer that did not come from here, or a text without a zero byte at its end.
//
// THREADS. You MAY call from any thread, and from several at once. She does one thing at a time, so a call
// waits until the one before it is done. Most take a few milliseconds. Loading the longest battle takes less than
// half a second. A thread with a stack of 128 KB is enough.
//
// NO EXCEPTION ever comes out of these functions.

extern "C"
{

// Something that only the library can look into. You hold a pointer to it.
struct XpiredAdapter;

// Make an Adapter, with a `SimMediator` in it. A game makes one and keeps it until it ends. No battle is open yet.
//
//   folder    Where the saves are. Each battle gets a folder in there, which has its ID as its name. It does not
//             have to exist yet. Two Adapters MUST NOT have the same battle open, because both would write its save.
//   build     Which build of your game this is, such as "my-game 0.1.0". It is written into the logs, for whoever
//             reads them later. Nothing depends on it.
//   adapter   Where to put the pointer to the new Adapter. When something is wrong, a null pointer is put there.
//
// Returns {"answer":null}, or a problem. You MUST give this text back with `xpired_free_text`, and the Adapter
// with `xpired_free`.
char* xpired_new(const char* folder, const char* build, XpiredAdapter** adapter);

// Ask her for something, and wait until it is done.
//
//   adapter   From `xpired_new`.
//   request   One of the requests in part 3, in JSON.
//
// Returns {"answer":...} when it worked, and {"problem":...} when it did not. Part 3 has the answers, and part 5
// the problems. This is never a null pointer. You MUST give the text back with `xpired_free_text`.
char* xpired_ask(const XpiredAdapter* adapter, const char* request);

// Give back a text that you got from `xpired_new` or `xpired_ask`. A null pointer is fine, and does nothing.
void xpired_free_text(char* text);

// Give back an Adapter. No other thread may be using it. A null pointer is fine, and does nothing.
//
// This does not say whether the open battle was saved. So ask for `close` first, which does.
void xpired_free(XpiredAdapter* adapter);

} // extern "C"

// ---------------------------------------------------------------------------------------------------------
// 2. HOW TO PLAY A BATTLE
//
//   1. Call `xpired_new` once, when the game starts.
//   2. Begin a battle with the request `start_random`, or go on with a saved one with `load`. The answer has the ID
//      of the battle, which most other requests need.
//   3. Ask for an `update` with `known` 0. The answer has everything that the player's team knows, and what each
//      of its units can do now. Draw that.
//   4. When the player decides something, send an `order`. The answer has what the team learned from it, and what
//      its units can do next. After the order that ends the turn, the bots have had theirs too.
//
//      Part 6 says how to draw without working out what an event means, and which order a click means.
//
//   5. Go on until `is_over` is true. For the next battle, begin again with step 2.
//   6. Before the game ends, ask for `close`, and then call `xpired_free`.
//
// Nobody has to save. She does it after every order. At any time, one battle is open, or none is. To start or load
// another one closes the one before.
//
// ---------------------------------------------------------------------------------------------------------
// 3. EVERY REQUEST, WITH AN EXAMPLE
//
// A request is an object with one name in it, which is what to do. All fields have to be there unless it says
// otherwise, and no others may be. The examples are from a battle of one soldier against one alien. A test sends all
// of them, and compares which fields the answers have.
//
//   battle_id   The ID of a battle, as text
//   team        `soldiers` or `aliens`. Events call it `side`, which is older.
//   players     Who plays each team: `person`, `careful_bot` or `hunter_bot`. A hunter goes after its enemies, and
//               cares less about being hit.
//   a tile      [x, y, level], such as [4,5,0]. X grows to the east and Y to the south. Level 0 is the ground.
//   notices     What to tell the player apart from the battle, such as that the disk is full. It is a list of texts,
//               and mostly empty. Each text comes only once, in the answer to whichever request is the next that has
//               `notices`. So you have to show them after every one of these requests.
//
// Nothing that you get here tells a player more than their team knows. The files in the folder do: a save and a log
// have everything, also the seed, with which somebody could work out every roll of the dice.
//
// start_random: Start a battle on a new map, and let the bots play until a person has to decide.
//
// Request: {"start_random":{"players":{"soldiers":"person","aliens":"hunter_bot"}}}
// Answer:  {"answer":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94","is_over":false,"notices":[]}}
//
// start_again: Start the battle of a save again from its beginning, as a new battle with an ID of its own. Map, units
// and dice are the same as the first time. The save stays as it is.
//
// Request: {"start_again":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94",
//              "players":{"soldiers":"person","aliens":"hunter_bot"}}}
// Answer:  {"answer":{"battle_id":"5d0c9f1e-2b7a-4c3d-8e6f-1a2b3c4d5e6f","is_over":false,"notices":[]}}
//
// load: Go on with a save. `players` can be others than before. With `orders`, the battle goes back to where it was
// after that many orders, those of all teams counted together. 0 is its beginning. Leave `orders` out to go on where
// the save ends.
//
// Request: {"load":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94",
//              "players":{"soldiers":"person","aliens":"hunter_bot"},"orders":0}}
// Answer:  {"answer":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94","is_over":false,"notices":[]}}
//
// update: Say what a team knows and what it can do now. This changes nothing. `known` is how many events you have
// already, and those are left out. With 0 you get all of them, which is what you need after starting or loading.
//
//   events    What the team learned, in the order in which it happened. `Event` in engine/src/events.rs describes each
//             of them. The first one of a battle is `team_briefed`, and has the map and the units of the team.
//   known     How many events the team has learned since the start of the battle, these included. Send this number with
//             the next update.
//   choices   What each living unit of the team can do now. It is empty while another team moves, and when the battle is
//             over. `UnitChoices` in engine/src/choices.rs describes every field.
//   is_over   Whether the battle has ended. Its last event says who won.
//
// Request: {"update":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94","team":"soldiers","known":0}}
// Answer:  {"answer":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94",
//              "events":[{"type":"turn_started","turn":1,"side":"soldiers"}],
//              "known":4,
//              "choices":[{"unit":1,"actions":2,"ammo":4,
//                  "grenades":[{"name":"frag grenade","reach":7,"blast":4,"damage":3,"wall_blast":2,"wall_damage":8}],
//                  "steps":[{"to":[1,0,0],"before":[0,0,0],"cost":2,"cover":[0,0,0,0]}],
//                  "shots":[{"target":2,"chance":70,"critical":60,"cover":0,"flanked":true}],
//                  "throws":[[5,0,0]],
//                  "overwatch":true,"reload":false,"doors":[]}],
//              "is_over":false,"notices":[]}}
//
// order: Tell a unit to do something, let the bots play until a person has to decide, and save the battle. `team` is
// the team that the person plays. The answer looks like the one to `update`, and has only what is new. Part 4 has every
// order.
//
// Request: {"order":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94","team":"soldiers",
//              "order":{"type":"overwatch","unit":1}}}
// Answer:  {"answer":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94",
//              "events":[{"type":"order_given","side":"soldiers","order":{"type":"overwatch","unit":1}},
//                  {"type":"overwatch_set","unit":1}],
//              "known":6,
//              "choices":[{"unit":1,"actions":0,"ammo":4,
//                  "grenades":[{"name":"frag grenade","reach":7,"blast":4,"damage":3,"wall_blast":2,"wall_damage":8}],
//                  "steps":[],"shots":[],"throws":[],"overwatch":false,"reload":false,"doors":[]}],
//              "is_over":false,"notices":[]}}
//
// preview: Work out what the next grenade of a unit would do at a tile, as far as its team knows. Nobody throws it. `units`
// are the IDs of those who would be hurt, friends too. Somebody whom the team does not see is not in there. `buildings` are
// those that this throw would bring to the point of collapse, by their numbers in the list `structures` of the map, counted
// from 0. When one falls, everybody inside dies, friends too. So ask the player before such a throw.
//
// Request: {"preview":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94","team":"soldiers","unit":1,"at":[6,0,0]}}
// Answer:  {"answer":{"tiles":[[4,0,0],[5,0,0],[6,0,0],[7,0,0]],"units":[2],"buildings":[]}}
//
// scene: Say everything that there is to draw for a team, after the first `known` events that it has learned. Ask for this
// after starting or loading a battle, with the `known` from an `update`. Part 6 describes the things in `scene`. `turn` says
// whose turn it is, and is null when `known` is 0.
//
// Request: {"scene":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94","team":"soldiers","known":4}}
// Answer:  {"answer":{"turn":{"number":1,"team":"soldiers"},
//              "scene":{
//                  "tiles":[{"at":[0,0,0],"terrain":"grass","height":0,"up":0,"rise":0,"in_view":true}],
//                  "obstacles":[],"links":[],"buildings":[],
//                  "units":[{"id":1,"name":"Unit 1","team":"soldiers","at":[0,0,0],"height":0,"hp":5,"full_hp":5,
//                      "is_dead":false,"overwatch":false,"cover":[0,0,0,0]}],
//                  "markers":[]},
//              "notices":[]}}
//
// changes: Say what happened after the first `known` events, one event after the other, and what each of them changes in the
// scene. Ask for this after an `order`, with the `known` from before the order. So an animation can come between two of
// them.
//
//   event     The same as in the answer to the order
//   text      What to tell the player, or null when there is nothing worth telling. Part 6 lists the events without one.
//   where     Where on the map it happens, as a list of positions, so that a camera can go there. There are never more than two.
//             With two, somebody did something to somebody else or to a tile, and the first one is where whoever did it is.
//             With one, that is the place to look at. When the team does not see who fired a shot, the first of the two is the
//             tile from which the shot came. When it does not see who threw a grenade, there is only the tile where it went
//             off. The list is empty for `team_briefed`, `turn_started`, `order_given`, `sight_changed` and `battle_ended`.
//             A shot from (2, 1) at somebody on (7, 1) has [[2,1,0],[7,1,0]].
//   turn      Whose turn it is after this event
//   changed   The things that are new or different now. They look the same as in a scene, and each is there as a whole.
//   gone      What to take away: the `at` of a tile, the `number` of a link or a building, the `id` of an obstacle or a unit,
//             and the `unit` of a marker
//
// Request: {"changes":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94","team":"soldiers","known":1}}
// Answer:  {"answer":{"changes":[
//              {"event":{"type":"turn_started","turn":1,"side":"soldiers"},
//                  "text":"Turn 1 of the soldiers begins.",
//                  "where":[],
//                  "turn":{"number":1,"team":"soldiers"},
//                  "changed":{"tiles":[],"obstacles":[],"links":[],"buildings":[],"units":[],"markers":[]},
//                  "gone":{"tiles":[],"obstacles":[],"links":[],"buildings":[],"units":[],"markers":[]}}],
//              "notices":[]}}
//
// click: Say which order a click of the player means. This gives no order. `unit` is the one that the player commands now.
// `on` is what they clicked: {"tile":[x,y,level]}, {"unit":ID} or {"obstacle":ID}. `throwing` is whether they want to throw a
// grenade, for which your game has a button. Send `order` as it is, or do nothing when it is null. Part 6 says more.
//
// Request: {"click":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94","team":"soldiers","unit":1,"on":{"unit":2},
//              "throwing":false}}
// Answer:  {"answer":{"order":{"type":"shoot","unit":1,"target":2},"notices":[]}}
//
// close: Close the open battle. Its save stays. When it could not be saved, this is a problem of the kind `unsaved`,
// and the battle is still open.
//
// Request: {"close":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94"}}
// Answer:  {"answer":null}
//
// close_without_saving: Close the open battle although it could not be saved. Everything since its last save is lost. You
// MUST NOT send this before the player has agreed. Part 5 says when it is needed. When the battle is saved, this is a
// problem of the kind `mistake`.
//
// Request: {"close_without_saving":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94"}}
// Answer:  {"answer":null}
//
// saves: List every save, the newest first. This is quick, because it reads only the start of each file. So a save in the
// list can still be damaged. `saved_at` is in milliseconds since the start of 1970, in UTC. `winner` is a team, or null
// when nobody has won. For a save that cannot be loaded, `problem` says why, and `label` can be null.
//
// Request: {"saves":{}}
// Answer:  {"answer":[{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94",
//              "label":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94","turn":1,"is_over":false,"winner":null,
//                  "saved_at":1798221973007},
//              "problem":null}]}
//
// check: Find out whether a save can be loaded. This takes as long as loading it, and changes nothing. `orders` is how
// many orders it has. `log` says whether the log beside it belongs to it: `yes`, `no` or `cannot_tell`.
//
// Request: {"check":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94"}}
// Answer:  {"answer":{"label":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94","turn":1,"is_over":false,"winner":null,
//                  "saved_at":1798221973007},
//              "orders":0,"log":"yes"}}
//
// ---------------------------------------------------------------------------------------------------------
// 4. EVERY ORDER, WITH AN EXAMPLE
//
// `unit` is the ID of the unit that does it. `choices` in the last answer has everything that is allowed now, so your
// program does not have to know the rules.
//
// Walk. `path` has every tile on the way, without the one where the unit stands now. To get it from `choices`, start with
// the step whose `to` is the goal, go on with the step whose `to` is its `before`, and so on until where the unit stands.
//
// Order: {"type":"move","unit":1,"path":[[1,0,0],[2,0,0]]}
//
// Shoot at an enemy, throw the next grenade, or fire at the first enemy who moves in view.
//
// Order: {"type":"shoot","unit":1,"target":2}
// Order: {"type":"throw_grenade","unit":1,"at":[6,0,0]}
// Order: {"type":"overwatch","unit":1}
//
// Fill the weapon, and open or close a door. `door` is the ID of the door.
//
// Order: {"type":"reload","unit":1}
// Order: {"type":"use_door","unit":1,"door":3}
//
// End the turn of the whole team.
//
// Order: {"type":"end_turn"}
//
// ---------------------------------------------------------------------------------------------------------
// 5. WHAT CAN GO WRONG
//
// Problem: {"problem":{"kind":"not_open","message":"This battle is not open. Load it first.","detail":null}}
//
//   kind      What your program can decide by. See below.
//   message   What to tell the player, in whole sentences.
//   detail    What whoever writes the game wants to know, or null. Write it into the log of your game, and do not show it
//             to the player.
//
// The kinds:
//
//   refused           The rules do not allow this order now. Nothing has changed.
//   not_open          This is not the open battle. Load it first.
//   unsaved           The open battle could not be saved, so what you asked for would lose a part of it. Nothing has changed.
//                     Ask the player. If it is fine, send `close_without_saving`, and then do the same again.
//   missing           There is no such save, or it has fewer orders than you asked for.
//   disk              The save or the folder cannot be read.
//   file              The save is damaged, or somebody changed it.
//   format            Another version of the game made the save.
//   setup             No battle can start from what is in the save, although the file is as it was. That is a mistake in Xpired.
//   replay            The rules do not allow one of the orders in the save. That is a mistake in Xpired too.
//   replay_checksum   Played again, the battle did not go as it did the first time. That is a mistake in Xpired too.
//   mistake           You asked for something that makes no sense, such as a request that does not exist, a field that is
//                     missing or one too many. `detail` says what it is. A team without a player is a `mistake` too.
//   crash             There is a mistake in Xpired. Your program goes on, and so does she. Nobody can play on in the battle,
//                     because it may be half changed, so it is closed. Its save has everything up to the last time that it
//                     was saved. Offer the player to load it. Sometimes, only starting or loading another battle failed, and
//                     the old one is still open. An `update` for it shows which of the two it is: it works, or it says
//                     `not_open`.
//
// When something cannot be saved, that is no problem in this sense, because the battle can go on. It is in `notices`.
//
// Two kinds of crash end your whole program, and nobody can catch them: when there is no memory left, and when the stack of a
// thread is full.
//
// ---------------------------------------------------------------------------------------------------------
// 6. HOW TO DRAW A BATTLE
//
// A SCENE is everything that there is to draw for one team at one moment. Everything in it is true as far as the team knows.
// There are six lists of things, and part 3 has the requests.
//
//   1. After starting or loading, ask for an `update` with `known` 0, and then for the `scene` with the `known` of the
//      answer. Put each thing in its place.
//   2. After each order, ask for the `changes` with the `known` from before the order. For one change after the other: take away
//      what is `gone`, put everything in its place that is `changed`, and show the `text`. A thing in `changed` takes the
//      place of the one with the same key, if there is one.
//
// So your game needs one function for each kind of thing that puts it in its place, and one that takes it away. What it has
// to remember is only what it shows, by its key. The library remembers nothing about that, so you can ask for any moment
// again. A `known` that is higher than the number of events so far is a problem of the kind `mistake`.
//
// HEIGHTS are whole numbers, on which a storey of a building is 8 high, a low wall 4, and eyes are 6 above the ground. How long
// a tile is in the same measure is up to your game.
//
// Each kind of thing, with an example. The key of each comes first.
//
// A tile, which is the ground or a floor. On a slope, `height` is that of the low side, and the opposite side is `rise`
// higher. `up` is that high side: 0 is north, 1 east, 2 south and 3 west. It means nothing when `rise` is 0. `in_view` says
// whether the team sees the tile now. Everybody knows the whole map, so all tiles are there from the start.
//
// Tile: {"at":[4,5,1],"terrain":"grass","height":8,"up":0,"rise":0,"in_view":false}
//
// An obstacle, such as a wall, a door, a crate or rubble. It stands either on an `edge` or on `tiles`, and the other one is null
// or empty. An edge is [x, y, level, axis]. With the axis 0 it is the west side of that tile, and with 1 the north side. It
// reaches from `foot` up to `top`. When the two are the same, people see through it, as with a wire fence, and how high it
// looks is up to your game. `is_open` and `swings_into`, the tile that it moves through, are null for everything but a door.
// The `top` of an open door is that of the closed one.
//
// `in_view` says whether to draw it as something in view. It is true when the team sees one of the two tiles beside its `edge`,
// or one of its `tiles` or of those that share an edge with them. When there is none of these tiles, the next level below that
// has one counts. That is so for a wall of an upper floor beside the hole above some stairs, which looks the same as the wall
// below it then. Without any tile below it either, it is false. This is no rule, and only about drawing: everybody knows every
// obstacle from the start, and learns of everything that breaks, in view or not.
//
// Obstacle: {"id":3,"kind":"wall","hp":6,"foot":0,"top":8,"edge":[6,4,0,0],"tiles":[],"is_open":null,"swings_into":null,
//              "in_view":false}
// Obstacle: {"id":8,"kind":"crate","hp":6,"foot":0,"top":4,"edge":null,"tiles":[[8,8,0]],"is_open":null,"swings_into":null,
//              "in_view":true}
// Obstacle: {"id":9,"kind":"door","hp":6,"foot":0,"top":8,"edge":[9,9,0,1],"tiles":[],"is_open":false,"swings_into":[9,9,0],
//              "in_view":true}
//
// A link, which is a ladder or stairs. `height` is the height of the tile at that end. `in_view` is true when the team sees the
// tile at one of its two ends. That too is only about drawing.
//
// Link: {"number":0,"kind":"ladder","a":{"at":[4,6,0],"height":0},"b":{"at":[4,5,1],"height":8},"in_view":false}
//
// A building. Its walls and floors are in the lists above, so there is nothing to draw but a warning: when
// `falls_after_turn_of` is not null, it is about to collapse, and falls when a turn of that team ends. Everybody on one of
// its `tiles` dies then.
//
// Building: {"number":0,"name":"Hut",
//              "tiles":[[4,4,0],[4,5,0],[5,4,0],[5,5,0],[4,4,1],[4,5,1],[5,4,1],[5,5,1]],"falls_after_turn_of":"aliens"}
//
// A unit: everybody on the team, the enemies in view, and the dead whom the team knows of. `height` is that of its feet.
// When a floor falls, a body on it comes down to the next tile below.
//
// `cover` is what the cover on each side of the tile takes off the chance to hit that unit, in percent: north, east, south and
// west, in this order, and 0 where there is none. A `step` in part 3 has the same four numbers. They change without a step of
// the unit too, for example when somebody opens a door beside it or a crate breaks, and then the unit is in `changed`. The dead
// have four zeros.
//
// Unit: {"id":1,"name":"Unit 1","team":"soldiers","at":[0,4,0],"height":0,"hp":5,"full_hp":5,"is_dead":false,"overwatch":false,
//              "cover":[0,0,0,0]}
//
// A marker, which is where the team last saw an enemy who is out of view now. `unit` is the ID of the enemy. The enemy may be
// somewhere else by now, or dead. Somebody whom nobody saw gets no marker, not even after a shot.
//
// A SHOT OUT OF THE DARK. When the team does not see who fires, `unit` of `shot_fired` is 0. Then `start` is not where the
// shooter is, but the last tile out of view on the way of the shot, right before the shot comes into view. So draw it from there
// to `end`: the player sees from which direction it comes, and not from how far away. `chance`, `cover`, `flanked` and `roll`
// are null then, because they could give that away. The event `unit_revealed` follows, and `at` in it is the same tile. After a
// blocked door, `unit_revealed` has the tile where somebody really is.
//
// Event: {"type":"shot_fired","unit":0,"target":1,"start":[4,0,0],"end":[0,0,0],"reaction":false,"chance":null,"cover":null,
//              "flanked":null,"roll":null,"result":"miss"}
//
// Marker: {"unit":10,"name":"Unit 10","team":"aliens","at":[5,5,0],"height":0}
//
// EVENTS WITHOUT A TEXT. All others have one, in whole sentences.
//
//   unit_moved         The player sees it. An order to move has a text of its own.
//   sight_changed      The player sees it.
//   unit_revealed      The shot or the blocked door right before it says it.
//   order_given        Only an order to move has a text. For all others, the next event says it.
//   obstacle_damaged   Only when the obstacle is still there
//
// WHAT A CLICK MEANS
//
//   On a tile              Walk there, or shoot at the enemy who is in view on it
//   On a unit              Shoot at it
//   On an obstacle         Open or close it, if it is a door beside the unit
//   With `throwing`        Throw the next grenade at that tile, or at the tile of that unit. For something that stands on
//                          tiles, such as a crate, it is the first of them that is in `throws`. A wall or a door means nothing here.
//
// `order` is null when a click means nothing: the unit cannot do that now, it is not the turn of the team, or the thing is
// not there any more. Then your game does nothing, or shows that it is not possible. A click on a unit of the team itself is null
// too. Usually that is how a player chooses whom to command, and only your game knows who that is, so look at that first. For a
// click on a marker, ask with its tile.
//
// Overwatch, a reload and the end of the turn need no click on the map. Give them buttons, and send the orders of part 4.

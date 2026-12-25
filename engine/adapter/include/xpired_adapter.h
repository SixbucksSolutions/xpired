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

extern "C" {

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
char *xpired_new(const char *folder, const char *build, XpiredAdapter **adapter);

// Ask her for something, and wait until it is done.
//
//   adapter   From `xpired_new`.
//   request   One of the requests in part 3, in JSON.
//
// Returns {"answer":...} when it worked, and {"problem":...} when it did not. Part 3 has the answers, and part 5
// the problems. This is never a null pointer. You MUST give the text back with `xpired_free_text`.
char *xpired_ask(const XpiredAdapter *adapter, const char *request);

// Give back a text that you got from `xpired_new` or `xpired_ask`. A null pointer is fine, and does nothing.
void xpired_free_text(char *text);

// Give back an Adapter. No other thread may be using it. A null pointer is fine, and does nothing.
//
// This does not say whether the open battle was saved. So ask for `close` first, which does.
void xpired_free(XpiredAdapter *adapter);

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
//               and mostly empty. Each text comes only once, so you have to show it.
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

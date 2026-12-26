# Glossary

The words that mean something special in Xpired, or that you need before our other documents make sense. Everything else you can
look up elsewhere.

You do not have to learn these. Read [The basics](#the-basics) once, which takes three minutes, and come back when a word stops you.

**When you write, these words are fixed.** Use them in the sense that they have here, and no other word for the same thing. Whoever needs
a new one adds it here first. [AGENTS.md](../AGENTS.md#names) has the rule.

## The basics

### Unit

One soldier or one alien.

### Team

Everybody who fights together. Today there are two, the soldiers and the aliens. Later there can be more, such as animals.

Say team, and not side. Python, the viewer, saves and recordings still say `side`, which is older. A tile or a wall has sides, and that is fine.

### Order

What somebody tells a unit to do, such as "unit 4, shoot at unit 6". The player gives orders, and so do bots.

### Event

One thing that happened: a step, a shot, a wall that breaks, a unit that dies. One order can lead to many events. Everything that a
battle tells to anybody is a list of events.

### Setup

How a battle starts: the map, the units, the rules and the seed.

### Seed

One whole number that all randomness in a battle comes from. The map and every roll of the dice follow from it. So the same seed and
the same orders always give the same battle. The game keeps it in the sim engine and in the save, and tells it to nobody.
[ADR0008](adr/0008-secret-seeds-and-chacha20.md) says what somebody could do with it.

### Campaign

Several battles that belong together and are played one after the other. There is none in Xpired yet, only single battles.

### Sim engine

The code that knows the rules and decides what happens. "Sim" is short for simulation. We have two, one in Python and one in Rust. We
never say only "engine", because in game development that means something like Unreal or Unity.

### SimMediator

The part between the sim engine and everybody who wants something from it. We call her "she". She runs the turns, saves, loads, and tells
each team only what it knows. She has a slot for one battle, and that is the only one that can be played. In
[`engine/mediator`](../engine/mediator).

### Bot

The part of the program that commands a team when no person does.

### UI subsystem

What the player sees and clicks. UI is short for user interface. For now, it is a page in the browser, which we also call the
**viewer**. Unreal Engine 5 will take its place.

### Adapter

A translator between a UI subsystem and the `SimMediator`, when the two are written in different languages. It decides nothing. It takes text
in JSON, calls the right function, and gives the answer back as text. There is one for each kind of UI subsystem:

- **For Unreal Engine 5,** it is a library that the game calls directly, like any other function in C++. It is in
  [`engine/adapter`](../engine/adapter), and [this](architecture.md#how-a-program-in-c-calls-her) is how to use it.
- **For the browser,** the text comes over the network. That is [`server.py`](../src/xpired/server.py), and it calls `games.py`, because the
  browser game does not use the `SimMediator` yet.

## In a battle

### Overwatch

A unit waits, and fires once at the next enemy who moves and whom it could shoot at. The name comes from the military and is common in games of this
kind. Say "a shot on overwatch", and not "a reaction".

### Cover

What stands between a unit and whoever shoots at it, and makes it harder to hit. Low cover is a hedge or a hay bale, and high cover is a wall or a crate.
It helps only against shots from its own side. See [the rules](rules.md#cover).

### Flanked

Without at least low cover against the one who shoots, mostly because that one stands at the side or behind. A hit is much more likely to
be a critical one then, which does more damage.

### Lean

To look and shoot around a corner without leaving the tile. See [the rules](rules.md#leaning).

### Sense, see, learn, know and remember

Five words that are close, and not the same:

- A team **senses** something when one of its units notices it, in whatever way.
- To **see** is one way to sense: one of its units has the tile or the enemy in view right now.
- What a team senses, it **learns**. It gets an event about it, which can say less than what really happened.
- What a team has learned, it **knows**, until it learns something else. Everybody knows the map from the start.
- What it knows and does not sense any more, it **remembers**, such as the tile where an enemy was last.

*Example: an alien fires out of the dark. No soldier sees it, but everybody notices a shot. So the soldiers sense it, and learn on which
tile it came into their view. They know that now, although they have seen nobody. They remember it until they see that tile without the alien.*

### Fog of War

Everything that a team does not sense. What happens in there did not happen, as far as that team is concerned. In the code, `FogOfWar` holds what
a team sees, and when a tile went out of view.

### Scene

Everything that there is to draw for one team at one moment: tiles, obstacles, links, buildings, units and markers, each with where it
is and how high. A piece of Rust in [`engine/scene`](../engine/scene) works it out from the events that the team has learned, so that Unreal
only has to draw. A scene in Unreal is something else: everything that is in its world.

### Marker

A sign on the tile where a team last saw an enemy who is out of view now. The enemy may have left since, or be dead. The marker goes
when the team sees that tile again, when it sees the enemy somewhere else, when it sees the enemy die, or when the building with that tile collapses.

A marker is only for an enemy whom the team has seen. When somebody fires out of the dark, the team learns only
[where the shot came into its view](rules.md#a-shot-from-out-of-view). When somebody holds a door, it learns on which tile they are. It knows
this until it sees the tile. But it does not learn who it was, and there is no marker. A UI subsystem can let that tile
flash for a moment.

### Look

When a unit works out what it sees. That happens after every step, and takes most of the time in a battle.

### Line of sight

A straight line between the eyes of two units. If nothing is in its way, they see each other. We also say that a line is **open** or
**clear**.

## On the map

### Position

X, Y and level of a tile, written (4, 5, 0), or (4, 5) on the ground. X grows to the east and Y to the south, so north is where Y is
smaller.

### Edge

The side that two tiles share. Walls, fences and doors stand on edges, and not on tiles.

### Level

Which surface a tile belongs to: 0 for the ground, 1 for the floor above it, and so on. It does not say how high that is. A hill on level
0 can be higher than a roof on level 1.

### Height

How high something is, on one scale for everything. A storey of a building is 8, a low wall 4, and eyes are 6 above the ground.

### Obstacle

Anything in the way: a wall on an edge, a crate on a tile, a truck on several.

### Link

A ladder or stairs.

### Building

A house or anything else that can collapse, with the tiles, obstacles and links that belong to it. Say building, and not structure. In the
code and in saves, what the map says about one is still called `Structure`, which is older.

### Support

An obstacle that carries a building. When more than half of them are gone, the building collapses.

### Place

A drawing made by hand of something that can be on a map, such as a farmhouse or a harbor. The map generator puts a few of them onto land
that it makes up. In [`src/xpired/places`](../src/xpired/places).

### Theme

A kind of map, such as a farm or a Greek island village. It says which places can be on it, and what the land looks like.

## What is kept

### Save

The setup and all orders of a battle, in a file. Loading it plays the orders again. See
[what a save holds](architecture.md#what-a-save-holds).

### Candidate

A battle that is about to start, or one from a save that is being loaded, before anybody can play it. When something is wrong with it, it
is gone, and nothing has changed. When it is fine, it becomes the open battle of the [`SimMediator`](#simmediator).

### Recording

A file with all events of a battle. The browser game uses these as its saves.

### Replay

To play a battle again from its setup and its orders. It MUST come out the same.

### Log

A file beside each save, for finding out later what went wrong. No battle needs it to load.

### FORMAT

The version of the layout of a file. There are two numbers with this name, one for recordings and one for saves. See
[ADR0006](adr/0006-old-saves-keep-working.md#three-numbers-that-go-up).

### Checksum

A short number worked out from a long text. When a single letter of the text changes, the checksum comes out completely different. So one
can tell later whether a file is still the same.

### Fingerprint

The checksum of many battles together. When two computers get the same one, all of these battles went the same on both.

## In our documents

### ADR

Short for architecture decision record. [One of our big decisions](adr/README.md), written down with the reasons.

### Witness

What we call the sim engine in Python. Like a witness in a trial, it says independently what happened. It plays the same battles as the one
in Rust, and when they do not agree, something is wrong. See [ADR0003](adr/0003-python-engine-as-witness.md).

### Written test

A test that somebody wrote for one rule, by hand. The others compare the two sim engines in thousands of battles that nobody wrote.

### Slice

One thin, level layer of the map, packed into a single large number. That is how Python works out quickly who sees whom. See
[ADR0005](adr/0005-sight-with-real-heights.md).

### Dry hole

An idea that we tried, and that led nowhere. The word is from drilling for oil. See [the list](speed.md#dry-holes).

### OBE

Short for "overcome by events". Something that does not matter any more because the situation has changed, and not because it was done or
given up.

## How we work

### Card

A piece of work on our board. A number such as #0074 is a card. The board is called Xpired, in the program localswim. If you work with us and
cannot open it, ask Terry.

### Sprint

A stretch of work that we plan together, and finish before we plan the next one.

### Ceremony

What we do after every sprint, before we plan the next one: play what was built, read it, talk about it, and clean up.
[AGENTS.md](../AGENTS.md#after-every-sprint) has the steps.

### Terry

Started Xpired, leads it, and has the last word.

### Agent

An AI that works on the code, mostly Claude. Agents wrote most of what you see here.

### Architect

Whoever plans the work, reads every change and merges it. Usually that is an agent.

### Keeper

The agent on Terry's laptop that looks after the computers in the cloud on which the others work.

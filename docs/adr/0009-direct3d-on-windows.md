# ADR0009 · Draw with Direct3D 12 on Windows

**Accepted · 2026-12-25**

Unreal Engine 5 can talk to a graphics card in more than one way. This says which one we use, so that nobody has to think it
through again.

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

A game does not talk to the driver of a graphics card directly. In between is a **graphics API**, which is a set of functions for
drawing. **Direct3D** is the one from Microsoft, and works on Windows. **Vulkan** is an open standard, and works on Linux too. Vulkan is known
to be harder to use, and to give experts more control and more speed.

Unreal lets us choose between them on Windows
([its documentation](https://dev.epicgames.com/documentation/en-us/unreal-engine/windows-settings-in-the-unreal-engine-project-settings)).
Should we take Vulkan?

## Decision

**On Windows, the game draws with Direct3D 12.** That is the line `DefaultGraphicsRHI` in
[`DefaultEngine.ini`](../../unreal/Config/DefaultEngine.ini). We SHOULD NOT spend time on comparing the two, until something under
[When to reopen](#when-to-reopen) has happened.

Terry, December 25, 2026: "D3D has been litigated, trust me bro."

## Why

- **We would not get the control.** All code that calls Direct3D or Vulkan is Epic's, and we write none of it. We only tell Unreal what to
  draw. So Vulkan would be a switch between two things that Epic has written, and not a tool in our hands.
- **There is nothing to win today.** On the laptop, which has a weak graphics card, one picture takes about 7 milliseconds. The monitor
  shows 120 pictures in a second, so it takes a new one only every 8 milliseconds.
- **A second way to draw is a second thing to test.** Every picture and every speed that we check would have to be checked with both.

**Why is this not like ChaCha20?** There, we also took the more demanding way ([ADR0008](0008-secret-seeds-and-chacha20.md)). But that code is ours,
and it gives us something that we need: nobody can work out the seed. Here, the code belongs to somebody else, and it would give us nothing that
we need.

**What speaks against it:** we have not measured it. It is possible that Vulkan is faster for our game. We decided that even then, it would not be
worth it now.

## When to reopen

- A profile shows that pictures come too slowly, and that they wait for the graphics API or the driver. We make a profile after every
  sprint ([the ceremonies](../../AGENTS.md#after-every-sprint)).
- We want the game to run on Linux, where there is no Direct3D of its own.
- Epic stops supporting Direct3D 12, or recommends another one for Windows.

Then play the same battles with both on the same computer, before anybody decides.

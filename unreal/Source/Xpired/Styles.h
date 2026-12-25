#pragma once

#include "CoreMinimal.h"
#include "Shapes.h"

/**
 * Colors as in a web page: 0xRRGGBB. docs/colors.md says why they are these, and test_unreal.py compares them.
 * They come out on the screen exactly as they are here, because nothing in the game has a light.
 */
namespace Colors
{
// Grounds, which are dark or bright, and never in between
constexpr uint32 Grass = 0x074403;
constexpr uint32 Crops = 0x393f00;
constexpr uint32 Water = 0x00336b;
constexpr uint32 Street = 0x282b2f;
constexpr uint32 Pavement = 0x383c3f;
constexpr uint32 Dirt = 0x47290e;
constexpr uint32 Floor = 0x4b381c;
constexpr uint32 Roof = 0x541911;
constexpr uint32 Sand = 0xb79d65;
constexpr uint32 Snow = 0xaeb6bc;

// What stands on them
constexpr uint32 Wall = 0xb6b1a7;
constexpr uint32 Stone = 0x989ca0;
constexpr uint32 Metal = 0x8eaec2;
constexpr uint32 Wood = 0xc59061;
constexpr uint32 Door = 0xe08256;
constexpr uint32 Glass = 0x90d3df;
constexpr uint32 Bush = 0x5fb45b;

// Who fights, and what the player has to find
constexpr uint32 Soldier = 0xa9d5fb;
constexpr uint32 Alien = 0x31fdac;
constexpr uint32 Warning = 0xfecf3f;
constexpr uint32 Text = 0xf9f9f9;
/** Around every figure, along every edge and behind every text */
constexpr uint32 Outline = 0x080a0e;

/** How bright a color is, as WCAG measures it, from 0 for black to 1 for white. */
double Luminance(uint32 Color);
/** The same tint with another luminance. */
uint32 WithLuminance(uint32 Color, double Luminance);
/** How a ground and a thing look out of view. The dark grounds stay dark, and the bright ones become dark. */
uint32 GroundOutOfView(uint32 Color);
uint32 ThingOutOfView(uint32 Color);
}

/** How one kind of tile or obstacle looks. */
struct FStyle
{
	uint32 Color;
	EShape Shape = EShape::Box;
	/** How much of the width of its tile it fills. */
	float Width = 0.8f;
	/** Whether there is a frame without anything in it above the part that blocks sight, as in a window. */
	bool bHasOpening = false;
	/** Whether it is nothing but a frame, because one sees through all of it. */
	bool bIsFrame = false;
};

/** Return the style of an obstacle or a tile by its name, such as "crate" or "grass". */
const FStyle& StyleOf(const FString& Name);

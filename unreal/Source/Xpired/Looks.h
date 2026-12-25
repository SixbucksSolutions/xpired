#pragma once

#include "CoreMinimal.h"

/** The basic shapes that come with Unreal. */
enum class EShape : uint8
{
	Box,
	Cylinder,
	Cone,
	Sphere,
};

/** How one kind of tile or obstacle looks. */
struct FLook
{
	/** As in a web page: 0xRRGGBB. */
	uint32 Color;
	EShape Shape = EShape::Box;
	/** How much of the width of its tile it fills. */
	float Width = 0.8f;
	/** Whether there is a frame without anything in it above the part that blocks sight, as in a window. */
	bool bHasOpening = false;
	/** Whether it is nothing but a frame, because one sees through all of it. */
	bool bIsFrame = false;
};

/** Return the look of an obstacle or a tile by its name, such as "crate" or "grass". */
const FLook& LookOf(const FString& Name);

/** For everything that is not on the map itself. No obstacle and no tile may come near the two teams. */
namespace Colors
{
constexpr uint32 Soldiers = 0x1f8bff;
constexpr uint32 Aliens = 0xff1fc7;
constexpr uint32 Chosen = 0xffe81f;
constexpr uint32 Overwatch = 0xffffff;
constexpr uint32 Collapse = 0xff2a12;
constexpr uint32 Ladder = 0xe0b45c;
}

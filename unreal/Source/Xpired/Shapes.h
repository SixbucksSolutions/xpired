#pragma once

#include "CoreMinimal.h"

class UStaticMesh;

enum class EShape : uint8
{
	Box,
	/** A box whose top goes up to one side. */
	Wedge,
	Cylinder,
	Cone,
	Ball,
	/** Only a flat strip along the four edges, with a dark line on both sides. It can rise like a wedge. Nobody can click it. */
	Frame,
	/** The same strip along a circle. */
	Ring,
};

/** What the faces of a shape are painted with. Each has a slot for a material of its own. */
enum class EFace : uint8
{
	Top,
	/** Sides that look to the east or west */
	EastWest,
	NorthSouth,
	/** The dark lines along the edges */
	Line,
	Count,
};

/** Everything that makes one mesh another than the next, in whole millimeters. */
struct FShapeSize
{
	EShape Shape = EShape::Box;
	FIntVector Size = FIntVector::ZeroValue;
	int32 LineWidth = 0;
	/** Of a wedge, a frame or a ring: how much higher its high side is, and which side that is, from 0 for north to 3 for west. */
	int32 Rise = 0;
	int32 Up = 0;

	bool operator==(const FShapeSize&) const = default;
	friend uint32 GetTypeHash(const FShapeSize& Of)
	{
		return HashCombine(GetTypeHash(Of.Size),
			GetTypeHash(FIntVector4(static_cast<int32>(Of.Shape), Of.LineWidth, Of.Rise, Of.Up)));
	}
};

/**
 * Build a mesh with its middle at zero. The size is in the mesh, and not in the scale of whoever uses it, so that the
 * lines along the edges are equally wide everywhere.
 */
UStaticMesh* BuildShape(const FShapeSize& Of, UObject* Owner);

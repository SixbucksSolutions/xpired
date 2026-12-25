#include "Shapes.h"

#include "Engine/StaticMesh.h"
#include "MeshDescription.h"
#include "PhysicsEngine/BodySetup.h"
#include "StaticMeshAttributes.h"

namespace
{
/** How many flat sides a round shape has. */
constexpr int32 Around = 16;
/** From the bottom of a ball to its top */
constexpr int32 Rows = 8;

class FBuilder
{
public:
	explicit FBuilder(double InLineWidth) : LineWidth(InLineWidth), Attributes(Mesh)
	{
		Attributes.Register();
		for (int32 Face = 0; Face < static_cast<int32>(EFace::Count); Face++)
		{
			const FPolygonGroupID Group = Mesh.CreatePolygonGroup();
			Attributes.GetPolygonGroupMaterialSlotNames()[Group] = NameOf(Face);
			Groups.Add(Group);
		}
	}

	static FName NameOf(int32 Face) { return FName(TEXT("Face"), Face + 1); }

	/** Add a flat face with corners in order around it. `Out` points away from the shape. */
	void AddFace(const TArray<FVector>& Corners, const FVector& Out, bool bHasLines)
	{
		AllCorners.Append(Corners);
		const EFace Paint = Out.Z > 0.5 ? EFace::Top : FMath::Abs(Out.X) > FMath::Abs(Out.Y) ? EFace::EastWest : EFace::NorthSouth;
		if (!bHasLines || LineWidth <= 0.0)
		{
			Fill(Corners, Out, Paint);
			return;
		}
		double Shortest = UE_DOUBLE_BIG_NUMBER;
		for (int32 At = 0; At < Corners.Num(); At++)
		{
			Shortest = FMath::Min(Shortest, FVector::Distance(Corners[At], Corners[(At + 1) % Corners.Num()]));
		}
		// Most of a narrow face still has to be bright.
		const TArray<FVector> Inner = MoveInwards(Corners, Out, FMath::Min(LineWidth, Shortest / 5));
		for (int32 At = 0; At < Corners.Num(); At++)
		{
			const int32 Next = (At + 1) % Corners.Num();
			Fill({Corners[At], Corners[Next], Inner[Next], Inner[At]}, Out, EFace::Line);
		}
		Fill(Inner, Out, Paint);
	}

	FMeshDescription Mesh;
	TArray<FVector> AllCorners;

private:
	/** Return the corners of the same face without a strip along each of its edges. */
	TArray<FVector> MoveInwards(const TArray<FVector>& Corners, const FVector& Out, double Width) const
	{
		FVector Middle = FVector::ZeroVector;
		for (const FVector& Corner : Corners)
		{
			Middle += Corner / Corners.Num();
		}
		const auto Inwards = [&](int32 At)
		{
			const FVector Edge = Corners[(At + 1) % Corners.Num()] - Corners[At];
			const FVector Side = (Out ^ Edge).GetSafeNormal();
			return ((Middle - Corners[At]) | Side) > 0.0 ? Side : -Side;
		};
		TArray<FVector> Result;
		for (int32 At = 0; At < Corners.Num(); At++)
		{
			const FVector One = Inwards((At + Corners.Num() - 1) % Corners.Num());
			const FVector Other = Inwards(At);
			// This point has the same distance from both edges that meet in the corner.
			Result.Add(Corners[At] + (One + Other) * Width / (1.0 + (One | Other)));
		}
		return Result;
	}

	void Fill(const TArray<FVector>& Corners, const FVector& Out, EFace Paint)
	{
		TArray<FVertexInstanceID> Points;
		for (const FVector& Corner : Corners)
		{
			const FVertexID Vertex = Mesh.CreateVertex();
			Attributes.GetVertexPositions()[Vertex] = FVector3f(Corner);
			const FVertexInstanceID Point = Mesh.CreateVertexInstance(Vertex);
			Attributes.GetVertexInstanceNormals()[Point] = FVector3f(Out);
			Points.Add(Point);
		}
		// Unreal draws a triangle only for those who see its corners go around clockwise.
		const bool bIsClockwise = (((Corners[1] - Corners[0]) ^ (Corners[2] - Corners[0])) | Out) < 0.0;
		for (int32 At = 2; At < Points.Num(); At++)
		{
			const FVertexInstanceID Triangle[] = {Points[0], Points[bIsClockwise ? At - 1 : At], Points[bIsClockwise ? At : At - 1]};
			Mesh.CreateTriangle(Groups[static_cast<int32>(Paint)], Triangle);
		}
	}

	double LineWidth;
	FStaticMeshAttributes Attributes;
	TArray<FPolygonGroupID> Groups;
};

/** Add a box whose four upper corners can be of different heights. They begin in the northwest and go on clockwise. */
void AddBlock(FBuilder& Builder, const FVector& Half, const double (&Tops)[4])
{
	const FVector2D Corners[] = {{-Half.X, -Half.Y}, {Half.X, -Half.Y}, {Half.X, Half.Y}, {-Half.X, Half.Y}};
	const FVector Outs[] = {{0, -1, 0}, {1, 0, 0}, {0, 1, 0}, {-1, 0, 0}};
	TArray<FVector> Top;
	for (int32 At = 0; At < 4; At++)
	{
		Top.Add(FVector(Corners[At], Tops[At]));
	}
	for (int32 At = 0; At < 4; At++)
	{
		const int32 Next = (At + 1) % 4;
		Builder.AddFace({FVector(Corners[At], -Half.Z), FVector(Corners[Next], -Half.Z), Top[Next], Top[At]}, Outs[At], true);
	}
	Builder.AddFace(Top, ((Top[2] - Top[0]) ^ (Top[3] - Top[1])).GetSafeNormal(), true);
}

/** Add what one gets by turning a line around the Z axis. Its points are a radius and a height, from the bottom to the top. */
void AddRound(FBuilder& Builder, const FVector& Half, const TArray<FVector2D>& Line)
{
	const auto Point = [&](const FVector2D& Of, int32 Side)
	{
		const double Angle = UE_DOUBLE_TWO_PI * Side / Around;
		return FVector(FMath::Cos(Angle) * Of.X * Half.X, FMath::Sin(Angle) * Of.X * Half.Y, Of.Y * Half.Z);
	};
	for (int32 At = 0; At + 1 < Line.Num(); At++)
	{
		const FVector2D& Low = Line[At];
		const FVector2D& High = Line[At + 1];
		for (int32 Side = 0; Side < Around; Side++)
		{
			TArray<FVector> Corners;
			if (Low.X > 0.0)
			{
				Corners.Append({Point(Low, Side), Point(Low, Side + 1)});
			}
			else
			{
				Corners.Add(Point(Low, Side));
			}
			Corners.Add(Point(High, Side + 1));
			if (High.X > 0.0)
			{
				Corners.Add(Point(High, Side));
			}
			const FVector Across = (Corners[1] - Corners[0]) ^ (Corners[2] - Corners[0]);
			const FVector Middle = (Point(Low, Side) + Point(High, Side + 1)) / 2;
			const FVector Out = (Across | FVector(Middle.X, Middle.Y, 0.0)) < 0.0 ? -Across : Across;
			Builder.AddFace(Corners, Out.GetSafeNormal(), false);
		}
	}
	for (const bool bIsTop : {false, true})
	{
		const FVector2D& End = bIsTop ? Line.Last() : Line[0];
		if (End.X > 0.0)
		{
			TArray<FVector> Corners;
			for (int32 Side = 0; Side < Around; Side++)
			{
				Corners.Add(Point(End, Side));
			}
			Builder.AddFace(Corners, bIsTop ? FVector::UpVector : FVector::DownVector, bIsTop);
		}
	}
}
}

UStaticMesh* BuildShape(const FShapeSize& Of, UObject* Owner)
{
	const FVector Half = FVector(Of.Size) / 10.0 / 2.0;
	FBuilder Builder(Of.LineWidth / 10.0);
	switch (Of.Shape)
	{
		case EShape::Box:
			AddBlock(Builder, Half, {Half.Z, Half.Z, Half.Z, Half.Z});
			break;
		case EShape::Wedge:
		{
			double Tops[4];
			for (int32 At = 0; At < 4; At++)
			{
				// The side with the number N lies between the corners N and N + 1.
				const bool bIsHigh = At == Of.Up || At == (Of.Up + 1) % 4;
				Tops[At] = bIsHigh ? Half.Z : Half.Z - Of.Rise / 10.0;
			}
			AddBlock(Builder, Half, Tops);
			break;
		}
		case EShape::Cylinder:
			AddRound(Builder, Half, {{1.0, -1.0}, {1.0, 1.0}});
			break;
		case EShape::Cone:
			AddRound(Builder, Half, {{1.0, -1.0}, {0.0, 1.0}});
			break;
		case EShape::Ball:
		{
			TArray<FVector2D> Line;
			for (int32 Row = 0; Row <= Rows; Row++)
			{
				const double Angle = UE_DOUBLE_PI * Row / Rows;
				Line.Add(FVector2D(Row % Rows == 0 ? 0.0 : FMath::Sin(Angle), -FMath::Cos(Angle)));
			}
			AddRound(Builder, Half, Line);
			break;
		}
	}

	UStaticMesh* Result = NewObject<UStaticMesh>(Owner);
	for (int32 Face = 0; Face < static_cast<int32>(EFace::Count); Face++)
	{
		UMaterialInterface* const None = nullptr;
		FStaticMaterial& Slot = Result->GetStaticMaterials().Add_GetRef(FStaticMaterial(None, FBuilder::NameOf(Face)));
		// How large a picture is on it. We have none, but Unreal wants to know.
		Slot.UVChannelData = FMeshUVChannelInfo(1.0f);
	}
	UStaticMesh::FBuildMeshDescriptionsParams Params;
	Params.bMarkPackageDirty = false;
	Params.bCommitMeshDescription = false;
	// A finished game can only build in this way.
	Params.bFastBuild = true;
	// So that ABattleScene::Describe can read where the corners are.
	Params.bAllowCpuAccess = true;
	Result->BuildFromMeshDescriptions({&Builder.Mesh}, Params);

	// For the clicks: exactly this shape, because all of them are convex.
	FKConvexElem Body;
	Body.VertexData = Builder.AllCorners;
	Body.UpdateElemBox();
	Result->CreateBodySetup();
	UBodySetup* Setup = Result->GetBodySetup();
	Setup->AggGeom.ConvexElems.Add(Body);
	Setup->CollisionTraceFlag = CTF_UseSimpleAsComplex;
	Setup->InvalidatePhysicsData();
	Setup->CreatePhysicsMeshes();
	return Result;
}

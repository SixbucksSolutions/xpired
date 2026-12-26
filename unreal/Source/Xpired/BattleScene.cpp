#include "BattleScene.h"

#include "Engine/CollisionProfile.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Policies/CondensedJsonPrintPolicy.h"
#include "Serialization/JsonWriter.h"
#include "StaticMeshResources.h"
#include "Styles.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
constexpr double FloorThickness = 15.0;
constexpr double WallThickness = 16.0;
constexpr double BarThickness = 10.0;
/** How far the bars around a building go above its highest floor. */
constexpr double HeightAboveRoof = 180.0;
/** Of a frame, compared with its tile. The frames of a blast fit into those of a walk. */
constexpr double WideFrame = 0.88;
constexpr double NarrowFrame = 0.7;
/** Of the ring around the feet of who is chosen, in centimeters. It fits between them and the bars for their cover. */
constexpr double RingWidth = 140.0;
/** The dark lines along all edges. With them, one can count the tiles, and tell a wall from the wall behind it. */
constexpr double EdgeLine = 3.0;
/** A door has a bold frame, for those who cannot tell its color from that of a wall. */
constexpr double DoorLine = 16.0;
/** Of the bars that show cover, in centimeters: from the middle of the tile to them, and how long and thick they are. */
constexpr double ToCover = 82.0;
constexpr double CoverLength = 100.0;
constexpr double CoverThickness = 7.0;
/** How high a bar is for each percent that the cover takes off the chance to hit */
constexpr double CoverHeight = 1.25;
/** What is around a figure. No strong red is bright, so aliens need a line in white to be seen on dark ground. */
constexpr FLine Dark{Colors::Outline, 6.0};
constexpr FLine AroundSoldiers[] = {Dark};
constexpr FLine AroundAliens[] = {{Colors::Text, 7.0}, Dark};
/** A marker consists of nothing but its lines, so the one in the color of the aliens is bold. */
constexpr FLine AroundMarkers[] = {{Colors::Alien, 13.0}, {Colors::Text, 7.0}, Dark};
/** A wall ends just below the top of the floor above it, so that nobody sees it there. */
constexpr double BelowFloor = 6.0;
/** How far down the ground goes, so that nobody looks under a hill. All of it is equally deep, and shares one mesh. */
constexpr double GroundThickness = 900.0;
/** How high a wire fence looks, on the scale of the library. It says only that people see through. */
constexpr int32 FenceHeight = 4;
constexpr int32 Storey = 8;
/**
 * How bright the sides of a box are, in percent of its top. Nothing has a light, so this is what tells them apart. Any
 * darker, and wood would have less than 3 to 1 on some grounds.
 */
constexpr int32 LightFromEast = 88;
constexpr int32 LightFromNorth = 76;

/** Each list of a scene, and the field that is the key in it. */
const TPair<const TCHAR*, const TCHAR*> Lists[] = {
	{TEXT("tiles"), TEXT("at")},
	{TEXT("obstacles"), TEXT("id")},
	{TEXT("links"), TEXT("number")},
	{TEXT("units"), TEXT("id")},
	{TEXT("markers"), TEXT("unit")},
	// Last, because the warning lies on the tiles of the building.
	{TEXT("buildings"), TEXT("number")},
};

TArray<int32> Numbers(const TArray<TSharedPtr<FJsonValue>>& Values)
{
	TArray<int32> Result;
	for (const TSharedPtr<FJsonValue>& Value : Values)
	{
		Result.Add(static_cast<int32>(Value->AsNumber()));
	}
	return Result;
}

/** The same text for the same key, whether it is a number or a tile. It is JSON, so a click can send it back. */
FString KeyText(const FJsonValue& Key)
{
	if (Key.Type != EJson::Array)
	{
		return FString::FromInt(static_cast<int32>(Key.AsNumber()));
	}
	return TEXT("[") + FString::JoinBy(Numbers(Key.AsArray()), TEXT(","), &FString::FromInt) + TEXT("]");
}

/** The middle of a tile, at a height on the scale of the library. */
FVector MiddleOf(const TArray<int32>& At, double Height)
{
	constexpr double Tile = ABattleScene::TileLength;
	return {(At[0] + 0.5) * Tile, (At[1] + 0.5) * Tile, Height * ABattleScene::Step};
}

FVector MiddleOf(const FJsonObject& Thing)
{
	return MiddleOf(Numbers(Thing.GetArrayField(TEXT("at"))), Thing.GetNumberField(TEXT("height")));
}

uint32 TeamColor(const FJsonObject& Thing)
{
	return Thing.GetStringField(TEXT("team")) == TEXT("soldiers") ? Colors::Soldier : Colors::Alien;
}

/** The color of an obstacle or a link, which can be out of view like a tile. */
uint32 ThingColor(const FJsonObject& Thing, uint32 Color)
{
	bool bIsInView = true;
	Thing.TryGetBoolField(TEXT("in_view"), bIsInView);
	return bIsInView ? Color : Colors::ThingOutOfView(Color);
}

/** Take a thing off the screen. */
void Clear(FThing& Thing)
{
	for (UPiece* Piece : Thing.Pieces)
	{
		Piece->DestroyComponent();
	}
	Thing.Pieces.Reset();
}

/** How high the middle of each side of a mesh is on top, from its middle: north, east, south and west. */
TArray<double> SideHeights(const UStaticMesh& Mesh)
{
	const FBox Box = Mesh.GetBoundingBox();
	// Those of the upper corners, from the northwest on clockwise. What is round has no corners.
	double Corners[4] = {Box.Min.Z, Box.Min.Z, Box.Min.Z, Box.Min.Z};
	const FPositionVertexBuffer& Points =
		Mesh.GetRenderData()->LODResources[0].VertexBuffers.PositionVertexBuffer;
	for (uint32 At = 0; At < Points.GetNumVertices(); At++)
	{
		const FVector Point(Points.VertexPosition(At));
		const bool bIsWest = Point.X < Box.Min.X + 0.1;
		const bool bIsNorth = Point.Y < Box.Min.Y + 0.1;
		if ((bIsWest || Point.X > Box.Max.X - 0.1) && (bIsNorth || Point.Y > Box.Max.Y - 0.1))
		{
			const int32 West = bIsNorth ? 0 : 3;
			const int32 East = bIsNorth ? 1 : 2;
			double& Corner = Corners[bIsWest ? West : East];
			Corner = FMath::Max(Corner, Point.Z);
		}
	}
	TArray<double> Result;
	for (int32 Side = 0; Side < 4; Side++)
	{
		Result.Add((Corners[Side] + Corners[(Side + 1) % 4]) / 2);
	}
	return Result;
}
} // namespace

void UPiece::ShowUpTo(int32 HighestLevel)
{
	const bool bIsShown = Level <= HighestLevel;
	SetVisibility(bIsShown);
	SetCollisionEnabled(
		bIsShown && bCanBeClicked ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
}

ABattleScene::ABattleScene()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	// Packaging takes along only what something refers to. A path in a text is no reference, but
	// what a constructor loads in this way is. This is a material of Unreal that shows one color without any light.
#ifndef __clang_analyzer__ // It would follow this far into the headers of Unreal, and report what is there.
	static const ConstructorHelpers::FObjectFinder<UMaterialInterface> Plain(
		TEXT("/Engine/EngineDebugMaterials/LevelColorationUnlitMaterial.LevelColorationUnlitMaterial"));
	Material = Plain.Object;
#endif
}

void ABattleScene::Show(const FJsonObject& Scene)
{
	TArray<FString> Names;
	Clear(Steps);
	Clear(Blast);
	Clear(Effect);
	Things.GetKeys(Names);
	for (const FString& Name : Names)
	{
		TakeAway(Name);
	}
	for (const auto& [List, Key] : Lists)
	{
		for (const TSharedPtr<FJsonValue>& Thing : Scene.GetArrayField(List))
		{
			Put(List, *Thing->AsObject());
		}
	}
	PlaceSigns();
}

void ABattleScene::Change(const FJsonObject& What)
{
	const TSharedPtr<FJsonObject>& Gone = What.GetObjectField(TEXT("gone"));
	const TSharedPtr<FJsonObject>& Changed = What.GetObjectField(TEXT("changed"));
	for (const auto& [List, Key] : Lists)
	{
		for (const TSharedPtr<FJsonValue>& One : Gone->GetArrayField(List))
		{
			TakeAway(FString(List) + TEXT(" ") + KeyText(*One));
		}
	}
	for (const auto& [List, Key] : Lists)
	{
		for (const TSharedPtr<FJsonValue>& Thing : Changed->GetArrayField(List))
		{
			Put(List, *Thing->AsObject());
		}
	}
	PlaceSigns();
}

void ABattleScene::SetHighestLevel(int32 Level)
{
	int32 Top = 0;
	for (const TPair<FString, FThing>& Thing : Things)
	{
		for (const UPiece* Piece : Thing.Value.Pieces)
		{
			Top = FMath::Max(Top, Piece->Level);
		}
	}
	HighestLevel = FMath::Clamp(Level, 0, Top);
	for (const TPair<FString, FThing>& Thing : Things)
	{
		for (UPiece* Piece : Thing.Value.Pieces)
		{
			Piece->ShowUpTo(HighestLevel);
		}
	}
	for (const FThing* Frames : {&Steps, &Blast})
	{
		for (UPiece* Piece : Frames->Pieces)
		{
			Piece->ShowUpTo(HighestLevel);
		}
	}
	PlaceSigns();
}

void ABattleScene::Choose(const FString& Unit)
{
	Chosen = Unit;
	PlaceSigns();
}

void ABattleScene::ShowChoices(const TSharedPtr<FJsonObject>& Choices, bool bIsThrowing)
{
	Clear(Steps);
	for (TPair<FString, FThing>& Thing : Things)
	{
		Thing.Value.Odds.Reset();
	}
	if (!Choices)
	{
		return;
	}
	Current = &Steps;
	CurrentList = TEXT("steps");
	if (bIsThrowing)
	{
		for (const TSharedPtr<FJsonValue>& At : Choices->GetArrayField(TEXT("throws")))
		{
			AddTileFrame(At, WideFrame, Colors::Soldier);
		}
		return;
	}
	for (const TSharedPtr<FJsonValue>& One : Choices->GetArrayField(TEXT("steps")))
	{
		AddTileFrame(One->AsObject()->TryGetField(TEXT("to")), WideFrame, Colors::Soldier);
	}
	for (const TSharedPtr<FJsonValue>& One : Choices->GetArrayField(TEXT("shots")))
	{
		const TSharedPtr<FJsonObject> Shot = One->AsObject();
		if (FThing* Target =
				Things.Find(FString::Printf(TEXT("units %d"), Shot->GetIntegerField(TEXT("target")))))
		{
			const FString Cover =
				Shot->GetBoolField(TEXT("flanked"))
					? FString(TEXT("flanked"))
					: FString::Printf(TEXT("cover takes %d%%"), Shot->GetIntegerField(TEXT("cover")));
			Target->Odds = FString::Printf(TEXT("%d%% to hit, %d%% critical, %s"),
				Shot->GetIntegerField(TEXT("chance")), Shot->GetIntegerField(TEXT("critical")), *Cover);
		}
	}
}

void ABattleScene::AddTileFrame(const TSharedPtr<FJsonValue>& At, double Part, uint32 Color)
{
	if (const FThing* Tile = FindTile(At))
	{
		CurrentKey = KeyText(*At);
		CurrentLevel = Tile->Level;
		// Just above the ground, on which it would flicker
		const FVector Size(TileLength * Part, TileLength * Part, Tile->Rise * Part);
		PaintFaces(
			*Place(EShape::Frame, Size, 0.0, Tile->Place + FVector(0.0, 0.0, 2.0), Size.Z, Tile->Up), Color);
	}
}

void ABattleScene::ShowPreview(const TSharedPtr<FJsonObject>& Preview)
{
	Clear(Blast);
	for (TPair<FString, FThing>& Thing : Things)
	{
		Thing.Value.Odds.Reset();
	}
	if (!Preview)
	{
		return;
	}
	Current = &Blast;
	CurrentList = TEXT("blast");
	for (const TSharedPtr<FJsonValue>& At : Preview->GetArrayField(TEXT("tiles")))
	{
		AddTileFrame(At, NarrowFrame, Colors::Warning);
	}
	for (const TSharedPtr<FJsonValue>& Number : Preview->GetArrayField(TEXT("buildings")))
	{
		CurrentKey = KeyText(*Number);
		if (const FThing* Building = Things.Find(TEXT("buildings ") + CurrentKey))
		{
			AddBars(*Building);
		}
	}
	for (const TSharedPtr<FJsonValue>& Unit : Preview->GetArrayField(TEXT("units")))
	{
		if (FThing* Hurt = Things.Find(TEXT("units ") + KeyText(*Unit)))
		{
			Hurt->Odds = TEXT("would be hurt");
		}
	}
}

FString ABattleScene::NameOf(const TSharedPtr<FJsonValue>& At)
{
	return KeyText(*At);
}

void ABattleScene::AddFlash(const FVector& Middle, double Size)
{
	AddFigure(EShape::Ball, Colors::Warning, Middle, FVector(Size), {Dark});
}

void ABattleScene::ShowEffect(const TSharedPtr<FJsonObject>& Event)
{
	Clear(Effect);
	if (!Event)
	{
		return;
	}
	Current = &Effect;
	CurrentList = TEXT("effects");
	CurrentKey = TEXT("0");
	CurrentLevel = 0;
	bCanBeClicked = false;
	const FString Type = Event->GetStringField(TEXT("type"));
	// Not on the ground, but where people hold a weapon
	const FVector Chest(0.0, 0.0, 120.0);
	if (Type == TEXT("shot_fired"))
	{
		const FThing* From = FindTile(Event->TryGetField(TEXT("start")));
		const FThing* To = FindTile(Event->TryGetField(TEXT("end")));
		if (From && To)
		{
			const FVector Way = To->Place - From->Place;
			const FVector Middle = (From->Place + To->Place) / 2 + Chest;
			// One mesh for all of them, as long as a tile, because only the length differs.
			AddFigure(EShape::Box, Colors::Warning, Middle, FVector(TileLength, 7.0, 7.0), {Dark});
			for (UPiece* Piece : Effect.Pieces)
			{
				Piece->SetRelativeLocationAndRotation(Middle, Way.Rotation());
				Piece->SetRelativeScale3D(FVector(Way.Size() / TileLength, 1.0, 1.0));
			}
			AddFlash(To->Place + Chest, 40.0);
		}
	}
	else if (Type == TEXT("grenade_exploded"))
	{
		for (const TSharedPtr<FJsonValue>& At : Event->GetArrayField(TEXT("tiles")))
		{
			if (const FThing* Tile = FindTile(At))
			{
				AddFlash(Tile->Place + Chest / 2, 90.0);
			}
		}
	}
	else if (Type == TEXT("unit_revealed"))
	{
		if (const FThing* Tile = FindTile(Event->TryGetField(TEXT("at"))))
		{
			AddFlash(Tile->Place + Chest, 70.0);
		}
	}
}

void ABattleScene::PlaceSigns()
{
	Clear(Signs);
	Current = &Signs;
	CurrentLevel = 0;
	bCanBeClicked = false;
	const FThing* Unit = FindUnit(Chosen);
	if (Unit && !Unit->bIsDead)
	{
		CurrentList = TEXT("ring");
		CurrentKey = Chosen;
		// On the ground, which can be a slope, and higher than the frame on a tile
		const FThing* Tile = Things.Find(TEXT("tiles ") + Unit->Tiles[0]);
		const double Rise = Tile ? Tile->Rise * RingWidth / TileLength : 0.0;
		const FVector Size(RingWidth, RingWidth, Rise);
		PaintFaces(
			*Place(EShape::Ring, Size, 0.0, Unit->Place + FVector(0.0, 0.0, 3.0), Rise, Tile ? Tile->Up : 0),
			Colors::Text);
	}
	CurrentList = TEXT("poles");
	for (const TPair<FString, FThing>& Thing : Things)
	{
		if (Thing.Value.bIsDead || Thing.Value.Level <= HighestLevel ||
			!Thing.Key.Split(TEXT("units "), nullptr, &CurrentKey))
		{
			continue;
		}
		const FVector Feet = Thing.Value.Place;
		// The floors in between are hidden, so look for the highest one that is not.
		const TArray<int32> At = {
			FMath::FloorToInt32(Feet.X / TileLength), FMath::FloorToInt32(Feet.Y / TileLength)};
		const FThing* Tile = nullptr;
		for (int32 Level = HighestLevel; Level >= 0 && !Tile; Level--)
		{
			Tile = Things.Find(FString::Printf(TEXT("tiles [%d,%d,%d]"), At[0], At[1], Level));
		}
		if (Tile)
		{
			const double Height = Feet.Z - Tile->Place.Z;
			AddFigure(EShape::Cylinder, Colors::Text, Tile->Place + FVector(0.0, 0.0, Height / 2),
				FVector(8.0, 8.0, Height), {Dark});
		}
	}
}

void ABattleScene::TakeAway(const FString& Name)
{
	if (FThing* Thing = Things.Find(Name))
	{
		Clear(*Thing);
		Things.Remove(Name);
	}
}

void ABattleScene::Put(const FString& List, const FJsonObject& Thing)
{
	for (const auto& [Name, Key] : Lists)
	{
		if (List == Name)
		{
			CurrentKey = KeyText(*Thing.TryGetField(Key));
		}
	}
	CurrentList = List;
	CurrentLevel = 0;
	bCanBeClicked = true;
	const FString Name = List + TEXT(" ") + CurrentKey;
	TakeAway(Name);
	Current = &Things.Add(Name);
	if (List == TEXT("tiles"))
	{
		PutTile(Thing);
	}
	else if (List == TEXT("obstacles"))
	{
		PutObstacle(Thing);
	}
	else if (List == TEXT("links"))
	{
		PutLink(Thing);
	}
	else if (List == TEXT("buildings"))
	{
		PutBuilding(Thing);
	}
	else if (List == TEXT("units"))
	{
		PutUnit(Thing);
	}
	else
	{
		PutMarker(Thing);
	}
}

void ABattleScene::PutTile(const FJsonObject& Tile)
{
	const TArray<int32> At = Numbers(Tile.GetArrayField(TEXT("at")));
	const double Rise = Tile.GetNumberField(TEXT("rise")) * Step;
	const FVector Middle = MiddleOf(Tile);
	const uint32 Bright = StyleOf(Tile.GetStringField(TEXT("terrain"))).Color;
	const uint32 Color = Tile.GetBoolField(TEXT("in_view")) ? Bright : Colors::GroundOutOfView(Bright);
	CurrentLevel = Current->Level = At[2];
	Current->Place = Middle + FVector(0.0, 0.0, Rise / 2);
	Current->Rise = Rise;
	Current->Up = Tile.GetIntegerField(TEXT("up"));

	const double Half = TileLength / 2;
	const double Below = Middle.Z - (At[2] == 0 ? GroundThickness : FloorThickness);
	const FVector Low(Middle.X - Half, Middle.Y - Half, Below);
	const FVector High = Middle + FVector(Half, Half, Rise);
	const EShape Shape = Rise > 0.0 ? EShape::Wedge : EShape::Box;
	UPiece* Piece = Place(Shape, High - Low, EdgeLine, (Low + High) / 2, Rise, Current->Up);
	PaintFaces(*Piece, Color);
}

void ABattleScene::PutObstacle(const FJsonObject& Obstacle)
{
	const TArray<TSharedPtr<FJsonValue>>* Edge = nullptr;
	if (Obstacle.TryGetArrayField(TEXT("edge"), Edge))
	{
		PutOnEdge(Obstacle, Numbers(*Edge));
		return;
	}
	const FStyle& Style = StyleOf(Obstacle.GetStringField(TEXT("kind")));
	const uint32 Color = ThingColor(Obstacle, Style.Color);
	const double Foot = Obstacle.GetNumberField(TEXT("foot")) * Step;
	const double Top = FMath::Max(Obstacle.GetNumberField(TEXT("top")) * Step, Foot + Step);
	for (const TSharedPtr<FJsonValue>& Value : Obstacle.GetArrayField(TEXT("tiles")))
	{
		Current->Tiles.Add(KeyText(*Value));
		const TArray<int32> At = Numbers(Value->AsArray());
		CurrentLevel = At[2];
		FVector Middle = MiddleOf(At, 0.0);
		Middle.Z = (Foot + Top - BelowFloor) / 2;
		const double Width = Style.Width * TileLength;
		Add(Style.Shape, Color, Middle, FVector(Width, Width, Top - BelowFloor - Foot));
	}
}

void ABattleScene::PutOnEdge(const FJsonObject& Obstacle, const TArray<int32>& Edge)
{
	const FStyle& Style = StyleOf(Obstacle.GetStringField(TEXT("kind")));
	const uint32 Color = ThingColor(Obstacle, Style.Color);
	bool bIsOpen = false;
	// Null for everything but a door
	const bool bIsDoor = Obstacle.TryGetBoolField(TEXT("is_open"), bIsOpen);
	const int32 Foot = Obstacle.GetIntegerField(TEXT("foot"));
	const int32 Top = Obstacle.GetIntegerField(TEXT("top"));
	CurrentLevel = Edge[2];

	// From the corner in the northwest of the tile, the west side goes south, and the north side goes east.
	const FVector Corner(Edge[0] * TileLength, Edge[1] * TileLength, 0.0);
	const bool bIsWestSide = Edge[3] == 0;
	FVector Along = bIsWestSide ? FVector::YAxisVector : FVector::XAxisVector;
	FVector Across = bIsWestSide ? FVector::XAxisVector : FVector::YAxisVector;
	FVector Start = Corner;

	const TArray<TSharedPtr<FJsonValue>>* Into = nullptr;
	if (bIsOpen && Obstacle.TryGetArrayField(TEXT("swings_into"), Into))
	{
		// The door turns around the corner, into the tile on one side of the edge or on the other.
		const FVector Middle = MiddleOf(Numbers(*Into), 0.0);
		const double Direction = FMath::Sign((Middle - Corner) | Across);
		Swap(Along, Across);
		Along *= Direction;
		Start += Across * WallThickness;
	}
	const auto Box = [&](double From, double To, double Thickness,
						 TFunctionRef<void(FVector, FVector)> Draw) {
		const FVector Side = Across * Thickness / 2;
		const FVector End = Start + Along * TileLength;
		FVector Low = (Start - Side).ComponentMin(End - Side);
		FVector High = (Start + Side).ComponentMax(End + Side);
		Low.Z = From * Step;
		// Where two walls meet, both would be equally high, and their tops would flicker.
		High.Z = To * Step - BelowFloor - (bIsWestSide ? 1.0 : 0.0);
		Draw(Low, High);
	};
	const auto Solid = [&](FVector Low, FVector High) {
		AddBox(Color, Low, High, bIsDoor ? DoorLine : EdgeLine);
	};
	// People see through what has only a frame.
	const auto Frame = [&](FVector Low, FVector High) { AddFrame(Color, Low, High); };
	if (Top == Foot || Style.bIsFrame)
	{
		Box(Foot, Top == Foot ? Foot + FenceHeight : Top, BarThickness, Frame);
		return;
	}
	Box(Foot, Top, WallThickness, Solid);
	if (bIsDoor)
	{
		const FVector Handle = Start + Along * TileLength * 0.78 + FVector(0.0, 0.0, (Foot + Top) * Step / 2);
		const FVector Half =
			Along.GetAbs() * 9.0 + Across * (WallThickness / 2 + 1.0) + FVector(0.0, 0.0, 9.0);
		AddBox(Colors::Outline, Handle - Half, Handle + Half);
	}
	if (Style.bHasOpening && Top < Foot + Storey)
	{
		Box(Top, Foot + Storey, BarThickness, Frame);
	}
}

void ABattleScene::PutLink(const FJsonObject& Link)
{
	const TSharedPtr<FJsonObject>& A = Link.GetObjectField(TEXT("a"));
	const TSharedPtr<FJsonObject>& B = Link.GetObjectField(TEXT("b"));
	FVector Low = MiddleOf(*A);
	FVector High = MiddleOf(*B);
	if (Low.Z > High.Z)
	{
		Swap(Low, High);
	}
	CurrentLevel =
		FMath::Min(Numbers(A->GetArrayField(TEXT("at")))[2], Numbers(B->GetArrayField(TEXT("at")))[2]);
	// One clicks on the tiles at its ends, and it would be in the way.
	bCanBeClicked = false;
	const FVector Flat = FVector(High.X - Low.X, High.Y - Low.Y, 0.0);
	// Some go straight up, from one floor to the one above. Those stand at the north side of their tile.
	const bool bIsStraight = Flat.IsNearlyZero();
	const FVector Direction = bIsStraight ? FVector(0.0, -1.0, 0.0) : Flat.GetSafeNormal();
	const FVector Side = bIsStraight ? Direction * TileLength / 2 : Flat / 2;
	// On the side of the lower tile, because a wall may stand between the two.
	const FVector Foot = Low + Side - Direction * 20.0;
	const bool bIsLadder = Link.GetStringField(TEXT("kind")) == TEXT("ladder");
	const double Width = bIsLadder ? 70.0 : 160.0;
	const FVector Wide = FVector(FMath::Abs(Direction.Y), FMath::Abs(Direction.X), 0.0) * Width / 2;
	const FVector Thick = Direction.GetAbs() * BarThickness / 2;
	// Stairs can end as high as the floor that they lead to. Then there is a threshold, so that one sees the way.
	const double Height = FMath::Max(High.Z - Low.Z, 6.0);
	const uint32 Color = ThingColor(Link, Colors::Wood);
	if (!bIsLadder)
	{
		AddBox(Color, Foot - Wide - Thick, Foot + Wide + Thick + FVector(0.0, 0.0, Height));
		return;
	}
	AddFrame(Color, Foot - Wide - Thick, Foot + Wide + Thick + FVector(0.0, 0.0, Height));
	constexpr double BetweenRungs = 40.0;
	for (int32 Rung = 1; Rung * BetweenRungs < Height; Rung++)
	{
		const FVector At = Foot + FVector(0.0, 0.0, Rung * BetweenRungs);
		AddBox(Color, At - Wide - Thick, At + Wide + Thick + FVector(0.0, 0.0, 6.0));
	}
}

void ABattleScene::PutBuilding(const FJsonObject& Building)
{
	Current->Name = Building.GetStringField(TEXT("name"));
	Current->Tiles.Reset();
	for (const TSharedPtr<FJsonValue>& At : Building.GetArrayField(TEXT("tiles")))
	{
		Current->Tiles.Add(KeyText(*At));
	}
	FString Team;
	if (!Building.TryGetStringField(TEXT("falls_after_turn_of"), Team))
	{
		return;
	}
	bCanBeClicked = false;
	FBox Around(ForceInit);
	for (const TSharedPtr<FJsonValue>& At : Building.GetArrayField(TEXT("tiles")))
	{
		if (const FThing* Tile = Things.Find(TEXT("tiles ") + KeyText(*At)))
		{
			CurrentLevel = Numbers(At->AsArray())[2];
			// Stripes like those of the tape around a building site
			const FVector Half(TileLength * 0.4, TileLength * 0.4, 1.0);
			AddBox(Colors::Outline, Tile->Place - Half, Tile->Place + Half);
			for (const double Stripe : {-0.28, 0.0, 0.28})
			{
				const FVector Middle = Tile->Place + FVector(0.0, TileLength * Stripe, 2.0);
				AddBox(Colors::Warning, Middle - FVector(Half.X, 16.0, 1.0),
					Middle + FVector(Half.X, 16.0, 1.0), 0.0);
			}
			Around += Tile->Place;
		}
	}
	AddBars(*Current);
	// Higher than the names of those who are in there
	Current->Place = FVector(Around.GetCenter().X, Around.GetCenter().Y, Around.Max.Z + Storey * Step / 2);
	Current->Label = FString::Printf(TEXT("%s  collapses when the %s end their turn"), *Current->Name, *Team);
}

void ABattleScene::AddBars(const FThing& Building)
{
	FBox Around(ForceInit);
	for (const FString& At : Building.Tiles)
	{
		if (const FThing* Tile = Things.Find(TEXT("tiles ") + At))
		{
			Around += Tile->Place;
		}
	}
	// Outside of the walls
	Around = Around.ExpandBy(FVector(TileLength / 2 + BarThickness, TileLength / 2 + BarThickness, 0.0));
	// They stay when the floors of the building are hidden.
	CurrentLevel = 0;
	const FVector Half(BarThickness / 2, BarThickness / 2, 0.0);
	const double Top = Around.Max.Z + HeightAboveRoof;
	for (const FVector2D& Corner : {FVector2D(Around.Min), FVector2D(Around.Max.X, Around.Min.Y),
			 FVector2D(Around.Max), FVector2D(Around.Min.X, Around.Max.Y)})
	{
		AddBox(Colors::Warning, FVector(Corner, Around.Min.Z) - Half, FVector(Corner, Top) + Half);
	}
	const FVector Bar(0.0, 0.0, BarThickness);
	for (const double Y : {Around.Min.Y, Around.Max.Y})
	{
		AddBox(Colors::Warning, FVector(Around.Min.X, Y, Top) - Half,
			FVector(Around.Max.X, Y, Top) + Half + Bar);
	}
	for (const double X : {Around.Min.X, Around.Max.X})
	{
		AddBox(Colors::Warning, FVector(X, Around.Min.Y, Top) - Half,
			FVector(X, Around.Max.Y, Top) + Half + Bar);
	}
}

void ABattleScene::PutUnit(const FJsonObject& Unit)
{
	const FVector Feet = MiddleOf(Unit);
	const uint32 Color = TeamColor(Unit);
	const bool bIsSoldier = Color == Colors::Soldier;
	Current->Place = Feet;
	Current->Team = Unit.GetStringField(TEXT("team"));
	Current->bIsDead = Unit.GetBoolField(TEXT("is_dead"));
	Current->Level = Numbers(Unit.GetArrayField(TEXT("at")))[2];
	Current->Name = Unit.GetStringField(TEXT("name"));
	Current->Tiles = {KeyText(*Unit.TryGetField(TEXT("at")))};
	// Units are never hidden, on whichever floor they are. So their level stays 0.
	if (Current->bIsDead)
	{
		// One can walk over a body, so a click goes through it to the tile.
		bCanBeClicked = false;
		Add(EShape::Box, Colors::Dead(Color), Feet + FVector(0.0, 0.0, 12.0), FVector(150.0, 50.0, 24.0));
		return;
	}
	// Soldiers are slim and aliens are round, for those who cannot tell the colors apart.
	if (bIsSoldier)
	{
		AddFigure(EShape::Cylinder, Color, Feet + FVector(0.0, 0.0, 65.0), FVector(70.0, 70.0, 130.0),
			AroundSoldiers);
		AddFigure(
			EShape::Ball, Color, Feet + FVector(0.0, 0.0, 155.0), FVector(52.0, 52.0, 52.0), AroundSoldiers);
	}
	else
	{
		AddAlien(Color, AroundAliens, Feet);
	}
	const bool bWaits = Unit.GetBoolField(TEXT("overwatch"));
	if (bWaits)
	{
		AddFigure(
			EShape::Ball, Colors::Text, Feet + FVector(0.0, 0.0, 205.0), FVector(28.0, 28.0, 28.0), {Dark});
	}
	if (bIsSoldier)
	{
		AddCover(Unit, Color, AroundSoldiers);
	}
	else
	{
		AddCover(Unit, Color, AroundAliens);
	}
	Current->Health = Unit.GetIntegerField(TEXT("hp"));
	Current->FullHealth = Unit.GetIntegerField(TEXT("full_hp"));
	Current->Label = FString::Printf(TEXT("%s%s%s"), *Current->Name,
		Current->Level > 0 ? *FString::Printf(TEXT("  floor %d"), Current->Level) : TEXT(""),
		bWaits ? TEXT("  on overwatch") : TEXT(""));
}

void ABattleScene::AddCover(const FJsonObject& Unit, uint32 Color, TConstArrayView<FLine> Lines)
{
	// They are taken away together with the unit, and have a name of their own only for the checks.
	CurrentList = TEXT("cover");
	bCanBeClicked = false;
	const FThing* Tile = Things.Find(TEXT("tiles ") + Current->Tiles[0]);
	const TArray<int32> Cover = Numbers(Unit.GetArrayField(TEXT("cover")));
	// In the order north, east, south and west
	const FVector Sides[] = {{0, -1, 0}, {1, 0, 0}, {0, 1, 0}, {-1, 0, 0}};
	for (int32 Side = 0; Side < 4; Side++)
	{
		if (Cover[Side] <= 0)
		{
			continue;
		}
		const FVector Along(Sides[Side].Y, Sides[Side].X, 0.0);
		FVector Size = Along.GetAbs() * CoverLength + Sides[Side].GetAbs() * CoverThickness;
		// On a slope, a bar goes from the lowest ground below it to so far above the highest one.
		const FVector Uphill = Tile ? Sides[Tile->Up] * Tile->Rise / TileLength : FVector::ZeroVector;
		const double Ground = Current->Place.Z + (Uphill | Sides[Side]) * ToCover;
		const double Uneven = FMath::Abs(Uphill | Along) * CoverLength / 2;
		Size.Z = Cover[Side] * CoverHeight + Uneven * 2;
		AddFigure(EShape::Box, Color,
			FVector(Current->Place.X, Current->Place.Y, Ground - Uneven + Size.Z / 2) + Sides[Side] * ToCover,
			Size, Lines);
	}
}

void ABattleScene::PutMarker(const FJsonObject& Marker)
{
	const FVector Feet = MiddleOf(Marker);
	Current->Place = Feet;
	Current->Team = Marker.GetStringField(TEXT("team"));
	Current->Label = FString::Printf(TEXT("%s  was here"), *Marker.GetStringField(TEXT("name")));
	// A click goes through it to its tile.
	bCanBeClicked = false;
	// The body and the lines of an alien, but dark inside. With a head too, its wide lines would cross when seen from above.
	AddFigure(EShape::Ball, Colors::Outline, Feet + FVector(0.0, 0.0, 60.0), FVector(115.0, 115.0, 120.0),
		AroundMarkers);
}

// NOLINTNEXTLINE(readability-function-size): Most callers leave out the last two
UPiece* ABattleScene::Place(
	EShape Shape, const FVector& Size, double LineWidth, const FVector& Middle, double Rise, int32 Up)
{
	const auto Millimeters = [](double Length) { return FMath::RoundToInt32(Length * 10.0); };
	const FShapeSize Of{Shape, {Millimeters(Size.X), Millimeters(Size.Y), Millimeters(Size.Z)},
		Millimeters(LineWidth), Millimeters(Rise), Rise > 0.0 ? Up : 0};
	UStaticMesh*& Mesh = Meshes.FindOrAdd(Of);
	if (!Mesh)
	{
		Mesh = BuildShape(Of, this);
		KeptMeshes.Add(Mesh);
	}
	UPiece* Piece = NewObject<UPiece>(this);
	Piece->List = CurrentList;
	Piece->Key = CurrentKey;
	Piece->Level = CurrentLevel;
	Piece->SetStaticMesh(Mesh);
	Piece->SetupAttachment(RootComponent);
	Piece->SetRelativeLocation(Middle);
	Piece->SetCastShadow(false);
	Piece->bCanBeClicked = bCanBeClicked;
	Piece->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
	Piece->ShowUpTo(HighestLevel);
	Piece->RegisterComponent();
	Current->Pieces.Add(Piece);
	return Piece;
}

void ABattleScene::PaintFaces(UPiece& Piece, uint32 Color, bool bHasShade)
{
	const auto PaintFace = [&](EFace Face, uint32 With, int32 Light = FullLight) {
		Piece.SetMaterial(static_cast<int32>(Face), Paint(With, bHasShade ? Light : FullLight));
	};
	PaintFace(EFace::Top, Color);
	PaintFace(EFace::EastWest, Color, LightFromEast);
	PaintFace(EFace::NorthSouth, Color, LightFromNorth);
	PaintFace(EFace::Line, Colors::Outline);
}

void ABattleScene::Add(EShape Shape, uint32 Color, const FVector& Middle, const FVector& Size)
{
	PaintFaces(*Place(Shape, Size, EdgeLine, Middle), Color);
	// The lines of a box are on its faces, and what is round has no edges for them.
	if (Shape != EShape::Box)
	{
		AddOutline(Shape, Dark.Color, Middle, Size, Dark.Width);
	}
}

void ABattleScene::AddFigure(
	EShape Shape, uint32 Color, const FVector& Middle, const FVector& Size, TConstArrayView<FLine> Lines)
{
	PaintFaces(*Place(Shape, Size, 0.0, Middle), Color, /* bHasShade */ false);
	double Width = 0.0;
	for (const FLine& Line : Lines)
	{
		Width += Line.Width;
		AddOutline(Shape, Line.Color, Middle, Size, Width);
	}
}

void ABattleScene::AddAlien(uint32 Color, TConstArrayView<FLine> Lines, const FVector& Feet)
{
	AddFigure(EShape::Ball, Color, Feet + FVector(0.0, 0.0, 60.0), FVector(115.0, 115.0, 120.0), Lines);
	AddFigure(EShape::Cone, Color, Feet + FVector(0.0, 0.0, 145.0), FVector(70.0, 70.0, 80.0), Lines);
}

void ABattleScene::AddOutline(
	EShape Shape, uint32 Color, const FVector& Middle, const FVector& Size, double Width)
{
	// It begins just above the ground, so that there is a line around the feet too.
	const FVector Around(Width * 2, Width * 2, Width);
	const bool bWasClickable = bCanBeClicked;
	bCanBeClicked = false;
	UPiece* Piece = Place(Shape, Size + Around, 0.0, Middle + FVector(0.0, 0.0, Width / 2 + 0.5));
	bCanBeClicked = bWasClickable;
	Piece->bIsOutline = true;
	// Only the inside of what is behind the figure is drawn.
	Piece->SetReverseCulling(true);
	PaintFaces(*Piece, Color, /* bHasShade */ false);
	Piece->SetMaterial(static_cast<int32>(EFace::Line), Paint(Color));
}

void ABattleScene::AddBox(uint32 Color, const FVector& Low, const FVector& High, double LineWidth)
{
	PaintFaces(*Place(EShape::Box, High - Low, LineWidth, (Low + High) / 2), Color);
}

void ABattleScene::AddFrame(uint32 Color, const FVector& Low, const FVector& High)
{
	const FVector Size = High - Low;
	const FVector Along = Size.X > Size.Y ? FVector::XAxisVector : FVector::YAxisVector;
	const FVector Rest = Along * ((Size | Along) - BarThickness);
	AddBox(Color, Low, High - Rest);
	AddBox(Color, Low + Rest, High);
	AddBox(Color, FVector(Low.X, Low.Y, High.Z - BarThickness), High);
}

UMaterialInstanceDynamic* ABattleScene::Paint(uint32 Color, int32 Light)
{
	TObjectPtr<UMaterialInstanceDynamic>& Paint =
		Paints.FindOrAdd(FIntPoint(static_cast<int32>(Color), Light));
	if (!Paint)
	{
		if (Light != FullLight)
		{
			Color = Colors::WithLuminance(Color, Colors::Luminance(Color) * Light / FullLight);
		}
		Paint = UMaterialInstanceDynamic::Create(Material, this);
		Paint->SetVectorParameterValue(TEXT("Color"), Colors::Linear(Color));
	}
	return Paint;
}

FString ABattleScene::Describe() const
{
	return Describe(
		[](const UPiece& Piece) { return Piece.List != TEXT("steps") && Piece.List != TEXT("blast"); });
}

FString ABattleScene::DescribeBlast() const
{
	return Describe([](const UPiece& Piece) { return Piece.List == TEXT("blast"); });
}

FString ABattleScene::DescribeSteps() const
{
	return Describe([](const UPiece& Piece) { return Piece.List == TEXT("steps"); });
}

FString ABattleScene::Describe(TFunctionRef<bool(const UPiece&)> IsWanted) const
{
	FString Text;
	const auto Writer = TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Text);
	Writer->WriteArrayStart();
	TMap<const UStaticMesh*, TArray<double>> Heights;
	// Without the two for how much one sees through it
	constexpr int32 LettersOfColor = 6;
	const auto Write = [&](const UPiece& Piece) {
		const FBox Box = Piece.Bounds.GetBox();
		const auto* Paint = Cast<UMaterialInstanceDynamic>(Piece.GetMaterial(0));
		FLinearColor Color;
		Paint->GetVectorParameterValue(TEXT("Color"), Color);
		Writer->WriteObjectStart();
		Writer->WriteValue(TEXT("list"), Piece.List);
		Writer->WriteRawJSONValue(TEXT("key"), Piece.Key);
		Writer->WriteValue(TEXT("is_outline"), Piece.bIsOutline);
		Writer->WriteValue(TEXT("color"), Color.ToFColorSRGB().ToHex().Left(LettersOfColor));
		Writer->WriteValue(TEXT("shown"), Piece.IsRegistered() && Piece.IsVisible());
		TArray<int32> Corners;
		for (const FVector& Corner : {Box.Min, Box.Max})
		{
			Corners.Append({FMath::RoundToInt32(Corner.X), FMath::RoundToInt32(Corner.Y),
				FMath::RoundToInt32(Corner.Z)});
		}
		Writer->WriteValue(TEXT("box"), Corners);
		// How high the middle of each side of its top is. Only that says which way a slope goes.
		TArray<double>& Sides = Heights.FindOrAdd(Piece.GetStaticMesh());
		if (Sides.IsEmpty())
		{
			Sides = SideHeights(*Piece.GetStaticMesh());
		}
		TArray<int32> Tops;
		for (const double Height : Sides)
		{
			Tops.Add(FMath::RoundToInt32(Piece.GetComponentLocation().Z + Height));
		}
		Writer->WriteValue(TEXT("top"), Tops);
		Writer->WriteObjectEnd();
	};
	// All pieces that there are, and not those that are remembered. So a forgotten one is in here too.
	TArray<UPiece*> Pieces;
	GetComponents(Pieces);
	for (const UPiece* Piece : Pieces)
	{
		if (IsWanted(*Piece))
		{
			Write(*Piece);
		}
	}
	Writer->WriteArrayEnd();
	Writer->Close();
	return Text;
}

FString ABattleScene::DescribeLabels() const
{
	FString Text;
	const auto Writer = TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Text);
	Writer->WriteArrayStart();
	for (const TPair<FString, FThing>& Thing : Things)
	{
		if (!Thing.Value.Label.IsEmpty())
		{
			Writer->WriteObjectStart();
			Writer->WriteValue(TEXT("thing"), Thing.Key);
			Writer->WriteValue(TEXT("label"), Thing.Value.Label);
			Writer->WriteValue(TEXT("odds"), Thing.Value.Odds);
			Writer->WriteValue(TEXT("health"), TArray<int32>{Thing.Value.Health, Thing.Value.FullHealth});
			Writer->WriteObjectEnd();
		}
	}
	Writer->WriteArrayEnd();
	Writer->Close();
	return Text;
}

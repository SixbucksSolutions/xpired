#include "BattleScene.h"

#include "Engine/CollisionProfile.h"
#include "Engine/StaticMesh.h"
#include "Looks.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Serialization/JsonWriter.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
/** A gap between the tiles, so that one can count them. */
constexpr double Seam = 4.0;
constexpr double FloorThickness = 15.0;
constexpr double WallThickness = 16.0;
constexpr double BarThickness = 10.0;
/** A wall ends as high as the floor above it. Without this, one would see it through the gaps of that floor. */
constexpr double BelowFloor = 6.0;
/** The ground reaches down to here, so that nobody looks under a hill. It is far below every map. */
constexpr double Bottom = -900.0;
/** How high a wire fence looks, on the scale of the library. It says only that people see through. */
constexpr int32 FenceHeight = 4;
constexpr int32 Storey = 8;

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
	return FVector((At[0] + 0.5) * Tile, (At[1] + 0.5) * Tile, Height * ABattleScene::Step);
}

FVector MiddleOf(const FJsonObject& Thing)
{
	return MiddleOf(Numbers(Thing.GetArrayField(TEXT("at"))), Thing.GetNumberField(TEXT("height")));
}

/** The same color, as it looks out of view. */
uint32 Darker(uint32 Color)
{
	const auto Part = [Color](int32 Shift) { return (((Color >> Shift) & 0xff) * 45 / 100) << Shift; };
	return Part(16) | Part(8) | Part(0);
}

uint32 TeamColor(const FJsonObject& Thing)
{
	return Thing.GetStringField(TEXT("team")) == TEXT("soldiers") ? Colors::Soldiers : Colors::Aliens;
}
}

void UPiece::ShowUpTo(int32 HighestLevel)
{
	const bool bIsShown = Level <= HighestLevel;
	SetVisibility(bIsShown);
	SetCollisionEnabled(bIsShown && bCanBeClicked ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
}

ABattleScene::ABattleScene()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	// Packaging takes along only what something refers to. A path in a text is no reference, but
	// what a constructor loads in this way is. The order is that of EShape.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cylinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cone(TEXT("/Engine/BasicShapes/Cone.Cone"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	Shapes = {Cube.Object, Cylinder.Object, Cone.Object, Sphere.Object};
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Basic(
		TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	Material = Basic.Object;
}

void ABattleScene::Show(const FJsonObject& Scene)
{
	TArray<FString> Names;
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

void ABattleScene::Change(const FJsonObject& Change)
{
	const TSharedPtr<FJsonObject> Gone = Change.GetObjectField(TEXT("gone"));
	const TSharedPtr<FJsonObject> Changed = Change.GetObjectField(TEXT("changed"));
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
	HighestLevel = Level;
	for (const TPair<FString, FThing>& Thing : Things)
	{
		for (UPiece* Piece : Thing.Value.Pieces)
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

void ABattleScene::PlaceSigns()
{
	for (UPiece* Piece : Signs.Pieces)
	{
		Piece->DestroyComponent();
	}
	Signs.Pieces.Reset();
	Current = &Signs;
	CurrentLevel = 0;
	bCanBeClicked = false;
	const FThing* Unit = FindUnit(Chosen);
	if (Unit && !Unit->bIsDead)
	{
		CurrentList = TEXT("ring");
		CurrentKey = Chosen;
		Add(EShape::Cylinder, Colors::Chosen, Unit->Place + FVector(0.0, 0.0, 3.0), FVector(150.0, 150.0, 6.0));
	}
	CurrentList = TEXT("poles");
	for (const TPair<FString, FThing>& Thing : Things)
	{
		if (Thing.Value.bIsDead || Thing.Value.Level <= HighestLevel || !Thing.Key.Split(TEXT("units "), nullptr, &CurrentKey))
		{
			continue;
		}
		const FVector Feet = Thing.Value.Place;
		// The floors in between are hidden, so look for the highest one that is not.
		const TArray<int32> At = {FMath::FloorToInt32(Feet.X / TileLength), FMath::FloorToInt32(Feet.Y / TileLength)};
		const FThing* Tile = nullptr;
		for (int32 Level = HighestLevel; Level >= 0 && !Tile; Level--)
		{
			Tile = Things.Find(FString::Printf(TEXT("tiles [%d,%d,%d]"), At[0], At[1], Level));
		}
		if (Tile)
		{
			const double Height = Feet.Z - Tile->Place.Z;
			Add(EShape::Cylinder, Colors::Overwatch, Tile->Place + FVector(0.0, 0.0, Height / 2), FVector(8.0, 8.0, Height));
		}
	}
}

void ABattleScene::TakeAway(const FString& Name)
{
	if (const FThing* Thing = Things.Find(Name))
	{
		for (UPiece* Piece : Thing->Pieces)
		{
			Piece->DestroyComponent();
		}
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
	const uint32 Bright = LookOf(Tile.GetStringField(TEXT("terrain"))).Color;
	const uint32 Color = Tile.GetBoolField(TEXT("in_view")) ? Bright : Darker(Bright);
	CurrentLevel = At[2];
	Current->Place = Middle + FVector(0.0, 0.0, Rise / 2);

	const double Half = (TileLength - Seam) / 2;
	const double Below = At[2] == 0 ? Bottom : Middle.Z - FloorThickness;
	AddBox(Color, FVector(Middle.X - Half, Middle.Y - Half, Below), Middle + FVector(Half, Half, 0.0));
	if (Rise == 0.0)
	{
		return;
	}
	// North, east, south and west. X grows to the east, and Y to the south.
	static const FVector Sides[] = {{0, -1, 0}, {1, 0, 0}, {0, 1, 0}, {-1, 0, 0}};
	const FVector Up = Sides[Tile.GetIntegerField(TEXT("up"))];
	const FVector Along = Up * TileLength + FVector(0.0, 0.0, Rise);
	// Unreal has no basic shape like a wedge. Without these, one could look under the slope from the side.
	constexpr int32 Strips = 5;
	const FVector Across = FVector(Up.Y, Up.X, 0.0).GetAbs() * Half;
	for (int32 Strip = 1; Strip < Strips; Strip++)
	{
		const double Part = static_cast<double>(Strip) / Strips;
		const FVector From = Middle + Up * Half * (Part * 2 - 1);
		const FVector To = Middle + Up * Half + FVector(0.0, 0.0, FMath::Max(1.0, Rise * Part - FloorThickness / 2));
		const FVector Low = From.ComponentMin(To) - Across;
		const FVector High = From.ComponentMax(To) + Across;
		AddBox(Color, Low, High);
	}
	const FRotator Rotation = FRotationMatrix::MakeFromXZ(Along, FVector::UpVector).Rotator();
	const FVector Down = -FRotationMatrix(Rotation).GetUnitAxis(EAxis::Z) * FloorThickness / 2;
	Add(EShape::Box, Color, Current->Place + Down,
		FVector(Along.Size() - Seam, TileLength - Seam, FloorThickness), Rotation);
}

void ABattleScene::PutObstacle(const FJsonObject& Obstacle)
{
	const TArray<TSharedPtr<FJsonValue>>* Edge;
	if (Obstacle.TryGetArrayField(TEXT("edge"), Edge))
	{
		PutOnEdge(Obstacle, Numbers(*Edge));
		return;
	}
	const FLook& Look = LookOf(Obstacle.GetStringField(TEXT("kind")));
	const double Foot = Obstacle.GetNumberField(TEXT("foot")) * Step;
	const double Top = FMath::Max(Obstacle.GetNumberField(TEXT("top")) * Step, Foot + Step);
	for (const TSharedPtr<FJsonValue>& Value : Obstacle.GetArrayField(TEXT("tiles")))
	{
		const TArray<int32> At = Numbers(Value->AsArray());
		CurrentLevel = At[2];
		FVector Middle = MiddleOf(At, 0.0);
		Middle.Z = (Foot + Top - BelowFloor) / 2;
		const double Width = Look.Width * TileLength;
		Add(Look.Shape, Look.Color, Middle, FVector(Width, Width, Top - BelowFloor - Foot));
	}
}

void ABattleScene::PutOnEdge(const FJsonObject& Obstacle, const TArray<int32>& Edge)
{
	const FLook& Look = LookOf(Obstacle.GetStringField(TEXT("kind")));
	const int32 Foot = Obstacle.GetIntegerField(TEXT("foot"));
	const int32 Top = Obstacle.GetIntegerField(TEXT("top"));
	CurrentLevel = Edge[2];

	// From the corner in the northwest of the tile, the west side goes south, and the north side goes east.
	const FVector Corner(Edge[0] * TileLength, Edge[1] * TileLength, 0.0);
	const bool bIsWestSide = Edge[3] == 0;
	FVector Along = bIsWestSide ? FVector::YAxisVector : FVector::XAxisVector;
	FVector Across = bIsWestSide ? FVector::XAxisVector : FVector::YAxisVector;
	FVector Start = Corner;

	bool bIsOpen = false;
	Obstacle.TryGetBoolField(TEXT("is_open"), bIsOpen);
	const TArray<TSharedPtr<FJsonValue>>* Into;
	if (bIsOpen && Obstacle.TryGetArrayField(TEXT("swings_into"), Into))
	{
		// The door turns around the corner, into the tile on one side of the edge or on the other.
		const FVector Middle = MiddleOf(Numbers(*Into), 0.0);
		const double Direction = FMath::Sign((Middle - Corner) | Across);
		Swap(Along, Across);
		Along *= Direction;
		Start += Across * WallThickness;
	}
	const auto Box = [&](double From, double To, double Thickness, TFunctionRef<void(FVector, FVector)> Draw)
	{
		const FVector Side = Across * Thickness / 2;
		const FVector End = Start + Along * TileLength;
		FVector Low = (Start - Side).ComponentMin(End - Side);
		FVector High = (Start + Side).ComponentMax(End + Side);
		Low.Z = From * Step;
		High.Z = To * Step - BelowFloor;
		Draw(Low, High);
	};
	const auto Solid = [&](FVector Low, FVector High) { AddBox(Look.Color, Low, High); };
	// People see through what has only a frame.
	const auto Frame = [&](FVector Low, FVector High) { AddFrame(Look.Color, Low, High); };
	if (Top == Foot || Look.bIsFrame)
	{
		Box(Foot, Top == Foot ? Foot + FenceHeight : Top, BarThickness, Frame);
		return;
	}
	Box(Foot, Top, WallThickness, Solid);
	if (Look.bHasOpening && Top < Foot + Storey)
	{
		Box(Top, Foot + Storey, BarThickness, Frame);
	}
}

void ABattleScene::PutLink(const FJsonObject& Link)
{
	const TSharedPtr<FJsonObject> A = Link.GetObjectField(TEXT("a"));
	const TSharedPtr<FJsonObject> B = Link.GetObjectField(TEXT("b"));
	FVector Low = MiddleOf(*A);
	FVector High = MiddleOf(*B);
	if (Low.Z > High.Z)
	{
		Swap(Low, High);
	}
	CurrentLevel = FMath::Min(Numbers(A->GetArrayField(TEXT("at")))[2], Numbers(B->GetArrayField(TEXT("at")))[2]);
	// One clicks on the tiles at its ends, and it would be in the way.
	bCanBeClicked = false;
	const FVector Flat = FVector(High.X - Low.X, High.Y - Low.Y, 0.0);
	const FVector Direction = Flat.GetSafeNormal();
	// On the side of the lower tile, because a wall may stand between the two.
	const FVector Foot = Low + Flat / 2 - Direction * 20.0;
	const bool bIsLadder = Link.GetStringField(TEXT("kind")) == TEXT("ladder");
	const double Width = bIsLadder ? 70.0 : 160.0;
	const FVector Side = FVector(FMath::Abs(Direction.Y), FMath::Abs(Direction.X), 0.0) * Width / 2;
	const FVector Thick = Direction.GetAbs() * BarThickness / 2;
	const double Height = High.Z - Low.Z;
	if (!bIsLadder)
	{
		AddBox(Colors::Ladder, Foot - Side - Thick, Foot + Side + Thick + FVector(0.0, 0.0, Height));
		return;
	}
	AddFrame(Colors::Ladder, Foot - Side - Thick, Foot + Side + Thick + FVector(0.0, 0.0, Height));
	for (double Rung = 40.0; Rung < Height; Rung += 40.0)
	{
		const FVector At = Foot + FVector(0.0, 0.0, Rung);
		AddBox(Colors::Ladder, At - Side - Thick, At + Side + Thick + FVector(0.0, 0.0, 6.0));
	}
}

void ABattleScene::PutBuilding(const FJsonObject& Building)
{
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
			Add(EShape::Cylinder, Colors::Collapse, Tile->Place + FVector(0.0, 0.0, 2.0), FVector(110.0, 110.0, 4.0));
			Around += Tile->Place;
		}
	}
	// Higher than the names of those who are in there
	Current->Place = FVector(Around.GetCenter().X, Around.GetCenter().Y, Around.Max.Z + Storey * Step / 2);
	Current->Label = FString::Printf(TEXT("%s  about to collapse"), *Building.GetStringField(TEXT("name")));
}

void ABattleScene::PutUnit(const FJsonObject& Unit)
{
	const FVector Feet = MiddleOf(Unit);
	const uint32 Color = TeamColor(Unit);
	const bool bIsSoldier = Color == Colors::Soldiers;
	Current->Place = Feet;
	Current->Team = Unit.GetStringField(TEXT("team"));
	Current->bIsDead = Unit.GetBoolField(TEXT("is_dead"));
	// Units are never hidden, on whichever floor they are. So their level stays 0.
	if (Current->bIsDead)
	{
		// One can walk over a body, so a click goes through it to the tile.
		bCanBeClicked = false;
		Add(EShape::Box, Darker(Color), Feet + FVector(0.0, 0.0, 12.0), FVector(150.0, 50.0, 24.0));
		return;
	}
	// Soldiers are slim and aliens are round, for those who cannot tell the colors apart.
	if (bIsSoldier)
	{
		Add(EShape::Cylinder, Color, Feet + FVector(0.0, 0.0, 65.0), FVector(70.0, 70.0, 130.0));
		Add(EShape::Sphere, Color, Feet + FVector(0.0, 0.0, 155.0), FVector(52.0, 52.0, 52.0));
	}
	else
	{
		Add(EShape::Sphere, Color, Feet + FVector(0.0, 0.0, 60.0), FVector(115.0, 115.0, 120.0));
		Add(EShape::Cone, Color, Feet + FVector(0.0, 0.0, 145.0), FVector(70.0, 70.0, 80.0));
	}
	const bool bWaits = Unit.GetBoolField(TEXT("overwatch"));
	if (bWaits)
	{
		Add(EShape::Sphere, Colors::Overwatch, Feet + FVector(0.0, 0.0, 205.0), FVector(28.0, 28.0, 28.0));
	}
	const int32 Level = Numbers(Unit.GetArrayField(TEXT("at")))[2];
	Current->Level = Level;
	Current->Label = FString::Printf(TEXT("%s  %d/%d%s%s"), *Unit.GetStringField(TEXT("name")),
		Unit.GetIntegerField(TEXT("hp")), Unit.GetIntegerField(TEXT("full_hp")),
		Level > 0 ? *FString::Printf(TEXT("  floor %d"), Level) : TEXT(""), bWaits ? TEXT("  on overwatch") : TEXT(""));
}

void ABattleScene::PutMarker(const FJsonObject& Marker)
{
	const FVector Feet = MiddleOf(Marker);
	Current->Place = Feet;
	Current->Team = Marker.GetStringField(TEXT("team"));
	Current->Label = FString::Printf(TEXT("%s  was here"), *Marker.GetStringField(TEXT("name")));
	// A click goes through it to its tile.
	bCanBeClicked = false;
	Add(EShape::Cylinder, Darker(TeamColor(Marker)), Feet + FVector(0.0, 0.0, 4.0), FVector(120.0, 120.0, 8.0));
	Add(EShape::Cone, Darker(TeamColor(Marker)), Feet + FVector(0.0, 0.0, 50.0), FVector(40.0, 40.0, 84.0));
}

UPiece* ABattleScene::Add(
	EShape Shape, uint32 Color, const FVector& Middle, const FVector& Size, const FRotator& Rotation)
{
	UPiece* Piece = NewObject<UPiece>(this);
	Piece->List = CurrentList;
	Piece->Key = CurrentKey;
	Piece->Level = CurrentLevel;
	Piece->SetStaticMesh(Shapes[static_cast<int32>(Shape)]);
	Piece->SetMaterial(0, Paint(Color));
	Piece->SetupAttachment(RootComponent);
	// The basic shapes are 100 long, wide and high, with their middle at zero.
	Piece->SetRelativeTransform(FTransform(Rotation, Middle, Size / 100.0));
	Piece->bCanBeClicked = bCanBeClicked;
	Piece->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
	Piece->ShowUpTo(HighestLevel);
	Piece->RegisterComponent();
	Current->Pieces.Add(Piece);
	return Piece;
}

void ABattleScene::AddBox(uint32 Color, const FVector& Low, const FVector& High)
{
	Add(EShape::Box, Color, (Low + High) / 2, High - Low);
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

UMaterialInstanceDynamic* ABattleScene::Paint(uint32 Color)
{
	TObjectPtr<UMaterialInstanceDynamic>& Paint = Paints.FindOrAdd(Color);
	if (!Paint)
	{
		Paint = UMaterialInstanceDynamic::Create(Material, this);
		Paint->SetVectorParameterValue(TEXT("Color"), FLinearColor::FromSRGBColor(FColor(0xff000000 | Color)));
	}
	return Paint;
}

FString ABattleScene::Describe() const
{
	FString Text;
	const auto Writer = TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Text);
	Writer->WriteArrayStart();
	const auto Write = [&Writer](const UPiece& Piece)
	{
		const FBox Box = Piece.Bounds.GetBox();
		const auto* Paint = Cast<UMaterialInstanceDynamic>(Piece.GetMaterial(0));
		FLinearColor Color;
		Paint->GetVectorParameterValue(TEXT("Color"), Color);
		Writer->WriteObjectStart();
		Writer->WriteValue(TEXT("list"), Piece.List);
		Writer->WriteRawJSONValue(TEXT("key"), Piece.Key);
		Writer->WriteValue(TEXT("shape"), Piece.GetStaticMesh()->GetName());
		Writer->WriteValue(TEXT("color"), Color.ToFColorSRGB().ToHex().Left(6));
		Writer->WriteValue(TEXT("shown"), Piece.IsRegistered() && Piece.IsVisible());
		TArray<int32> Corners;
		for (const FVector& Corner : {Box.Min, Box.Max})
		{
			Corners.Append({FMath::RoundToInt32(Corner.X), FMath::RoundToInt32(Corner.Y), FMath::RoundToInt32(Corner.Z)});
		}
		Writer->WriteValue(TEXT("box"), Corners);
		// How high the middle of each side of its top is. Only that says which way a slope goes.
		TArray<int32> Heights;
		for (const FVector& Side : {FVector(0, -1, 0), FVector(1, 0, 0), FVector(0, 1, 0), FVector(-1, 0, 0)})
		{
			const FTransform& Place = Piece.GetComponentTransform();
			// The box may be turned, so look for the side of it that points there.
			const FVector Local = Place.InverseTransformVectorNoScale(Side);
			const FVector Nearest = FMath::Abs(Local.X) > FMath::Abs(Local.Y)
				? FVector(FMath::Sign(Local.X), 0.0, 0.0)
				: FVector(0.0, FMath::Sign(Local.Y), 0.0);
			Heights.Add(FMath::RoundToInt32(Place.TransformPosition(Nearest * 50.0 + FVector(0.0, 0.0, 50.0)).Z));
		}
		Writer->WriteValue(TEXT("top"), Heights);
		Writer->WriteObjectEnd();
	};
	// All pieces that there are, and not those that are remembered. So a forgotten one is in here too.
	TArray<UPiece*> Pieces;
	GetComponents(Pieces);
	for (const UPiece* Piece : Pieces)
	{
		Write(*Piece);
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
			Writer->WriteObjectEnd();
		}
	}
	Writer->WriteArrayEnd();
	Writer->Close();
	return Text;
}

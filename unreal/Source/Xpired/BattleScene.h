#pragma once

#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "GameFramework/Actor.h"
#include "Shapes.h"

#include "BattleScene.generated.h"

class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMesh;

/** One simple shape on the screen. A thing of a scene, such as a wall or a unit, has one or more of them. */
UCLASS()
class UPiece : public UStaticMeshComponent
{
	GENERATED_BODY()

public:
	/** Which list of the scene the thing is in, such as "units". */
	FString List;
	/** The key of the thing in that list, in JSON. */
	FString Key;
	/** Pieces above the highest level that the player wants to see are hidden. */
	int32 Level = 0;
	/** A click goes through a piece without this, and hits what is behind it. */
	bool bCanBeClicked = true;
	/** Whether it is the line around another piece. */
	bool bIsOutline = false;

	/** Nobody can click what they do not see. */
	void ShowUpTo(int32 HighestLevel);
};

/** A line around a figure. */
struct FLine
{
	uint32 Color = 0;
	/** In centimeters */
	double Width = 0.0;
};

/** Everything that is remembered about a thing on the screen. */
USTRUCT()
struct FThing
{
	GENERATED_BODY()

	UPROPERTY()
	TArray<TObjectPtr<UPiece>> Pieces;

	/** The middle of what one stands on, or the feet. */
	FVector Place = FVector::ZeroVector;
	/** Of a tile: how much higher its high side is, and which side that is, from 0 for north to 3 for west. */
	double Rise = 0.0;
	int32 Up = 0;
	/** What somebody is called. */
	FString Name;
	/** What to write above it, or nothing. */
	FString Label;
	/** What a shot or the grenade of the chosen unit would do, or nothing when it does nothing there. */
	FString Odds;
	/** For a row of small bars below the label. Without any, both are 0. */
	int32 Health = 0;
	int32 FullHealth = 0;
	/** The floor of a unit or a tile. */
	int32 Level = 0;
	/** Where a unit or an obstacle stands, or all tiles of a building, as the library writes them, such as [4,5,0]. */
	TArray<FString> Tiles;
	// Only for a unit
	FString Team;
	bool bIsDead = false;
};

/**
 * Draws a battle. It puts the things of a scene in their places and takes them away, exactly as the library
 * says. engine/adapter/include/xpired_adapter.h describes every kind of thing in its part 6. This knows no rule and
 * no event, and remembers only what is on the screen.
 */
UCLASS()
class ABattleScene : public AActor
{
	GENERATED_BODY()

public:
	ABattleScene();

	/** Centimeters. A tile is as long as a storey is high, more or less. */
	static constexpr double TileLength = 200.0;
	/** How many centimeters one step on the library's scale of heights is. A storey has 8. */
	static constexpr double Step = 30.0;

	/** Take everything away, and draw this scene. */
	void Show(const FJsonObject& Scene);
	/** Take away what is `gone`, and draw what has `changed`. */
	void Change(const FJsonObject& What);
	/** Hide everything above this level, apart from units and markers. It stays between the ground and the highest level that there is. */
	void SetHighestLevel(int32 Level);
	int32 GetHighestLevel() const { return HighestLevel; }
	/** Put the ring that marks who gets the orders under this unit. */
	void Choose(const FString& Unit);
	/**
	 * Show where a unit can walk and how likely its shots hit, or how far it can throw. Without choices, take that away.
	 * This is what the library says about a unit in `choices`.
	 */
	void ShowChoices(const TSharedPtr<FJsonObject>& Choices, bool bIsThrowing);
	/** Show what a grenade would do, or take that away when there is nothing. This is what the library answers to `preview`. */
	void ShowPreview(const TSharedPtr<FJsonObject>& Preview);
	/** Show a line for a shot and a flash for an explosion, until the next event is shown. All others have nothing, and neither has null. */
	void ShowEffect(const TSharedPtr<FJsonObject>& Event);

	/** All units and markers, by their list and key, such as "units 3". */
	const TMap<FString, FThing>& GetThings() const { return Things; }
	const FThing* FindUnit(const FString& Unit) const { return Things.Find(TEXT("units ") + Unit); }
	const FThing* FindBuilding(int32 Number) const
	{
		return Things.Find(FString::Printf(TEXT("buildings %d"), Number));
	}
	/** A tile as the library writes it, such as [4,5,0], or null when there is none. */
	const FThing* FindTile(const TSharedPtr<FJsonValue>& At) const
	{
		return Things.Find(TEXT("tiles ") + NameOf(At));
	}
	/** The same text for the same tile, as in `FThing::Tiles`. */
	static FString NameOf(const TSharedPtr<FJsonValue>& At);

	/** Say what really stands on the screen, read from the pieces themselves: a list in JSON. */
	FString Describe() const;
	/** The same, only for the frames on tiles to walk or throw to, or on those that a grenade would hit. */
	FString DescribeSteps() const;
	FString DescribeBlast() const;
	bool HasEffect() const { return !Effect.Pieces.IsEmpty(); }
	/** Say which text belongs above which thing: a list in JSON. */
	FString DescribeLabels() const;

private:
	void Put(const FString& List, const FJsonObject& Thing);
	void TakeAway(const FString& Name);
	/** Put the ring under who is chosen, and a pole under everybody whose floor is hidden. */
	void PlaceSigns();
	/** Put a frame on a tile, as wide as this part of it. */
	void AddTileFrame(const TSharedPtr<FJsonValue>& At, double Part, uint32 Color);
	/** Put bars around the tiles of a building, so that it can be seen from far away. */
	void AddBars(const FThing& Building);
	void AddFlash(const FVector& Middle, double Size);
	/** Put a bar on each side of somebody's tile that has cover. The more it takes off the chance to hit them, the higher it is. */
	void AddCover(const FJsonObject& Unit, uint32 Color, TConstArrayView<FLine> Lines);
	FString Describe(TFunctionRef<bool(const UPiece&)> IsWanted) const;

	void PutTile(const FJsonObject& Tile);
	void PutObstacle(const FJsonObject& Obstacle);
	void PutOnEdge(const FJsonObject& Obstacle, const TArray<int32>& Edge);
	void PutLink(const FJsonObject& Link);
	void PutBuilding(const FJsonObject& Building);
	void PutUnit(const FJsonObject& Unit);
	void PutMarker(const FJsonObject& Marker);

	/** Add a shape to the thing that is being put in its place. */
	void Add(EShape Shape, uint32 Color, const FVector& Middle, const FVector& Size);
	void AddBox(uint32 Color, const FVector& Low, const FVector& High, double LineWidth = 3.0);
	/** Two posts and a bar on top, for what people see through. */
	void AddFrame(uint32 Color, const FVector& Low, const FVector& High);
	/** Add a part of somebody whom the player has to find at once: one color from every side, and lines around it, from the inner one to the outer one. */
	void AddFigure(
		EShape Shape, uint32 Color, const FVector& Middle, const FVector& Size, TConstArrayView<FLine> Lines);
	void AddAlien(uint32 Color, TConstArrayView<FLine> Lines, const FVector& Feet);
	/** Add a line around a shape, so wide that it can be seen outside of the ones before it. */
	void AddOutline(EShape Shape, uint32 Color, const FVector& Middle, const FVector& Size, double Width);

	/** Put a mesh of this shape and size there, still without a color. `Rise` and `Up` are for a wedge. */
	UPiece* Place(EShape Shape, const FVector& Size, double LineWidth, const FVector& Middle,
		double Rise = 0.0, int32 Up = 0);
	void PaintFaces(UPiece& Piece, uint32 Color, bool bHasShade = true);
	static constexpr int32 FullLight = 100;
	/** The material for a color, with this much of its luminance in percent. */
	UMaterialInstanceDynamic* Paint(uint32 Color, int32 Light = FullLight);

	UPROPERTY()
	TMap<FString, FThing> Things;

	/** One for each color, so that Unreal can draw all things of one color together. */
	UPROPERTY()
	TMap<FIntPoint, TObjectPtr<UMaterialInstanceDynamic>> Paints;

	/** One for each shape and size */
	TMap<FShapeSize, UStaticMesh*> Meshes;
	/** The same ones. Unreal throws away what no property refers to. */
	UPROPERTY()
	TArray<TObjectPtr<UStaticMesh>> KeptMeshes;

	UPROPERTY()
	TObjectPtr<UMaterialInterface> Material;

	/** What belongs to no thing of the scene, and changes with what the player does. */
	UPROPERTY()
	FThing Signs;
	UPROPERTY()
	FThing Steps;
	UPROPERTY()
	FThing Blast;
	/** What flashes for a moment */
	UPROPERTY()
	FThing Effect;

	FString Chosen;
	int32 HighestLevel = 0;

	// Of the thing that is being put in its place
	FThing* Current = nullptr;
	FString CurrentList;
	FString CurrentKey;
	int32 CurrentLevel = 0;
	bool bCanBeClicked = true;
};

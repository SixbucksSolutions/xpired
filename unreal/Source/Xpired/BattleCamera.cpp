#include "BattleCamera.h"

#include "Algo/AllOf.h"
#include "BattleScene.h"
#include "Camera/CameraComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

namespace
{
constexpr double DegreesPerSecond = 90.0;
constexpr double LowestPitch = 12.0;
constexpr double HighestPitch = 85.0;
constexpr double Nearest = 500.0;
constexpr double Farthest = 5000.0;
/** From the left side of the window to the right one, whatever shape it has, in degrees */
constexpr double WidthOfView = 60.0;
constexpr double SecondsToGlide = 0.35;
/** The middle of somebody, above their feet */
const FVector Belly(0.0, 0.0, 65.0);
/** From farther away than this, people are too small. */
constexpr double FarthestToSee = 3200.0;
/** Which part of the picture counts, from its middle to its sides. Texts cover the rest. */
constexpr double PartOfWidth = 0.75;
constexpr double PartOfHeight = 0.5;
}

ABattleCamera::ABattleCamera()
{
	PrimaryActorTick.bCanEverTick = true;
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	RootComponent = Camera;
	// Otherwise, black bars fill a window that is not 16 to 9.
	Camera->SetConstraintAspectRatio(false);
	Camera->SetFieldOfView(WidthOfView);
	Camera->SetAspectRatioAxisConstraint(AspectRatio_MaintainXFOV);
	Camera->bOverrideAspectRatioAxisConstraint = true;
	// Otherwise, Unreal changes all colors, as film does. Then they would not be those of docs/colors.md.
	FPostProcessSettings& Colors = Camera->PostProcessSettings;
	Colors.bOverride_ToneCurveAmount = Colors.bOverride_ExpandGamut = Colors.bOverride_BlueCorrection = true;
	Colors.ToneCurveAmount = Colors.ExpandGamut = Colors.BlueCorrection = 0.0f;
	Look(View);
}

void ABattleCamera::Place()
{
	View.Pitch = FMath::Clamp(View.Pitch, LowestPitch, HighestPitch);
	View.Distance = FMath::Clamp(View.Distance, Nearest, Farthest);
	SetActorLocationAndRotation(View.Eye(), View.Direction());
}

void ABattleCamera::Look(const FView& NewView)
{
	View = NewView;
	Place();
	Goal = View;
	Glided = 1.0;
}

void ABattleCamera::GlideTo(const FView& NewView)
{
	Start = View;
	Goal = NewView;
	// The short way around
	Goal.Yaw = Start.Yaw + FRotator::NormalizeAxis(NewView.Yaw - Start.Yaw);
	Glided = 0.0;
}

void ABattleCamera::LookAt(const FVector& Middle)
{
	FView Moved = Goal;
	Moved.Middle = Middle;
	GlideTo(Moved);
}

void ABattleCamera::Zoom(double Factor)
{
	bIsHeld = true;
	FView Moved = View;
	Moved.Distance *= Factor;
	Look(Moved);
}

TArray<FToSee> ABattleCamera::WhatToSee(const FJsonObject& Event, const ABattleScene& Scene)
{
	TArray<FToSee> Wanted;
	const auto Add = [&Wanted](const FThing* Thing, const FString& Name)
	{
		if (Thing)
		{
			Wanted.Add({Thing->Place + Belly, Name, Thing->Level});
		}
	};
	const auto AddNamed = [&](const TCHAR* List, int32 Key)
	{
		const FString Name = FString::Printf(TEXT("%s %d"), List, Key);
		Add(Scene.GetThings().Find(Name), Name);
	};
	int32 Number = 0;
	// Whoever is not on the screen is unknown to the team. Then nobody is told where the shot came from.
	for (const TCHAR* Field : {TEXT("unit"), TEXT("target")})
	{
		if (Event.TryGetNumberField(Field, Number))
		{
			AddNamed(TEXT("units"), Number);
		}
	}
	const TSharedPtr<FJsonObject>* Sighted;
	if (Event.TryGetObjectField(TEXT("unit"), Sighted))
	{
		AddNamed(TEXT("units"), (*Sighted)->GetIntegerField(TEXT("id")));
	}
	if (Event.TryGetNumberField(TEXT("building"), Number))
	{
		AddNamed(TEXT("buildings"), Number);
	}
	if (Event.GetStringField(TEXT("type")) == TEXT("grenade_exploded"))
	{
		Add(Scene.FindTile(Event.TryGetField(TEXT("at"))), FString());
	}
	return Wanted;
}

void ABattleCamera::Follow(const FJsonObject& Event, const TArray<FToSee>& Before, ABattleScene& Scene)
{
	const FString Type = Event.GetStringField(TEXT("type"));
	const TArray<FToSee> After = WhatToSee(Event, Scene);
	const TArray<FToSee>& Wanted = After.IsEmpty() ? Before : After;
	// Whoever goes out of sight leaves a marker. To look there would only tear the player away from their soldier.
	if (Wanted.IsEmpty() || Type == TEXT("unit_lost"))
	{
		return;
	}
	const auto IsInLast = [this](const FToSee& Each)
	{ return Last.ContainsByPredicate([&Each](const FToSee& Other) { return Other.Name == Each.Name && Other.Point == Each.Point; }); };
	if (!Algo::AllOf(Wanted, IsInLast))
	{
		WithIt = Type == TEXT("enemy_sighted") ? Last : TArray<FToSee>();
		Last = Wanted;
	}
	Shown = &Scene;
	bIsNew = true;
}

void ABattleCamera::ShowLast()
{
	bIsHeld = false;
	bIsNew = HasLast();
}

void ABattleCamera::Forget()
{
	Last.Reset();
	WithIt.Reset();
	bIsNew = false;
}

bool ABattleCamera::IsHidden(const FView& From, const FToSee& Wanted) const
{
	TArray<FHitResult> Hits;
	GetWorld()->LineTraceMultiByObjectType(Hits, From.Eye(), Wanted.Point, FCollisionObjectQueryParams::AllObjects);
	return Hits.ContainsByPredicate([&](const FHitResult& Hit)
	{
		const UPiece* Piece = Cast<UPiece>(Hit.GetComponent());
		return Piece && Piece->List + TEXT(" ") + Piece->Key != Wanted.Name;
	});
}

bool ABattleCamera::Shows(const FView& From, const TArray<FToSee>& Wanted) const
{
	int32 Width = 0;
	int32 Height = 0;
	GetWorld()->GetFirstPlayerController()->GetViewportSize(Width, Height);
	const double Widest = FMath::Tan(FMath::DegreesToRadians(WidthOfView / 2));
	const double Highest = Widest * Height / Width;
	for (const FToSee& Each : Wanted)
	{
		// In the directions of the camera: X is ahead, Y is right and Z is up.
		const FVector There = From.Direction().UnrotateVector(Each.Point - From.Eye());
		const bool bIsInside = There.X > 0.0 && There.X < FarthestToSee && FMath::Abs(There.Y) < There.X * Widest * PartOfWidth
			&& FMath::Abs(There.Z) < There.X * Highest * PartOfHeight;
		if (!bIsInside || IsHidden(From, Each))
		{
			return false;
		}
	}
	return true;
}

void ABattleCamera::ShowFloorOf(const TArray<FToSee>& Wanted)
{
	int32 Level = 0;
	for (const FToSee& Each : Wanted)
	{
		Level = FMath::Max(Level, Each.Level);
	}
	if (Shown->GetHighestLevel() != Level)
	{
		Shown->SetHighestLevel(Level);
	}
}

TOptional<FView> ABattleCamera::FindView(const TArray<FToSee>& Wanted) const
{
	if (Shows(Goal, Wanted))
	{
		return Goal;
	}
	FBox Around(ForceInit);
	for (const FToSee& Each : Wanted)
	{
		Around += Each.Point;
	}
	FView Tried = Goal;
	Tried.Middle = Around.GetCenter();
	// First without turning, then a bit to each side, and from higher up only when nothing else shows them
	for (const double Pitch : {Goal.Pitch, 40.0, 50.0, 60.0, 70.0, 80.0})
	{
		for (const double Turn : {0.0, 20.0, -20.0, 40.0, -40.0, 60.0, -60.0, 90.0, -90.0, 120.0, -120.0, 150.0, -150.0, 180.0})
		{
			for (const double Distance : {FMath::Clamp(Goal.Distance, 1400.0, 2200.0), 2600.0, 3000.0})
			{
				Tried.Pitch = Pitch;
				Tried.Yaw = Goal.Yaw + Turn;
				Tried.Distance = Distance;
				if (Shows(Tried, Wanted))
				{
					return Tried;
				}
			}
		}
	}
	return {};
}

void ABattleCamera::Show()
{
	TOptional<FView> Found;
	if (!WithIt.IsEmpty())
	{
		TArray<FToSee> Both = Last;
		Both.Append(WithIt);
		ShowFloorOf(Both);
		Found = FindView(Both);
	}
	if (!Found)
	{
		ShowFloorOf(Last);
		Found = FindView(Last);
	}
	if (!Found)
	{
		// Something hides them from everywhere, so at least go there.
		Found = Goal;
		Found->Middle = Last[0].Point;
		Found->Pitch = 60.0;
	}
	if (Found->Eye() != Goal.Eye() || Found->Middle != Goal.Middle)
	{
		GlideTo(*Found);
	}
}

void ABattleCamera::Tick(float Seconds)
{
	Super::Tick(Seconds);
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	// 1 for the first key, -1 for the second one, and 0 for none or both
	const auto Keys = [Player](const FKey& Plus, const FKey& Minus)
	{ return (Player->IsInputKeyDown(Plus) ? 1.0 : 0.0) - (Player->IsInputKeyDown(Minus) ? 1.0 : 0.0); };
	const double Forward = Keys(EKeys::W, EKeys::S);
	const double Right = Keys(EKeys::D, EKeys::A);
	const double Around = Keys(EKeys::E, EKeys::Q);
	const double Up = Keys(EKeys::Z, EKeys::X);
	if (Forward != 0.0 || Right != 0.0 || Around != 0.0 || Up != 0.0)
	{
		bIsHeld = true;
		FView Moved = View;
		// From farther away, the same step looks smaller.
		const FVector Step = FRotator(0.0, View.Yaw, 0.0).RotateVector(FVector(Forward, Right, 0.0));
		Moved.Middle += Step * View.Distance * Seconds;
		Moved.Yaw += Around * DegreesPerSecond * Seconds;
		Moved.Pitch += Up * DegreesPerSecond / 2 * Seconds;
		Look(Moved);
	}
	if (bIsNew && !bIsHeld)
	{
		Show();
	}
	bIsNew = false;
	if (IsGliding())
	{
		Glided = FMath::Min(Glided + Seconds / SecondsToGlide, 1.0);
		const double Part = FMath::InterpEaseInOut(0.0, 1.0, Glided, 2.0);
		View.Middle = FMath::Lerp(Start.Middle, Goal.Middle, Part);
		View.Yaw = FMath::Lerp(Start.Yaw, Goal.Yaw, Part);
		View.Pitch = FMath::Lerp(Start.Pitch, Goal.Pitch, Part);
		View.Distance = FMath::Lerp(Start.Distance, Goal.Distance, Part);
		Place();
	}
}

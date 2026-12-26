#include "BattleCamera.h"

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
}

ABattleCamera::ABattleCamera()
{
	PrimaryActorTick.bCanEverTick = true;
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	RootComponent = Camera;
	// Otherwise, black bars fill a window that is not 16 to 9.
	Camera->SetConstraintAspectRatio(false);
	// From the left side of the window to the right one, whatever shape it has
	Camera->SetFieldOfView(60.0f);
	Camera->SetAspectRatioAxisConstraint(AspectRatio_MaintainXFOV);
	Camera->bOverrideAspectRatioAxisConstraint = true;
	// Otherwise, Unreal changes all colors, as film does. Then they would not be those of docs/colors.md.
	FPostProcessSettings& Colors = Camera->PostProcessSettings;
	Colors.bOverride_ToneCurveAmount = Colors.bOverride_ExpandGamut = Colors.bOverride_BlueCorrection = true;
	Colors.ToneCurveAmount = Colors.ExpandGamut = Colors.BlueCorrection = 0.0f;
	Look(View);
}

void ABattleCamera::Look(const FView& NewView)
{
	View = NewView;
	View.Pitch = FMath::Clamp(View.Pitch, LowestPitch, HighestPitch);
	View.Distance = FMath::Clamp(View.Distance, Nearest, Farthest);
	const FRotator Direction(-View.Pitch, View.Yaw, 0.0);
	SetActorLocationAndRotation(View.Middle - Direction.Vector() * View.Distance, Direction);
}

void ABattleCamera::LookAt(const FVector& Middle)
{
	FView Moved = View;
	Moved.Middle = Middle;
	Look(Moved);
}

void ABattleCamera::Zoom(double Factor)
{
	FView Moved = View;
	Moved.Distance *= Factor;
	Look(Moved);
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
	if (Forward == 0.0 && Right == 0.0 && Around == 0.0 && Up == 0.0)
	{
		return;
	}
	FView Moved = View;
	// From farther away, the same step looks smaller.
	const FVector Step = FRotator(0.0, View.Yaw, 0.0).RotateVector(FVector(Forward, Right, 0.0));
	Moved.Middle += Step * View.Distance * Seconds;
	Moved.Yaw += Around * DegreesPerSecond * Seconds;
	Moved.Pitch += Up * DegreesPerSecond / 2 * Seconds;
	Look(Moved);
}

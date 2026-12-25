#pragma once

#include "GameFramework/Actor.h"

#include "BattleCamera.generated.h"

class UCameraComponent;

/** Where the camera looks, and from where. */
struct FView
{
	/** The point in the middle of the picture, in centimeters. */
	FVector Middle = FVector::ZeroVector;
	/** Which way it looks: 0 is east, and 90 is south. */
	double Yaw = -60.0;
	/** How far down it looks: 0 is along the ground, and 90 is straight down. */
	double Pitch = 40.0;
	/** From the camera to the middle. */
	double Distance = 2600.0;
};

/** The player moves it by hand: W, A, S and D over the ground, Q and E around, R and F up and down, and the wheel. */
UCLASS()
class ABattleCamera : public AActor
{
	GENERATED_BODY()

public:
	ABattleCamera();
	virtual void Tick(float Seconds) override;

	void Look(const FView& NewView);
	/** Move the point in the middle, and keep the direction and the distance. */
	void LookAt(const FVector& Middle);
	void Zoom(double Factor);
	const FView& GetView() const { return View; }

private:
	UPROPERTY()
	TObjectPtr<UCameraComponent> Camera;

	FView View;
};

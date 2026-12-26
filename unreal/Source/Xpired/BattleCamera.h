#pragma once

#include "GameFramework/Actor.h"

#include "BattleCamera.generated.h"

class ABattleScene;
class FJsonObject;
class UCameraComponent;
struct FThing;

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

	[[nodiscard]] FRotator Direction() const { return {-Pitch, Yaw, 0.0}; }
	[[nodiscard]] FVector Eye() const { return Middle - Direction().Vector() * Distance; }
};

/** Somebody or something that has to be in the picture. */
struct FToSee
{
	FVector Point = FVector::ZeroVector;
	/** What is there, such as "units 3" or "obstacles 7", or nothing. It cannot be in its own way. */
	FString Name;
	int32 Level = 0;
};

/**
 * The player moves it by hand: W, A, S and D over the ground, Q and E around, Z and X up and down, and the wheel.
 *
 * It also goes by itself to where something happens, and shows who did it to whom. The player wins: after a move by
 * hand it stays where it is until their next order, because whoever moves it wants to look at something.
 *
 * The library says where something happens, as far as the team knows. So after a shot out of the dark, it shows from
 * where the shot comes, and not where the shooter is.
 */
UCLASS()
class ABattleCamera : public AActor
{
	GENERATED_BODY()

public:
	ABattleCamera();
	virtual void Tick(float Seconds) override;

	/** Be there at once. */
	void Look(const FView& NewView);
	/**
	 * Glide to a view that shows this unit, whose name is such as "units 3", unless the present one does. When a battle has
	 * just begun, the camera is there at once, with the unit in the middle.
	 */
	void LookAt(const FThing& Unit, const FString& Name);
	void Zoom(double Factor);
	const FView& GetView() const { return View; }
	/** Where it will be when it has arrived. */
	const FView& GetGoal() const { return Goal; }
	bool IsGliding() const { return Glided < 1.0; }

	/** What somebody has to see to understand a change: what is where it happens. It is empty when there is nothing to see. */
	static TArray<FToSee> WhatToSee(const FJsonObject& Change, const ABattleScene& Scene);
	/**
	 * Go to where a change has happened with the next frame, unless the player moves the camera or already sees it well.
	 * `Before` is what there was to see before the scene changed, for what is gone now.
	 */
	void Follow(const FJsonObject& Change, const TArray<FToSee>& Before, ABattleScene& Scene);
	/** Follow again, because the player has given an order. */
	void FollowAgain() { bIsHeld = false; }
	/** Go to where the last thing happened, even if the player has moved the camera. */
	void ShowLast();
	bool HasLast() const { return !Last.IsEmpty(); }
	/** Forget what happened, because another battle begins. */
	void Forget();
	/** How long it has looked for a view at most, in seconds. Nothing moves on the screen meanwhile. */
	double GetLongestSearch() const { return LongestSearch; }

private:
	static FToSee ToSee(const FThing& Unit, const FString& Name);
	/** Glide to a view that shows the last thing that happened, unless the present one does. */
	void Show();
	/** Find a view that shows all of them, as near to the present one as possible. */
	TOptional<FView> FindView(const TArray<FToSee>& Wanted);
	/** The view for when something hides them from everywhere: at least go there. */
	FView FromAbove(const TArray<FToSee>& Wanted) const;
	/** Hide the roof above them. */
	void ShowFloorOf(const TArray<FToSee>& Wanted);
	/** Whether all of them are in the picture, large enough, and with nothing in the way. */
	bool Shows(const FView& From, const TArray<FToSee>& Wanted) const;
	bool IsHidden(const FView& From, const FToSee& Wanted) const;
	void GlideTo(const FView& NewView);
	void Place();

	UPROPERTY()
	TObjectPtr<UCameraComponent> Camera;

	/** Where it is now, where it came from and where it goes. */
	FView View;
	FView Start;
	FView Goal;
	/** How much of the way it has gone, from 0 to 1 */
	double Glided = 1.0;
	/** Whether the player has moved the camera since their last order. */
	bool bIsHeld = false;
	/** What there was to see when the last thing happened. After a shot, this stays the shot when it hurts or kills somebody. */
	TArray<FToSee> Last;
	/** When somebody comes into view: what there was to see before, which is mostly who has just walked and sees them now */
	TArray<FToSee> WithIt;
	/** Whether the camera still has to go there. */
	bool bIsNew = false;
	/** Whether a battle has just begun. The camera is still where the last one was, or at a corner of the map. */
	bool bBegins = true;
	double LongestSearch = 0.0;
	UPROPERTY()
	TObjectPtr<ABattleScene> Shown;
};

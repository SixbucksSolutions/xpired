#pragma once

#include "Subsystems/WorldSubsystem.h"
#include "TimerManager.h"

#include "PictureTaker.generated.h"

/**
 * Lets a program see what a player would see. When the game is started with `-Picture=FILE.png`, it saves
 * a picture of what its window shows, and quits. Without that, this does nothing.
 */
UCLASS()
class UPictureTaker : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void OnWorldBeginPlay(UWorld& World) override;

private:
	void TakeWhenReady();

	FString File;
	FTimerHandle Timer;
};

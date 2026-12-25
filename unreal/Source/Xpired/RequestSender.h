#pragma once

#include "Subsystems/GameInstanceSubsystem.h"

#include "RequestSender.generated.h"

/**
 * Lets a program play in the finished game, to see that battles go the same way in it as outside. When the
 * game is started with `-Requests=FILE -Answers=FILE`, it sends every line of the first file to the
 * `SimMediator`, and writes each answer into a line of the second one, exactly as it came. `BATTLE_ID` in a
 * request stands for the last battle that an answer has named. Unless it also takes a picture, the game quits
 * then. Without these options, this does nothing.
 */
UCLASS()
class URequestSender : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
};

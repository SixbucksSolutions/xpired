#pragma once

#include "GameFramework/GameModeBase.h"

#include "XpiredGameMode.generated.h"

/** Puts everything into the empty level when the game starts, and begins a battle. */
UCLASS()
class AXpiredGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AXpiredGameMode();

protected:
	virtual void BeginPlay() override;
};

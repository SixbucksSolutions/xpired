#pragma once

#include "GameFramework/GameModeBase.h"

#include "XpiredGameMode.generated.h"

class UTextureCube;

/** Puts everything into the empty level when the game starts, and begins a battle. */
UCLASS()
class AXpiredGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AXpiredGameMode();

protected:
	virtual void BeginPlay() override;

private:
	void PlaceLights();

	UPROPERTY()
	TObjectPtr<UTextureCube> Gray;
};

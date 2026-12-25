#pragma once

#include "GameFramework/HUD.h"

#include "BattleHud.generated.h"

/** Writes everything that the player reads: whose turn it is, what happened, who is who, and what the keys do. */
UCLASS()
class ABattleHud : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;

private:
	/** Write a line on a dark ground, and return how high it is. With `bIsAbove`, its middle is right above the point. */
	float Write(const FString& Text, const FLinearColor& Color, float X, float Y, bool bIsAbove = false);
};

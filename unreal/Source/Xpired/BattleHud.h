#pragma once

#include "Fonts/SlateFontInfo.h"
#include "GameFramework/HUD.h"

#include "BattleHud.generated.h"

struct FThing;

/** Writes everything that the player reads: whose turn it is, what happened, who is who, and what the keys do. */
UCLASS()
class ABattleHud : public AHUD
{
	GENERATED_BODY()

public:
	ABattleHud();
	virtual void DrawHUD() override;

	/** Where every text is in the window. None may touch another one. */
	const TArray<FBox2D>& GetPlates() const { return Plates; }

private:
	/** Break a text into lines that are not wider than this. */
	TArray<FString> Wrap(const FString& Text, float Width) const;
	/** Write some lines on a dark plate, and return how high it is. */
	float Write(const TArray<FString>& Lines, const FSlateFontInfo& Font, uint32 Color, const FVector2D& Corner);
	/** Move a plate up or down until it lies on no other one. Return whether there is room for it in the window. */
	bool FindRoom(FVector2D& Corner, const FVector2D& Size, bool bIsUp) const;
	/** Write who somebody is above their head, with a small bar for each point of health that they can have. */
	void WriteLabel(const FThing& Thing, const FVector2D& Middle);
	void DrawLine(const FString& Line, const FSlateFontInfo& Font, uint32 Color, const FVector2D& Corner);
	FVector2D Measure(const FString& Text, const FSlateFontInfo& Font) const;

	UPROPERTY()
	TObjectPtr<UFont> Inter;
	FSlateFontInfo Medium;
	FSlateFontInfo SemiBold;
	/** How high a line is, in pixels */
	double TextSize = 0.0;
	TArray<FBox2D> Plates;
};

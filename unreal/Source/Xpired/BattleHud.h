#pragma once

#include "Fonts/SlateFontInfo.h"
#include "GameFramework/HUD.h"

#include "BattleHud.generated.h"

class ABattleController;
class ABattleScene;
struct FButton;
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
	/** Every line of text that is in the window, in the order in which it was drawn. */
	const TArray<FString>& GetTexts() const { return Texts; }
	/** Where the news is that the player has to read before anything else. It is empty without any. */
	const FBox2D& GetNewsPlate() const { return News; }
	/** Every button that is in the window now, and where it is. */
	const TArray<TPair<const FButton*, FBox2D>>& GetButtons() const { return Buttons; }
	/** The button at a point of the window, or null. */
	const FButton* ButtonAt(const FVector2D& Point) const;

private:
	/** Break a text into lines that are not wider than this. */
	static TArray<FString> Wrap(const FString& Text, const FSlateFontInfo& Font, float Width);
	/** Write some lines on a dark plate, and return how high it is. */
	float Write(
		const TArray<FString>& Lines, const FSlateFontInfo& Font, uint32 Color, const FVector2D& Corner);
	/** Move a plate up or down until it lies on no other one. Return whether there is room for it in the window. */
	bool FindRoom(FVector2D& Corner, const FVector2D& Size, bool bIsUp) const;
	/** Draw a row of buttons for what the player can do now, or more rows from the bottom up. Return where the next one would go. */
	double WriteButtons(const ABattleController& Player, double Bottom);
	/** Write at the bottom what the keys without a button do, and return where that begins. */
	double WriteHelp(float Width);
	/** Write what the player has to read before anything else, between what is at the top and the buttons. */
	void WriteNews(const ABattleController& Player, float Width, double Top, double Bottom);
	/** Write who everybody in the window is. */
	void WriteLabels(const ABattleScene& Scene);
	/** Write who somebody is above their head, with a small bar for each point of health that they can have. */
	void WriteLabel(const FThing& Thing, const FVector2D& Middle);
	void DrawLine(const FString& Line, const FSlateFontInfo& Font, uint32 Color, const FVector2D& Corner);
	static FVector2D Measure(const FString& Text, const FSlateFontInfo& Font);

	UPROPERTY()
	TObjectPtr<UFont> Inter;
	FSlateFontInfo Medium;
	FSlateFontInfo SemiBold;
	/** How high a line is, in pixels */
	double TextSize = 0.0;
	TArray<FBox2D> Plates;
	FBox2D News;
	TArray<FString> Texts;
	TArray<TPair<const FButton*, FBox2D>> Buttons;
};

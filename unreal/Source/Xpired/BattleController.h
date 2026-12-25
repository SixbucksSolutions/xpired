#pragma once

#include "Dom/JsonObject.h"
#include "GameFramework/PlayerController.h"

#include "BattleController.generated.h"

class ABattleCamera;
class ABattleScene;
class UAdapter;

/** What a click on the screen came to. */
struct FClick
{
	/** What it hit, as the library wants it, such as {"tile":[4,5,0]}. It is empty when it hit nothing. */
	FString On;
	/** The order that it gave, or nothing. */
	FString Order;
};

/**
 * Takes the clicks and keys of the player, sends orders, and lets the scene show what comes of them, one event
 * after the other. Which order a click means is for the library to say.
 *
 * As long as events wait to be shown, the player cannot give another order.
 */
UCLASS()
class ABattleController : public APlayerController
{
	GENERATED_BODY()

public:
	ABattleController();
	virtual void Tick(float Seconds) override;

	/** Begin a battle with a request, which is `start_random` or `load`, and show it as it is now. */
	void Begin(const FString& Request);
	/** Begin a new battle on a new map. */
	void NewBattle();
	/** Show the battle as it was after this many events. */
	void ShowAt(int32 At);
	/** Show everything that came after what is on the screen, one event after the other. */
	void ShowLater();
	/** Do what a click with the mouse at this point of the window does. */
	FClick Click(const FVector2D& Point);

	bool IsBusy() const { return Next < Changes.Num(); }
	/** Show the next event now. */
	void ShowNext();

	/** What the player reads: the newest lines, the last one at the end. */
	const TArray<FString>& GetLines() const { return Lines; }
	/** Whose turn it is, or nothing before the battle. */
	const FString& GetTurn() const { return Turn; }
	/** How many events are shown. */
	int32 GetShown() const { return Shown; }

	/** Is called whenever something new is on the screen. */
	TFunction<void()> OnShown = [] {};

	UPROPERTY()
	TObjectPtr<ABattleScene> BattleScene;

	UPROPERTY()
	TObjectPtr<ABattleCamera> BattleCamera;

protected:
	virtual void SetupInputComponent() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	/** Send a request about the open battle. What goes wrong is told to the player, and nothing is returned. */
	TSharedPtr<FJsonObject> Ask(const TCHAR* What, const FString& Fields);
	TSharedPtr<FJsonObject> Take(const FString& Request);
	void GiveOrder(const FString& Order);
	void ReadTurn(const FJsonObject& Answer);
	void Say(const FString& Line);
	void Choose(const FString& Unit);
	/** Show the floor of the chosen unit, and nothing above it. Otherwise, a roof would hide who is inside. */
	void ShowFloor();
	/** Choose the next living unit of the team after the one that is chosen now. */
	void ChooseNext();

	void ClickWithMouse();
	void EndTurn();
	void ShowRest();
	void ShowMoreLevels();
	void ShowFewerLevels();
	void ZoomIn();
	void ZoomOut();
	void Quit();

	FString Battle;
	FString Chosen;
	FString Turn;
	TArray<FString> Lines;
	/** The events that the last order brought, and which one of them comes next. */
	TArray<TSharedPtr<FJsonValue>> Changes;
	int32 Next = 0;
	int32 Known = 0;
	int32 Shown = 0;
	double SecondsToNext = 0.0;
	/** Where the chosen unit was when its floor was shown. The player may have changed that since. */
	int32 Floor = 0;
};

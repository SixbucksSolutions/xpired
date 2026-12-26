#pragma once

#include "Dom/JsonObject.h"
#include "GameFramework/PlayerController.h"

#include "BattleController.generated.h"

class ABattleCamera;
class ABattleController;
class ABattleScene;
class UPiece;

/** What a click on the screen came to. */
struct FClick
{
	/** What it hit, as the library wants it, such as {"tile":[4,5,0]}. It is empty when it hit nothing. */
	FString On;
	/** The order that it gave, or nothing. */
	FString Order;
};

/** Something that the player can do with a key, or with a click on its button in the window. */
struct FButton
{
	FKey Key;
	/** What is on the button, after the name of the key. */
	const TCHAR* Text = nullptr;
	void (ABattleController::*Action)() = nullptr;
	/** Whether it does anything now. There is a button only then. */
	bool (ABattleController::*IsOffered)() const = nullptr;
};

/**
 * Takes the clicks and keys of the player, sends orders, and lets the scene show what comes of them, one event
 * after the other. Which order a click means and what a unit can do is for the library to say.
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
	virtual void EndPlay(EEndPlayReason::Type Reason) override;

	/** Go on with the last battle if it is not over, and begin a new one otherwise. */
	void Start();
	/** Begin a battle with a request, which is `start_random` or `load`, and show it as it is now. Return whether it worked. */
	bool Begin(const FString& Request);
	/** Show the battle as it was after this many events. */
	void ShowAt(int32 At);
	/** Show everything that came after what is on the screen, one event after the other. */
	void ShowLater();
	/** Do what a click with the mouse at this point of the window does. */
	FClick Click(const FVector2D& Point);
	/** Show what the grenade would do at this point of the window, if the chosen unit is about to throw one. */
	void Aim(const FVector2D& Point);

	bool IsBusy() const { return Next < Changes.Num(); }
	/** Whether the player still looks at the last event. They can already give an order. */
	bool IsShowing() const { return bIsShowing; }
	/** Show every event that is left, without a pause. */
	void ShowRest();
	/** End what is only there while events are shown. */
	void StopShowing();
	void GiveOrder(const FString& Order);
	/** Show the next event now. */
	void ShowNext();

	/** What the player reads: the newest lines, the last one at the end. */
	const TArray<FString>& GetLines() const { return Lines; }
	/** Whose turn it is, or nothing before the battle. */
	const FString& GetTurn() const { return Turn; }
	/**
	 * What the chosen unit still has: actions and shots. While it aims with a grenade, this says what that would do.
	 * It is empty when nobody can do anything.
	 */
	FString GetSupplies() const;
	/** What the player has to read before anything else, or nothing: who has won, a warning or a question. */
	FString GetNews() const;
	/** Whether the news is only how the battle has ended. Everything else MUST NOT cover what it is about. */
	bool IsEnding() const { return !IsAsked() && Warning.IsEmpty(); }
	/** How many events are shown. */
	int32 GetShown() const { return Shown; }

	/** Everything that there is a key for, apart from the camera. */
	static TConstArrayView<FButton> AllButtons();
	/** Do what the button with this key is for, if there is one now. */
	void Press(const FKey& Key);
	bool IsOffered(const FButton& Button) const { return (this->*Button.IsOffered)(); }

	/** Is called whenever something new is on the screen. */
	TFunction<void()> OnShown = [] {};
	/** Whether a grenade is aimed with the mouse. The checks say themselves where to aim. */
	bool bAimsWithMouse = true;

	UPROPERTY()
	TObjectPtr<ABattleScene> BattleScene;

	UPROPERTY()
	TObjectPtr<ABattleCamera> BattleCamera;

protected:
	virtual void SetupInputComponent() override;

private:
	/** Send a request. Return the answer, or nothing after a problem, which is told to the player. */
	TSharedPtr<FJsonValue> Take(const FString& Request);
	/** The same for a request about the open battle. */
	TSharedPtr<FJsonObject> Ask(const TCHAR* What, const FString& Fields);
	/** Read from an answer what the units can do next, and whether the battle is over. */
	void ReadChoices(const FJsonObject& Answer);
	/** What the chosen unit can do now, or null. */
	TSharedPtr<FJsonObject> ChoicesNow() const;
	/** Show where the chosen unit can walk and whom it can shoot, or nothing while others move. */
	void ShowChoices();
	void ReadTurn(const FJsonObject& Answer);
	/** What there is at a point of the window, or null. */
	const UPiece* PieceAt(const FVector2D& Point) const;
	/** Ask which order a click on something means. */
	TSharedPtr<FJsonObject> AskAbout(const FString& On);
	/** Show what a grenade would do with this order, or nothing without one. */
	void ShowPreview(const TSharedPtr<FJsonObject>& Order);
	/** Everybody of the team in a building that would be about to collapse, by name. */
	TArray<FString> OursInDanger() const;
	void Say(const FString& Line);
	void Choose(const FString& Unit);
	/** Show the floor of the chosen unit, and nothing above it. Otherwise, a roof would hide who is inside. */
	void ShowFloor();
	void ShowLevel(int32 NewLevel);
	/** Show every floor, or only those up to that of the chosen soldier. */
	void ShowOrHideRoofs();
	void ShowLast();
	bool HasLast() const;
	/** Close the open battle. Return whether that worked. If not, the player is asked whether to lose what is not saved. */
	bool Close();

	void ClickWithMouse();
	/** Choose the next living unit of the team after the one that is chosen now. */
	void ChooseNext();
	/** Choose the next living soldier, and stay with the camera where it is. */
	void ChooseLiving();
	void EndTurn();
	void Reload();
	void Watch();
	/** Let the next click throw a grenade, and not walk or shoot. */
	void StartThrowing();
	void StopThrowing();
	/** Throw it, although a building could fall on people of the team. */
	void ThrowAnyway();
	/** Take back the question, and lose nothing. Whoever was about to throw a grenade can aim again. */
	void TakeBack();
	/** Take back the question if there is one, and stop aiming otherwise. */
	void GoBack();
	/** The newest save that has no problem, or null. Without any save, only somebody who wants one is told. */
	TSharedPtr<FJsonObject> FindLastSave(bool bIsWanted);
	void Load(const FJsonObject& Save);
	/** Go on with the newest save that can be loaded. */
	void LoadLast();
	/** Begin a new battle on a new map. */
	void NewBattle();
	/** Do what the player wanted, although a part of the open battle is not saved. */
	void LoseRest();
	void ShowMoreLevels();
	void ShowFewerLevels();
	void ZoomIn();
	void ZoomOut();
	void Quit();

	// NOLINTNEXTLINE(readability-convert-member-functions-to-static): The list of buttons takes only methods
	bool Always() const { return true; }
	bool IsQuiet() const { return !IsBusy(); }
	bool CanBeginAgain() const { return IsQuiet() && !IsAsked(); }
	bool CanGoBack() const { return IsAsked() || bIsThrowing; }
	bool CanQuit() const { return !CanGoBack(); }
	bool CanCommand() const { return !IsBusy() && !Choices.IsEmpty(); }
	bool CanReload() const;
	bool CanWatch() const;
	bool CanThrow() const;
	bool IsThrowing() const { return bIsThrowing; }
	bool IsAsked() const { return !Question.IsEmpty(); }
	bool IsAskedToThrow() const { return !Dangerous.IsEmpty(); }
	bool IsAskedToLose() const { return IsAsked() && !IsAskedToThrow(); }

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
	bool bIsShowing = false;
	/** What each unit of the team can do after the last event that is known, as the library says it. */
	TArray<TSharedPtr<FJsonValue>> Choices;
	/** Who has won, or nothing before the end. */
	FString Ending;
	/** The highest floor that the player wants to see. While something happens elsewhere, the camera may show another one. */
	int32 Level = 0;
	/** Where the chosen unit was when its floor was shown. The player may have changed that since. */
	int32 Floor = 0;
	bool bIsThrowing = false;
	/** What the player aims at, and what the library says that a grenade would do there. */
	FString AimedAt;
	TSharedPtr<FJsonObject> Preview;
	/** The order to throw that waits until the player has answered the question, or nothing. */
	FString Dangerous;
	/** What to ask the player when something would be lost, and what to do again if they agree. */
	FString Question;
	/** Everything that the player has to know apart from the battle, such as that it could not be saved. It stays until the next order. */
	FString Warning;
	TFunction<void()> Again;
};

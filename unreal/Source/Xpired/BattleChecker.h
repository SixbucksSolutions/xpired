#pragma once

#include "Dom/JsonObject.h"
#include "GameFramework/Actor.h"

#include "BattleChecker.generated.h"

class ABattleController;

/**
 * Lets a program play in the finished game and see what a player would see. It is only there when the game is
 * started with `-Steps=FILE -Report=FILE`. Each line of the first file is one step:
 *
 *   {"begin":{"load":{...}}}      Begin a battle with this request.
 *   {"start":true}                Do what the game does when a player starts it.
 *   {"show_at":1}                 Show the battle as it was after so many events.
 *   {"show_later":true}           Show each event after that.
 *   {"look":{"middle":[x,y,z],"yaw":-60,"pitch":35,"distance":1600}}   Move the camera.
 *   {"click":[x,y,z]}             Click where the camera shows this point of the world, in centimeters.
 *   {"aim":[x,y,z]}               Aim there with a grenade.
 *   {"button":"Enter"}            Click the button of this key in the window, if it is there.
 *   {"key":"Enter"}               Press a key.
 *   {"order":{...}}               Give an order without a click.
 *   {"wait":0.5}                  Do nothing for so many seconds.
 *   {"hold":"W"}                  Hold a key down for some frames, or with "seconds" for so long.
 *   {"picture":"FILE.png"}        Save a picture of the window.
 *
 * With `"at_once":true` in it, a step does not wait until the events before it are shown.
 *
 * The report has two lines for each step: one with the longest pause after it and where the camera is, and one with
 * what the player can do and read when everything is shown. Both say where the camera goes and who is hidden from there.
 * It also has one for each event that is shown, with everything that stands on the screen then. unreal/screen.py
 * compares it with what should be there. The game quits after the last step.
 */
UCLASS()
class ABattleChecker : public AActor
{
	GENERATED_BODY()

public:
	ABattleChecker();
	virtual void Tick(float Seconds) override;

protected:
	virtual void BeginPlay() override;

private:
	void Take(const FJsonObject& Step);
	void Click(const FVector& World);
	void ClickButton(const FString& Key);
	void ClickAt(const FVector2D& OnScreen);
	void Press(const FString& Key, EInputEvent Event);
	void TakePicture(const FString& File);
	void Write(const TCHAR* What, const FString& Json);
	void WriteScreen();
	/** Say where the camera goes, and what hides whom from there, asked of Unreal. */
	FString DescribeGoal() const;
	/** Write what the player can do, now that everything is shown. */
	void WriteState();

	ABattleController* Player = nullptr;
	FString Report;
	TArray<TSharedPtr<FJsonObject>> Steps;
	int32 Next = 0;
	/** The step that everything on the screen came from. Its events may be shown long after it was taken. */
	int32 Current = 0;
	/** Whether the report still needs the line for that step. */
	bool bIsUnderWay = false;
	/** A key reaches the game one frame later, and so does the new view of a camera that has moved. */
	int32 FramesToWait = 0;
	/** The longest pause since the step began, in seconds: this is what a player feels. */
	double LongestFrame = 0.0;
	double SecondsToWait = 0.0;
	/** The key that is held down. */
	FString Held;
	double LastTick = 0.0;
	bool bWaitsForFile = false;
	/** How much of this frame went into the report. No player has to wait for that. */
	double SecondsToWrite = 0.0;
};

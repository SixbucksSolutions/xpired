#include "XpiredGameMode.h"

#include "BattleCamera.h"
#include "BattleChecker.h"
#include "BattleController.h"
#include "BattleHud.h"
#include "BattleScene.h"
#include "Engine/World.h"
#include "TestOption.h"

AXpiredGameMode::AXpiredGameMode()
{
	// No pawn, which would bring a camera and a shape of its own.
	DefaultPawnClass = nullptr;
	PlayerControllerClass = ABattleController::StaticClass();
	HUDClass = ABattleHud::StaticClass();
}

void AXpiredGameMode::BeginPlay()
{
	Super::BeginPlay();
	ABattleController* Player = CastChecked<ABattleController>(GetWorld()->GetFirstPlayerController());
	Player->BattleScene = GetWorld()->SpawnActor<ABattleScene>();
	Player->BattleCamera = GetWorld()->SpawnActor<ABattleCamera>();
	Player->SetViewTarget(Player->BattleCamera);
	if (!TestOption(TEXT("Steps=")).IsEmpty())
	{
		GetWorld()->SpawnActor<ABattleChecker>();
	}
	// Otherwise, a program sends the requests, and a battle of our own would close the one that it plays.
	else if (TestOption(TEXT("Requests=")).IsEmpty())
	{
		Player->NewBattle();
	}
}

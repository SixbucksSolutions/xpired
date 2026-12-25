#include "XpiredGameMode.h"

#include "BattleCamera.h"
#include "BattleChecker.h"
#include "BattleController.h"
#include "BattleHud.h"
#include "BattleScene.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "Engine/TextureCube.h"
#include "Engine/World.h"
#include "TestOption.h"
#include "UObject/ConstructorHelpers.h"

AXpiredGameMode::AXpiredGameMode()
{
	// No pawn, which would bring a camera and a shape of its own.
	DefaultPawnClass = nullptr;
	PlayerControllerClass = ABattleController::StaticClass();
	HUDClass = ABattleHud::StaticClass();
	// Packaging takes it along because a constructor loads it.
	static ConstructorHelpers::FObjectFinder<UTextureCube> Texture(
		TEXT("/Engine/EngineResources/GrayLightTextureCube.GrayLightTextureCube"));
	Gray = Texture.Object;
}

void AXpiredGameMode::BeginPlay()
{
	Super::BeginPlay();
	PlaceLights();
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

void AXpiredGameMode::PlaceLights()
{
	ADirectionalLight* Sun = GetWorld()->SpawnActor<ADirectionalLight>();
	Sun->SetMobility(EComponentMobility::Movable);
	// From this angle, each side of a box gets another amount of light, so that one can tell them apart. An
	// angle given to SpawnActor would be added to the one that every new light of this kind has already.
	Sun->SetActorRotation(FRotator(-55.0, 25.0, 0.0));
	Sun->GetLightComponent()->SetIntensity(1.5f);

	// The same light from everywhere, so that nothing is black in the shadow.
	ASkyLight* Sky = GetWorld()->SpawnActor<ASkyLight>();
	USkyLightComponent* Light = Sky->GetLightComponent();
	Light->SetMobility(EComponentMobility::Movable);
	Light->SourceType = SLS_SpecifiedCubemap;
	Light->SetCubemap(Gray);
	Light->SetIntensity(0.65f);
}

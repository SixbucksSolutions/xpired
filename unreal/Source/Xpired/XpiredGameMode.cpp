#include "XpiredGameMode.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

AXpiredGameMode::AXpiredGameMode()
{
	// No pawn, which would bring a camera and a shape of its own.
	DefaultPawnClass = nullptr;

	// Packaging takes along only what something refers to. A path in a text is no reference, but
	// what a constructor loads in this way is.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Mesh(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Material(
		TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	BoxMesh = Mesh.Object;
	BoxMaterial = Material.Object;
}

void AXpiredGameMode::BeginPlay()
{
	Super::BeginPlay();
	PlaceBox();
	PlaceLight();
	PlaceCamera();
}

void AXpiredGameMode::PlaceBox()
{
	AStaticMeshActor* Box = GetWorld()->SpawnActor<AStaticMeshActor>();
	// Unreal refuses to give a mesh to an actor that is not movable once the game runs.
	Box->SetMobility(EComponentMobility::Movable);
	UStaticMeshComponent* Shape = Box->GetStaticMeshComponent();
	Shape->SetStaticMesh(BoxMesh);
	// unreal/picture.py looks for this orange.
	Shape->CreateDynamicMaterialInstance(0, BoxMaterial)
		->SetVectorParameterValue(TEXT("Color"), FLinearColor(1.0f, 0.25f, 0.02f));
}

void AXpiredGameMode::PlaceLight()
{
	ADirectionalLight* Light = GetWorld()->SpawnActor<ADirectionalLight>();
	Light->SetMobility(EComponentMobility::Movable);
	// The camera sees the top and two sides of the box. From this angle, each of them gets another
	// amount of light, so that one can tell them apart. An angle given to SpawnActor would be added to
	// the one that every new light of this kind has already.
	Light->SetActorRotation(FRotator(-50.0, 20.0, 0.0));
	// Lux. The usual 10 turn the orange into white, because the camera does not adapt to the light.
	Light->GetLightComponent()->SetIntensity(3.0f);
}

void AXpiredGameMode::PlaceCamera()
{
	// Centimeters, and the box is 100 wide with its middle at zero.
	const FVector Place(-250.0, -250.0, 220.0);
	ACameraActor* Camera = GetWorld()->SpawnActor<ACameraActor>(Place, (-Place).Rotation());
	// Otherwise, black bars fill a window that is not 16 to 9.
	Camera->GetCameraComponent()->SetConstraintAspectRatio(false);
	GetWorld()->GetFirstPlayerController()->SetViewTarget(Camera);
}

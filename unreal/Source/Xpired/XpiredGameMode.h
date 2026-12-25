#pragma once

#include "GameFramework/GameModeBase.h"

#include "XpiredGameMode.generated.h"

class UMaterialInterface;
class UStaticMesh;

/** Puts everything into the empty level when the game starts: a box, a light and a camera. */
UCLASS()
class AXpiredGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AXpiredGameMode();

protected:
	virtual void BeginPlay() override;

private:
	void PlaceBox();
	void PlaceLight();
	void PlaceCamera();

	// Unreal deletes an object that no UPROPERTY points to, even while a plain pointer still does.
	UPROPERTY()
	TObjectPtr<UStaticMesh> BoxMesh;

	UPROPERTY()
	TObjectPtr<UMaterialInterface> BoxMaterial;
};

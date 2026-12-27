#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "EciSimGameMode.generated.h"

/** Deneme sahasını kurar, sürülebilen her türden birini yan yana koyar. */
UCLASS()
class AEciSimGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AEciSimGameMode();
	virtual void StartPlay() override;
	virtual void RestartPlayer(AController* NewPlayer) override {}  // oyuncu, sahnedeki araçlardan birini alır
};

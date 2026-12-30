#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "AISimGameModeBase.generated.h"

/** Turkiye oyun kipi: varsayilan pawn = ucus kamerasi. */
UCLASS()
class AISIM_API AAISimGameModeBase : public AGameModeBase
{
	GENERATED_BODY()

public:
	AAISimGameModeBase();
};

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "EciSimGameMode.generated.h"

class ASimEntity;
struct FSimTypeInfo;

/** Deneme sahasını kurar; istenen türü sahaya getirir. */
UCLASS()
class AEciSimGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AEciSimGameMode();
	virtual void StartPlay() override;
	virtual void RestartPlayer(AController* NewPlayer) override {}  // oyuncu aracını listeden seçer

	/** Tür sahadaysa onu verir, değilse yerine koyar. Current silinmez. */
	ASimEntity* Bring(const FSimTypeInfo& Type, const ASimEntity* Current);

private:
	static constexpr int32 Kept = 3;  // aynı anda sahada duran araç
	struct FParked
	{
		TWeakObjectPtr<ASimEntity> Entity;
		int32 Slot = 0;
	};
	TArray<FParked> Parked;  // eskiden yeniye
};

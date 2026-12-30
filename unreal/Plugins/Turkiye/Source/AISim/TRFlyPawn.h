// Turkiye ucus kamerasi: DefaultPawn (WASD + fare, E/Q yukari/asagi) + hizi zemin ustu yukseklige gore olcekler.
// Fare tekerlegi hiz carpanini 1.5x adimlarla degistirir (0.05..20), Shift basiliyken x4.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/DefaultPawn.h"
#include "TRFlyPawn.generated.h"

UCLASS()
class AISIM_API ATRFlyPawn : public ADefaultPawn
{
	GENERATED_BODY()

public:
	ATRFlyPawn(const FObjectInitializer& ObjectInitializer);

	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Turkiye") float SpeedMultiplier = 1.f;

private:
	void SpeedUp() { SpeedMultiplier = FMath::Min(SpeedMultiplier * 1.5f, 20.f); }
	void SpeedDown() { SpeedMultiplier = FMath::Max(SpeedMultiplier / 1.5f, 0.05f); }
	void BoostOn() { bBoost = true; }
	void BoostOff() { bBoost = false; }
	bool bBoost = false;
};

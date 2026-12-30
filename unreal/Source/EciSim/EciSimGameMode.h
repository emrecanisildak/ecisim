#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "SimEarth.h"
#include "EciSimGameMode.generated.h"

class ASimEntity;
class ATestCourse;
struct FSimTypeInfo;

/** Elle uçuş ve sürüş: haritada yerküre varsa Konya'da, yoksa sade deneme sahasında. İstenen türü yerine getirir. */
UCLASS()
class AEciSimGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AEciSimGameMode();
	virtual void StartPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void RestartPlayer(AController* NewPlayer) override {}  // oyuncu aracını listeden seçer

	/** Tür sahadaysa onu verir, değilse yerine koyar. Current silinmez. */
	ASimEntity* Bring(const FSimTypeInfo& Type, const ASimEntity* Current);
	/** Uçuşun havada başladığı yer; Place.Location'ın yüksekliği de içindedir. */
	FSimEarth::FPlace GetAirStart(bool bHelicopter) const;
	/** Güneşin ufuktan yüksekliği, derece. */
	void SetSun(double HeightDeg);
	/** Konya; deneme sahasında nullptr. */
	const FSimEarth* GetEarth() const { return Earth.IsFound() ? &Earth : nullptr; }

private:
	static constexpr int32 Kept = 3;  // aynı anda sahada duran araç
	struct FParked
	{
		TWeakObjectPtr<ASimEntity> Entity;
		int32 Slot = 0;
	};
	TArray<FParked> Parked;  // eskiden yeniye
	FSimEarth Earth;
	UPROPERTY() TObjectPtr<ATestCourse> Course;
};

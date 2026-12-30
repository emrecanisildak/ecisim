#pragma once

#include "CoreMinimal.h"
#include "SimSensor.h"
#include "Subsystems/WorldSubsystem.h"
#include "SimSensorFeed.generated.h"

class ASimEntity;
class UDirectionalLightComponent;

/** Isı kamerası ve gece görüşün girdisi: güneş, hava, yüzeylerin sıcaklığı ve sahnedeki sıcak gövdeler. Kip sim.sensor ile seçilir. */
UCLASS()
class USimSensorFeed : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override { return WorldType == EWorldType::Game || WorldType == EWorldType::PIE; }

	/** Sıradaki kip: gündüz, sıcak beyaz, sıcak siyah, gece görüş yeşil, gece görüş beyaz. */
	static void NextMode(int32 Step = 1);
	static FString ModeName(ESimSensor Mode);
	/** Havanın yerdeki sıcaklığı, K; algılayıcı gündüz kipindeyken eskidir. */
	double GetAir() const { return Table.Air; }

private:
	void Step(UWorld* World, ELevelTick Type, float DeltaTime);
	void LookAtSky(FSimSensorFrame& Frame);
	void AddBodies(FSimSensorFrame& Frame);
	void Mark(ASimEntity& Entity, uint8 Number);
	void Release();

	FDelegateHandle Handle;
	TWeakObjectPtr<AActor> Georeference;
	TWeakObjectPtr<UDirectionalLightComponent> Sun;
	TMap<TWeakObjectPtr<ASimEntity>, uint8> Numbers;
	FSimSurfaceInput Solved;
	FSimSurfaceTable Table;
	double NextLook = 0, GroundZ = 0, SeenFar = 40000, Cloud = 0, Rain = 0, Snow = 0, Dust = 0, SnowCover = 0, Wind = 2, MoonLux = 0, Warmer = 0;
	bool bSolved = false, bOn = false, bSearched = false;
	FVector2D Place = FVector2D(37.87, 32.49);  // enlem, boylam
};

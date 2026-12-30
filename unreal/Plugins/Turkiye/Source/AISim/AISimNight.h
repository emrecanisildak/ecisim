// Gece/gunduz surucusu: gunes yuksekliginden 0..1 "Night" degeri hesaplar,
// MPC_AISimNight koleksiyonuna yazar (bina pencereleri, sokak lambalari, anit ve
// havaalani isiklari buna bagli) ve pozlama araligini gece degerlerine kaydirir.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "AISimNight.generated.h"

class UMaterialParameterCollection;
class APostProcessVolume;

UCLASS()
class AISIM_API UAISimNightSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

	UFUNCTION(BlueprintPure, Category = "AISim") float GetNight() const { return Night; }
	/** Kendi gunesin (UDS disi) yuksekligi, derece; gunes yoksa 90. */
	float GetSunElevation() const { return SunElev; }
	/**
	 * Açık havanın pusu: görüş (m) ve o görüşün geçerli olduğu yerin deniz seviyesinden yüksekliği (m). Atmosferin parçacıkları
	 * 1,2 km'de e kat seyrelir: yükseltisi hesaba katılmazsa Konya ovasının havası istenenin iki katı berrak olur. 0: seviyenin değeri.
	 */
	void SetAir(double SeenMeters, double GroundMeters) { AirSeen = SeenMeters; AirGround = GroundMeters; }

private:
	float SunElevationDeg(bool& bFound) const;

	UPROPERTY(Transient) TObjectPtr<UMaterialParameterCollection> Collection;
	struct FExposure { float Min = 0; float Max = 0; float Bias = 0; float Sky = 1; };
	TMap<TWeakObjectPtr<AActor>, FExposure> DayValues;
	float Night = -1.f;
	float SunElev = 90.f;
	FVector2f LogEV = FVector2f::ZeroVector;
	struct FGrade { FVector4 Sat, ShadowSat, ShadowOff; bool bSet = false; };
	TMap<TWeakObjectPtr<AActor>, FGrade> Grades;
	TWeakObjectPtr<class UMaterialInstanceDynamic> CloudMid;
	TMap<TWeakObjectPtr<class USkyAtmosphereComponent>, FVector2f> OzoneValues;
	TMap<TWeakObjectPtr<class USkyAtmosphereComponent>, FVector2f> MieValues;   // X sacilim, Y emilim (seviye degeri)
	double AirSeen = 0.0, AirGround = 0.0, AirMie = 0.0;
	float CloudBase = 0.f;
	float CloudNow = -99.f;
	float Smoothed = -1.f;
	float Overcast = 0.f;  // kapalı havanın pozlama payı, EV
	bool bWaterReflOff = false;
	float LogTimer = 100.f;
	struct FFogDay { FLinearColor In; FLinearColor Dir; bool bSet = false; };
	TMap<TWeakObjectPtr<class UExponentialHeightFogComponent>, FFogDay> FogValues;
	TMap<TWeakObjectPtr<class UDirectionalLightComponent>, FVector2f> SunValues;
};

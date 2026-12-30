// Hava durumu + hibrit gokyuzu (ROADMAP "Hava durumu plani").
//
//  - Ultra Dynamic Weather (UDW) hava durumunu, yagis/simsek/ses/materyal durumunu surer ("Change Weather").
//  - Gokyuzu: acik/az bulutlu havada projenin rigi (CesiumSunSky + VolumetricCloud + post-process; daha gercekci),
//    kapali/yagisli/sisli/tozlu havada Ultra Dynamic Sky (UDS; bulut tavani, sis, kendi pozlamasi). Gecis aninda
//    gorunurluk degisir; ikisi ayni tarih/saat/konumla kurulur (Tools/ue/setup_uds.py, setup_weather.py).
//  - UDS yukseklik sisi duzlemsel dunya-Z: kameranin altindaki zemin kotuna tasinir (Kapadokya 1.1 km kot).
// Konsol: tr.weather <on ayar> [gecis s] (Clear_Skies, Partly_Cloudy, Cloudy, Overcast, Foggy, Rain_Light, Rain,
//         Rain_Thunderstorm, Snow_Light, Snow, Snow_Blizzard, Sand_Dust_Calm, Sand_Dust_Storm), tr.sky own|uds|auto,
//         tr.lightning, tr.time <saat 0-24> (-TRTime=), tr.weather random (bolgesel iklim on ayariyla rastgele hava; kameranin konumuna gore:
//         Karadeniz, Marmara, Ege/Akdeniz, Ic Anadolu, Dogu, Guneydogu). Komut satiri: -TRWeather=<on ayar>|random.
//  - Otomatik gokyuzu UDW durumundan (MPC: bulut ortusu, sis, yagis, toz) histerezisle secilir: rastgele havada da calisir.
// Derleme bagimliligi yok: UDS/UDW Blueprint'tir; ozellik ve fonksiyonlara yansima ile erisilir.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "TRWeather.generated.h"

UCLASS()
class AISIM_API UTRWeatherSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UTRWeatherSubsystem, STATGROUP_Tickables); }
	virtual bool IsTickable() const override { return bReady; }
	virtual bool IsTickableWhenPaused() const override { return true; }   // TRSim duraklatmasinda gokyuzu gecisleri

	/** false: on ayar ya da UDW yok. */
	bool SetWeather(const FString& Preset, float TransitionSeconds);
	/** Bolgesel iklim on ayari + UDW rastgele hava degisimi. */
	bool StartRandomWeather();
	/** 0 kendi rig, 1 UDS, -1 otomatik (on ayara gore). */
	void SetSkyOverride(int32 Mode);
	void FlashLightning();
	/** Yerel saat (0-24): CesiumSunSky SolarTime + UDS Time of Day (hhmm). */
	void SetTimeOfDay(float Hours);
	/** Takvim günü ve yer: güneş (CesiumSunSky) ile ayın (UDS) doğuşu, batışı ve evresi bunlardan çıkar. Ardından SetTimeOfDay çağrılır. */
	void SetDate(int32 Year, int32 Month, int32 Day);
	void SetPlace(double Latitude, double Longitude, double TimeZone);
	bool IsUdsSky() const { return bUdsSky; }
	const FString& GetPreset() const { return Preset; }
	/** Kapalı havada gündüz pozlamasına eklenecek EV: gözün uyumu olmadan sabah yağmuru gece gibi karanlık kalıyordu. */
	float GetExposureBoost() const;
	/** Sisin yoğunluğunu görüş uzaklığından kurar; TopMeters: pusun yüksekliği (yarıya indiği kat). 0: gökyüzünün kendi sisi kalır. */
	void SetVisibility(double Meters, double TopMeters, double InDust = 0) { SeenFar = Meters; HazeTop = TopMeters; Dust = InDust; }
	/** Yerdeki kar örtüsü, 0-1. Gökyüzü yalnızca yağan karı bilir; yerdeki kar açık havada da durur ve bütün malzemelere buradan ulaşır. */
	void SetSnowCover(double Cover) { SnowCover = FMath::Clamp(static_cast<float>(Cover), 0.f, 1.f); }
	/** Işıkölçer karı gri sanıp görüntüyü karartır: fotoğrafçının karda yaptığı gibi açılacak pozlama, EV. */
	float GetSnowLift() const { return 0.7f * FMath::Max(LaidSnow, 0.f); }
	/** Kapalı ve yağışlı gündüzün beyaz dengesi, 0-1: gözün alıştığı gibi mavi bulut ışığı griye çekilir. */
	void ToneDay(float Share);
	/** Havadaki toz ışığı kendi rengine boyar: parlaklık kalır, renk toza döner. */
	FLinearColor Dusty(const FLinearColor& C) const { return FMath::Lerp(C, FLinearColor(1.28f, 0.957f, 0.61f) * C.GetLuminance(), HeldDust); }

private:
	void ApplySky(bool bUds);
	void UpdateFogHeight();
	void HoldVisibility(float DeltaTime);
	void LaySnow();
	float SnowCover = 0.f, OwnSnow = 0.f, LaidSnow = -1.f;  // senaryonunki, gökyüzünün kendi hesabı, malzemelere en son yazılan
	double SeenFar = 0.0, HazeTop = 300.0, HeldFar = 0.0, HeldTop = 300.0, Dust = 0.0;
	float HeldDust = 0.f;
	TMap<TWeakObjectPtr<class UExponentialHeightFogComponent>, TStaticArray<FLinearColor, 3>> FogColors;  // toz boyamadan önceki renkler
	TMap<TWeakObjectPtr<class UExponentialHeightFogComponent>, float> FogLimits;  // görüş kısalmadan önceki en fazla örtme
	UPROPERTY(Transient) TArray<TObjectPtr<UObject>> Kept;
	void DriveNightSky();
	static bool WantsUds(const FString& Preset);
	/** -1 karar yok (MPC okunamadi), 0 kendi, 1 UDS. */
	int32 WantsUdsFromState(bool bCurrentlyUds) const;
	FString ClimateForCamera() const;
	double LastAuto = 0.0;
	double LastClimate = 0.0;
	bool bRandom = false;
	bool bAutoSky = false;
	bool bNightUds = false;

	TWeakObjectPtr<AActor> Uds, Udw;
	UPROPERTY(Transient) TObjectPtr<class UPostProcessComponent> NightTone;
	UPROPERTY(Transient) TObjectPtr<class UPostProcessComponent> DayTone;
	TArray<TWeakObjectPtr<AActor>> OwnRig;
	FString Preset = TEXT("Clear_Skies");
	int32 SkyOverride = -1;
	bool bUdsSky = false;
	bool bReady = false;
	double LastFog = 0.0;
	float Glow = -1.f;            // gece göğüne en son yazılan parlaklık
	/** -TRSkyShots: gokyuzu degisiminden sonra +0.1..8 s kare (gecis kararmasi teshisi). */
	double SkySwitchAt = -1.0;
	/** Gecisten sonra goz uyumu hizi gecici olarak yukseltilir (kendi rig sabit EV, UDS otomatik EV). */
	void SetFastAdaptation(bool bFast);
	bool bFastAdapt = false;
	int32 SkyShot = 0;
};

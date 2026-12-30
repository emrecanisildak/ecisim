// Turkiye render cekirdegi: Cesium karo akisini performans icin yonetir. Tek dunya alt sistemi, yalniz Game/PIE.
//  - Acilis profili: delik yok, ata on yukleme, gorus disi kaba LOD, onbellek, eszamanli yukleme, katman bazli fizik.
//  - Ileri bakis kamerasi: hizli ucusta karolar gidilecek yere gore yuklenir.
//  - Hizda ayrinti: hiz arttikca SSE buyur (daha az karo), yavaslayinca geri gelir.
//  - Guncelleme seyreltme: Cesium gorus secimi oyun is parcacigini doyurmasin (kare basina tileset siniri).
//  - Irtifada sokak olcekli katmanlar askiya alinir/gizlenir.
//  - Bellek bekcisi: commit butceyi asinca kademeli kabalastirma.
//  - Kok kaydirma: georeference koku kameranin altina tasinir.
//  - Veri kaynagi: tileset ve rasterler dogrudan diskten (file:///) ya da legacy MapServer (-TRMapServer); <katman>_opt
//    (KTX2 + meshopt, Tools/optimize_tiles.py) varsa otomatik secilir.
//  - Kalite profilleri: SSE + olceklenebilirlik + ekran yuzdesi.
//  - Duman testi: -TRSmoke[=rapor.json] -> bakis noktalarini dolasir, yukleme suresi + kare olcumu + ekran goruntusu,
//    Saved/Smoke/ altina yazar ve oyunu kapatir.
// Konsol: tr.quality 0..3, tr.sse <x>, tr.throttle 0|1, tr.lookahead <s>, tr.hud 0|1,
//         tr.goto <lon> <lat> [agl_m] [heading] [pitch], tr.fps 0|1 (sol ust FPS; -TRNoFps kapatir)
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "TRStreamingSubsystem.generated.h"

class ACameraActor;
class FJsonObject;

UCLASS()
class AISIM_API UTRStreamingSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	/** TRSim duraklatmasinda (UE dunya duraklatmasi) karo akisi, irtifa, kok kaydirma surer. */
	virtual bool IsTickableWhenPaused() const override { return true; }

	/** Kok kaydirma olayi (TRSim): false = kaydirmadan hemen once, true = hemen sonra. Varliklar cografi durumlarini
	 *  saklayip yeni kokte geri yazar (fizik hizi dahil). */
	DECLARE_MULTICAST_DELEGATE_OneParam(FTRRebase, bool);
	static FTRRebase& OnRebase() { static FTRRebase D; return D; }

	/** Kamera zemin ustu yukseklik (m); bilinmiyorsa elipsoit yuksekligi, o da yoksa -1. */
	UFUNCTION(BlueprintPure, Category = "Turkiye") float GetCameraAglM() const { return (float)CameraAglM; }
	UFUNCTION(BlueprintPure, Category = "Turkiye") float GetViewSpeedMps() const { return (float)ViewSpeed; }
	UFUNCTION(BlueprintPure, Category = "Turkiye") int32 GetMemoryLevel() const { return MemLevel; }
	/** Gorunur tileset'lerin en dusuk yukleme ilerlemesi (0..100). */
	UFUNCTION(BlueprintPure, Category = "Turkiye") float GetMinLoadProgress() const;

	UFUNCTION(BlueprintCallable, Category = "Turkiye") void SetSseScale(float Scale);
	/** Kalite profili (ROADMAP Q1; tablo TRStreamingSubsystem.cpp kProfiles): 0 hiz (~150 fps hedefi, RTX 3060 Laptop
	 *  1080p), 1 dengeli (~100 fps), 2 bugunku gercekcilik (varsayilan), 3 guclu makine (45-50 fps hedefi). Motor
	 *  olceklenebilirligi, dinamik cozunurluk butcesi, bulut, SSE, zemin ortusu, kucuk katmanlar, UDS tick araligi. */
	UFUNCTION(BlueprintCallable, Category = "Turkiye") void SetQuality(int32 Level);
	UFUNCTION(BlueprintPure, Category = "Turkiye") int32 GetQuality() const { return QualityLevel; }
	UFUNCTION(BlueprintCallable, Category = "Turkiye") void SetThrottle(bool bOn);
	UFUNCTION(BlueprintCallable, Category = "Turkiye") void SetLookAhead(float Seconds) { LookAheadOverride = Seconds; }
	/** Kamerayi (lon, lat) uzerine, zemin ustu AglM metreye tasi; heading kuzeyden saat yonu, pitch asagi negatif. */
	UFUNCTION(BlueprintCallable, Category = "Turkiye") void GoTo(double Lon, double Lat, double AglM = 1500.0, double HeadingDeg = 0.0, double PitchDeg = -30.0);

	/** Veri kokune gore adres ("traffic/13/x-y.bin" -> file:///.../tr/traffic/13/x-y.bin ya da MapServer). Bos: henuz belli degil. */
	FString LayerUrl(const FString& Rel) const { return DataPrefix.IsEmpty() ? FString() : DataPrefix + TEXT("/tr/") + Rel; }

	bool bHud = false;
	/** Sol ust kosede surekli FPS (UDebugDrawService, Development + Shipping). Duman/ucus testinde kapali. */
	bool bFps = true;

private:
	struct FLayer
	{
		TWeakObjectPtr<AActor> Actor;
		FString Name;
		double BaseSse = 16.0;
		bool bMajor = false;
		bool bHighHide = false;
		bool bNightOnly = false;
		bool bLoading = true;
		int32 Phase = 0;
		bool bHiddenByUs = false;
	};

	void RouteData(UWorld& World);
	FString DataPrefix;
	void ScanTilesets();
	void ApplyProfile();
	void SetCloudShadowResolution(int32 Res);
	void ApplySse();
	void ApplyCache();
	void TickSlow(double Now);            // 10 Hz
	void TickThrottle();                  // her kare
	void TickMemoryGuard(double Now);
	void UpdateAgl(const FVector& CamLoc);
	void MaybeRebase();
	void DrawHud() const;
	void TickHighAltitudeView();
	void TickGroundMode();
	bool bCloudsOffByAlt = false;
	FString LastLayerHide;
	int32 LastLayerHideCount = -1;
	float AppliedApScale = 1.f;
	TMap<TWeakObjectPtr<UObject>, float> ApBase;   // CesiumSunSky aktoru ya da SkyAtmosphere bileseni -> ozgun deger
	void DrawFps(class UCanvas* Canvas, class APlayerController* PC);
	FDelegateHandle FpsDrawHandle;
	float FpsSmoothMs = 0.f;
	void SetHidden(FLayer& L, bool bHide);
	void RevealSome();
	/** Yeniden acilan katmanin, sahneye sirasi gelmemis parcalari. */
	TArray<TWeakObjectPtr<UPrimitiveComponent>> Reveal;
	ACameraActor* SpawnHiddenCamera();
	void ReleaseLookAhead();
	float LookAhead() const;

	TArray<FLayer> Layers;
	TWeakObjectPtr<AActor> Georeference;
	TWeakObjectPtr<ACameraActor> AheadCam;
	bool bAheadRegistered = false;

	float SseScale = 1.f;
	float FlightK = 1.f;
	float AppliedFlightK = 1.f;
	float LookAheadOverride = -1.f;
	bool bThrottle = true;
	bool bHighAltitude = false;

	double NextSlow = 0.0;
	double NextMatOverride = 0.0;
	double NextScan = 0.0;
	double LastSampleTime = -1.0;
	FVector LastSampleLoc = FVector::ZeroVector;
	double ViewSpeed = 0.0;
	double CameraAglM = -1.0;
	uint64 FrameNo = 0;
	uint64 MinorRotate = 0;
	FVector LastCamLoc = FVector::ZeroVector;
	FRotator LastCamRot = FRotator::ZeroRotator;
	float UpdatesPerFrame = 0.f;

	int32 MemLevel = 0;
	double NextMemCheck = 0.0;
	double MemLevelSince = 0.0;
	double MemCalmSince = -1.0;
	double MemCalmNeed = 10.0;          // geri donus icin sakin sure (s); gidip gelirse katlanir
	bool bMemLowered = false;
	double MemUsedGB = 0.0;
	double MemBudgetGB = 0.0;
	double MemFreeCommitGB = 0.0;
	int32 Rebases = 0;
	int32 QualityLevel = -1;
	/** Kalite profilinin hacimsel bulutu kapattigi durum (yuksek irtifa mantigi geri acmaz). */
	bool bCloudsOffByQuality = false;
	/** Kalite profilinin gizledigi (ve guncellemesini askiya aldigi) katmanlar. */
	TSet<FString> QualityHiddenLayers;
	/** Kalite profilinin katman basina ek SSE carpani (ApplySse). */
	TMap<FString, float> QualityLayerSse;
	// KS1.2 yer kipi (tr.groundmode)
	bool bGroundMode = false;
	TMap<FString, float> GroundLayerSse;
	TMap<FString, FString> GroundSavedCVars;
	FString GroundSseApplied, GroundCVarsApplied;
	/** Ikincil katman guncelleme araligi carpani (kalite 0/1'de seyrek). */
	int32 MinorIntervalScale = 1;
	int32 CoverShadowsOverride = -1;   // -TRCoverShadows= (A/B; profil ExecCmds'ten sonra uygulandigi icin)
	void ApplySkyTickInterval(float Seconds);
	/** Q2: kullanilmayan Cesium Gaussian splat Niagara sistemini kapatir (tr.fx.splats). */
	void ApplySplatSystem();
	double NextSplatCheck = 0.0;
	/** Yere yakinken karo materyallerinin dokularini tam mip ile bellekte tutar (SharpTileTexturesAglM). */
	void TickTileTextures(double Now);
	double NextTileTextures = 0.0;
	bool bSharpTiles = false;
	int32 SharpTileCount = 0;
	TSet<FName> SharpTileNames;                         // gunluge bir kez yazilanlar

	// duman testi
	struct FSmokeView { FString Name; double Lon, Lat, Agl, Heading, Pitch, Hour = -1; };      // Hour < 0: saat değişmez
	void TickSmoke(double Now, float DeltaTime);
	void FinishSmoke();
	bool bSmoke = false;
	FString SmokeOut;
	TArray<FSmokeView> SmokeViews;
	int32 SmokeIdx = -1;
	int32 SmokePhase = 0;
	double SmokePhaseStart = 0.0;
	double SmokeShaderWait0 = 0.0, SmokeShaderLog = 0.0;   // golgelendirici derlemesi beklenir (editor surumu)
	double SmokeViewStart = 0.0;
	double SmokeLoadS = 0.0;
	bool bSmokeTimedOut = false;
	bool bSmokeProfiled = false;
	TArray<float> SmokeFrame, SmokeGame, SmokeRender, SmokeGpu, SmokeResPct, SmokeRhi, SmokeRenderWait, SmokeSwap;
	FString SmokeRegion;
	TArray<TSharedPtr<FJsonObject>> SmokeResults;

	// ucus testi (-TRFlight=<rapor.json>, ROADMAP M5): hareket halinde akis, takilma, gec beliren karo
	struct FFlightSeg { FString Name; double Lon0, Lat0, Lon1, Lat1, Agl, Speed, Pitch, Agl1 = 0.0; };   // Agl1 > 0: irtifa Agl -> Agl1 geometrik
	bool NoPhysics(const FString& Layer) const;
	void TickFlight(double Now, float DeltaTime);
	void FinishFlightSeg(double Now);
	void FinishFlight();
	bool bFlight = false;
	FString FlightOut;
	TArray<FFlightSeg> FlightSegs;
	int32 FlightIdx = -1;
	int32 FlightPhase = 0;
	double FlightPhaseStart = 0.0;
	double FlightDist = 0.0;
	double FlightLen = 1.0;
	double FlightGround = -1.0e9;
	double FlightNextShot = 0.0;
	int32 FlightShot = 0;
	int32 FlightSkip = 0;
	int32 FlightHitch50 = 0, FlightHitch100 = 0, FlightRebases0 = 0;
	TArray<float> FlightFrames, FlightLoads;
	double FlightVramMax = 0.0, FlightMemMax = 0.0;
	TArray<TSharedPtr<FJsonValue>> FlightSecs;
	double FlightSecStart = 0.0;
	TArray<float> FlightSecFrames;
	float FlightSecLoadMin = 100.f;
	TArray<TSharedPtr<FJsonObject>> FlightResults;
	bool bFiles = true;
};

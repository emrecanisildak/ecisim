// Turkiye render ayarlari: Project Settings > Game > Turkiye Render
// (Config/DefaultGame.ini [/Script/AISim.TRRenderSettings]). Katmanlar tileset URL klasoruyle anilir:
// base, buildings, rooftops, facades, prefabs, roads, street_furniture, lamplight, water, airports, landmarks, hero.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "TRRenderSettings.generated.h"

/** Karo ve raster kaynagi. */
UENUM()
enum class ETRDataSource : uint8
{
	/** Dogrudan diskten (file:///): HTTP yok, MapServer gerekmez. Varsayilan. */
	Files,
	/** Legacy: MapServer (MapServer/legacy/server.py) uzerinden HTTP. Komut satiri -TRMapServer. */
	MapServer,
};

UCLASS(config = Game, defaultconfig, meta = (DisplayName = "Turkiye Render"))
class AISIM_API UTRRenderSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	UTRRenderSettings();
	virtual FName GetCategoryName() const override { return TEXT("Game"); }

	// ---------------------------------------------------------------- veri kaynagi

	/** Files: tileset ve rasterler diskten okunur. MapServer: eski HTTP yolu (geri donus icin). */
	UPROPERTY(config, EditAnywhere, Category = "Data")
	ETRDataSource DataSource = ETRDataSource::Files;

	/** Veri koku (icinde tr/<katman>/). Bos = <proje>/../MapServer/data. Komut satiri -TRDataRoot=. */
	UPROPERTY(config, EditAnywhere, Category = "Data")
	FString DataRoot;

	/** Legacy MapServer adresi. Komut satiri -TRMapServer[=http://ip:8080] (eski -TRTilesetHost= de gecerli). */
	UPROPERTY(config, EditAnywhere, Category = "Data")
	FString MapServerUrl = TEXT("http://127.0.0.1:8080");

	/** <katman>_opt/tileset.json varsa (Tools/optimize_tiles.py, KTX2 + meshopt) onu kullan. -TRNoOpt kapatir. */
	UPROPERTY(config, EditAnywhere, Category = "Data")
	bool bUseOptimizedLayers = true;

	// ---------------------------------------------------------------- kalite

	/** Acilis kalite profili (ROADMAP Q1): 0 hiz (~150 fps, RTX 3060 Laptop 1080p), 1 dengeli (~100 fps), 2 gercekci
	 *  (varsayilan; eski -1 ile ayni), 3 guclu makine. -1 dokunma. Calisirken: tr.quality N. Komut satiri -TRQuality=N. */
	UPROPERTY(config, EditAnywhere, Category = "Quality", meta = (ClampMin = "-1", ClampMax = "3"))
	int32 DefaultQuality = 2;

	/** Bulut golge haritasi ust cozunurlugu (r.VolumetricCloud.ShadowMap.MaxResolution); 0 = dokunma. Motor
	 *  512 x isik CloudShadowMapResolutionScale kullanir (Turkiye gunesi 2.0 -> 1024). RTX 3060 Laptop: 1024 -> 7.8 ms,
	 *  512 -> ~2.5 ms, 384 -> ~1.5 ms, 256 -> ~1 ms; 384 gorselde gurultu tabaninda (13 Ekim, sabit 1080p), 256 orman/
	 *  Kapadokya'da fark (ROADMAP M2). Kalite 0 en fazla 256 kullanir. */
	UPROPERTY(config, EditAnywhere, Category = "Quality", meta = (ClampMin = "0", ClampMax = "4096"))
	int32 CloudShadowMaxResolution = 384;

	/** Bulut gokyuzu AO'su ust cozunurlugu (r.VolumetricCloud.SkyAO.MaxResolution); 0 = dokunma. 1080p RTX 3060 Laptop:
	 *  varsayilan 1.9 ms -> 256'da ~0.66 ms -> 128'de ~0.21 ms, goruntu farki gurultu tabaninda (ROADMAP, 13 Ekim). */
	UPROPERTY(config, EditAnywhere, Category = "Quality", meta = (ClampMin = "0", ClampMax = "4096"))
	int32 CloudSkyAOMaxResolution = 128;

	/** Dinamik cozunurluk (TSR): GPU kare suresi hedefin ustune cikinca ic cozunurluk MinScreenPercentage'a kadar duser.
	 *  1080p RTX 3060 Laptop: en agir goruslerde 33 -> 39 fps, keskinlik farki gozle secilmiyor (ROADMAP). -1 = dokunma. */
	UPROPERTY(config, EditAnywhere, Category = "Quality", meta = (ClampMin = "-1", ClampMax = "100"))
	float DynamicResTargetMs = 24.f;
	/** 60 -> 50 (8 Ekim): isinmis GPU'da karadeniz_yer (orman, yer seviyesi) %60 tabaninda 33-35.6 fps idi; %50 ile 37.5.
	 *  Diger gorusler %90+ cozunurlukte kalir (etkisiz). */
	UPROPERTY(config, EditAnywhere, Category = "Quality", meta = (ClampMin = "30", ClampMax = "100"))
	float DynamicResMinPercent = 50.f;

	/** Akan trafik (TRTraffic): yogunluk carpani (0 kapali; konsol tr.traffic, komut satiri -TRTraffic=), kamera cevresi
	 *  yaricapi (m), arac ust siniri, gorundugu en buyuk yerden yukseklik (m). */
	UPROPERTY(config, EditAnywhere, Category = "Traffic", meta = (ClampMin = "0", ClampMax = "3"))
	float TrafficDensity = 1.f;
	UPROPERTY(config, EditAnywhere, Category = "Traffic", meta = (ClampMin = "100", ClampMax = "2000"))
	float TrafficRadiusM = 500.f;
	UPROPERTY(config, EditAnywhere, Category = "Traffic", meta = (ClampMin = "0", ClampMax = "2000"))
	int32 TrafficMaxCars = 400;
	UPROPERTY(config, EditAnywhere, Category = "Traffic", meta = (ClampMin = "10", ClampMax = "3000"))
	float TrafficMaxAglM = 600.f;
	/** Yayalar (TRPeople): yogunluk carpani (0 kapali; konsol tr.people, komut satiri -TRPeople=), yaricap, en cok kisi, en yuksek kamera. */
	UPROPERTY(config, EditAnywhere, Category = "People", meta = (ClampMin = "0", ClampMax = "3"))
	float PeopleDensity = 1.f;
	UPROPERTY(config, EditAnywhere, Category = "People", meta = (ClampMin = "40", ClampMax = "400"))
	float PeopleRadiusM = 130.f;
	UPROPERTY(config, EditAnywhere, Category = "People", meta = (ClampMin = "0", ClampMax = "400"))
	int32 PeopleMax = 90;
	UPROPERTY(config, EditAnywhere, Category = "People", meta = (ClampMin = "10", ClampMax = "600"))
	float PeopleMaxAglM = 110.f;

	/** Kare hizi siniri (t.MaxFPS). Neden: GPU sinirli calisirken kare sureleri 17-37 ms arasinda oynuyor (ort 23.6, ss 2.5 ms);
	 *  hareket eden arac/gemi izlenirken zemin "tekleyerek" akiyor. 40 fps sinirla kare suresi 25.0 ms sabit (ss 0.1 ms;
	 *  ROADMAP "Tekleme", 14 Kasim). -1 = otomatik (kalite 2: 60, kalite 3: 30, kalite 0-1: sinirsiz), 0 = sinirsiz.
	 *  Komut satiri -TRMaxFps=N. Duman/ucus olcumlerinde (-TRSmoke / -TRFlight) uygulanmaz. */
	UPROPERTY(config, EditAnywhere, Category = "Quality", meta = (ClampMin = "-1", ClampMax = "240"))
	int32 MaxFps = -1;

	/** Gok isigi carpani (r.SkylightIntensityMultiplier). Lumen Cesium karolarini gormedigi icin (mesafe alani yok) golgede
	 *  sekme isigi eksik, golgeler koyu-mavi (yol 33/255). 1.5: golge 46/255, gunesli yuzeyler degismez (ROADMAP). 0 = dokunma. */
	UPROPERTY(config, EditAnywhere, Category = "Quality", meta = (ClampMin = "0", ClampMax = "4"))
	float SkyLightMultiplier = 1.5f;

	// ---------------------------------------------------------------- karo akisi (Cesium tileset profili)

	/** Cesium occlusion culling: dag ardinda / binalarin arkasinda kalan karolar yuklenmez ve inceltilmez.
	 *  Cesium'un deneysel ozelligi: DefaultEngine.ini EnableExperimentalOcclusionCullingFeature=True gerekir. */
	UPROPERTY(config, EditAnywhere, Category = "Streaming")
	bool bOcclusionCulling = false;

	/** Acilista profili butun Cesium tileset'lerine uygula. Komut satiri: -TRNoProfile kapatir. */
	UPROPERTY(config, EditAnywhere, Category = "Streaming")
	bool bApplyStreamingProfile = true;

	/** Acilista Cesium istek onbellegini bosalt (yerel MapServer icin gereksiz; tek is parcacikli SQLite darbogazi).
	 *  MapServer'i ag uzerinden --cache-max-age ile kullaniyorsaniz kapatin. Komut satiri: -TRKeepCesiumCache. */
	UPROPERTY(config, EditAnywhere, Category = "Streaming")
	bool bClearCesiumRequestCache = true;

	/** Cocuk karolar yuklenmeden ebeveyn birakilmaz: delik / parca parca belirme olmaz. */
	UPROPERTY(config, EditAnywhere, Category = "Streaming")
	bool bForbidHoles = true;

	/** Kardes karolari on yukle. Kapali: 6 GB GPU'da bellek tasmasi (DEVICE_REMOVED) goruldu (c28). */
	UPROPERTY(config, EditAnywhere, Category = "Streaming")
	bool bPreloadSiblings = false;

	/** Gorus disindaki karolari kaba seviyede tut: kamera donunce bos alan gorulmez. */
	UPROPERTY(config, EditAnywhere, Category = "Streaming")
	bool bKeepCulledTiles = true;

	UPROPERTY(config, EditAnywhere, Category = "Streaming", meta = (ClampMin = "8", ClampMax = "1024"))
	float CulledScreenSpaceError = 128.f;

	/** LOD degisiminde dither gecisi (yalniz materyali FadePercentage tasiyan tileset'lerde). */
	UPROPERTY(config, EditAnywhere, Category = "Streaming")
	bool bLodTransitions = true;

	/** Cesium LoadingDescendantLimit. Dortlu agac tileset'lerinde 1000 en hizlisi (B10l: oyun is parcacigi 46 -> 12 ms). */
	UPROPERTY(config, EditAnywhere, Category = "Streaming", meta = (ClampMin = "0", ClampMax = "100000"))
	int32 LoadingDescendantLimit = 1000;

	/** MaximumScreenSpaceError carpani (1 = tileset'in kendi degeri; buyuk = kaba/hizli). Komut satiri -TRSse=, konsol tr.sse. */
	UPROPERTY(config, EditAnywhere, Category = "Streaming", meta = (ClampMin = "0.25", ClampMax = "4"))
	float ScreenSpaceErrorScale = 1.f;

	UPROPERTY(config, EditAnywhere, Category = "Streaming", meta = (ClampMin = "4", ClampMax = "128"))
	int32 MaxSimultaneousTileLoads = 32;

	/** Tileset basina karo onbellegi (MB); base ve buildings iki kati. */
	UPROPERTY(config, EditAnywhere, Category = "Streaming", meta = (ClampMin = "32", ClampMax = "4096"))
	int32 TileCacheMB = 256;

	/** Fizik (carpisma) mesh'i kurulmayacak katmanlar: yukleme hizi. base acik kalmali (zemin isini, ucus yuksekligi). */
	UPROPERTY(config, EditAnywhere, Category = "Streaming")
	TArray<FString> NoPhysicsLayers;

	// ---------------------------------------------------------------- hareket halinde akis

	/** Ileri bakis (s): hizli gorus icin karolar gidilecek yere gore onceden yuklenir. 0 = kapali. */
	UPROPERTY(config, EditAnywhere, Category = "Motion", meta = (ClampMin = "0", ClampMax = "30"))
	float LookAheadSeconds = 6.f;

	/** Hizda ayrinti: gorus hizi FlightSpeedLow..High (m/s) arasinda SSE 1..FlightSseScaleMax katina cikar. 1 = kapali. */
	UPROPERTY(config, EditAnywhere, Category = "Motion", meta = (ClampMin = "1.0", ClampMax = "4.0"))
	float FlightSseScaleMax = 1.5f;

	UPROPERTY(config, EditAnywhere, Category = "Motion")
	float FlightSpeedLow = 80.f;

	UPROPERTY(config, EditAnywhere, Category = "Motion")
	float FlightSpeedHigh = 400.f;

	// ---------------------------------------------------------------- oyun is parcacigi butcesi

	/** Tileset guncelleme seyreltme: ana katmanlar hareket/yuklemede her kare, ikinciller MinorUpdateInterval karede bir. */
	UPROPERTY(config, EditAnywhere, Category = "Throttle")
	bool bThrottleTilesetUpdates = true;

	UPROPERTY(config, EditAnywhere, Category = "Throttle")
	TArray<FString> MajorLayers;

	UPROPERTY(config, EditAnywhere, Category = "Throttle", meta = (ClampMin = "1", ClampMax = "16"))
	int32 MinorUpdateInterval = 3;

	/** Bir karede en fazla guncellenen tileset (0 = sinirsiz). */
	UPROPERTY(config, EditAnywhere, Category = "Throttle", meta = (ClampMin = "0", ClampMax = "32"))
	int32 MaxTilesetUpdatesPerFrame = 5;

	/** Kamera bu yuksekligin (m, zemin ustu) ustundeyken sokak olcekli katmanlar askiya alinip gizlenir; %80'inde geri gelir. */
	UPROPERTY(config, EditAnywhere, Category = "Throttle", meta = (ClampMin = "0", ClampMax = "10000"))
	float HighAltitudeHideAglM = 400.f;

	UPROPERTY(config, EditAnywhere, Category = "Throttle")
	TArray<FString> HighAltitudeHiddenLayers;

	/** G12a: yalniz gece cizilen katmanlar (AISimNight < 0.02 iken gizli ve guncellenmez). */
	UPROPERTY(config, EditAnywhere, Category = "Throttle")
	TArray<FString> NightOnlyLayers;

	// ---------------------------------------------------------------- doku netligi

	/** Kamera bu yuksekligin (m, zemin ustu) altindayken karo materyallerinin dokulari tam cozunurlukte bellekte tutulur.
	 *  Cesium karo mesh'lerinde UV yogunlugu (UVChannelData) yok: UE doku akisi mip'i oldugundan dusuk seciyor, kaldirim ve
	 *  asfalt yakinda bulanik kaliyordu (ROADMAP G1). 0 = kapali. */
	UPROPERTY(config, EditAnywhere, Category = "Textures", meta = (ClampMin = "0", ClampMax = "10000"))
	float SharpTileTexturesAglM = 300.f;

	/** Doku havuzu (MB, r.Streaming.PoolSize), kalite 2 ve 3. 0 = olceklenebilirlik varsayilani (800 / 1000). */
	UPROPERTY(config, EditAnywhere, Category = "Textures", meta = (ClampMin = "0", ClampMax = "16384"))
	int32 TexturePoolMb = 1100;

	// ---------------------------------------------------------------- bellek

	/** Bellek bekcisi: UE commit'i butceyi asinca ikincil katmanlar kabalasir, onbellek kuculur, seviye 3'te gizlenir. */
	UPROPERTY(config, EditAnywhere, Category = "Memory")
	bool bMemoryGuard = true;

	/** GB; 0 = fiziksel RAM x 0,75 (en az 6). */
	UPROPERTY(config, EditAnywhere, Category = "Memory", meta = (ClampMin = "0", ClampMax = "1024"))
	float MemoryGuardBudgetGB = 0.f;

	// ---------------------------------------------------------------- dunya / kamera

	/** Kamera georeference kokunden bu kadar uzaklasinca kok kameranin altina tasinir (km; hassasiyet ve yerel "yukari"). 0 = kapali. */
	UPROPERTY(config, EditAnywhere, Category = "World", meta = (ClampMin = "0"))
	float RebaseDistanceKm = 50.f;

	/** Ucus kamerasi hizi = zemin ustu yukseklik x bu deger (m/s per m), [Min, Max] araliginda; fare tekerlegi carpar. */
	UPROPERTY(config, EditAnywhere, Category = "Camera")
	float SpeedPerAglMeter = 1.0f;

	UPROPERTY(config, EditAnywhere, Category = "Camera")
	float MinSpeedMps = 12.f;

	UPROPERTY(config, EditAnywhere, Category = "Camera")
	float MaxSpeedMps = 15000.f;
};

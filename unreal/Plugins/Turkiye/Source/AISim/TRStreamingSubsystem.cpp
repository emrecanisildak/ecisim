#include "TRStreamingSubsystem.h"

#include "AISimGroundCover.h"
#include "AISimNight.h"
#include "AISimOcean.h"
#include "TRGeo.h"
#include "TRRenderSettings.h"
#include "TRWeather.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "CollisionQueryParams.h"
#include "Debug/DebugDrawService.h"
#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/HitResult.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMemory.h"
#include "Materials/MaterialInterface.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/UObjectIterator.h"
#include "Misc/App.h"
#include "ProfilingDebugging/MiscTrace.h"
#include "Particles/ParticleSystemComponent.h"
#include "DynamicRHI.h"
#include "DynamicResolutionState.h"
#include "RHIStats.h"
#include "RenderTimer.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/Paths.h"
#include "Scalability.h"
#include "UnrealClient.h"
#if WITH_EDITOR
#include "ShaderCompiler.h"
#endif

DEFINE_LOG_CATEGORY_STATIC(LogTRStreaming, Log, All);

namespace
{
	const UTRRenderSettings* Settings() { return GetDefault<UTRRenderSettings>(); }

	bool MaterialSupportsFade(AActor* T)
	{
		// Cesium LOD gecisi materyalde FadePercentage ister; yoksa gecis suresince iki karo ust uste cizilir (z-fighting).
		FObjectPropertyBase* P = T ? CastField<FObjectPropertyBase>(T->GetClass()->FindPropertyByName(TEXT("Material"))) : nullptr;
		UMaterialInterface* M = P ? Cast<UMaterialInterface>(P->GetObjectPropertyValue_InContainer(T)) : nullptr;
		if (!M) return true;
		TArray<FMaterialParameterInfo> Infos;
		TArray<FGuid> Ids;
		M->GetAllScalarParameterInfo(Infos, Ids);
		for (const FMaterialParameterInfo& I : Infos)
		{
			if (I.Name == TEXT("FadePercentage")) return true;
		}
		return false;
	}

	double MemCacheFactor(int32 Level) { return Level >= 2 ? 0.25 : (Level == 1 ? 0.5 : 1.0); }

	FVector2D HalfViewport()
	{
		FVector2D Size(960.0, 540.0);
		if (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport)
		{
			const FIntPoint S = GEngine->GameViewport->Viewport->GetSizeXY();
			if (S.X > 0 && S.Y > 0) Size = FVector2D(S.X * 0.5, S.Y * 0.5);
		}
		return Size;
	}

	bool TraceDown(UWorld* World, const FVector& From, const FVector& To, const AActor* Ignore, FHitResult& Hit)
	{
		FCollisionQueryParams Q(SCENE_QUERY_STAT(TRAgl), true, Ignore);
		if (World->LineTraceSingleByChannel(Hit, From, To, ECC_Visibility, Q)) return true;
		return World->LineTraceSingleByObjectType(Hit, From, To, FCollisionObjectQueryParams(FCollisionObjectQueryParams::AllStaticObjects), Q);
	}

	// ---------------------------------------------------------------- konsol komutlari
	UTRStreamingSubsystem* Sub(UWorld* World) { return World ? World->GetSubsystem<UTRStreamingSubsystem>() : nullptr; }

	FAutoConsoleCommandWithWorldAndArgs CmdSse(TEXT("tr.sse"), TEXT("tr.sse <carpan>: karo ayrintisi (1 ozgun, 2 iki kat kaba, 0.75 ince)"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UTRStreamingSubsystem* S = Sub(World); S && Args.Num() > 0) S->SetSseScale(FCString::Atof(*Args[0]));
		}));
	FAutoConsoleCommandWithWorldAndArgs CmdQuality(TEXT("tr.quality"), TEXT("tr.quality 0|1|2|3: hiz (~150 fps) / dengeli (~100) / gercekci (varsayilan) / guclu makine"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UTRStreamingSubsystem* S = Sub(World); S && Args.Num() > 0) S->SetQuality(FCString::Atoi(*Args[0]));
		}));
	FAutoConsoleCommandWithWorldAndArgs CmdThrottle(TEXT("tr.throttle"), TEXT("tr.throttle 0|1: tileset guncelleme seyreltme"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UTRStreamingSubsystem* S = Sub(World); S && Args.Num() > 0) S->SetThrottle(FCString::Atoi(*Args[0]) != 0);
		}));
	FAutoConsoleCommandWithWorldAndArgs CmdAhead(TEXT("tr.lookahead"), TEXT("tr.lookahead <s>: ileri bakis suresi (0 kapali)"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UTRStreamingSubsystem* S = Sub(World); S && Args.Num() > 0) S->SetLookAhead(FCString::Atof(*Args[0]));
		}));
	FAutoConsoleCommandWithWorldAndArgs CmdHud(TEXT("tr.hud"), TEXT("tr.hud 0|1: ekranda akis/hiz/bellek ozeti"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UTRStreamingSubsystem* S = Sub(World)) S->bHud = Args.Num() > 0 ? FCString::Atoi(*Args[0]) != 0 : !S->bHud;
		}));
	// G6: gorunurluk ve GPU sahnesi yuku bilesen sayisiyla artar. Aktor basina kayitli / son karede cizilen bilesen, ornek sayisi.
	void DumpPrims(UWorld* World, const FString& Tag)
	{
		struct FRow { int32 Reg = 0, Drawn = 0, Inst = 0, Shadow = 0; };
		TMap<FString, FRow> Rows;
		FRow All;
		for (TObjectIterator<UPrimitiveComponent> It; It; ++It)
		{
			UPrimitiveComponent* C = *It;
			if (C->GetWorld() != World || !C->IsRegistered() || !C->SceneProxy) continue;
			const AActor* O = C->GetOwner();
			FString Key = O ? O->GetName() : FString(TEXT("-"));
			if (const FString L = O ? FTRGeo::LayerOf(O) : FString(); !L.IsEmpty()) Key = L;
			const UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C);
			const int32 N = I ? I->GetInstanceCount() : 1;
			const int32 D = C->WasRecentlyRendered(0.2f) ? 1 : 0;
			for (FRow* R : {&Rows.FindOrAdd(Key), &All}) { ++R->Reg; R->Drawn += D; R->Inst += N; R->Shadow += C->CastShadow ? 1 : 0; }
		}
		Rows.ValueSort([](const FRow& A, const FRow& B) { return A.Reg > B.Reg; });
		UE_LOG(LogTRStreaming, Log, TEXT("TRPRIMS %s toplam: %d bilesen, %d cizilen, %d ornek, %d golge"), *Tag, All.Reg, All.Drawn, All.Inst, All.Shadow);
		int32 K = 0;
		for (const auto& P : Rows)
		{
			if (++K > 24) break;
			UE_LOG(LogTRStreaming, Log, TEXT("TRPRIMS %s   %-34s %5d / %5d cizilen, %6d ornek, %5d golge"), *Tag, *P.Key, P.Value.Reg, P.Value.Drawn, P.Value.Inst, P.Value.Shadow);
		}
	}
	FAutoConsoleCommandWithWorldAndArgs CmdPrims(TEXT("tr.prims"), TEXT("tr.prims: katman/aktor basina bilesen sayisini gunluge yazar"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) { DumpPrims(World, TEXT("elle")); }));
	FAutoConsoleCommandWithWorldAndArgs CmdFps(TEXT("tr.fps"), TEXT("tr.fps 0|1: sol ust kosede FPS"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (UTRStreamingSubsystem* S = Sub(World)) S->bFps = Args.Num() > 0 ? FCString::Atoi(*Args[0]) != 0 : !S->bFps;
		}));
	// tr.matparam <ad> <deger> | <ad> <r> <g> <b>: calisma aninda materyal parametresi (Cesium karo MID'leri ve diger
	// MID'ler; o parametreye sahip olanlar). Yeni yuklenen karolara da 1 s'de bir yeniden uygulanir. Ayar denemeleri
	// icin (materyali yeniden uretmeden A/B); kalici deger build_*_material.py'ye yazilir. "tr.matparam clear".
	struct FMatOverride { FName Name; FLinearColor V; bool bVec; };
	TArray<FMatOverride> GMatOverrides;

	int32 ApplyMatOverrides(UWorld* World)
	{
		int32 N = 0;
		for (TObjectIterator<UMaterialInstanceDynamic> It; It; ++It)
		{
			UMaterialInstanceDynamic* M = *It;
			if (M->HasAnyFlags(RF_ClassDefaultObject)) continue;      // Cesium MID'lerinin outer'i dunyada degil
			for (const FMatOverride& O : GMatOverrides)
			{
				if (O.bVec)
				{
					FLinearColor Cur;
					if (M->GetVectorParameterValue(FHashedMaterialParameterInfo(O.Name), Cur) && Cur != O.V)
					{
						M->SetVectorParameterValue(O.Name, O.V);
						++N;
					}
				}
				else
				{
					float Cur;
					if (M->GetScalarParameterValue(FHashedMaterialParameterInfo(O.Name), Cur) && Cur != O.V.R)
					{
						M->SetScalarParameterValue(O.Name, O.V.R);
						++N;
					}
				}
			}
		}
		return N;
	}

	FAutoConsoleCommandWithWorldAndArgs CmdMatParam(TEXT("tr.matparam"),
		TEXT("tr.matparam <ad> <deger> | <ad> <r> <g> <b> | clear: calisma aninda materyal parametresi (deneme)"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (Args.Num() == 1 && Args[0] == TEXT("clear")) { GMatOverrides.Reset(); return; }
			if (Args.Num() < 2 || !World) return;
			FMatOverride O{FName(*Args[0]), FLinearColor(FCString::Atof(*Args[1]), 0.f, 0.f, 1.f), Args.Num() >= 4};
			if (O.bVec) O.V = FLinearColor(FCString::Atof(*Args[1]), FCString::Atof(*Args[2]), FCString::Atof(*Args[3]), 1.f);
			GMatOverrides.RemoveAll([&O](const FMatOverride& X) { return X.Name == O.Name; });
			GMatOverrides.Add(O);
			UE_LOG(LogTemp, Log, TEXT("tr.matparam %s: %d MID"), *Args[0], ApplyMatOverrides(World));
		}));
	FAutoConsoleCommandWithWorldAndArgs CmdGoTo(TEXT("tr.goto"), TEXT("tr.goto <lon> <lat> [agl_m=1500] [heading=0] [pitch=-30]"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			UTRStreamingSubsystem* S = Sub(World);
			if (!S || Args.Num() < 2) return;
			auto Arg = [&Args](int32 i, double D) { return Args.IsValidIndex(i) ? FCString::Atod(*Args[i]) : D; };
			S->GoTo(Arg(0, 0), Arg(1, 0), Arg(2, 1500), Arg(3, 0), Arg(4, -30));
		}));
}

// ==================================================================== yasam dongusu

bool UTRStreamingSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UTRStreamingSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UTRStreamingSubsystem, STATGROUP_Tickables);
}

void UTRStreamingSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	const UTRRenderSettings* S = Settings();
	const TCHAR* Cmd = FCommandLine::Get();

	static bool bCacheCleared = false;                    // surec basina bir kez
	if (S->bClearCesiumRequestCache && !bCacheCleared && !FParse::Param(Cmd, TEXT("TRKeepCesiumCache")))
	{
		bCacheCleared = FTRGeo::ClearCesiumRequestCache();
	}

	RouteData(InWorld);

	if (FParse::Param(Cmd, TEXT("TRNoGroundCover")))
	{
		for (TActorIterator<AAISimGroundCover> It(&InWorld); It; ++It) It->Destroy();
	}

	Georeference = FTRGeo::FindGeoreference(&InWorld);
	SseScale = S->ScreenSpaceErrorScale;
	FParse::Value(Cmd, TEXT("-TRSse="), SseScale);
	SseScale = FMath::Clamp(SseScale, 0.25f, 4.f);
	bThrottle = !FParse::Param(Cmd, TEXT("TRNoThrottle"));
	bHud = FParse::Param(Cmd, TEXT("TRHud"));
	bFps = !FParse::Param(Cmd, TEXT("TRNoFps"));
	if (!FpsDrawHandle.IsValid())
	{
		FpsDrawHandle = UDebugDrawService::Register(TEXT("Game"), FDebugDrawDelegate::CreateUObject(this, &UTRStreamingSubsystem::DrawFps));
	}
	ScanTilesets();
	if (S->bApplyStreamingProfile && !FParse::Param(Cmd, TEXT("TRNoProfile"))) ApplyProfile();
	SetCloudShadowResolution(S->CloudShadowMaxResolution);
	if (S->SkyLightMultiplier > 0.f)
	{
		if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(TEXT("r.SkylightIntensityMultiplier")))
			C->Set(S->SkyLightMultiplier, ECVF_SetByGameSetting);
	}
	if (S->DynamicResTargetMs > 0.f && !FParse::Param(Cmd, TEXT("TRNoDynRes")))
	{
		IConsoleManager& CM = IConsoleManager::Get();
		auto SetCV = [&CM](const TCHAR* N, float V) { if (IConsoleVariable* C = CM.FindConsoleVariable(N)) C->Set(V, ECVF_SetByGameSetting); };
		SetCV(TEXT("r.DynamicRes.OperationMode"), 2.f);
		float BudgetMs = S->DynamicResTargetMs;
		FParse::Value(Cmd, TEXT("-TRDynResMs="), BudgetMs);          // A/B: -TRDynResMs=20
		SetCV(TEXT("r.DynamicRes.FrameTimeBudget"), BudgetMs);
		SetCV(TEXT("r.DynamicRes.MinScreenPercentage"), S->DynamicResMinPercent);
		SetCV(TEXT("r.DynamicRes.MaxScreenPercentage"), 100.f);
	}
	if (S->CloudSkyAOMaxResolution > 0)
	{
		if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("r.VolumetricCloud.SkyAO.MaxResolution")))
		{
			V->Set(S->CloudSkyAOMaxResolution, ECVF_SetByGameSetting);
		}
	}
	int32 Quality = S->DefaultQuality;
	FParse::Value(Cmd, TEXT("-TRQuality="), Quality);
	if (Quality >= 0) SetQuality(Quality);

	if (FParse::Param(Cmd, TEXT("TRSmoke")) || FParse::Value(Cmd, TEXT("-TRSmoke="), SmokeOut))
	{
		bSmoke = true;
		if (SmokeOut.IsEmpty()) SmokeOut = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Smoke/report.json"));
		SmokeOut = FPaths::ConvertRelativePathToFull(SmokeOut);
		SmokeViews = {
			{TEXT("ankara_kizilay"), 32.8540, 39.9200, 600.0, 20.0, -25.0},
			{TEXT("istanbul_bogaz"), 29.0600, 41.0900, 500.0, 200.0, -15.0},
			{TEXT("antalya_kiyi"), 30.7200, 36.8650, 250.0, 260.0, -10.0},
			{TEXT("kapadokya"), 34.8300, 38.6400, 1500.0, 90.0, -20.0},
			{TEXT("karadeniz_orman"), 40.3000, 40.6400, 300.0, 180.0, -15.0},
			{TEXT("istanbul_ufuk"), 28.9500, 40.9900, 1200.0, 45.0, -6.0},      // S1: uzak sehir silueti
			{TEXT("bolu_orman"), 31.5500, 40.6000, 700.0, 20.0, -8.0},         // G2: Bati Karadeniz ormani, 1-10 km
			{TEXT("konya_alcak"), 32.6000, 37.9500, 120.0, 60.0, -14.0},       // G1: alcak ucus, tarla
			{TEXT("ankara_bozkir"), 32.6500, 39.8000, 150.0, 200.0, -12.0},    // G1: alcak ucus, bozkir/tepe
			{TEXT("toros_3000"), 30.4500, 36.9500, 3000.0, 330.0, -14.0},     // tipik seyir irtifasi: Toroslar, Antalya
			{TEXT("istanbul_3000"), 28.7000, 40.9000, 3000.0, 60.0, -10.0},   // S1: 3 km'den sehre yaklasma (13-40 km siluet)
			{TEXT("esenboga"), 32.9600, 40.0900, 300.0, 20.0, -8.0},          // havalimani yaklasma (pist 03R)
			{TEXT("ankara_yer"), 32.8600, 39.9330, 2.0, 30.0, 4.0},             // yer seviyesi (hava durumu: yagis parcaciklari)
			{TEXT("karadeniz_yer"), 40.2850, 40.6250, 2.0, 160.0, 6.0},        // yer seviyesi, orman/vadi
			{TEXT("ankara_cami"), 32.8678, 39.9246, 60.0, 315.0, -6.0},        // mahalle camisi minaresi (G3b), 150 m
			{TEXT("goreme_alcak"), 34.8420, 38.6560, 220.0, 70.0, -12.0},      // G6: Goreme/Pasabagi peribacalari
			{TEXT("pasabagi_yakin"), 34.8470, 38.6680, 70.0, 45.0, -14.0},     // G6: yakin peribacasi (oyma acikliklar)
			{TEXT("konya_tarla"), 32.6500, 38.0300, 60.0, 45.0, -18.0},        // G1: tarla parselleri, 60 m
			{TEXT("koy_prefab"), 36.3000, 37.0900, 150.0, 0.0, -15.0},          // ev kiti (prefabs) koy, Osmaniye/Kadirli
			{TEXT("egirdir_golu"), 30.8500, 37.9000, 300.0, 0.0, -10.0},        // ic su: Egirdir Golu (water katmani)
			{TEXT("nehir_kizilirmak"), 34.8500, 38.7100, 200.0, 90.0, -15.0},   // nehir: Kizilirmak, Avanos
			{TEXT("kopru_15temmuz"), 29.0300, 41.0330, 120.0, 20.0, -2.0},       // G6: Bogaz koprusu (hero), su ustu
			{TEXT("pamukkale"), 29.1080, 37.9230, 200.0, 85.0, -8.0},           // G6: travertenler (Denizli), batidan
			{TEXT("pamukkale_yakin"), 29.1175, 37.9225, 50.0, 70.0, -18.0},     // G6: teras havuzlari yakindan
			{TEXT("istanbul_uzak"), 28.9500, 40.7400, 1500.0, 0.0, -4.0},      // S1 LOD2: Marmara'dan ~30 km uzaktaki sehir silueti
			{TEXT("turkiye_yuksek"), 35.0000, 39.0000, 60000.0, 0.0, -60.0},
			// 13 Ekim kullanici istekleri (U1..U6)
			{TEXT("orman_orta"), 40.3000, 40.6400, 120.0, 180.0, -4.0},         // U1: orman 0.3-3 km, alcak
			{TEXT("bolu_alcak"), 31.5500, 40.6000, 150.0, 20.0, -5.0},          // U1: orman orta mesafe
			{TEXT("bozkir_orta"), 32.6500, 39.8000, 40.0, 200.0, -6.0},         // U2: ot/cali orta mesafe
			{TEXT("turkiye_20km"), 33.0000, 38.5000, 20000.0, 0.0, -30.0},      // U3: yuksek irtifa, egik
			{TEXT("turkiye_150km"), 35.0000, 39.0000, 150000.0, 0.0, -70.0},  // U3: butun Anadolu
			{TEXT("turkiye_400km"), 35.0000, 38.5000, 400000.0, 0.0, -88.0},  // U3: butun Turkiye
			{TEXT("turkiye_8km"), 32.8500, 39.6000, 8000.0, 0.0, -20.0},        // U3
			{TEXT("kure_1500km"), 35.0000, 38.0000, 1500000.0, 0.0, -89.0},   // U8: ulke + komsular
			{TEXT("kure_5000km"), 35.0000, 35.0000, 5000000.0, 0.0, -89.0},   // U8: yarim kure
			{TEXT("kure_12000km"), 35.0000, 30.0000, 12000000.0, 0.0, -89.0}, // U8: butun dunya kuresi
			{TEXT("mecidiyekoy"), 28.9818, 41.0640, 60.0, 0.0, -18.0},          // U4: metro istasyonu (layer -2) Buyukdere Cd
			{TEXT("gise_esenyurt"), 28.6746, 41.0500, 60.0, 0.0, -15.0},        // U4: gise (layer 1) otoyol ustu
			{TEXT("ankara_bulvar"), 32.8540, 39.9100, 25.0, 0.0, -12.0},        // U6: bulvar serit cizgileri
			{TEXT("cevreyolu_yakin"), 32.648978, 39.799355, 6.0, 313.6, -6.0},  // U6: Ankara Cevre Yolu (otoyol, 4 serit tek yon), yan
			{TEXT("cevreyolu_ust"), 32.648816, 39.799225, 25.0, 313.6, -20.0},  // U6: ayni, serit ustu
			{TEXT("cami_kubbe"), 32.8680, 39.9243, 70.0, 315.0, -22.0},         // GR1: mahalle camisi kubbesi (800 m2), 130 m
			{TEXT("cami_ist"), 28.9545, 41.0245, 120.0, 315.0, -20.0},          // GR1: Fatih/Carsamba camileri
			{TEXT("guc_hatti"), 32.5909, 39.8943, 40.0, 60.0, -6.0},            // GR3: 380 kV hat (Ankara bati), 250 m
			{TEXT("cadde_agac"), 32.8545, 39.9120, 18.0, 0.0, -10.0},           // GR2: Ataturk Bulvari, sokak agaclari
			{TEXT("cadde_agac_yer"), 32.8545, 39.9120, 4.0, 0.0, -3.0},         // GR12: ayni, yaya gozu (yakin plan agac modeli)
			// GR13 yol ustu nesne (Tools/audit_road_overlap.py orneklerinden): orman icinden gecen yollar, yol yonune bakis
			{TEXT("yol_orman_bolu"), 31.5020, 40.8454, 40.0, 80.0, -18.0},      // Bolu kuzeyi, orman ici koy yolu
			{TEXT("yol_karadeniz"), 40.2620, 40.7136, 60.0, 90.0, -15.0},       // Trabzon ici, vadi yolu (tertiary)
			// 17 Ekim GR6 bahce (OSM en yogun z13 hucresi, tur tr_vegetation.orchard_type) / GR7 orman turu
			{TEXT("bahce_zeytin"), 36.5845, 36.4688, 120.0, 0.0, -14.0},        // GR6: Hatay zeytinligi
			{TEXT("bahce_fistik"), 37.8589, 36.8565, 120.0, 0.0, -14.0},        // GR6: Gaziantep Antep fistigi
			{TEXT("bahce_narenciye"), 36.1011, 36.9268, 100.0, 0.0, -12.0},     // GR6: Dortyol-Erzin narenciye
			{TEXT("bag_denizli"), 29.0259, 37.5913, 80.0, 0.0, -14.0},          // GR6: Cal/Bekilli baglari
			{TEXT("findik_ordu"), 38.0786, 40.9355, 150.0, 180.0, -14.0},       // GR6: Ordu-Giresun findikligi
			{TEXT("cay_rize"), 40.4077, 41.0350, 150.0, 180.0, -14.0},          // GR6: Rize cay bahceleri
			{TEXT("ege_kizilcam"), 28.4000, 37.0800, 250.0, 0.0, -12.0},        // GR7: Mugla kizilcam ormani
			{TEXT("dkd_ladin"), 39.6000, 40.7800, 300.0, 0.0, -12.0},           // GR7: Macka ladin/kayin
			// KS0.1 kara simulasyonu: surucu gozu (2 m), yol ekseninde, yol yonune bakis (OSM yol 1/4 noktasi)
			{TEXT("yer_bulvar"), 32.855325, 39.911178, 2.0, 339.7, -2.0},       // Ankara Ataturk Bulvari (primary)
			{TEXT("yer_ist_sokak"), 28.954189, 41.024068, 2.0, 19.5, -2.0},     // Istanbul Fatih dar sokak (residential)
			{TEXT("yer_koy"), 36.298819, 37.089442, 2.0, 235.4, -2.0},          // Kadirli koy yolu (unclassified, ev kiti)
			{TEXT("yer_cevreyolu"), 32.646012, 39.801462, 2.0, 147.9, -2.0},    // Ankara Cevre Yolu (motorway)
			{TEXT("yer_bozkir"), 32.652664, 39.796291, 2.0, 303.3, -2.0},       // bozkir toprak yol (track)
			{TEXT("yer_orman_yol"), 40.269551, 40.716022, 2.0, 344.4, -2.0},    // Karadeniz vadi yolu (tertiary, yamac)
			{TEXT("yer_toros"), 31.787489, 37.041930, 2.0, 25.1, -2.0},         // Toros dag yolu (secondary, Akseki)
			{TEXT("yer_kiyi"), 30.609891, 36.847120, 2.0, 262.8, -2.0},         // Antalya Akdeniz Bulvari (kiyi)
			{TEXT("yer_bolu_orman"), 31.487211, 40.849341, 2.0, 309.0, -2.0},   // Bolu orman yolu (unclassified)
			// KS2.6 ust gecit / kopru kot ayrimi (alttaki yolun ustunden gecen kopru): havadan egik + alt yoldan
			{TEXT("kopru_ank"), 32.612069, 39.884700, 45.0, 0.0, -22.0},        // Ankara: otoyol, primary ustunde (50 m kopru)
			{TEXT("kopru_ank2"), 32.601700, 39.850900, 45.0, 0.0, -22.0},       // Ankara: secondary, trunk ustunde
			{TEXT("kopru_ist"), 28.886053, 41.055450, 45.0, 0.0, -22.0},        // Istanbul: trunk ustunde trunk (26 m)
			{TEXT("kopru_ist2"), 28.921423, 41.023400, 45.0, 0.0, -22.0},       // Istanbul: primary, trunk_link ustunde
			{TEXT("alt_ist2"), 28.921423, 41.023650, 3.0, 0.0, 2.0},            // ayni, alttaki yoldan (goz hizasi)
			{TEXT("alt_ank2"), 32.601700, 39.851200, 4.0, 0.0, 2.0},            // Ankara ust gecit, alttan
			{TEXT("ust_ist2"), 28.920300, 41.024321, 9.0, 90.0, -6.0},          // kopru yaklasimi: rampadan kopruye bakis
			// D1 acik deniz (FFT okyanus): gemi koprusu yuksekligi, su ustu, tekrar deseni denetimi (yuksek), Karadeniz
			{TEXT("deniz_acik"), 30.900000, 36.300000, 15.0, 200.0, -5.0},      // Antalya korfezi aciklari, gunese dogru
			{TEXT("deniz_alcak"), 30.900000, 36.300000, 3.0, 250.0, -2.0},      // su ustu 3 m (bot)
			{TEXT("deniz_yuksek"), 30.900000, 36.300000, 800.0, 200.0, -18.0},  // tekrar eden desen / ufuk
			{TEXT("deniz_karadeniz"), 31.500000, 41.700000, 15.0, 330.0, -5.0}, // Karadeniz aciklari
			{TEXT("deniz_hat"), 30.900000, 36.300000, 0.0, 250.0, 0.0},         // D4 su hatti (D5: yukseklik deniz seviyesine gore)
			{TEXT("deniz_alti"), 30.900000, 36.300000, -3.0, 250.0, 12.0},      // D4 su alti 3 m derinlik, yukari egik (yuzey alttan)
			{TEXT("deniz_sig"), 30.640000, 36.850000, -1.5, 300.0, -8.0},       // D5 kiyiya yakin sig su alti (Konyaalti aciklari): deniz tabani gorunur
		};
		FString Only;   // -TRSmokeViews=antalya_kiyi,istanbul_bogaz : yalniz bu gorusler (hizli A/B)
		if (FParse::Value(Cmd, TEXT("-TRSmokeViews="), Only, false))
		{
			// Opt-in close-ups. Keep the standard smoke sequence and memory budget unchanged.
			SmokeViews.Add({TEXT("pilot_agac"), 32.855376, 39.911282, 1.65, 139.0, -30.0});
			SmokeViews.Add({TEXT("pilot_giris"), 28.954210, 41.024738, 1.65, 201.0, -3.0});
			SmokeViews.Add({TEXT("pilot_surucu"), 32.855325, 39.911178, 1.20, 339.7, -2.0});
			SmokeViews.Add({TEXT("pilot_vitrin"), 32.855497, 39.911010, 1.65, 94.0, 1.0});
			SmokeViews.Add({TEXT("pilot_fatih"), 28.954122, 41.024144, 1.65, 223.0, 2.0});
			TArray<FString> Keep;
			Only.ParseIntoArray(Keep, TEXT(","));
			SmokeViews.RemoveAll([&Keep](const FSmokeView& V) { return !Keep.Contains(V.Name); });
		}
		// -TRSmokeAt=ad:lon:lat:agl:yon:egim[:saat];ad2:... : derlemesiz ek goruslerin listesi (tek basina verilirse yalniz bunlar)
		FString At;
		if (FParse::Value(Cmd, TEXT("-TRSmokeAt="), At, false))
		{
			if (Only.IsEmpty()) SmokeViews.Reset();
			TArray<FString> Items;
			At.ParseIntoArray(Items, TEXT(";"));
			for (const FString& Item : Items)
			{
				TArray<FString> F;
				Item.ParseIntoArray(F, TEXT(":"));
				if (F.Num() != 6 && F.Num() != 7) { UE_LOG(LogTRStreaming, Warning, TEXT("TRSmokeAt gecersiz: %s"), *Item); continue; }
				SmokeViews.Add({F[0], FCString::Atod(*F[1]), FCString::Atod(*F[2]), FCString::Atod(*F[3]), FCString::Atod(*F[4]), FCString::Atod(*F[5]), F.Num() > 6 ? FCString::Atod(*F[6]) : -1.0});
			}
		}
		SmokePhaseStart = FPlatformTime::Seconds();
		// ProfileGPU gorselleyici penceresi acik kaldikca Slate her kare ~3-6 ms ekliyordu (oyun is parcacigi olcumu)
		if (IConsoleVariable* UI = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ProfileGPU.ShowUI"))) UI->Set(0, ECVF_SetByCode);
		UE_LOG(LogTRStreaming, Log, TEXT("TRSMOKE basladi: %d gorus -> %s"), SmokeViews.Num(), *SmokeOut);
	}
	if (FParse::Value(Cmd, TEXT("-TRFlight="), FlightOut))
	{
		// M5 ucus testi: sabit hizla guzergah, irtifa yer izinden (AGL, yumusatilmis). Bolum: ad, bas lon/lat, son lon/lat,
		// AGL m, hiz m/s, bakis egimi. -TRFlightSegs=a,b ile secim.
		bFlight = true;
		FlightOut = FPaths::ConvertRelativePathToFull(FlightOut);
		FlightSegs = {
			{TEXT("ankara_alcak"), 32.8000, 39.9000, 32.9000, 39.9500, 300.0, 80.0, -12.0},     // sehir, alcak, ~10 km
			{TEXT("istanbul_bogaz"), 29.0200, 41.0400, 29.0700, 41.1800, 500.0, 120.0, -10.0},  // Bogaz boyunca, ~16 km
			{TEXT("anadolu_seyir"), 32.6000, 39.8500, 32.0500, 39.7800, 3000.0, 250.0, -8.0},  // seyir, ~47 km
			{TEXT("karadeniz_orman"), 40.2500, 40.6600, 40.3300, 40.6000, 150.0, 60.0, -10.0}, // orman, zemin ortusu akisi
			{TEXT("koy_prefab"), 36.2500, 37.0500, 36.3500, 37.1300, 150.0, 60.0, -12.0},     // ev kiti koyleri (prefabs 11/1230-796 200 MB)
			{TEXT("bolu_orman"), 31.5000, 40.5600, 31.6200, 40.6600, 250.0, 80.0, -6.0},      // U1: orman orta mesafe, hareket
			{TEXT("konya_ova"), 32.8900, 37.7700, 32.8200, 37.8100, 100.0, 170.0, -8.0},        // ekili ova, alçak ve hızlı, ~7,6 km
			{TEXT("konya_kent"), 32.4700, 37.8500, 32.5300, 37.9100, 300.0, 170.0, -10.0},      // kent merkezinden havaalanına, ~8,5 km
			{TEXT("konya_orman"), 32.2500, 38.1300, 32.3100, 38.0900, 150.0, 120.0, -8.0},      // Altınapa kuzeyi, ~7 km
			{TEXT("kure_cikis"), 32.8000, 39.9000, 33.0000, 39.9000, 500.0, 400.0, -60.0, 8000000.0},  // U8: Ankara -> 8000 km (~43 s)
			{TEXT("kure_inis"), 33.0000, 39.9000, 32.8000, 39.9000, 8000000.0, 400.0, -60.0, 500.0},   // U8: 8000 km -> Ankara
			{TEXT("kure_kaydir"), 20.0000, 39.0000, 50.0000, 39.0000, 8000000.0, 86000.0, -89.0},              // U8: 8000 km yatay kaydirma (~30 s)
		};
		FString Only;
		if (FParse::Value(Cmd, TEXT("-TRFlightSegs="), Only, false))
		{
			TArray<FString> Keep;
			Only.ParseIntoArray(Keep, TEXT(","));
			FlightSegs.RemoveAll([&Keep](const FFlightSeg& G) { return !Keep.Contains(G.Name); });
		}
		FlightPhaseStart = FPlatformTime::Seconds();
		UE_LOG(LogTRStreaming, Log, TEXT("TRFLIGHT basladi: %d bolum -> %s"), FlightSegs.Num(), *FlightOut);
	}
}

void UTRStreamingSubsystem::RouteData(UWorld& World)
{
	const UTRRenderSettings* S = Settings();
	const TCHAR* Cmd = FCommandLine::Get();
	bool bHttp = S->DataSource == ETRDataSource::MapServer;
	FString Server = S->MapServerUrl, V;
	if (FParse::Value(Cmd, TEXT("-TRMapServer="), V) || FParse::Value(Cmd, TEXT("-TRTilesetHost="), V))
	{
		bHttp = true;
		Server = V;
	}
	else if (FParse::Param(Cmd, TEXT("TRMapServer"))) bHttp = true;
	if (FParse::Param(Cmd, TEXT("TRFiles"))) bHttp = false;

	FString Root = S->DataRoot;
	FParse::Value(Cmd, TEXT("-TRDataRoot="), Root);
	if (Root.IsEmpty())
	{
		// <proje>/../MapServer/data; yoksa ust klasorlerde ara (paket depo icinde, ornegin Package/Windows/AISim ->
		// <depo>/MapServer/data: veri pakete kopyalanmadan yerel veri seti okunur)
		Root = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("../MapServer/data")));
		FString Dir = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir());
		FPaths::NormalizeDirectoryName(Dir);
		for (int32 i = 0; i < 6 && !FPaths::DirectoryExists(FPaths::Combine(Root, TEXT("tr"))); ++i)
		{
			Dir = FPaths::GetPath(Dir);
			if (Dir.IsEmpty()) break;
			const FString Cand = FPaths::Combine(Dir, TEXT("MapServer/data"));
			if (FPaths::DirectoryExists(FPaths::Combine(Cand, TEXT("tr")))) Root = Cand;
		}
	}
	Root = FPaths::ConvertRelativePathToFull(Root);
	FPaths::NormalizeDirectoryName(Root);
	UE_LOG(LogTRStreaming, Log, TEXT("veri koku: %s"), *Root);
	if (!bHttp && !FPaths::DirectoryExists(Root))
	{
		UE_LOG(LogTRStreaming, Warning, TEXT("veri koku yok (%s): legacy MapServer'a (%s) donuluyor"), *Root, *Server);
		bHttp = true;
	}
	Server = Server.TrimStartAndEnd().Replace(TEXT("\\"), TEXT("/"));
	while (Server.EndsWith(TEXT("/"))) Server.LeftChopInline(1);
	const FString FileRoot = Root.Replace(TEXT(" "), TEXT("%20"));
	const FString Prefix = bHttp ? Server : (FileRoot.StartsWith(TEXT("/")) ? TEXT("file://") : TEXT("file:///")) + FileRoot;
	DataPrefix = Prefix;
	const bool bOpt = S->bUseOptimizedLayers && !FParse::Param(Cmd, TEXT("TRNoOpt"));
	bFiles = !bHttp;

	// "http://host/tr/base/tileset.json" | "file:///.../tr/base/tileset.json" -> Prefix + "/tr/base[_opt]/tileset.json"
	const bool bSplit = bFiles && !FParse::Param(Cmd, TEXT("TRNoSplit"));
	int32 NSplit = 0;
	TSet<FString> MergedAway;                       // <katman>_opt/merged.json: baska katmana katilmis katmanlar (P5)
	auto Rewrite = [&](const FString& Url, bool bTileset, bool& bOptUsed) -> FString
	{
		bOptUsed = false;
		FString Path, Rest;
		if (Url.StartsWith(Prefix + TEXT("/"))) Path = Url.Mid(Prefix.Len() + 1);
		else if (Url.StartsWith(TEXT("file:")))
		{
			const int32 I = Url.Find(TEXT("/tr/"));
			if (I == INDEX_NONE) return Url;
			Path = Url.Mid(I + 1);
		}
		else if (!Url.Split(TEXT("://"), nullptr, &Rest) || !Rest.Split(TEXT("/"), nullptr, &Path)) return Url;
		if (bTileset)
		{
			TArray<FString> Parts;
			Path.ParseIntoArray(Parts, TEXT("/"));
			if (bOpt && Parts.Num() >= 3 && !Parts[1].EndsWith(TEXT("_opt")))
			{
				TArray<FString> OptParts = Parts;
				OptParts[1] += TEXT("_opt");
				const FString OptPath = FString::Join(OptParts, TEXT("/"));
				if (FPaths::FileExists(FPaths::Combine(Root, OptPath)))
				{
					Path = OptPath;
					bOptUsed = true;
					FString MergedText;
					TSharedPtr<FJsonObject> MergedJson;
					const FString MergedFile = FPaths::Combine(Root, Parts[0], OptParts[1], TEXT("merged.json"));
					const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
					if (FFileHelper::LoadFileToString(MergedText, *MergedFile)
					    && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(MergedText), MergedJson) && MergedJson.IsValid()
					    && MergedJson->TryGetArrayField(TEXT("merged"), List))
					{
						for (const TSharedPtr<FJsonValue>& Item : *List) MergedAway.Add(Item->AsString().ToLower());
					}
				}
			}
			// Tools/split_tilesets.py: agac bolge bolge dis dosyalarda (acilista ~1 milyon dugum yerine binlerce). Eskiyse asil liste.
			if (bSplit && Path.EndsWith(TEXT("/tileset.json")))
			{
				const FString SplitPath = Path.LeftChop(5) + TEXT(".split.json");
				IFileManager& FM = IFileManager::Get();
				const FDateTime TS = FM.GetTimeStamp(*FPaths::Combine(Root, SplitPath)), TF = FM.GetTimeStamp(*FPaths::Combine(Root, Path));
				if (TS > FDateTime::MinValue())
				{
					if (TS >= TF) { Path = SplitPath; ++NSplit; }
					else UE_LOG(LogTRStreaming, Warning, TEXT("bolunmus liste eski, asil kullaniliyor: %s (Tools/split_tilesets.py kosun)"), *Path);
				}
			}
		}
		return Prefix + TEXT("/") + Path;
	};

	int32 NT = 0, NOpt = 0;
	TArray<AActor*> Ts;
	FTRGeo::GetTilesets(&World, Ts);
	for (AActor* T : Ts)
	{
		FStrProperty* P = CastField<FStrProperty>(T->GetClass()->FindPropertyByName(TEXT("Url")));
		if (!P) continue;
		const FString Old = P->GetPropertyValue_InContainer(T);
		bool bOptUsed = false;
		const FString New = Rewrite(Old, true, bOptUsed);
		NOpt += bOptUsed ? 1 : 0;
		if (New == Old) continue;
		P->SetPropertyValue_InContainer(T, New);
		FTRGeo::CallNoArgs(T, TEXT("RefreshTileset"));
		++NT;
	}
	int32 NMerged = 0;
	for (AActor* T : Ts)
	{
		if (MergedAway.Contains(FTRGeo::LayerOf(T)))
		{
			T->Destroy();                                // icerigi baska tileset'te: guncelleme maliyeti kalkar
			++NMerged;
		}
	}
	bool bDummy = false;
	for (TActorIterator<AAISimOcean> It(&World); It; ++It) It->SeaTileUrl = Rewrite(It->SeaTileUrl, false, bDummy);
	for (TActorIterator<AAISimGroundCover> It(&World); It; ++It)
	{
		for (FString* U : {&It->CoverUrl, &It->MaskUrl, &It->CanopyUrl, &It->SurfaceUrl})
			if (!U->IsEmpty()) *U = Rewrite(*U, false, bDummy);
		for (FAISimCoverLayer& L : It->CoverLayers)
			if (!L.PointsUrl.IsEmpty()) L.PointsUrl = Rewrite(L.PointsUrl, false, bDummy);   // GR12 sokak agaci noktalari
	}
	UE_LOG(LogTRStreaming, Log, TEXT("veri kaynagi: %s (%s); %d tileset yonlendirildi, %d optimize katman (_opt), %d bolunmus liste, %d katman birlestirildigi icin kaldirildi"),
	       bHttp ? TEXT("legacy MapServer") : TEXT("dosya"), *Prefix, NT, NOpt, NSplit, NMerged);
}

void UTRStreamingSubsystem::SetCloudShadowResolution(int32 Res)
{
	if (Res <= 0) return;
	if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("r.VolumetricCloud.ShadowMap.MaxResolution")))
	{
		V->Set(Res, ECVF_SetByGameSetting);
	}
}

namespace
{
// ROADMAP Q1 kalite profilleri. 2 = eski varsayilan (bugunku gercekcilik) ile birebir: -1 alanlari TRRenderSettings'ten.
// Olcum: TR_RESX=1920 TR_RESY=1080 bin	est_smoke.bat <ad> -TRQuality=N (RTX 3060 Laptop 6 GB).
struct FQualityProfile
{
	int32 Scalability;          // sg.* gruplari (ResolutionQuality haric: dinamik cozunurluk yonetir)
	float DynResMs;             // r.DynamicRes.FrameTimeBudget (-1: ayar)
	float DynResMinPct;         // (-1: ayar)
	float Sse;                  // karo SSE carpani
	int32 Clouds;               // 0 hacimsel bulut yok, 1 bulut var golge/gok AO yok, 2 tam
	int32 CloudShadowRes;       // r.VolumetricCloud.ShadowMap.MaxResolution (-1: ayar)
	int32 CloudSkyAORes;        // r.VolumetricCloud.SkyAO.MaxResolution (-1: ayar)
	float CoverRadius;          // tr.cover.radius
	float CoverDensity;         // tr.cover.density
	int32 CoverSkinned;         // tr.cover.skinned (Megaplant iskeletli agaclar + ruzgar)
	int32 CoverShadows;         // tr.cover.shadows
	float SkyTickS;             // UDS/UDW Blueprint tick araligi (0 = her kare; acik havada gizli ama 2.7-3.3 ms/kare)
	int32 MinorScale;           // ikincil katman guncelleme araligi carpani
	float NanitePixelsPerEdge;  // r.Nanite.MaxPixelsPerEdge
	const TCHAR* Hidden;        // gizlenen + askiya alinan katmanlar ('+')
	const TCHAR* LayerSse;      // katman basina ek SSE carpani ("streettrees=3+orchards=2")
	float ShadowLodBias;        // r.Shadow.Virtual.ResolutionLodBiasDirectional(+Moving); her seviyede acik yazilir (2: 0,
	                            // 3: -1.5 = motorun ShadowQuality@2/3 degeri): SetByGameSetting olceklenebilirligi ezer
	float CoverCellScale;       // tr.cover.cellscale: hucre boyu x (2 -> 4 kat az HISM bileseni, render is parcacigi)
	int32 GiLevel;              // sg.GlobalIlluminationQuality (-1 = Scalability; Lumen Medium binalarda koyu leke)
	int32 ShadowLevel;          // sg.ShadowQuality (-1 = Scalability; 0 = r.ShadowQuality 0: hic dinamik golge yok)
	int32 AAMethod;             // r.AntiAliasingMethod: 4 TSR, 2 TAA (+ r.TemporalAA.Upsampling); TSR render is parcaciginda 1.3 ms
	int32 Cas;                  // r.VRS.ContrastAdaptiveShading (render is parcacigi 0.34 ms; GPU sinirli seviyelerde kazanc)
	int32 Wind;                 // tr.cover.wind (DynamicWind render is parcacigi 0.5 ms)
	int32 Nanite;               // r.Nanite: 0 = yedek mesh (K0 render is parcacigi 8.6 -> 7.4 ms, 115 -> 134 fps; gorsel fark
	                            //   secilmiyor) - Nanite derinlik on gecisini zorunlu kilar + kendi gecisleri
	const TCHAR* Extra;         // baska konsol degiskenleri: "ad=deger+ad=deger"
};
const FQualityProfile kProfiles[4] = {
	// 0: sokak agaci kart katmani kentte GPU'nun ~1/3'u (Ankara 9.8 -> 6.5 ms); yakin plan agaclari (zemin ortusu) kalir.
	//    Sinir render is parcacigi (~9 ms, RHI beklemesi dahil): 1080p 101-121 fps (q0_r1)
	{0, 6.4f, 50.f, 2.0f, 0, 0, 0, 0.5f, 0.5f, 0, 0, 0.25f, 3, 2.f,
	 TEXT("street_furniture+lamplight+barriers+powerwires+streettrees"), TEXT(""), 2.f, 1.f, -1, -1, 2, 0, 0, 0, TEXT("")},
	// 1: ilk surum 55-74 fps (GPU 12-16 ms): ortu golgesi (orman VSM Nanite 2.6 ms), iskeletli agac (hiz 0.7 ms), sokak
	//    agaci kartlari (kent on + taban gecisi ~3.9 ms) -> kapali/gizli; VSM bir kademe kaba
	//    SSE 1.5 -> 2: Ankara 65 -> 74, Bolu 68 -> 73 fps (render is parcacigi: daha az Cesium karosu)
	//    Lumen Medium (GI 1) binalarda koyu leke birakiyordu -> GI 0 (Lumen kapali, gok isigi) + ortu golgesi: orman
	//    tabani golgeli (golgesiz ortu orman zeminini duz/parlak yapiyordu), 3 gorus 72.5 -> 70.3 fps
	{1, 9.5f, 50.f, 2.0f, 1, 0, 0, 0.75f, 0.75f, 0, 1, 0.1f, 2, 1.5f, TEXT("streettrees"), TEXT(""), 1.f, 1.f, 0, -1, 4, 1, 1, 1, TEXT("")},
	// 2: 1080p'de en az 55 fps (ecisim, 28 Aralik; butce 17,5 ms, sinir 60 fps; RTX 3060 Laptop, Konya, sabit %67 cozunurluk, GPU ms):
	//    sokak 18.9 -> 16.2, sehir ustu 23.8 -> 17.1; kalanini dinamik cozunurluk kapatir. En buyuk kalem iskeletli agaclarin
	//    kemik hesabi (2.1 ms), sonra bulut golgesi (1.7 -> ~0.6). Akan trafik ve yayalar olculebilir yuk degil, acik kalir.
	{2, 17.5f, 45.f, 1.0f, 2, 192, -1, 1.f, 1.f, 0, 1, 0.f, 1, 1.f, TEXT(""), TEXT(""), 0.f, 1.f, -1, -1, 4, 1, 0, 1,
	 TEXT("r.VolumetricCloud.ShadowMap.RaySampleMaxCount=48+r.VolumetricCloud.ViewRaySampleMaxCount=192+r.VolumetricCloud.ReflectionRaySampleMaxCount=16+r.SkyLight.RealTimeReflectionCapture.TimeSlice.SkyCloudCubeFacePerFrame=1+r.Shadow.Virtual.NonNanite.IncludeInCoarsePages=0+r.Shadow.Virtual.SMRT.RayCountDirectional=4+r.Shadow.Virtual.SMRT.SamplesPerRayDirectional=2")},
	{3, 20.f, 70.f, 0.75f, 2, 512, 256, 1.25f, 1.25f, 1, 1, 0.f, 1, 1.f, TEXT(""), TEXT(""), -1.5f, 1.f, -1, -1, 4, 1, 1, 1, TEXT("")},
};
}

void UTRStreamingSubsystem::SetQuality(int32 Level)
{
	Level = FMath::Clamp(Level, 0, 3);
	const FQualityProfile& P = kProfiles[Level];
	const UTRRenderSettings* S = Settings();
	IConsoleManager& CM = IConsoleManager::Get();
	auto SetCV = [&CM](const TCHAR* N, float V) { if (IConsoleVariable* C = CM.FindConsoleVariable(N)) C->Set(V, ECVF_SetByGameSetting); };

	Scalability::FQualityLevels Q = Scalability::GetQualityLevels();
	const float ResQ = Q.ResolutionQuality;
	Q.SetFromSingleQualityLevel(P.Scalability);
	Q.ResolutionQuality = ResQ;
	int32 Gi = P.GiLevel;
	FParse::Value(FCommandLine::Get(), TEXT("-TRGi="), Gi);              // A/B: -TRGi=2
	if (Gi >= 0) Q.GlobalIlluminationQuality = Gi;
	int32 Sh = P.ShadowLevel;
	FParse::Value(FCommandLine::Get(), TEXT("-TRShadowQ="), Sh);         // A/B: -TRShadowQ=1
	if (Sh >= 0) Q.ShadowQuality = Sh;
	FParse::Value(FCommandLine::Get(), TEXT("-TRCoverShadows="), (int32&)CoverShadowsOverride);
	Scalability::SetQualityLevels(Q);

	if (S->DynamicResTargetMs > 0.f && !FParse::Param(FCommandLine::Get(), TEXT("TRNoDynRes")))
	{
		float BudgetMs = P.DynResMs > 0.f ? P.DynResMs : S->DynamicResTargetMs;
		FParse::Value(FCommandLine::Get(), TEXT("-TRDynResMs="), BudgetMs);          // A/B: -TRDynResMs=20
		SetCV(TEXT("r.DynamicRes.OperationMode"), 2.f);
		SetCV(TEXT("r.DynamicRes.FrameTimeBudget"), BudgetMs);
		SetCV(TEXT("r.DynamicRes.MinScreenPercentage"), P.DynResMinPct > 0.f ? P.DynResMinPct : S->DynamicResMinPercent);
		SetCV(TEXT("r.DynamicRes.MaxScreenPercentage"), 100.f);
	}
	{
		// kare hizi siniri: esit aralikli kareler (tekleme). Olcum kosularinda kapali (tavan fps olculur).
		const TCHAR* Cmd = FCommandLine::Get();
		FString Dummy;
		const bool bMeasuring = FParse::Param(Cmd, TEXT("TRSmoke")) || FParse::Value(Cmd, TEXT("-TRSmoke="), Dummy) || FParse::Value(Cmd, TEXT("-TRFlight="), Dummy);
		int32 Cap = S->MaxFps < 0 ? (Level == 2 ? 60 : (Level == 3 ? 30 : 0)) : S->MaxFps;
		if (bMeasuring) Cap = 0;
		FParse::Value(Cmd, TEXT("-TRMaxFps="), Cap);
		SetCV(TEXT("t.MaxFPS"), (float)FMath::Max(Cap, 0));
	}
	SetSseScale(P.Sse);

	// hacimsel bulut: 0'da kapali (yuksek irtifa mantigi geri acmaz), 1'de golge haritasi + gok AO yok
	if (P.Clouds == 0 && !bCloudsOffByQuality) SetCV(TEXT("r.VolumetricCloud"), 0.f);
	if (P.Clouds > 0 && bCloudsOffByQuality && !bCloudsOffByAlt) SetCV(TEXT("r.VolumetricCloud"), 1.f);
	bCloudsOffByQuality = P.Clouds == 0;
	SetCV(TEXT("r.VolumetricCloud.ShadowMap"), P.Clouds >= 2 ? 1.f : 0.f);
	SetCV(TEXT("r.VolumetricCloud.SkyAO"), P.Clouds >= 2 ? 1.f : 0.f);
	if (P.Clouds >= 2)
	{
		SetCloudShadowResolution(P.CloudShadowRes >= 0 ? P.CloudShadowRes : S->CloudShadowMaxResolution);
		const int32 Ao = P.CloudSkyAORes >= 0 ? P.CloudSkyAORes : S->CloudSkyAOMaxResolution;
		if (Ao > 0) SetCV(TEXT("r.VolumetricCloud.SkyAO.MaxResolution"), (float)Ao);
	}

	SetCV(TEXT("tr.cover.radius"), P.CoverRadius);                // AISimGroundCover degisimi gorup yeniden kurar
	SetCV(TEXT("tr.cover.density"), P.CoverDensity);
	SetCV(TEXT("tr.cover.skinned"), (float)P.CoverSkinned);
	SetCV(TEXT("tr.cover.shadows"), (float)(CoverShadowsOverride >= 0 ? CoverShadowsOverride : P.CoverShadows));   // A/B
	SetCV(TEXT("tr.cover.cellscale"), P.CoverCellScale);
	SetCV(TEXT("r.Nanite.MaxPixelsPerEdge"), P.NanitePixelsPerEdge);
	if (Level >= 2 && S->TexturePoolMb > 0) SetCV(TEXT("r.Streaming.PoolSize"), (float)S->TexturePoolMb);
	SetCV(TEXT("r.AntiAliasingMethod"), (float)P.AAMethod);
	SetCV(TEXT("r.TemporalAA.Upsampling"), P.AAMethod == 2 ? 1.f : 0.f);   // TAA + dinamik cozunurluk: TAAU
	SetCV(TEXT("r.VRS.ContrastAdaptiveShading"), (float)P.Cas);
	SetCV(TEXT("tr.cover.wind"), (float)P.Wind);
	SetCV(TEXT("r.Nanite"), (float)P.Nanite);
	SetCV(TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectional"), P.ShadowLodBias);
	SetCV(TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectionalMoving"), P.ShadowLodBias > 0.f ? P.ShadowLodBias + 0.5f : P.ShadowLodBias);
	{
		TArray<FString> Extra;
		FString(P.Extra).ParseIntoArray(Extra, TEXT("+"));
		for (const FString& E : Extra)
		{
			FString Name, Val;
			if (E.Split(TEXT("="), &Name, &Val)) SetCV(*Name, FCString::Atof(*Val));
		}
	}
	MinorIntervalScale = FMath::Max(1, P.MinorScale);
	ApplySkyTickInterval(P.SkyTickS);

	QualityHiddenLayers.Reset();
	TArray<FString> Hidden;
	FString(P.Hidden).ParseIntoArray(Hidden, TEXT("+"));
	for (const FString& H : Hidden) QualityHiddenLayers.Add(H);
	QualityLayerSse.Reset();
	TArray<FString> Ls;
	FString(P.LayerSse).ParseIntoArray(Ls, TEXT("+"));
	for (const FString& E : Ls)
	{
		FString Name, Val;
		if (E.Split(TEXT("="), &Name, &Val)) QualityLayerSse.Add(Name, FCString::Atof(*Val));
	}
	ApplySse();

	QualityLevel = Level;
	UE_LOG(LogTRStreaming, Log, TEXT("kalite %d: olceklenebilirlik %d, dinamik cozunurluk %.1f ms, SSE x%.2f, bulut %d, ortu x%.2f/%.2f iskeletli %d, gok tick %.2f s, gizli '%s'"),
	       Level, P.Scalability, P.DynResMs > 0.f ? P.DynResMs : S->DynamicResTargetMs, P.Sse, P.Clouds, P.CoverRadius, P.CoverDensity,
	       P.CoverSkinned, P.SkyTickS, P.Hidden);
}

void UTRStreamingSubsystem::ApplySkyTickInterval(float Seconds)
{
	UWorld* World = GetWorld();
	if (!World) return;
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		const FString N = It->GetClass()->GetName();
		if (N.StartsWith(TEXT("Ultra_Dynamic_Sky")) || N.StartsWith(TEXT("Ultra_Dynamic_Weather"))) It->SetActorTickInterval(Seconds);
	}
}

void UTRStreamingSubsystem::Deinitialize()
{
	if (bCloudsOffByAlt)
	{
		if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(TEXT("r.VolumetricCloud"))) C->Set(1, ECVF_SetByCode);
		bCloudsOffByAlt = false;
	}
	if (FpsDrawHandle.IsValid())
	{
		UDebugDrawService::Unregister(FpsDrawHandle);
		FpsDrawHandle.Reset();
	}
	ReleaseLookAhead();
	if (ACameraActor* C = AheadCam.Get()) C->Destroy();
	Layers.Reset();
	Super::Deinitialize();
}

void UTRStreamingSubsystem::Tick(float DeltaTime)
{
	UWorld* World = GetWorld();
	if (!World || !World->HasBegunPlay()) return;
	const double Now = FPlatformTime::Seconds();
	if (Now >= NextScan)
	{
		NextScan = Now + 2.0;
		if (!Georeference.IsValid()) Georeference = FTRGeo::FindGeoreference(World);
		for (FLayer& L : Layers)
		{
			if (AActor* A = L.Actor.Get()) L.bLoading = FTRGeo::GetNumber(A, TEXT("LoadProgress"), 100.0) < 99.9;
		}
	}
	if (Now >= NextSlow)
	{
		NextSlow = Now + 0.1;
		TickSlow(Now);
	}
	TickThrottle();
	if (bSmoke) TickSmoke(Now, DeltaTime);
	if (bFlight) TickFlight(Now, DeltaTime);
}

// ==================================================================== profil

bool UTRStreamingSubsystem::NoPhysics(const FString& Layer) const
{
	// TRRenderSettings.NoPhysicsLayers + komut satiri -TRNoPhysics=a,b (A/B olcumu)
	static TArray<FString> Extra = []
	{
		TArray<FString> R;
		FString V;
		if (FParse::Value(FCommandLine::Get(), TEXT("-TRNoPhysics="), V, false)) V.ParseIntoArray(R, TEXT(","));
		return R;
	}();
	// KS2.1: -TRPhysics=roads+barriers -> varsayilan fiziksiz katmanda carpisma ac (kara simulasyonu: kopru, bordur)
	static TArray<FString> Force = []
	{
		TArray<FString> R;
		FString V;
		const TCHAR* Delims[] = {TEXT(","), TEXT("+")};
		if (FParse::Value(FCommandLine::Get(), TEXT("-TRPhysics="), V, false)) V.ParseIntoArray(R, Delims, 2);
		return R;
	}();
	if (Force.Contains(Layer)) return false;  // haritada kapali kalmissa ScanTilesets acar
	if (Extra.Contains(Layer)) return true;
	// KS2.1: TRSim sunucusu acikken yol katmaninda carpisma var (arac asfalta/bordure/kopru tabliyesine basar; yol
	// tasarim yuzeyi KS2.2 arazinin ustunde). Sim kapaliyken eski davranis (yukleme hizi); kapatma: -TRNoPhysics=roads
	static const bool bSim = FParse::Param(FCommandLine::Get(), TEXT("TRSimServer")) || FCString::Strifind(FCommandLine::Get(), TEXT("-TRSimServer=")) != nullptr;
	if (bSim && Layer == TEXT("roads")) return false;
	return Settings()->NoPhysicsLayers.Contains(Layer);
}

void UTRStreamingSubsystem::ScanTilesets()
{
	const UTRRenderSettings* S = Settings();
	TArray<AActor*> Ts;
	FTRGeo::GetTilesets(GetWorld(), Ts);
	TArray<FLayer> Next;
	for (int32 i = 0; i < Ts.Num(); ++i)
	{
		FLayer L;
		L.Actor = Ts[i];
		L.Name = FTRGeo::LayerOf(Ts[i]);
		L.BaseSse = FTRGeo::GetNumber(Ts[i], TEXT("MaximumScreenSpaceError"), 16.0);
		for (const FLayer& Old : Layers)
		{
			if (Old.Actor == L.Actor) { L.BaseSse = Old.BaseSse; L.bHiddenByUs = Old.bHiddenByUs; }
		}
		L.bMajor = S->MajorLayers.Contains(L.Name);
		L.bHighHide = S->HighAltitudeHiddenLayers.Contains(L.Name);
		L.bNightOnly = S->NightOnlyLayers.Contains(L.Name.Replace(TEXT("_opt"), TEXT("")));
		L.Phase = i;
		Next.Add(L);
	}
	Layers = MoveTemp(Next);
}

void UTRStreamingSubsystem::ApplyProfile()
{
	const UTRRenderSettings* S = Settings();
	int32 NFade = 0;
	for (FLayer& L : Layers)
	{
		AActor* T = L.Actor.Get();
		if (!T) continue;
		FTRGeo::SetBool(T, TEXT("ForbidHoles"), S->bForbidHoles);
		FTRGeo::SetBool(T, TEXT("PreloadAncestors"), true);
		FTRGeo::SetBool(T, TEXT("PreloadSiblings"), S->bPreloadSiblings);
		FTRGeo::SetBool(T, TEXT("EnableFrustumCulling"), true);
		FTRGeo::SetBool(T, TEXT("EnforceCulledScreenSpaceError"), S->bKeepCulledTiles);
		const bool bFade = S->bLodTransitions && MaterialSupportsFade(T);
		FTRGeo::SetBool(T, TEXT("UseLodTransitions"), bFade);
		FTRGeo::SetNumber(T, TEXT("LodTransitionLength"), 0.5);
		NFade += bFade ? 1 : 0;
		const int32 Loads = (int32)FTRGeo::GetNumber(T, TEXT("MaximumSimultaneousTileLoads"), 20.0);
		FTRGeo::SetNumber(T, TEXT("MaximumSimultaneousTileLoads"), FMath::Max(Loads, S->MaxSimultaneousTileLoads));
		FTRGeo::SetNumber(T, TEXT("LoadingDescendantLimit"), (double)S->LoadingDescendantLimit);
		int32 Occ = S->bOcclusionCulling ? 1 : 0;
		FParse::Value(FCommandLine::Get(), TEXT("-TROcclusion="), Occ);    // KS1.1 A/B (DefaultEngine.ini ozellik kapisi acik olmali)
		if (!FTRGeo::SetBool(T, TEXT("EnableOcclusionCulling"), Occ != 0) && Occ != 0 && &L == &Layers[0])
		{
			UE_LOG(LogTRStreaming, Warning, TEXT("Cesium tileset'inde EnableOcclusionCulling yok (eklenti surumu?)"));
		}
		// Su haritada carpismasiz kayitli; goldeki izler ve serpinti icin -TRPhysics=water ile acilir.
		if (NoPhysics(L.Name)) FTRGeo::SetBool(T, TEXT("CreatePhysicsMeshes"), false);
		else if (L.Name == TEXT("water") && FCString::Strifind(FCommandLine::Get(), TEXT("water"))) FTRGeo::SetBool(T, TEXT("CreatePhysicsMeshes"), true);
	}
	ApplySse();
	ApplyCache();
	for (FLayer& L : Layers)
	{
		if (AActor* T = L.Actor.Get())
		{
			FTRGeo::CallNoArgs(T, TEXT("RefreshTileset"));
			UE_LOG(LogTRStreaming, Log, TEXT("katman %-16s SSE %.1f (taban %.1f) onbellek %.0f MB fizik %d ana %d (%s)"), *L.Name,
			       FTRGeo::GetNumber(T, TEXT("MaximumScreenSpaceError"), -1.0), L.BaseSse,
			       FTRGeo::GetNumber(T, TEXT("MaximumCachedBytes"), 0.0) / 1048576.0, NoPhysics(L.Name) ? 0 : 1,
			       L.bMajor ? 1 : 0, *T->GetName());
		}
	}
	UE_LOG(LogTRStreaming, Log, TEXT("akis profili: %d tileset, SSE x%.2f, LOD gecisi %d tileset"), Layers.Num(), SseScale, NFade);
}

void UTRStreamingSubsystem::ApplySse()
{
	const UTRRenderSettings* S = Settings();
	// bellek bekcisi: zemin disindaki katmanlar seviye 1'de x1.5, 2+'da x3 kaba (zemin delik birakmasin diye dokunulmaz)
	const float MemK = MemLevel >= 2 ? 3.f : (MemLevel == 1 ? 1.5f : 1.f);
	for (const FLayer& L : Layers)
	{
		AActor* T = L.Actor.Get();
		if (!T) continue;
		const FString Short = L.Name.Replace(TEXT("_opt"), TEXT(""));
		const float* QK = QualityLayerSse.Find(Short);
		const float* GK = bGroundMode ? GroundLayerSse.Find(Short) : nullptr;      // KS1.2 yer kipi
		const double K = SseScale * AppliedFlightK * (L.Name == TEXT("base") ? 1.f : MemK) * (QK ? *QK : 1.f) * (GK ? *GK : 1.f);
		FTRGeo::SetNumber(T, TEXT("MaximumScreenSpaceError"), L.BaseSse * K);
		FTRGeo::SetNumber(T, TEXT("CulledScreenSpaceError"), S->CulledScreenSpaceError * K);
	}
}

void UTRStreamingSubsystem::ApplyCache()
{
	const UTRRenderSettings* S = Settings();
	for (const FLayer& L : Layers)
	{
		AActor* T = L.Actor.Get();
		if (!T) continue;
		const bool bBig = L.Name == TEXT("base") || L.Name == TEXT("buildings");
		FTRGeo::SetNumber(T, TEXT("MaximumCachedBytes"), (double)S->TileCacheMB * (bBig ? 2.0 : 1.0) * 1048576.0 * MemCacheFactor(MemLevel));
	}
}

void UTRStreamingSubsystem::SetSseScale(float Scale)
{
	SseScale = FMath::Clamp(Scale, 0.25f, 4.f);
	ApplySse();
	UE_LOG(LogTRStreaming, Log, TEXT("karo ayrintisi SSE x%.2f (hizda x%.2f)"), SseScale, AppliedFlightK);
}

void UTRStreamingSubsystem::SetThrottle(bool bOn)
{
	bThrottle = bOn;
	if (!bOn)
	{
		for (const FLayer& L : Layers)
			if (AActor* A = L.Actor.Get()) FTRGeo::SetBool(A, TEXT("SuspendUpdate"), false);
	}
}

float UTRStreamingSubsystem::GetMinLoadProgress() const
{
	float Min = 100.f;
	for (const FLayer& L : Layers)
	{
		const AActor* A = L.Actor.Get();
		if (A && !A->IsHidden()) Min = FMath::Min(Min, (float)FTRGeo::GetNumber(const_cast<AActor*>(A), TEXT("LoadProgress"), 100.0));
	}
	return Min;
}

float UTRStreamingSubsystem::LookAhead() const
{
	return LookAheadOverride >= 0.f ? LookAheadOverride : Settings()->LookAheadSeconds;
}

// ==================================================================== 10 Hz: hiz, ileri bakis, irtifa, bellek, kok

ACameraActor* UTRStreamingSubsystem::SpawnHiddenCamera()
{
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ACameraActor* C = GetWorld()->SpawnActor<ACameraActor>(ACameraActor::StaticClass(), FTransform::Identity, P);
	if (C)
	{
		C->SetActorHiddenInGame(true);
		C->SetActorEnableCollision(false);
		C->GetCameraComponent()->bConstrainAspectRatio = false;
	}
	return C;
}

void UTRStreamingSubsystem::ReleaseLookAhead()
{
	if (bAheadRegistered && AheadCam.IsValid())
	{
		FTRGeo::SyncCesiumCamera(GetWorld(), AheadCam->GetCameraComponent(), FVector2D::ZeroVector, false);
	}
	bAheadRegistered = false;
}

// U3 (13 Ekim): Turkiye'ye yuksekten bakis. Hacimsel bulut 60-400 km'de GPU'nun ~10 ms'si (CloudView 5-7 + golge
// 2.7 + gok AO; dinamik cozunurluk %50'ye iner) ve ulkeyi orter; atmosfer perspektifi (Rayleigh) zemini maviye boyar.
// Bulut: esik ustunde r.VolumetricCloud 0 (materyalde opaklik parametresi yok; histerezis). Atmosfer: irtifayla
// AerialPerspectiveViewDistanceScale ozgun deger -> min (dogrusal).
static TAutoConsoleVariable<float> CVarHighCloudOffKm(TEXT("r.TR.HighAltCloudOffKm"), 30.f,
	TEXT("Kamera bu irtifanin (km, zemin ustu) ustundeyken hacimsel bulut kapali; %85'inin altinda geri acilir. 0 = kapali."));
static TAutoConsoleVariable<float> CVarHighApStartKm(TEXT("r.TR.HighAltApStartKm"), 5.f,
	TEXT("Atmosfer perspektifi azaltma baslangic irtifasi (km)."));
static TAutoConsoleVariable<float> CVarHighApEndKm(TEXT("r.TR.HighAltApEndKm"), 50.f,
	TEXT("Atmosfer perspektifi azaltma bitis irtifasi (km)."));
static TAutoConsoleVariable<float> CVarHighApMin(TEXT("r.TR.HighAltApMin"), 0.08f,
	TEXT("Bitis irtifasinda AerialPerspectiveViewDistanceScale carpani (1 = degisiklik yok)."));

// Teshis: tr.layer.hide base+roads -> bu katmanlarin tileset aktorleri gizlenir (bos = hepsi gorunur; ExecCmds icin '+').
// Q2: Cesium'un Gaussian splat Niagara sistemi (CesiumGaussianSplatSystemActor) splat karosu olmasa da her karede
// GPU benzetimi hazirliyor: render is parcaciginda FXSystemPreRender ~1.2 ms (Insights, K0 karadeniz_yer). Veride splat yok.
static TAutoConsoleVariable<int32> CVarFxSplats(TEXT("tr.fx.splats"), 0,
	TEXT("1: Cesium Gaussian splat Niagara sistemi calisir (splat tileset'i icin). 0: kapali (veride splat yok)."));

static TAutoConsoleVariable<FString> CVarLayerHide(TEXT("tr.layer.hide"), TEXT(""),
	TEXT("Teshis: gizlenecek katmanlar (tileset klasoru, + ya da ; ile). Bos = gizleme yok."));

static bool IsUserHiddenLayer(const FString& Name)
{
	const FString H = CVarLayerHide.GetValueOnGameThread();
	if (H.IsEmpty()) return false;
	TArray<FString> Parts;
	const TCHAR* Delims[] = {TEXT("+"), TEXT(";"), TEXT(",")};
	H.ParseIntoArray(Parts, Delims, 3);
	return Parts.Contains(Name) || Parts.Contains(Name.Replace(TEXT("_opt"), TEXT("")));
}

void UTRStreamingSubsystem::TickHighAltitudeView()
{
	{
		// 13 Ekim: acilista (ExecCmds) deger katmanlar taranmadan once geliyordu -> katman sayisi degisince de uygula
		const FString H = CVarLayerHide.GetValueOnGameThread();
		if (H != LastLayerHide || Layers.Num() != LastLayerHideCount)
		{
			for (FLayer& L : Layers)
			{
				AActor* A = L.Actor.Get();
				if (!A) continue;
				const bool bHide = IsUserHiddenLayer(L.Name);
				if (bHide) A->SetActorHiddenInGame(true);
				else if (!L.bHiddenByUs) A->SetActorHiddenInGame(false);
			}
			if (H != LastLayerHide) UE_LOG(LogTRStreaming, Log, TEXT("tr.layer.hide: '%s'"), *H);
			LastLayerHide = H;
			LastLayerHideCount = Layers.Num();
		}
	}
	UWorld* World = GetWorld();
	if (!World || CameraAglM < 0.0) return;
	const double Km = CameraAglM / 1000.0;
	const float OffKm = CVarHighCloudOffKm.GetValueOnGameThread();
	bool bWantOff = bCloudsOffByAlt;
	if (OffKm <= 0.f || bCloudsOffByQuality) bWantOff = false;   // kalite 0 bulutu kendisi kapatir
	else if (!bCloudsOffByAlt && Km > OffKm) bWantOff = true;
	else if (bCloudsOffByAlt && Km < OffKm * 0.85) bWantOff = false;
	if (bWantOff != bCloudsOffByAlt)
	{
		if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(TEXT("r.VolumetricCloud")))
		{
			if (!bCloudsOffByQuality) C->Set(bWantOff ? 0 : 1, ECVF_SetByCode);
			bCloudsOffByAlt = bWantOff;
			UE_LOG(LogTRStreaming, Log, TEXT("yuksek irtifa (%.0f km): hacimsel bulut %s"), Km, bWantOff ? TEXT("kapali") : TEXT("acik"));
		}
	}
	const float A0 = CVarHighApStartKm.GetValueOnGameThread(), A1 = CVarHighApEndKm.GetValueOnGameThread();
	const float T = A1 > A0 ? FMath::Clamp((float)((Km - A0) / (A1 - A0)), 0.f, 1.f) : 0.f;
	const float K = FMath::Lerp(1.f, CVarHighApMin.GetValueOnGameThread(), T);
	if (FMath::Abs(K - AppliedApScale) < 0.01f) return;
	AppliedApScale = K;
	for (TObjectIterator<USkyAtmosphereComponent> It; It; ++It)
	{
		USkyAtmosphereComponent* Sky = *It;
		if (Sky->GetWorld() != World) continue;
		AActor* Owner = Sky->GetOwner();
		// CesiumSunSky her karede bileseni kendi AerialPerspectiveViewDistanceScale ozelliginden yazar -> aktor ozelligi
		FFloatProperty* Prop = Owner ? CastField<FFloatProperty>(Owner->GetClass()->FindPropertyByName(TEXT("AerialPerspectiveViewDistanceScale"))) : nullptr;
		UObject* Key = Prop ? (UObject*)Owner : (UObject*)Sky;
		const float Cur = Prop ? Prop->GetPropertyValue_InContainer(Owner) : Sky->AerialPespectiveViewDistanceScale;
		const float* Base = ApBase.Find(Key);
		const float B = Base ? *Base : ApBase.Add(Key, Cur);
		if (Prop) Prop->SetPropertyValue_InContainer(Owner, B * K);
		else Sky->SetAerialPespectiveViewDistanceScale(B * K);
	}
}

// KS1.2 yer kipi: kamera yere yakin ve yavasken (kara simulasyonu) akis/render butcesi yakin ayrintiya kayar.
// tr.groundmode 0 kapali | 1 otomatik (AGL < tr.groundmode.agl, cikis x1.5). Girerken/cikarken:
//   tr.groundmode.sse   "katman=carpan+..." (uzak katmanlar kaba; yerden ufuk ~5 km, cogu ortulu)
//   tr.groundmode.cvars "ad=deger+..."     (konsol degiskenleri; cikista onceki deger geri yazilir)
static TAutoConsoleVariable<int32> CVarGroundMode(TEXT("tr.groundmode"), 0, TEXT("KS1.2 yer kipi: 0 kapali, 1 otomatik"));
static TAutoConsoleVariable<float> CVarGroundAgl(TEXT("tr.groundmode.agl"), 40.f, TEXT("yer kipi giris AGL (m); cikis x1.5"));
static TAutoConsoleVariable<FString> CVarGroundSse(TEXT("tr.groundmode.sse"), TEXT(""), TEXT("yer kipinde katman SSE carpani: buildings=1.5+forest=2"));
static TAutoConsoleVariable<FString> CVarGroundCVars(TEXT("tr.groundmode.cvars"), TEXT(""), TEXT("yer kipinde konsol degiskenleri: r.X=1+r.Y=0.5"));

void UTRStreamingSubsystem::TickGroundMode()
{
	const int32 Mode = CVarGroundMode.GetValueOnGameThread();
	const float Agl = CVarGroundAgl.GetValueOnGameThread();
	bool bWant = bGroundMode;
	if (Mode == 0 || CameraAglM < 0.0) bWant = false;
	else if (!bGroundMode && CameraAglM < Agl && ViewSpeed < 60.0) bWant = true;
	else if (bGroundMode && (CameraAglM > Agl * 1.5 || ViewSpeed > 80.0)) bWant = false;
	const FString Sse = CVarGroundSse.GetValueOnGameThread(), Cv = CVarGroundCVars.GetValueOnGameThread();
	if (bWant == bGroundMode && (!bGroundMode || (Sse == GroundSseApplied && Cv == GroundCVarsApplied))) return;
	IConsoleManager& CM = IConsoleManager::Get();
	// once eski degerleri geri yaz (cikis ya da ayar degisimi)
	for (const TPair<FString, FString>& P : GroundSavedCVars)
		if (IConsoleVariable* C = CM.FindConsoleVariable(*P.Key)) C->Set(*P.Value, ECVF_SetByCode);
	GroundSavedCVars.Reset();
	GroundLayerSse.Reset();
	bGroundMode = bWant;
	GroundSseApplied = Sse;
	GroundCVarsApplied = Cv;
	if (bGroundMode)
	{
		TArray<FString> Parts;
		Sse.ParseIntoArray(Parts, TEXT("+"));
		for (const FString& E : Parts)
		{
			FString N, V;
			if (E.Split(TEXT("="), &N, &V)) GroundLayerSse.Add(N, FCString::Atof(*V));
		}
		Parts.Reset();
		Cv.ParseIntoArray(Parts, TEXT("+"));
		for (const FString& E : Parts)
		{
			FString N, V;
			if (!E.Split(TEXT("="), &N, &V)) continue;
			if (IConsoleVariable* C = CM.FindConsoleVariable(*N))
			{
				GroundSavedCVars.Add(N, C->GetString());
				C->Set(*V, ECVF_SetByCode);
			}
			else UE_LOG(LogTRStreaming, Warning, TEXT("yer kipi: konsol degiskeni yok: %s"), *N);
		}
	}
	ApplySse();
	UE_LOG(LogTRStreaming, Log, TEXT("yer kipi %s (AGL %.0f m, hiz %.0f m/s): sse '%s' cvars '%s'"), bGroundMode ? TEXT("acik") : TEXT("kapali"),
	       CameraAglM, ViewSpeed, *Sse, *Cv);
}

void UTRStreamingSubsystem::ApplySplatSystem()
{
	const bool bOn = CVarFxSplats.GetValueOnGameThread() != 0;
	for (TObjectIterator<UFXSystemComponent> It; It; ++It)
	{
		UFXSystemComponent* C = *It;
		AActor* Owner = C->GetOwner();
		if (C->GetWorld() != GetWorld() || !Owner) continue;
		// aktor ornegi "CesiumGaussianSplatSystemActor" (sinif adi farkli olabilir): ad ya da sinif "GaussianSplat" icerir
		if (!Owner->GetName().Contains(TEXT("GaussianSplat")) && !Owner->GetClass()->GetName().Contains(TEXT("GaussianSplat"))) continue;
		if (bOn == C->IsActive() && bOn == C->IsVisible()) continue;
		if (bOn) C->Activate(); else C->Deactivate();
		C->SetVisibility(bOn);
		C->SetComponentTickEnabled(bOn);
		UE_LOG(LogTRStreaming, Log, TEXT("Cesium splat sistemi %s (%s / %s)"), bOn ? TEXT("acik") : TEXT("kapali"), *Owner->GetName(), *C->GetName());
	}
}

// tr.sharptiles 0|1: karo dokularinin tam mip'te tutulmasi (A/B). Kapatinca akis ~30 s icinde eski mip'e doner.
static TAutoConsoleVariable<int32> CVarSharpTiles(TEXT("tr.sharptiles"), 1, TEXT("yere yakinken karo dokulari tam cozunurlukte (0 kapali)"));

void UTRStreamingSubsystem::TickTileTextures(double Now)
{
	const float Limit = Settings()->SharpTileTexturesAglM;
	if (Limit <= 0.f || Now < NextTileTextures) return;
	const bool bWant = CVarSharpTiles.GetValueOnGameThread() != 0 && MemLevel < 3 && CameraAglM >= 0.0
	                   && CameraAglM < Limit * (bSharpTiles ? 1.5f : 1.f);
	NextTileTextures = Now + (bWant ? 10.0 : 1.0);
	if (bWant != bSharpTiles) UE_LOG(LogTRStreaming, Log, TEXT("karo dokulari %s (AGL %.0f m)"), bWant ? TEXT("tam mip") : TEXT("serbest"), CameraAglM);
	bSharpTiles = bWant;
	if (!bWant) return;                                     // sureli istek kendiliginden duser
	TSet<UTexture2D*> Seen;
	double Mb = 0.0;
	for (const FLayer& L : Layers)
	{
		UMaterialInterface* M = Cast<UMaterialInterface>(FTRGeo::GetObjectRef(L.Actor.Get(), TEXT("Material")));
		if (!M) continue;
		TArray<UTexture*> Used;
		M->GetUsedTextures(Used);
		for (UTexture* U : Used)
		{
			UTexture2D* T = Cast<UTexture2D>(U);
			if (!T || T->NeverStream || Seen.Contains(T)) continue;
			Seen.Add(T);
			T->SetForceMipLevelsToBeResident(30.f);
			const double Size = T->CalcTextureMemorySizeEnum(TMC_AllMips) / 1048576.0;
			Mb += Size;
			if (!SharpTileNames.Contains(T->GetFName()))
			{
				SharpTileNames.Add(T->GetFName());
				UE_LOG(LogTRStreaming, Verbose, TEXT("karo dokusu %s: %dx%d %.1f MB"), *T->GetName(), T->GetSizeX(), T->GetSizeY(), Size);
			}
		}
	}
	if (SharpTileCount != Seen.Num())
	{
		SharpTileCount = Seen.Num();
		UE_LOG(LogTRStreaming, Log, TEXT("karo dokulari: %d doku, tam mip toplami %.0f MB"), Seen.Num(), Mb);
	}
}

void UTRStreamingSubsystem::TickSlow(double Now)
{
	const UTRRenderSettings* S = Settings();
	UWorld* World = GetWorld();
	TickMemoryGuard(Now);
	if (Now >= NextSplatCheck)
	{
		NextSplatCheck = Now + 2.0;                         // Cesium sistemi sonradan da kurabilir
		ApplySplatSystem();
	}
	TickTileTextures(Now);
	if (GMatOverrides.Num() > 0 && Now >= NextMatOverride)
	{
		NextMatOverride = Now + 1.0;
		if (const int32 N = ApplyMatOverrides(World)) UE_LOG(LogTRStreaming, Log, TEXT("tr.matparam: %d MID guncellendi"), N);
	}
	APlayerController* PC = World->GetFirstPlayerController();
	if (!PC || !PC->PlayerCameraManager) return;
	MaybeRebase();
	const FVector Loc = PC->PlayerCameraManager->GetCameraLocation();
	const FRotator Rot = PC->PlayerCameraManager->GetCameraRotation();
	UpdateAgl(Loc);

	// irtifa: sokak olcekli katmanlar havadan gorunmez (histerezis %80)
	if (S->HighAltitudeHideAglM > 0.f && CameraAglM >= 0.0)
	{
		if (!bHighAltitude && CameraAglM > S->HighAltitudeHideAglM) bHighAltitude = true;
		else if (bHighAltitude && CameraAglM < S->HighAltitudeHideAglM * 0.8) bHighAltitude = false;
	}
	else bHighAltitude = false;
	TickHighAltitudeView();
	TickGroundMode();

	// gorus hizi
	double Speed = 0.0;
	FVector Vel = FVector::ZeroVector;
	const bool bHaveSpeed = LastSampleTime > 0.0;
	if (bHaveSpeed)
	{
		const double Dt = FMath::Max(Now - LastSampleTime, 1e-3);
		Vel = (Loc - LastSampleLoc) / Dt;                                 // cm/s
		Speed = Vel.Size() / 100.0;
		if (Speed < 30000.0) ViewSpeed = FMath::Lerp(ViewSpeed, Speed, 0.3); // isinlanma sicramalari yok sayilir
	}
	LastSampleLoc = Loc;
	LastSampleTime = Now;

	// ileri bakis kamerasi: karolar Ahead saniye sonraki konum icin de istenir
	const float Ahead = LookAhead();
	if (!bHaveSpeed)
	{
		// kok kaydirma / isinlanmadan sonraki ilk ornek: ileri bakis durumu korunur
	}
	else if (Ahead > 0.f && Speed > 40.0 && Speed < 30000.0)
	{
		if (!AheadCam.IsValid()) AheadCam = SpawnHiddenCamera();
		if (ACameraActor* C = AheadCam.Get())
		{
			C->SetActorLocationAndRotation(Loc + Vel * Ahead, Rot);
			C->GetCameraComponent()->SetFieldOfView(PC->PlayerCameraManager->GetFOVAngle());
			// 14 Ekim: Cesium ek kamerayi yapidaki Location/Rotation'dan kurar (bilesenden degil, eklenti hatasi, TRGeo.h):
			// yalniz ilk kayitta yazildigi icin ileri bakis kamerasi ilk konumunda donuyordu -> her ornekte yeniden yaz
			bAheadRegistered = FTRGeo::SyncCesiumCamera(World, C->GetCameraComponent(), HalfViewport(), true);
		}
	}
	else if (bAheadRegistered && (Ahead <= 0.f || Speed < 20.0))
	{
		ReleaseLookAhead();
	}

	// hizda ayrinti (yumusak; %8'den kucuk degisiklik uygulanmaz)
	float Target = 1.f;
	if (S->FlightSseScaleMax > 1.001f)
	{
		const float A = FMath::Clamp((float)(ViewSpeed - S->FlightSpeedLow) / FMath::Max(S->FlightSpeedHigh - S->FlightSpeedLow, 1.f), 0.f, 1.f);
		Target = 1.f + A * (S->FlightSseScaleMax - 1.f);
	}
	FlightK = FMath::Lerp(FlightK, Target, 0.05f);
	if (FMath::Abs(FlightK - AppliedFlightK) > 0.08f || (Target == 1.f && AppliedFlightK != 1.f && FMath::Abs(FlightK - 1.f) < 0.04f))
	{
		AppliedFlightK = FMath::Abs(FlightK - 1.f) < 0.04f ? 1.f : FlightK;
		ApplySse();
	}
	if (bHud) DrawHud();
}

void UTRStreamingSubsystem::UpdateAgl(const FVector& CamLoc)
{
	UWorld* World = GetWorld();
	AActor* Geo = Georeference.Get();
	const FVector Up = Geo ? FVector(FTRGeo::EsuToUnreal(Geo, CamLoc).TransformVector(FVector(0, 0, 1))).GetSafeNormal() : FVector::UpVector;
	APlayerController* PC = World->GetFirstPlayerController();
	FHitResult Hit;
	if (TraceDown(World, CamLoc, CamLoc - (Up.IsNearlyZero() ? FVector::UpVector : Up) * 5.0e6, PC ? PC->GetPawn() : nullptr, Hit))
	{
		CameraAglM = (CamLoc - Hit.ImpactPoint).Size() / 100.0;
		// D5: deniz tabani artik gercek derinlikte (-600 m'ye kadar): deniz ustunde zemin = deniz seviyesi (kamera su
		// ustundeyken). Yoksa kiyida alcak ucusta AGL yuzlerce metre cikar (sokak katmani gizleme, ucus hizi, yer kipi).
		if (Geo)
		{
			const double CamAlt = FTRGeo::ToLonLatAlt(Geo, CamLoc).Z;
			if (CamAlt >= 0.0 && FTRGeo::ToLonLatAlt(Geo, Hit.ImpactPoint).Z < 0.0) CameraAglM = CamAlt;
		}
	}
	else
	{
		CameraAglM = Geo ? FMath::Max(FTRGeo::ToLonLatAlt(Geo, CamLoc).Z, 0.0) : -1.0;   // karo yok: elipsoit yuksekligi
	}
}

void UTRStreamingSubsystem::MaybeRebase()
{
	const float Km = Settings()->RebaseDistanceKm;
	AActor* Geo = Georeference.Get();
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	APawn* Pawn = PC ? PC->GetPawn() : nullptr;
	if (Km <= 0.f || !Geo || !Pawn) return;
	const FVector Loc = Pawn->GetActorLocation();
	const FVector Lla = FTRGeo::ToLonLatAlt(Geo, Loc);
	// yatay mesafe (kamera izdusumu): kok 0 m'de kurulur, irtifa sayilirsa esik ustunde her denetimde kaydirirdi
	// (U8: kure gorunusunde saniyede ~5 kaydirma, her biri ~50 ms). Esik irtifayla buyur (en az 2 x AGL): 8000 km'de yatay
	// kaydirirken 50 km'de bir kaydirma (SetOrigin ~965 bilesen tasir, 20-50 ms) teklemeydi; yuksekte hassasiyet gereksiz
	const double ThrCm = FMath::Max((double)Km * 1.0e5, 2.0 * FMath::Max(CameraAglM, 0.0) * 100.0);
	if ((FTRGeo::ToUnreal(Geo, Lla.X, Lla.Y, 0.0) - Geo->GetActorLocation()).Size() < ThrCm) return;

	const FMatrix OldM = FTRGeo::EsuToUnreal(Geo, Loc);
	const FRotationMatrix R(PC->GetControlRotation());
	const FVector LocalFwd = OldM.InverseTransformVector(R.GetUnitAxis(EAxis::X));
	const FVector LocalUp = OldM.InverseTransformVector(R.GetUnitAxis(EAxis::Z));
	OnRebase().Broadcast(false);
	FTRGeo::SetOrigin(Geo, Lla.X, Lla.Y, 0.0);
	const FVector NewLoc = FTRGeo::ToUnreal(Geo, Lla.X, Lla.Y, Lla.Z);
	const FMatrix NewM = FTRGeo::EsuToUnreal(Geo, NewLoc);
	Pawn->SetActorLocation(NewLoc, false, nullptr, ETeleportType::TeleportPhysics);
	FRotator NewRot = FRotationMatrix::MakeFromXZ(FVector(NewM.TransformVector(LocalFwd)), FVector(NewM.TransformVector(LocalUp))).Rotator();
	NewRot.Roll = 0.f;
	PC->SetControlRotation(NewRot);
	// zemin ortusu hucreleri eski kokte Unreal konumlariyla kuruldu: yeniden kurulsun
	for (TActorIterator<AAISimGroundCover> It(GetWorld()); It; ++It) It->ClearAll();
	LastSampleTime = -1.0;
	++Rebases;
	OnRebase().Broadcast(true);
	UE_LOG(LogTRStreaming, Log, TEXT("georeference koku tasindi: %.5f, %.5f"), Lla.X, Lla.Y);
}

void UTRStreamingSubsystem::GoTo(double Lon, double Lat, double AglM, double HeadingDeg, double PitchDeg)
{
	UWorld* World = GetWorld();
	AActor* Geo = Georeference.Get();
	APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	APawn* Pawn = PC ? PC->GetPawn() : nullptr;
	if (!Geo || !Pawn) return;
	OnRebase().Broadcast(false);
	FTRGeo::SetOrigin(Geo, Lon, Lat, 0.0);
	OnRebase().Broadcast(true);
	// zemin yuksekligi: karo yuklu ise isinla, degilse 0 m (deniz) kabul edilir, kamera yukseklik AglM + 2500 m'den baslar
	const FVector Top = FTRGeo::ToUnreal(Geo, Lon, Lat, 9000.0);
	const FVector Bottom = FTRGeo::ToUnreal(Geo, Lon, Lat, -1000.0);
	FHitResult Hit;
	double Ground = 2500.0;
	// D5: deniz ustunde zemin = deniz seviyesi (deniz tabani gercek derinlikte); AglM < 0 su alti gorusu
	if (TraceDown(World, Top, Bottom, Pawn, Hit)) Ground = FMath::Max(FTRGeo::ToLonLatAlt(Geo, Hit.ImpactPoint).Z, 0.0);
	const FVector Loc = FTRGeo::ToUnreal(Geo, Lon, Lat, Ground + AglM);
	const FMatrix M = FTRGeo::EsuToUnreal(Geo, Loc);
	const double H = FMath::DegreesToRadians(HeadingDeg), P = FMath::DegreesToRadians(PitchDeg);
	const FVector FwdEsu(FMath::Sin(H) * FMath::Cos(P), -FMath::Cos(H) * FMath::Cos(P), FMath::Sin(P));
	FRotator Rot = FRotationMatrix::MakeFromXZ(FVector(M.TransformVector(FwdEsu)), FVector(M.TransformVector(FVector(0, 0, 1)))).Rotator();
	Rot.Roll = 0.f;
	Pawn->SetActorLocation(Loc, false, nullptr, ETeleportType::TeleportPhysics);
	PC->SetControlRotation(Rot);
	for (TActorIterator<AAISimGroundCover> It(World); It; ++It) It->ClearAll();
	LastSampleTime = -1.0;
	UE_LOG(LogTRStreaming, Log, TEXT("goto %.5f %.5f, zemin %.0f m, kamera %.0f m"), Lon, Lat, Ground, Ground + AglM);
}

// ==================================================================== bellek bekcisi

void UTRStreamingSubsystem::TickMemoryGuard(double Now)
{
	const UTRRenderSettings* S = Settings();
	if (!S->bMemoryGuard || Now < NextMemCheck) return;
	NextMemCheck = Now + 0.5;
	const FPlatformMemoryStats M = FPlatformMemory::GetStats();
	constexpr double GB = 1024.0 * 1024.0 * 1024.0;
	MemUsedGB = (double)M.UsedVirtual / GB;                         // surec commit'i
	MemFreeCommitGB = (double)M.AvailableVirtual / GB;              // Windows: sistemde bos commit
	MemBudgetGB = S->MemoryGuardBudgetGB > 0.f ? (double)S->MemoryGuardBudgetGB : FMath::Max(6.0, (double)M.TotalPhysical / GB * 0.75);
	const double P = MemUsedGB / FMath::Max(MemBudgetGB, 1.0);
	int32 Want = P >= 1.4 ? 3 : (P >= 1.2 ? 2 : (P >= 1.0 ? 1 : 0));
	// 17 Ekim: bos commit < 3 GB dogrudan 3 idi -> sistem yonetimli sayfa dosyasi (disk dolu iken kucuk) ile her acilista
	// seviye 3, geri donus P < 0.85 istedigi icin (UE ~12 GB, butce 11.8) oturum boyu ana olmayan katmanlar (orman, direk,
	// sokak agaci, lamba havuzu, bahce) gizli kaldi (14 Ekim'den beri). Seviye 3 yalniz gercek darlikta; 1.5-3 GB seviye 2
	// (katman gizlemez, SSE x3 + onbellek x0.25). Windows sayfa dosyasi gerektikce buyur (disk bos iken).
	if (MemFreeCommitGB > 0.0 && MemFreeCommitGB < 1.5) Want = 3;
	else if (MemFreeCommitGB > 0.0 && MemFreeCommitGB < 3.0) Want = FMath::Max(Want, 2);
	// 23 Aralik (G12e): geri donus her seviyede P < 0.85 istiyordu (UE tek basina ~1.05) -> sehir degisirken bir anlik tepe
	// oturum boyu seviye 2'de birakiyor, yollar kayboluyordu. Esik artik seviyenin kendi giris esiginin biraz alti;
	// indikten hemen sonra yeniden cikarsa bekleme suresi ikiye katlanir (gidip gelme olmasin).
	const double Down = MemLevel >= 3 ? 1.28 : (MemLevel == 2 ? 1.12 : 0.92);
	int32 Next = MemLevel;
	if (Want > MemLevel)
	{
		Next = Want;
		MemCalmSince = -1.0;
		if (bMemLowered && Now - MemLevelSince < 60.0) MemCalmNeed = FMath::Min(MemCalmNeed * 2.0, 240.0);
		bMemLowered = false;
	}
	else if (MemLevel > 0 && P < Down && (MemFreeCommitGB <= 0.0 || MemFreeCommitGB > 4.0))
	{
		if (MemCalmSince < 0.0) MemCalmSince = Now;
		if (Now - MemCalmSince > MemCalmNeed && Now - MemLevelSince > MemCalmNeed)
		{
			Next = MemLevel - 1;
			bMemLowered = true;
			MemCalmSince = Now;
		}
	}
	else MemCalmSince = -1.0;
	if (Next == MemLevel) return;
	UE_LOG(LogTRStreaming, Warning, TEXT("bellek bekcisi: seviye %d -> %d (commit %.1f / butce %.1f GB, sistemde bos commit %.1f GB)"),
	       MemLevel, Next, MemUsedGB, MemBudgetGB, MemFreeCommitGB);
	MemLevel = Next;
	MemLevelSince = Now;
	ApplySse();
	ApplyCache();
}

// ==================================================================== her kare: guncelleme seyreltme

void UTRStreamingSubsystem::SetHidden(FLayer& L, bool bHide)
{
	AActor* A = L.Actor.Get();
	if (!A) return;
	if (bHide && !A->IsHidden())
	{
		A->SetActorHiddenInGame(true);
		L.bHiddenByUs = true;
	}
	else if (!bHide && L.bHiddenByUs)
	{
		L.bHiddenByUs = false;
		if (IsUserHiddenLayer(L.Name)) return;      // tr.layer.hide ile gizlenmis: irtifa mantigi geri acmaz
		// Katmanin butun parcalari tek karede sahneye girerse (Konya'da 1126 kume) kare ~50 ms takilir: siraya konur (ecisim).
		TInlineComponentArray<UPrimitiveComponent*> Parts(A);
		for (UPrimitiveComponent* C : Parts)
		{
			if (C->bHiddenInGame || !C->IsVisible()) continue;
			C->bHiddenInGame = true;
			Reveal.Add(C);
		}
		A->SetActorHiddenInGame(false);
		L.bHiddenByUs = false;
	}
}

void UTRStreamingSubsystem::RevealSome()
{
	for (int32 i = 0; i < 40 && Reveal.Num() > 0; ++i)
		if (UPrimitiveComponent* C = Reveal.Pop(EAllowShrinking::No).Get()) C->SetHiddenInGame(false, false);
}

void UTRStreamingSubsystem::TickThrottle()
{
	RevealSome();
	const UTRRenderSettings* S = Settings();
	++FrameNo;
	if (FrameNo % 30 == 0)  // 2 cm'lik telin gölgesi, gölge haritasında yarım metrelik koyu şeride dönüşüyordu
		for (auto& L : Layers)
			if (AActor* A = L.Name == TEXT("powerwires") ? L.Actor.Get() : nullptr)
			{
				TInlineComponentArray<UPrimitiveComponent*> Wires(A);
				for (UPrimitiveComponent* C : Wires) if (C->CastShadow) C->SetCastShadow(false);
			}
	if (FrameNo % 10 == 0)  // karolardaki ağaçlar rüzgârla kıpırdadıkça gölge sayfaları her karede yeniden çiziliyordu
	{
		int32 Left = 12;    // yeni gelen karolar birkaç kareye yayılır
		for (auto& L : Layers)
			if (AActor* A = L.Name == TEXT("streettrees") || L.Name == TEXT("forest") || L.Name == TEXT("orchards") ? L.Actor.Get() : nullptr)
			{
				TInlineComponentArray<UPrimitiveComponent*> Trees(A);
				for (UPrimitiveComponent* C : Trees)
				{
					if (C->ShadowCacheInvalidationBehavior == EShadowCacheInvalidationBehavior::Rigid) continue;
					if (Left-- <= 0) break;
					C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
					C->MarkRenderStateDirty();
				}
			}
	}
	bool bMoving = bAheadRegistered;
	if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
	{
		if (PC->PlayerCameraManager)
		{
			const FVector L = PC->PlayerCameraManager->GetCameraLocation();
			const FRotator R = PC->PlayerCameraManager->GetCameraRotation();
			bMoving = bMoving || FVector::DistSquared(L, LastCamLoc) > 400.0 || !R.Equals(LastCamRot, 0.1f);
			LastCamLoc = L;
			LastCamRot = R;
		}
	}
	const bool bDoThrottle = bThrottle && S->bThrottleTilesetUpdates;
	TArray<AActor*, TInlineAllocator<16>> Want, WantMinor;
	const UAISimNightSubsystem* NightSys = GetWorld()->GetSubsystem<UAISimNightSubsystem>();
	const bool bDay = !NightSys || NightSys->GetNight() < 0.02f;
	for (FLayer& L : Layers)
	{
		AActor* A = L.Actor.Get();
		if (!A) continue;
		if ((L.bHighHide && bHighAltitude) || (L.bNightOnly && bDay) || (!L.bMajor && MemLevel >= 3) ||
		    QualityHiddenLayers.Contains(L.Name) || QualityHiddenLayers.Contains(L.Name.Replace(TEXT("_opt"), TEXT(""))))
		{
			FTRGeo::SetBool(A, TEXT("SuspendUpdate"), true);
			SetHidden(L, true);
			continue;
		}
		SetHidden(L, false);
		if (!bDoThrottle)
		{
			FTRGeo::SetBool(A, TEXT("SuspendUpdate"), false);
			continue;
		}
		int32 Interval;
		if (L.bMajor) Interval = (bMoving || L.bLoading) ? 1 : 2;
		else Interval = L.bLoading ? 2 : (bMoving ? S->MinorUpdateInterval : S->MinorUpdateInterval * 2) * MinorIntervalScale;
		const bool bUpdate = Interval <= 1 || ((FrameNo + (uint64)L.Phase) % (uint64)Interval) == 0;
		FTRGeo::SetBool(A, TEXT("SuspendUpdate"), true);
		if (bUpdate) (L.bMajor ? Want : WantMinor).Add(A);
	}
	if (!bDoThrottle) return;
	const int32 Cap = S->MaxTilesetUpdatesPerFrame > 0 ? S->MaxTilesetUpdatesPerFrame : 1000;
	int32 Updates = 0;
	for (AActor* A : Want)
	{
		if (Updates >= Cap) break;
		FTRGeo::SetBool(A, TEXT("SuspendUpdate"), false);
		++Updates;
	}
	const int32 NM = WantMinor.Num();
	for (int32 k = 0; k < NM && Updates < Cap; ++k)
	{
		FTRGeo::SetBool(WantMinor[(k + (int32)(MinorRotate % (uint64)NM)) % NM], TEXT("SuspendUpdate"), false);
		++Updates;
	}
	++MinorRotate;
	UpdatesPerFrame = FMath::Lerp(UpdatesPerFrame, (float)Updates, 0.05f);
}

// ==================================================================== ekran ozeti

void UTRStreamingSubsystem::DrawHud() const
{
	if (!GEngine) return;
	const float Fps = FApp::GetDeltaTime() > 0.0 ? 1.f / (float)FApp::GetDeltaTime() : 0.f;
	const FString Text = FString::Printf(
		TEXT("TR  %s q%d | %.0f fps | hiz %.0f m/s | AGL %.0f m | SSE x%.2f (hiz x%.2f) | yukleme %%%.0f | guncelleme %.1f/kare | bellek sv%d %.1f/%.1f GB | kok %d%s"),
		bFiles ? TEXT("dosya") : TEXT("mapserver"), QualityLevel, Fps, ViewSpeed, CameraAglM, SseScale, AppliedFlightK, GetMinLoadProgress(), UpdatesPerFrame, MemLevel, MemUsedGB, MemBudgetGB,
		Rebases, bHighAltitude ? TEXT(" | sokak katmanlari gizli") : TEXT(""));
	GEngine->AddOnScreenDebugMessage((uint64)0x7452534855440001ull, 0.25f, FColor(120, 230, 160), Text);
}

void UTRStreamingSubsystem::DrawFps(UCanvas* Canvas, APlayerController* PC)
{
	if (!bFps || bSmoke || bFlight || !Canvas || !GEngine || (PC && PC->GetWorld() != GetWorld())) return;
	// ~0.5 s ustel ortalama: okunabilir, tek kare sicramalarina titremez
	const float Ms = (float)FApp::GetDeltaTime() * 1000.f;
	if (Ms > 0.f) FpsSmoothMs = FpsSmoothMs <= 0.f ? Ms : FMath::Lerp(FpsSmoothMs, Ms, FMath::Clamp(Ms / 500.f, 0.01f, 1.f));
	if (FpsSmoothMs <= 0.f) return;
	const float Fps = 1000.f / FpsSmoothMs;
	const FString Text = QualityLevel >= 0 ? FString::Printf(TEXT("%.0f FPS  %.1f ms  K%d"), Fps, FpsSmoothMs, QualityLevel)
	                                       : FString::Printf(TEXT("%.0f FPS  %.1f ms"), Fps, FpsSmoothMs);
	const FLinearColor Col = Fps >= 35.f ? FLinearColor(0.35f, 1.f, 0.45f) : Fps >= 25.f ? FLinearColor(1.f, 0.85f, 0.2f) : FLinearColor(1.f, 0.3f, 0.25f);
	UFont* Font = GEngine->GetMediumFont();
	const float Scale = FMath::Max(1.f, Canvas->ClipY / 1080.f) * 1.4f;
	FCanvasTextItem Shadow(FVector2D(18.0, 14.0), FText::FromString(Text), Font, FLinearColor(0, 0, 0, 0.8f));
	Shadow.Scale = FVector2D(Scale, Scale);
	Canvas->DrawItem(Shadow);
	FCanvasTextItem Item(FVector2D(16.0, 12.0), FText::FromString(Text), Font, Col);
	Item.Scale = FVector2D(Scale, Scale);
	Canvas->DrawItem(Item);
}

// ==================================================================== duman testi (-TRSmoke)

namespace
{
	TSharedPtr<FJsonObject> Stats(TArray<float>& V)
	{
		TSharedPtr<FJsonObject> O = MakeShared<FJsonObject>();
		if (V.Num() == 0) return O;
		V.Sort();
		double Sum = 0.0;
		for (float X : V) Sum += X;
		O->SetNumberField(TEXT("avg"), FMath::RoundToDouble(Sum / V.Num() * 100.0) / 100.0);
		O->SetNumberField(TEXT("p50"), FMath::RoundToDouble(V[V.Num() / 2] * 100.0) / 100.0);
		O->SetNumberField(TEXT("p95"), FMath::RoundToDouble(V[FMath::Min(V.Num() - 1, (int32)(V.Num() * 0.95))] * 100.0) / 100.0);
		O->SetNumberField(TEXT("max"), FMath::RoundToDouble(V.Last() * 100.0) / 100.0);
		return O;
	}
}

void UTRStreamingSubsystem::TickSmoke(double Now, float DeltaTime)
{
	// 0 acilis bekle | 1 git + yukle | 2 ikinci git (zemin artik yuklu) + yukle | 3 otur | 4 olc | 5 ekran goruntusu
	const double InPhase = Now - SmokePhaseStart;
	auto Next = [this, Now](int32 Phase) { SmokePhase = Phase; SmokePhaseStart = Now; };
	bool bLoaded = GetMinLoadProgress() >= 99.9f;
#if WITH_EDITOR
	// Materyal degisince ilk kosuda golgelendiriciler derlenirken her sey varsayilan (dama) materyalle cizilir: bekle, faz suresi islemesin.
	if (SmokePhase <= 2 && GShaderCompilingManager && GShaderCompilingManager->IsCompiling()
		&& (SmokeShaderWait0 <= 0.0 || Now - SmokeShaderWait0 < 600.0))
	{
		if (SmokeShaderWait0 <= 0.0) SmokeShaderWait0 = Now;
		if (Now - SmokeShaderLog > 20.0)
		{
			SmokeShaderLog = Now;
			UE_LOG(LogTRStreaming, Log, TEXT("TRSMOKE golgelendirici bekleniyor: %d is"), GShaderCompilingManager->GetNumRemainingJobs());
		}
		SmokePhaseStart = Now;
		return;
	}
#endif
	switch (SmokePhase)
	{
	case 0:
		if (InPhase > 8.0)
		{
			// 11 Ekim: bagli oyun kumandasinin cubuk kaymasi (drift) olcum sirasinda kamerayi bakis yonunde (asagi)
			// ilerletiyordu (istanbul_bogaz 498 -> 16 m AGL). Olcumde oyuncu girdisi kapali.
			if (APlayerController* SPC = GetWorld()->GetFirstPlayerController())
			{
				SPC->SetIgnoreMoveInput(true);
				SPC->SetIgnoreLookInput(true);
			}
			SmokeIdx = 0;
			const FSmokeView& V0 = SmokeViews[0];
			GoTo(V0.Lon, V0.Lat, V0.Agl, V0.Heading, V0.Pitch);
			SmokeViewStart = Now;
			bSmokeTimedOut = false;
			Next(1);
		}
		break;
	case 1:
	case 2:
		if ((bLoaded && InPhase > 1.5) || InPhase > 90.0)
		{
			bSmokeTimedOut |= InPhase > 90.0;
			if (SmokePhase == 1)
			{
				const FSmokeView& V1 = SmokeViews[SmokeIdx];
				GoTo(V1.Lon, V1.Lat, V1.Agl, V1.Heading, V1.Pitch);
				if (UTRWeatherSubsystem* W = V1.Hour >= 0 ? GetWorld()->GetSubsystem<UTRWeatherSubsystem>() : nullptr) W->SetTimeOfDay(V1.Hour);
				Next(2);
			}
			else
			{
				SmokeLoadS = Now - SmokeViewStart;
				Next(3);
			}
		}
		break;
	case 3:
		if (InPhase > (SmokeViews[SmokeIdx].Hour >= 0 ? 9.0 : 2.0))      // saat değişince gök ve gözün uyumu otursun
		{
			SmokeFrame.Reset(); SmokeGame.Reset(); SmokeRender.Reset(); SmokeGpu.Reset(); SmokeResPct.Reset();
			SmokeRhi.Reset(); SmokeRenderWait.Reset(); SmokeSwap.Reset();
			bSmokeProfiled = false;
			// Q2: -TRSmokeDumpAve=RenderThread|GameThread|RHIThread -> olcum penceresinin ~100 karesinin ortalama agaci gunluge
			static FString DumpRoot;
			static const bool bDumpAve = FParse::Value(FCommandLine::Get(), TEXT("-TRSmokeDumpAve="), DumpRoot);
			// Q2: Unreal Insights bolgesi (olcum penceresi): -trace=default ile kosup TimingInsights.ExportTimerStatistics -region=
			SmokeRegion = TEXT("TRSmoke_") + SmokeViews[SmokeIdx].Name;
			TRACE_BEGIN_REGION(*SmokeRegion);
			if (FParse::Param(FCommandLine::Get(), TEXT("TRSmokeFxList")))
			{
				// Q2: render is parcaciginda FXSystemPreRender 1.2 ms (K0, acik hava): hangi parcacik bilesenleri calisiyor
				int32 NFx = 0, NActive = 0;
				for (TObjectIterator<UFXSystemComponent> It; It; ++It)
				{
					UFXSystemComponent* C = *It;
					if (C->GetWorld() != GetWorld() || !C->IsRegistered()) continue;
					++NFx;
					NActive += C->IsActive() ? 1 : 0;
					UFXSystemAsset* A = C->GetFXSystemAsset();
					UE_LOG(LogTRStreaming, Log, TEXT("TRSMOKE fx %s / %s: %s aktif %d gorunur %d"), C->GetOwner() ? *C->GetOwner()->GetName() : TEXT("-"),
					       *C->GetName(), A ? *A->GetName() : TEXT("-"), C->IsActive() ? 1 : 0, C->IsVisible() ? 1 : 0);
				}
				UE_LOG(LogTRStreaming, Log, TEXT("TRSMOKE fx toplam %d, aktif %d"), NFx, NActive);
			}
			if (FParse::Param(FCommandLine::Get(), TEXT("TRSmokePrims")))
			{
				DumpPrims(GetWorld(), SmokeViews[SmokeIdx].Name);
				if (GEngine) GEngine->Exec(GetWorld(), TEXT("tr.traffic.dump"));
			}
			if (bDumpAve && GEngine)
			{
				UE_LOG(LogTRStreaming, Log, TEXT("TRSMOKE dumpave %s %s"), *SmokeViews[SmokeIdx].Name, *DumpRoot);
				static float DumpMs = 0.05f;
				FParse::Value(FCommandLine::Get(), TEXT("-TRSmokeDumpMs="), DumpMs);
				GEngine->Exec(GetWorld(), *FString::Printf(TEXT("stat dumpave -num=100 -ms=%.3f -root=%s"), DumpMs, *DumpRoot));
			}
			Next(4);
		}
		break;
	case 4:
		SmokeFrame.Add(DeltaTime * 1000.f);
		SmokeGame.Add(FPlatformTime::ToMilliseconds(GGameThreadTime));
		SmokeRender.Add(FPlatformTime::ToMilliseconds(GRenderThreadTime));
		SmokeRhi.Add(FPlatformTime::ToMilliseconds(GRHIThreadTime));            // Q1: render/RHI darbogazi ayrimi
		SmokeRenderWait.Add(FPlatformTime::ToMilliseconds(GRenderThreadWaitTime));
		SmokeSwap.Add(FPlatformTime::ToMilliseconds(GSwapBufferTime));
		SmokeGpu.Add(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
		if (GEngine)
		{
			// dinamik cozunurluk: ic cozunurluk orani (% ekran; kapaliysa 100). GPU butceye kilitliyken keskinlik olcusu
			FDynamicResolutionStateInfos DR;
			GEngine->GetDynamicResolutionCurrentStateInfos(DR);
			const bool bOn = DR.Status == EDynamicResolutionStatus::Enabled || DR.Status == EDynamicResolutionStatus::DebugForceEnabled;
			// dinamik cozunurluk kapaliyken sabit yuzde (DLSS / TSR alt orneklemesi); 0 = varsayilan (100)
			static IConsoleVariable* PctVar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"));
			const float StaticPct = PctVar && PctVar->GetFloat() > 0.f ? PctVar->GetFloat() : 100.f;
			SmokeResPct.Add(bOn ? DR.ResolutionFractionApproximations[GDynamicPrimaryResolutionFraction] * 100.f : StaticPct);
		}
		// -TRSmokeNoGpuProfile: ProfileGPU ~400 ms takilma yapar; goz uyumu/gecis testlerini bozar
		static const bool bNoGpuProfile = FParse::Param(FCommandLine::Get(), TEXT("TRSmokeNoGpuProfile"));
		if (!bSmokeProfiled && InPhase > 3.0 && !bNoGpuProfile)
		{
			// ROADMAP M1: gecis bazinda GPU dokumu gunluge (LogRHI "Perf event"); Tools/smoke_gpu.py ayiklar
			bSmokeProfiled = true;
			UE_LOG(LogTRStreaming, Log, TEXT("TRSMOKE profilegpu %s"), *SmokeViews[SmokeIdx].Name);
			if (GEngine)
			{
				GEngine->Exec(GetWorld(), TEXT("ProfileGPU"));
				// M3: oyun is parcacigi agaci (>= 0.5 ms) gunluge; Tools/smoke_gpu.py --game ayiklar
				GEngine->Exec(GetWorld(), TEXT("stat dumpframe -ms=0.5 -root=GameThread"));
				// Q1: kalite 0/1'de darbogaz render is parcacigi (cizim komutu/gorunurluk)
				if (QualityLevel >= 0 && QualityLevel <= 1) GEngine->Exec(GetWorld(), TEXT("stat dumpframe -ms=0.3 -root=RenderThread"));
			}
		}
		if (InPhase > 6.0)
		{
			const FSmokeView& V = SmokeViews[SmokeIdx];
			TSharedPtr<FJsonObject> R = MakeShared<FJsonObject>();
			R->SetStringField(TEXT("view"), V.Name);
			R->SetNumberField(TEXT("load_s"), FMath::RoundToDouble(SmokeLoadS * 10.0) / 10.0);
			R->SetBoolField(TEXT("load_timeout"), bSmokeTimedOut);
			R->SetNumberField(TEXT("load_progress_min"), GetMinLoadProgress());
			R->SetNumberField(TEXT("fps"), SmokeFrame.Num() / FMath::Max(InPhase, 0.001));
			R->SetObjectField(TEXT("frame_ms"), Stats(SmokeFrame));
			R->SetObjectField(TEXT("game_ms"), Stats(SmokeGame));
			R->SetObjectField(TEXT("render_ms"), Stats(SmokeRender));
			R->SetObjectField(TEXT("rhi_ms"), Stats(SmokeRhi));
			R->SetObjectField(TEXT("render_wait_ms"), Stats(SmokeRenderWait));
			R->SetObjectField(TEXT("swap_ms"), Stats(SmokeSwap));
			R->SetObjectField(TEXT("gpu_ms"), Stats(SmokeGpu));
			R->SetObjectField(TEXT("res_pct"), Stats(SmokeResPct));
			R->SetNumberField(TEXT("agl_m"), FMath::RoundToDouble(CameraAglM));
			R->SetNumberField(TEXT("tileset_updates_per_frame"), UpdatesPerFrame);
			R->SetNumberField(TEXT("mem_commit_gb"), FMath::RoundToDouble((double)FPlatformMemory::GetStats().UsedVirtual / 1073741824.0 * 10.0) / 10.0);
			R->SetNumberField(TEXT("mem_level"), MemLevel);
			{
				// VRAM baskisi (1080p istanbul_bogaz bulut gecisleri 25-80x yavas, aralikli): doku havuzu durumu
				FTextureMemoryStats TS;
				RHIGetTextureMemoryStats(TS);
				R->SetNumberField(TEXT("vram_streaming_mb"), (double)(TS.StreamingMemorySize >> 20));
				R->SetNumberField(TEXT("vram_nonstreaming_mb"), (double)(TS.NonStreamingMemorySize >> 20));
				R->SetNumberField(TEXT("vram_pool_mb"), (double)(TS.TexturePoolSize >> 20));
				R->SetNumberField(TEXT("vram_dedicated_mb"), (double)(TS.DedicatedVideoMemory >> 20));
			}
			SmokeResults.Add(R);
			const FString Shot = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::GetPath(SmokeOut), V.Name + TEXT(".png")));
			FScreenshotRequest::RequestScreenshot(Shot, false, false);
			UE_LOG(LogTRStreaming, Log, TEXT("TRSMOKE %s: yukleme %.1f s%s, %.1f fps, kare p95 %.1f ms"), *V.Name, SmokeLoadS,
			       bSmokeTimedOut ? TEXT(" (ZAMAN ASIMI)") : TEXT(""), SmokeFrame.Num() / FMath::Max(InPhase, 0.001),
			       SmokeFrame.Num() ? R->GetObjectField(TEXT("frame_ms"))->GetNumberField(TEXT("p95")) : 0.0);
			TRACE_END_REGION(*SmokeRegion);
			Next(5);
		}
		break;
	case 5:
		if (InPhase > 1.5)
		{
			if (++SmokeIdx >= SmokeViews.Num())
			{
				FinishSmoke();
				return;
			}
			const FSmokeView& V = SmokeViews[SmokeIdx];
			GoTo(V.Lon, V.Lat, V.Agl, V.Heading, V.Pitch);
			SmokeViewStart = Now;
			bSmokeTimedOut = false;
			Next(1);
		}
		break;
	default:
		break;
	}
}

// ==================================================================== ucus testi (-TRFlight, M5)

void UTRStreamingSubsystem::TickFlight(double Now, float DeltaTime)
{
	UWorld* World = GetWorld();
	AActor* Geo = Georeference.Get();
	APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	APawn* Pawn = PC ? PC->GetPawn() : nullptr;
	if (!Geo || !Pawn) return;
	const double InPhase = Now - FlightPhaseStart;
	// 0 acilis bekle | 1 bolum basina git + yukle | 2 uc + olc
	if (FlightPhase == 0)
	{
		if (InPhase < 8.0) return;
		PC->SetIgnoreMoveInput(true);       // kumanda kaymasi (bkz. TickSmoke)
		PC->SetIgnoreLookInput(true);
		FlightIdx = 0;
		FlightPhase = 1;
		FlightPhaseStart = Now;
		FlightGround = -1.0e9;
		return;
	}
	if (FlightIdx >= FlightSegs.Num())
	{
		FinishFlight();
		return;
	}
	const FFlightSeg& G = FlightSegs[FlightIdx];
	const double Lat0 = FMath::DegreesToRadians(G.Lat0), Lat1 = FMath::DegreesToRadians(G.Lat1);
	const double DLon = FMath::DegreesToRadians(G.Lon1 - G.Lon0);
	const double Heading = FMath::RadiansToDegrees(FMath::Atan2(FMath::Sin(DLon) * FMath::Cos(Lat1),
		FMath::Cos(Lat0) * FMath::Sin(Lat1) - FMath::Sin(Lat0) * FMath::Cos(Lat1) * FMath::Cos(DLon)));
	if (FlightPhase == 1)
	{
		if (FlightGround < -1.0e8)
		{
			GoTo(G.Lon0, G.Lat0, G.Agl, Heading, G.Pitch);
			FlightGround = -1.0e7;                 // isinlandi; yer izi ucus basinda alinir
			FlightPhaseStart = Now;
			return;
		}
		// yuklensin (en az 4 s, en cok 40 s): olcum yukleme degil akis/ucus
		if ((GetMinLoadProgress() >= 99.9f && InPhase > 4.0) || InPhase > 40.0)
		{
			const double X = (G.Lat1 - G.Lat0) * 111320.0, Y = (G.Lon1 - G.Lon0) * 111320.0 * FMath::Cos(Lat0);
			FlightLen = FMath::Max(FMath::Sqrt(X * X + Y * Y), 1.0);
			FlightDist = 0.0;
			FlightFrames.Reset(); FlightLoads.Reset(); FlightSecs.Reset(); FlightSecFrames.Reset();
			FlightHitch50 = FlightHitch100 = 0;
			FlightVramMax = FlightMemMax = 0.0;
			FlightSecStart = Now;
			FlightSecLoadMin = 100.f;
			FlightNextShot = Now;
			FlightShot = 0;
			FlightRebases0 = Rebases;
			FlightPhase = 2;
			FlightPhaseStart = Now;
			UE_LOG(LogTRStreaming, Log, TEXT("TRFLIGHT %s: ucus basladi (%.1f km, %.0f m/s)"), *G.Name, FlightLen / 1000.0, G.Speed);
			{
				int32 NInst = 0, NColl = 0, NBodies = 0;
				for (TObjectIterator<UPrimitiveComponent> It; It; ++It)
				{
					if (It->GetWorld() != World || !It->GetClass()->GetName().Contains(TEXT("CesiumGltfInstanced"))) continue;
					++NInst;
					if (It->IsCollisionEnabled()) ++NColl;
					if (It->IsPhysicsStateCreated()) ++NBodies;
				}
				UE_LOG(LogTRStreaming, Log, TEXT("TRFLIGHT ornekli bilesen %d, carpisma acik %d, fizik durumu %d"), NInst, NColl, NBodies);
				TMap<FString, int64> ByOwner;     // katman (tileset aktor adi) -> ornek sayisi (fizik durumu kurulu)
				for (TObjectIterator<UInstancedStaticMeshComponent> It; It; ++It)
				{
					if (It->GetWorld() != World || !It->GetClass()->GetName().Contains(TEXT("CesiumGltfInstanced")) || !It->IsPhysicsStateCreated()) continue;
					ByOwner.FindOrAdd(GetNameSafe(It->GetOwner())) += It->GetInstanceCount();
				}
				for (const TPair<FString, int64>& P : ByOwner)
					UE_LOG(LogTRStreaming, Log, TEXT("TRFLIGHT fizikli ornek: %s %lld"), *P.Key, P.Value);
			}
		}
		return;
	}
	// ucus. Ekran goruntusu istegi sonraki 1-2 karede ~400 ms takilma yapar (olcum araci): 3 kare istatistik disi.
	const float Ms = DeltaTime * 1000.f;
	if (FlightSkip > 0) --FlightSkip;
	else
	{
		FlightFrames.Add(Ms);
		FlightSecFrames.Add(Ms);
		if (Ms > 50.f) ++FlightHitch50;
		if (Ms > 100.f) ++FlightHitch100;
	}
	const float Load = GetMinLoadProgress();
	FlightLoads.Add(Load);
	FlightSecLoadMin = FMath::Min(FlightSecLoadMin, Load);
	FlightDist += G.Speed * DeltaTime;
	const double T = FMath::Clamp(FlightDist / FlightLen, 0.0, 1.0);
	const double Lon = FMath::Lerp(G.Lon0, G.Lon1, T), Lat = FMath::Lerp(G.Lat0, G.Lat1, T);
	FHitResult Hit;
	if (TraceDown(World, FTRGeo::ToUnreal(Geo, Lon, Lat, 9000.0), FTRGeo::ToUnreal(Geo, Lon, Lat, -1000.0), Pawn, Hit))
	{
		const double Gz = FMath::Max(FTRGeo::ToLonLatAlt(Geo, Hit.ImpactPoint).Z, 0.0);   // D5: deniz ustunde deniz seviyesi
		if (FlightGround < -1.0e6) FlightGround = Gz;
		else FlightGround += (Gz - FlightGround) * FMath::Min(1.0, DeltaTime * (Gz > FlightGround ? 2.0 : 0.4));
	}
	const double Ground = FlightGround < -1.0e6 ? 0.0 : FlightGround;
	const double Agl = G.Agl1 > 0.0 ? G.Agl * FMath::Pow(G.Agl1 / G.Agl, T) : G.Agl;
	const FVector Loc = FTRGeo::ToUnreal(Geo, Lon, Lat, Ground + Agl);
	const FMatrix M = FTRGeo::EsuToUnreal(Geo, Loc);
	const double H = FMath::DegreesToRadians(Heading), P = FMath::DegreesToRadians(G.Pitch);
	const FVector FwdEsu(FMath::Sin(H) * FMath::Cos(P), -FMath::Cos(H) * FMath::Cos(P), FMath::Sin(P));
	FRotator Rot = FRotationMatrix::MakeFromXZ(FVector(M.TransformVector(FwdEsu)), FVector(M.TransformVector(FVector(0, 0, 1)))).Rotator();
	Rot.Roll = 0.f;
	Pawn->SetActorLocation(Loc, false, nullptr, ETeleportType::TeleportPhysics);
	PC->SetControlRotation(Rot);
	if (Now - FlightSecStart >= 1.0)
	{
		FTextureMemoryStats TS;
		RHIGetTextureMemoryStats(TS);
		const double Vram = (double)(TS.StreamingMemorySize >> 20);
		const double Mem = FMath::RoundToDouble((double)FPlatformMemory::GetStats().UsedVirtual / 1073741824.0 * 10.0) / 10.0;
		FlightVramMax = FMath::Max(FlightVramMax, Vram);
		FlightMemMax = FMath::Max(FlightMemMax, Mem);
		float Worst = 0.f;
		for (float F : FlightSecFrames) Worst = FMath::Max(Worst, F);
		TArray<TSharedPtr<FJsonValue>> Row;      // [t s, fps, en kotu kare ms, en dusuk yukleme %, akisli doku MB]
		Row.Add(MakeShared<FJsonValueNumber>(FMath::RoundToDouble((Now - FlightPhaseStart) * 10.0) / 10.0));
		Row.Add(MakeShared<FJsonValueNumber>(FMath::RoundToDouble(FlightSecFrames.Num() / (Now - FlightSecStart) * 10.0) / 10.0));
		Row.Add(MakeShared<FJsonValueNumber>(FMath::RoundToDouble(Worst * 10.0) / 10.0));
		Row.Add(MakeShared<FJsonValueNumber>(FMath::RoundToDouble(FlightSecLoadMin * 10.0) / 10.0));
		Row.Add(MakeShared<FJsonValueNumber>(Vram));
		FlightSecs.Add(MakeShared<FJsonValueArray>(Row));
		FlightSecFrames.Reset();
		FlightSecLoadMin = 100.f;
		FlightSecStart = Now;
	}
	if (Now >= FlightNextShot)
	{
		FlightNextShot = Now + 10.0;
		FlightSkip = 3;
		FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::GetPath(FlightOut),
			FString::Printf(TEXT("%s_%02d.png"), *G.Name, FlightShot++))), false, false);
	}
	if (T >= 1.0) FinishFlightSeg(Now);
}

void UTRStreamingSubsystem::FinishFlightSeg(double Now)
{
	const FFlightSeg& G = FlightSegs[FlightIdx];
	const double Dur = FMath::Max(Now - FlightPhaseStart, 0.001);
	int32 Pop = 0;
	double LoadSum = 0.0;
	for (float L : FlightLoads)
	{
		LoadSum += L;
		if (L < 99.f) ++Pop;
	}
	const int32 NFrames = FlightFrames.Num();
	TSharedPtr<FJsonObject> R = MakeShared<FJsonObject>();
	R->SetStringField(TEXT("segment"), G.Name);
	R->SetNumberField(TEXT("km"), FMath::RoundToDouble(FlightLen / 100.0) / 10.0);
	R->SetNumberField(TEXT("speed_ms"), G.Speed);
	R->SetNumberField(TEXT("agl_m"), G.Agl);
	R->SetNumberField(TEXT("seconds"), FMath::RoundToDouble(Dur * 10.0) / 10.0);
	R->SetNumberField(TEXT("fps"), FMath::RoundToDouble(NFrames / Dur * 10.0) / 10.0);
	R->SetNumberField(TEXT("hitch_50ms"), FlightHitch50);
	R->SetNumberField(TEXT("hitch_100ms"), FlightHitch100);
	// gec beliren karo gostergesi: gorunur katmanlardan en az birinin yuklemesi < %99 olan karelerin orani
	R->SetNumberField(TEXT("loading_frac"), FlightLoads.Num() ? FMath::RoundToDouble((double)Pop / FlightLoads.Num() * 1000.0) / 1000.0 : 0.0);
	R->SetNumberField(TEXT("load_avg"), FlightLoads.Num() ? FMath::RoundToDouble(LoadSum / FlightLoads.Num() * 10.0) / 10.0 : 100.0);
	R->SetNumberField(TEXT("vram_streaming_max_mb"), FlightVramMax);
	R->SetNumberField(TEXT("mem_commit_max_gb"), FlightMemMax);
	R->SetNumberField(TEXT("rebases"), Rebases - FlightRebases0);
	R->SetObjectField(TEXT("frame_ms"), Stats(FlightFrames));
	R->SetArrayField(TEXT("per_second"), FlightSecs);
	FlightResults.Add(R);
	UE_LOG(LogTRStreaming, Log, TEXT("TRFLIGHT %s: %.1f fps, takilma >50 ms %d / >100 ms %d, yukleniyor %.1f%%, doku max %.0f MB"),
	       *G.Name, NFrames / Dur, FlightHitch50, FlightHitch100, FlightLoads.Num() ? 100.0 * Pop / FlightLoads.Num() : 0.0, FlightVramMax);
	++FlightIdx;
	FlightPhase = 1;
	FlightPhaseStart = Now;
	FlightGround = -1.0e9;
}

void UTRStreamingSubsystem::FinishFlight()
{
	bFlight = false;
	TSharedPtr<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("quality"), QualityLevel);
	TArray<TSharedPtr<FJsonValue>> Segs;
	for (const TSharedPtr<FJsonObject>& R : FlightResults) Segs.Add(MakeShared<FJsonValueObject>(R));
	Root->SetArrayField(TEXT("segments"), Segs);
	FString Text;
	FJsonSerializer::Serialize(Root.ToSharedRef(), TJsonWriterFactory<>::Create(&Text));
	FFileHelper::SaveStringToFile(Text, *FlightOut);
	UE_LOG(LogTRStreaming, Log, TEXT("TRFLIGHT bitti -> %s"), *FlightOut);
	FPlatformMisc::RequestExit(false, TEXT("TRFlight"));
}

void UTRStreamingSubsystem::FinishSmoke()
{
	bSmoke = false;
	TSharedPtr<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetStringField(TEXT("data_source"), bFiles ? TEXT("files") : TEXT("mapserver"));
	Root->SetNumberField(TEXT("quality"), QualityLevel);
	Root->SetNumberField(TEXT("sse_scale"), SseScale);
	if (const UTRWeatherSubsystem* W = GetWorld()->GetSubsystem<UTRWeatherSubsystem>())
	{
		Root->SetStringField(TEXT("weather"), W->GetPreset());
		Root->SetStringField(TEXT("sky"), W->IsUdsSky() ? TEXT("uds") : TEXT("own"));
	}
	// UDW materyal durumu (islaklik/kar/toz): materyal entegrasyonu dogrulamasi
	if (UMaterialParameterCollection* C = LoadObject<UMaterialParameterCollection>(nullptr,
	        TEXT("/Game/UltraDynamicSky/Materials/Weather/UltraDynamicWeather_Parameters.UltraDynamicWeather_Parameters")))
	{
		if (UMaterialParameterCollectionInstance* I = GetWorld()->GetParameterCollectionInstance(C))
		{
			TSharedPtr<FJsonObject> M = MakeShared<FJsonObject>();
			for (const FCollectionScalarParameter& P : C->ScalarParameters)
			{
				float V = 0.f;
				if (I->GetScalarParameterValue(P.ParameterName, V)) M->SetNumberField(P.ParameterName.ToString(), FMath::RoundToDouble(V * 1000.0) / 1000.0);
			}
			Root->SetObjectField(TEXT("udw_mpc"), M);
		}
	}
	TArray<TSharedPtr<FJsonValue>> LayerNames;
	for (const FLayer& L : Layers)
	{
		if (const AActor* A = L.Actor.Get())
		{
			FString Url;
			if (const FStrProperty* P = CastField<FStrProperty>(A->GetClass()->FindPropertyByName(TEXT("Url")))) Url = P->GetPropertyValue_InContainer(A);
			LayerNames.Add(MakeShared<FJsonValueString>(L.Name + TEXT(" <- ") + Url));
		}
	}
	Root->SetArrayField(TEXT("layers"), LayerNames);
	TArray<TSharedPtr<FJsonValue>> Views;
	for (const TSharedPtr<FJsonObject>& R : SmokeResults) Views.Add(MakeShared<FJsonValueObject>(R));
	Root->SetArrayField(TEXT("views"), Views);
	FString Text;
	FJsonSerializer::Serialize(Root.ToSharedRef(), TJsonWriterFactory<>::Create(&Text));
	FFileHelper::SaveStringToFile(Text, *SmokeOut);
	UE_LOG(LogTRStreaming, Log, TEXT("TRSMOKE bitti -> %s"), *SmokeOut);
	FPlatformMisc::RequestExit(false, TEXT("TRSmoke"));
}

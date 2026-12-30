#include "TRWeather.h"

#include "Components/ExponentialHeightFogComponent.h"
#include "Components/LightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/HitResult.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "TRGeo.h"
#include "AISimNight.h"

DEFINE_LOG_CATEGORY_STATIC(LogTRWeather, Log, All);

namespace
{
	const TCHAR* kPresetDir = TEXT("/Game/UltraDynamicSky/Blueprints/Weather_Effects/Weather_Presets/");
	const TCHAR* kClimateDir = TEXT("/Game/UltraDynamicSky/Blueprints/Weather_Effects/Climate_Presets/");
	const TCHAR* kMpc = TEXT("/Game/UltraDynamicSky/Materials/Weather/UltraDynamicWeather_Parameters.UltraDynamicWeather_Parameters");

	const TCHAR* const kParticles[] = {TEXT("/Game/UltraDynamicSky/Particles/Dust"), TEXT("/Game/UltraDynamicSky/Particles/Rain"), TEXT("/Game/UltraDynamicSky/Particles/Snow")};

	UTRWeatherSubsystem* Find(UWorld* W) { return W ? W->GetSubsystem<UTRWeatherSubsystem>() : nullptr; }

	FAutoConsoleCommandWithWorldAndArgs CmdWeather(TEXT("tr.weather"),
		TEXT("tr.weather <on ayar> [gecis s]: Clear_Skies Partly_Cloudy Cloudy Overcast Foggy Rain_Light Rain Rain_Thunderstorm Snow_Light Snow Snow_Blizzard Sand_Dust_Calm Sand_Dust_Storm"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W)
		{
			if (UTRWeatherSubsystem* S = Find(W); S && Args.Num() > 0)
			{
				if (Args[0] == TEXT("random")) S->StartRandomWeather();
				else S->SetWeather(Args[0], Args.Num() > 1 ? FCString::Atof(*Args[1]) : 0.f);
			}
		}));
	FAutoConsoleCommandWithWorldAndArgs CmdSky(TEXT("tr.sky"), TEXT("tr.sky own|uds|auto: hibrit gokyuzu secimi"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W)
		{
			if (UTRWeatherSubsystem* S = Find(W); S && Args.Num() > 0)
			{
				S->SetSkyOverride(Args[0] == TEXT("own") ? 0 : (Args[0] == TEXT("uds") ? 1 : -1));
			}
		}));
	FAutoConsoleCommandWithWorldAndArgs CmdTime(TEXT("tr.time"), TEXT("tr.time <saat 0-24>: gunun saati (kendi gunes + UDS)"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W)
		{
			if (UTRWeatherSubsystem* S = Find(W); S && Args.Num() > 0) S->SetTimeOfDay(FCString::Atof(*Args[0]));
		}));
	FAutoConsoleCommandWithWorld CmdLightning(TEXT("tr.lightning"), TEXT("tr.lightning: simsek caktir (UDW Flash Lightning)"),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* W) { if (UTRWeatherSubsystem* S = Find(W)) S->FlashLightning(); }));

	bool ClassIs(const AActor* A, const TCHAR* Part) { return A && A->GetClass()->GetName().Contains(Part); }

	/** Blueprint fonksiyonu: nesne parametreleri sirayla Objects'ten, float/double parametreleri Floats'tan, bool true. */
	bool CallBP(AActor* A, const TCHAR* Name, TArrayView<UObject* const> Objects, TArrayView<const double> Floats)
	{
		UFunction* F = A ? A->FindFunction(FName(Name)) : nullptr;
		if (!F) return false;
		uint8* Buf = (uint8*)FMemory_Alloca(F->ParmsSize);
		FMemory::Memzero(Buf, F->ParmsSize);
		int32 Oi = 0, Fi = 0;
		for (TFieldIterator<FProperty> It(F); It && It->HasAnyPropertyFlags(CPF_Parm); ++It)
		{
			FProperty* P = *It;
			if (P->HasAnyPropertyFlags(CPF_ReturnParm | CPF_OutParm) && !P->HasAnyPropertyFlags(CPF_ReferenceParm)) { P->InitializeValue_InContainer(Buf); continue; }
			P->InitializeValue_InContainer(Buf);
			if (FObjectPropertyBase* O = CastField<FObjectPropertyBase>(P)) { if (Oi < Objects.Num()) O->SetObjectPropertyValue_InContainer(Buf, Objects[Oi++]); }
			else if (FDoubleProperty* D = CastField<FDoubleProperty>(P)) { if (Fi < Floats.Num()) D->SetPropertyValue_InContainer(Buf, Floats[Fi++]); }
			else if (FFloatProperty* Fl = CastField<FFloatProperty>(P)) { if (Fi < Floats.Num()) Fl->SetPropertyValue_InContainer(Buf, (float)Floats[Fi++]); }
			else if (FBoolProperty* B = CastField<FBoolProperty>(P)) { B->SetPropertyValue_InContainer(Buf, true); }
		}
		A->ProcessEvent(F, Buf);
		for (TFieldIterator<FProperty> It(F); It && It->HasAnyPropertyFlags(CPF_Parm); ++It) It->DestroyValue_InContainer(Buf);
		return true;
	}

	/** TR.Uds <süzgeç>: gökyüzü paketinin ayarlarını yazar; TR.Uds Adı_alt_çizgili=değer: değiştirir. */
	FAutoConsoleCommandWithWorldAndArgs GUdsCommand(TEXT("TR.Uds"), TEXT("Ultra Dynamic Sky ayarları: süzgeçle listeler, Ad=değer ile değiştirir"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			for (TActorIterator<AActor> It(World); It; ++It)
			{
				if (!It->GetClass()->GetName().StartsWith(TEXT("Ultra_Dynamic_Sky"))) continue;
				for (const FString& Arg : Args)
				{
					FString Name, Value;
					const bool bSet = Arg.Split(TEXT("="), &Name, &Value);
					if (!bSet) Name = Arg;
					Name.ReplaceInline(TEXT("_"), TEXT(" "));
					for (TFieldIterator<FProperty> P(It->GetClass()); P; ++P)
					{
						if (bSet ? !P->GetName().Equals(Name, ESearchCase::IgnoreCase) : !P->GetName().Contains(Name)) continue;
						if (bSet) P->ImportText_InContainer(*Value, *It, *It, PPF_None);
						FString Now;
						P->ExportText_InContainer(0, Now, *It, *It, *It, PPF_None);
						UE_LOG(LogTRWeather, Display, TEXT("UDS %s [%s] = %s"), *P->GetName(), *P->GetClass()->GetName(), *Now.Left(160));
					}
				}
				CallBP(*It, TEXT("Instant Time of Day Change"), {}, {});
			}
		}));

	TAutoConsoleVariable<float> CVarNightMoon(TEXT("tr.night.moon"), 0.75f, TEXT("Dolunayın ışığı, lüks"));
	TAutoConsoleVariable<float> CVarNightGlow(TEXT("tr.night.glow"), 0.95f, TEXT("Ay varken gece göğünün parlaklığı"));
	TAutoConsoleVariable<float> CVarNightDark(TEXT("tr.night.dark"), 2.5f, TEXT("Ay yokken gece göğünün parlaklığı: yıldız ışığı"));
	TAutoConsoleVariable<float> CVarNightDusk(TEXT("tr.night.dusk"), 3.6f, TEXT("Gece göğüne geçilirken eklenen parlaklık; güneş -15 dereceye inerken söner"));

	TAutoConsoleVariable<float> CVarNightColor(TEXT("tr.night.color"), 0.6f, TEXT("Gece koyu tonların renk doygunluğu"));

	/** Kendi göğümüz bu yüksekliğin altında ay ve yıldız gösteremez, zemin simsiyah kalır: gece göğüne geçilir. Dönüş 0,7 derece yukarıda. */
	TAutoConsoleVariable<float> CVarNightAt(TEXT("tr.night.at"), -5.f, TEXT("Gece göğüne geçilen güneş yüksekliği, derece"));

	/** Gökyüzü paketinin gece ayarı: ay ve yıldız ışığında tepeler, tarlalar ve çatılar seçilir. Yalnızca gece özellikleri değişir. */
	void SetNightSky(AActor* Sky)
	{
		static const TPair<const TCHAR*, double> Numbers[] = {{TEXT("Night Brightness"), 2.0}, {TEXT("Light Pollution Intensity"), 0.4}, {TEXT("Stars Intensity"), 3.0}};
		for (const auto& It : Numbers) if (!FTRGeo::SetNumber(Sky, It.Key, It.Value)) UE_LOG(LogTRWeather, Warning, TEXT("gece ayarı yok: %s"), It.Key);
		FTRGeo::SetNumber(Sky, TEXT("Moon Light Intensity"), CVarNightMoon.GetValueOnGameThread());
		if (const FStructProperty* Color = FindFProperty<FStructProperty>(Sky->GetClass(), TEXT("Base Sky Color (Night)")))
			if (Color->Struct == TBaseStructure<FLinearColor>::Get()) *Color->ContainerPtrToValuePtr<FLinearColor>(Sky) = FLinearColor(0.078f, 0.100f, 0.134f);
	}

	// Gizlerken kapatilan PP bilesenlerinin onceki durumu: UDS/UDW bazi PP'leri (ekran efektleri) kendisi kapali tutar;
	// hepsini acmak gecisten sonra ~0.5 s kenarda bej "parsomen" efekti gosteriyordu.
	TMap<TWeakObjectPtr<UPostProcessComponent>, bool> GSavedPP;

	void SetActorSky(AActor* A, bool bOn)
	{
		if (!A) return;
		A->SetActorHiddenInGame(!bOn);
		TInlineComponentArray<USceneComponent*> Comps(A);
		for (USceneComponent* C : Comps)
		{
			if (UPostProcessComponent* PP = Cast<UPostProcessComponent>(C))
			{
				if (!bOn)
				{
					if (!GSavedPP.Contains(PP)) GSavedPP.Add(PP, PP->bEnabled);
					PP->bEnabled = false;
				}
				else if (const bool* Was = GSavedPP.Find(PP))
				{
					PP->bEnabled = *Was;
					GSavedPP.Remove(PP);
				}
				continue;
			}
			if (C->IsA<ULightComponent>() || C->GetClass()->GetName().Contains(TEXT("Sky")) || C->GetClass()->GetName().Contains(TEXT("Cloud"))
			    || C->IsA<UExponentialHeightFogComponent>() || C->IsA<UPrimitiveComponent>())
			{
				C->SetVisibility(bOn, false);
			}
		}
		if (APostProcessVolume* V = Cast<APostProcessVolume>(A)) V->bEnabled = bOn;
	}
}

bool UTRWeatherSubsystem::WantsUds(const FString& P)
{
	return !(P.Equals(TEXT("Clear_Skies"), ESearchCase::IgnoreCase) || P.Equals(TEXT("Partly_Cloudy"), ESearchCase::IgnoreCase));
}

float UTRWeatherSubsystem::GetExposureBoost() const
{
	static const TMap<FString, float> Boost = {{TEXT("Cloudy"), 0.6f}, {TEXT("Overcast"), 2.1f}, {TEXT("Rain_Light"), 1.8f}, {TEXT("Rain"), 2.6f}, {TEXT("Rain_Thunderstorm"), 2.2f}, {TEXT("Sand_Dust_Storm"), 0.6f},
		{TEXT("Snow_Light"), 1.7f}, {TEXT("Snow"), 2.0f}, {TEXT("Snow_Blizzard"), 1.8f}, {TEXT("Foggy"), 1.9f}};
	static TAutoConsoleVariable<float> Extra(TEXT("tr.weather.ev"), 0.f, TEXT("Kapalı havada gündüz pozlamasına ek EV (ayar denemesi)"), ECVF_Default);
	const float* Found = bUdsSky ? Boost.Find(Preset) : nullptr;
	return bUdsSky ? FMath::Max(0.f, (Found ? *Found : 0.f) + Extra.GetValueOnGameThread()) : 0.f;
}

void UTRWeatherSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	for (TActorIterator<AActor> It(&InWorld); It; ++It)
	{
		AActor* A = *It;
		if (ClassIs(A, TEXT("Ultra_Dynamic_Sky"))) Uds = A;
		else if (ClassIs(A, TEXT("Ultra_Dynamic_Weather"))) Udw = A;
		else if (ClassIs(A, TEXT("CesiumSunSky")) || A->GetClass()->GetName() == TEXT("VolumetricCloud")
		         || A->GetClass()->GetName() == TEXT("ExponentialHeightFog") || A->IsA<APostProcessVolume>())
		{
			OwnRig.Add(A);
		}
	}
	int32 Month = 0;
	if (FParse::Value(FCommandLine::Get(), TEXT("-TRMonth="), Month) && Month >= 1 && Month <= 12)
		if (AActor* Sun = FTRGeo::FindActorByClassName(&InWorld, TEXT("CesiumSunSky"))) FTRGeo::SetNumber(Sun, TEXT("Month"), Month);
	float Hours = -1.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("-TRTime="), Hours) && Hours >= 0.f) SetTimeOfDay(Hours);
	if (!Uds.IsValid() || !Udw.IsValid())
	{
		UE_LOG(LogTRWeather, Log, TEXT("UDS/UDW yok: hava durumu kapali (kendi gokyuzu)"));
		return;
	}
	bReady = true;
	// Yağış ve toz parçacıkları ilk kullanımda yüklenince görüntü takılıyordu: baştan, arka planda yüklenir.
	for (const TCHAR* Name : kParticles)
		LoadPackageAsync(Name, FLoadPackageAsyncDelegate::CreateWeakLambda(this, [this](const FName&, UPackage* Package, EAsyncLoadingResult::Type) { if (Package) Kept.Add(Package); }));
	SetNightSky(Uds.Get());
	FString P = Preset;
	FParse::Value(FCommandLine::Get(), TEXT("-TRWeather="), P);
	if (P == TEXT("random")) StartRandomWeather();
	else SetWeather(P, 0.f);
}

bool UTRWeatherSubsystem::SetWeather(const FString& InPreset, float TransitionSeconds)
{
	if (!Udw.IsValid()) return false;
	UObject* Asset = LoadObject<UObject>(nullptr, *FString::Printf(TEXT("%s%s.%s"), kPresetDir, *InPreset, *InPreset));
	if (!Asset)
	{
		UE_LOG(LogTRWeather, Warning, TEXT("on ayar yok: %s"), *InPreset);
		return false;
	}
	UObject* Objs[] = {Asset};
	const double Fl[] = {FMath::Max(0.0, (double)TransitionSeconds)};
	const bool bOk = CallBP(Udw.Get(), TEXT("Change Weather"), Objs, Fl);
	if (!bOk)
	{
		if (FObjectPropertyBase* Prop = CastField<FObjectPropertyBase>(Udw->GetClass()->FindPropertyByName(TEXT("Weather"))))
			Prop->SetObjectPropertyValue_InContainer(Udw.Get(), Asset);
	}
	Preset = InPreset;
	bRandom = false;
	if (FByteProperty* R = CastField<FByteProperty>(Udw->GetClass()->FindPropertyByName(TEXT("Random Weather Variation"))))
		R->SetPropertyValue_InContainer(Udw.Get(), 0);
	// gecisli degisimde gokyuzu aninda degismez: UDW durumu (bulut/sis/yagis) esigi gecince Tick'te degisir
	bAutoSky = TransitionSeconds > 0.5f && SkyOverride < 0;
	if (!bAutoSky) ApplySky(SkyOverride >= 0 ? SkyOverride == 1 : WantsUds(Preset));
	LastAuto = 0.0;
	UE_LOG(LogTRWeather, Log, TEXT("hava: %s (gecis %.0f s, %s) gokyuzu: %s"), *Preset, TransitionSeconds,
	       bOk ? TEXT("Change Weather") : TEXT("ozellik"), bUdsSky ? TEXT("UDS") : TEXT("kendi"));
	return true;
}

FString UTRWeatherSubsystem::ClimateForCamera() const
{
	// Koppen yaklasimi: Karadeniz Cfa/Cfb, Marmara Csa/Cfa, Ege-Akdeniz Csa, Ic Anadolu BSk, Dogu Dfb, Guneydogu BSh
	UWorld* World = GetWorld();
	APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	AActor* Geo = FTRGeo::FindGeoreference(World);
	if (!PC || !PC->PlayerCameraManager || !Geo) return TEXT("Cold_Semi-Arid");
	const FVector L = FTRGeo::ToLonLatAlt(Geo, PC->PlayerCameraManager->GetCameraLocation());
	const double Lon = L.X, Lat = L.Y;
	if (Lat > 40.6 && Lon > 31.0 && Lon < 42.0) return TEXT("Humid_Subtropical");
	if (Lat > 40.3 && Lon <= 31.0) return TEXT("Mediterranean_Cool_Summer");
	if (Lon > 38.5 && Lat >= 38.3) return TEXT("Warm_Summer_Continental");
	if (Lon > 36.5 && Lat < 38.3) return TEXT("Hot_Semi-Arid");
	if (Lat < 37.6 || Lon < 28.8) return TEXT("Mediterranean_Hot_Summer");
	return TEXT("Cold_Semi-Arid");
}

bool UTRWeatherSubsystem::StartRandomWeather()
{
	if (!Udw.IsValid()) return false;
	const FString Climate = ClimateForCamera();
	UObject* C = LoadObject<UObject>(nullptr, *FString::Printf(TEXT("%s%s.%s"), kClimateDir, *Climate, *Climate));
	if (C)
	{
		UObject* Objs[] = {C};
		if (!CallBP(Udw.Get(), TEXT("Apply Climate Preset Object"), Objs, {}))
			UE_LOG(LogTRWeather, Warning, TEXT("Apply Climate Preset Object cagrilamadi"));
	}
	if (FByteProperty* R = CastField<FByteProperty>(Udw->GetClass()->FindPropertyByName(TEXT("Random Weather Variation"))))
		R->SetPropertyValue_InContainer(Udw.Get(), 3);                  // Random Interval
	const bool bOk = CallBP(Udw.Get(), TEXT("Restart Random Weather Variation"), {}, {})
	                 || CallBP(Udw.Get(), TEXT("Start Up Random Weather Variation"), {}, {});
	bRandom = true;
	Preset = TEXT("random:") + Climate;
	SkyOverride = -1;
	LastAuto = 0.0;
	UE_LOG(LogTRWeather, Log, TEXT("rastgele hava: iklim %s (%s)"), *Climate, bOk ? TEXT("baslatildi") : TEXT("baslatma cagrisi yok"));
	return true;
}

int32 UTRWeatherSubsystem::WantsUdsFromState(bool bCurrentlyUds) const
{
	static UMaterialParameterCollection* C = nullptr;
	if (!C) C = LoadObject<UMaterialParameterCollection>(nullptr, kMpc);
	UMaterialParameterCollectionInstance* I = C ? GetWorld()->GetParameterCollectionInstance(C) : nullptr;
	if (!I) return -1;
	auto Get = [I](const TCHAR* N) { float V = 0.f; I->GetScalarParameterValue(FName(N), V); return V; };
	const float Cov = Get(TEXT("Cloud Coverage")), Fog = Get(TEXT("Fog"));
	const float Precip = FMath::Max3(Get(TEXT("Raining")), Get(TEXT("Snowing")), Get(TEXT("Dusty")));
	// histerezis: UDS'ye gec 4 bulut / 1.5 sis / yagis; geri don 2.5 / 0.5 / ~0
	if (bCurrentlyUds) return (Cov < 2.5f && Fog < 0.5f && Precip < 0.02f) ? 0 : 1;
	return (Cov >= 4.f || Fog >= 1.5f || Precip > 0.05f) ? 1 : 0;
}

void UTRWeatherSubsystem::SetSkyOverride(int32 Mode)
{
	SkyOverride = Mode;
	ApplySky(Mode >= 0 ? Mode == 1 : WantsUds(Preset));
}

void UTRWeatherSubsystem::ApplySky(bool bUds)
{
	bUdsSky = bUds;
	SkySwitchAt = FPlatformTime::Seconds();
	SkyShot = 0;
	SetActorSky(Uds.Get(), bUds);
	for (const TWeakObjectPtr<AActor>& A : OwnRig) SetActorSky(A.Get(), !bUds);
	// gunes/ay/isiklari aninda yeniden hesaplat (gizliyken guncellenmemis olabilir; olcumde yon dogruydu,
	// asil kararma nedeni goz uyumuydu - asagida)
	if (bUds && Uds.IsValid()) CallBP(Uds.Get(), TEXT("Instant Time of Day Change"), {}, {});
	// iki rigin pozlamasi farkli (kendi: sabit EV 11.5-15, UDS: otomatik EV 1-20); UDS'nin yavas uyumu
	// (asagi 1, yukari 3 EV/s) gecisten 2-8 s sonra ekrani karartiyordu: birkac saniye hizli uyum
	SetFastAdaptation(true);
	LastFog = 0.0;
}

void UTRWeatherSubsystem::SetFastAdaptation(bool bFast)
{
	bFastAdapt = bFast;
	// iki yonde de: UDS -> kendi gecisinde ilk 0.5 s asiri parlak (ortalama 202, sonra 122) idi
	auto Apply = [bFast](FPostProcessSettings& P)
	{
		if (!P.bOverride_AutoExposureMinBrightness) return;   // yalniz pozlama ayarli PP
		P.bOverride_AutoExposureSpeedUp = true;
		P.bOverride_AutoExposureSpeedDown = true;
		P.AutoExposureSpeedUp = bFast ? 20.f : 3.f;
		P.AutoExposureSpeedDown = bFast ? 20.f : 1.f;
	};
	if (Uds.IsValid())
	{
		TInlineComponentArray<UPostProcessComponent*> Comps(Uds.Get());
		for (UPostProcessComponent* PP : Comps) Apply(PP->Settings);
	}
	for (const TWeakObjectPtr<AActor>& A : OwnRig)
		if (APostProcessVolume* V = Cast<APostProcessVolume>(A.Get())) Apply(V->Settings);
}

void UTRWeatherSubsystem::SetTimeOfDay(float Hours)
{
	Hours = FMath::Fmod(FMath::Max(0.f, Hours), 24.f);
	for (const TWeakObjectPtr<AActor>& A : OwnRig)
	{
		if (AActor* Sun = A.Get(); Sun && Sun->GetClass()->GetName().Contains(TEXT("CesiumSunSky")))
		{
			FTRGeo::SetNumber(Sun, TEXT("SolarTime"), Hours);
			FTRGeo::CallNoArgs(Sun, TEXT("UpdateSun"));
		}
	}
	if (AActor* U = Uds.Get())
	{
		const float Hhmm = FMath::FloorToFloat(Hours) * 100.f + FMath::Frac(Hours) * 60.f;
		// UDS: "Set Time of Day" (zaman degisikligini yayar) + "Instant Time of Day Change" (gunes/ay/isik aninda);
		// yalniz ozellik yazmak calisma aninda gunes yonunu guncellemiyordu.
		const double Fl[] = {Hhmm};
		if (!CallBP(U, TEXT("Set Time of Day"), {}, Fl)) FTRGeo::SetNumber(U, TEXT("Time of Day"), Hhmm);
		CallBP(U, TEXT("Instant Time of Day Change"), {}, {});
	}
	UE_LOG(LogTRWeather, Log, TEXT("saat: %.2f"), Hours);
}

void UTRWeatherSubsystem::FlashLightning()
{
	if (!Udw.IsValid() || !CallBP(Udw.Get(), TEXT("Flash Lightning"), {}, {}))
		UE_LOG(LogTRWeather, Warning, TEXT("Flash Lightning cagrilamadi"));
}

void UTRWeatherSubsystem::Tick(float DeltaTime)
{
	const double Now = FPlatformTime::Seconds();
	if (bRandom && Now - LastClimate > 30.0)
	{
		LastClimate = Now;
		const FString C = TEXT("random:") + ClimateForCamera();
		if (C != Preset) StartRandomWeather();          // bolge degisti (ucus): iklim on ayarini guncelle
	}
	if (SkyOverride < 0 && Now - LastAuto > 1.0)
	{
		LastAuto = Now;
		// gece (8 Ekim): kendi rigde gece gokyuzu yok (simsiyah, yildiz/ay yok, binalar gorunmez); UDS yildiz, ay ve gece
		// isimasi verir. Alacakaranlik (gunes 0..-5 derece) kendi rigde kalir (CesiumSunSky alacakaranligi; UDS bu
		// araliga simsiyah gece veriyordu). Gunes < -5 derece -> UDS, > -4,3 -> geri (histerezis);
		// -7..-10 arasinda kendi rig simsiyah kaliyor, ardindan UDS bir anda aydinlaniyordu.
		const UAISimNightSubsystem* NS = GetWorld() ? GetWorld()->GetSubsystem<UAISimNightSubsystem>() : nullptr;
		const float Elev = NS ? NS->GetSunElevation() : 90.f;
		const float NightAt = CVarNightAt.GetValueOnGameThread();
		if (Elev < NightAt) bNightUds = true;
		else if (Elev > NightAt + 0.7f) bNightUds = false;
		int32 W = -1;
		if (bRandom || bAutoSky) W = WantsUdsFromState(bUdsSky);
		else W = WantsUds(Preset) ? 1 : 0;
		if (bNightUds) W = 1;
		if (W >= 0 && (W == 1) != bUdsSky)
		{
			ApplySky(W == 1);
			UE_LOG(LogTRWeather, Log, TEXT("gokyuzu (otomatik, %s): %s"), bNightUds ? TEXT("gece") : TEXT("UDW durumu"),
			       bUdsSky ? TEXT("UDS") : TEXT("kendi"));
		}
	}
	if (bFastAdapt && Now - SkySwitchAt > 6.0) SetFastAdaptation(false);
	static const bool bShots = FParse::Param(FCommandLine::Get(), TEXT("TRSkyShots"));
	static const double kShotAt[] = {0.1, 0.5, 1.0, 2.0, 4.0, 8.0};
	if (bShots && SkySwitchAt > 0.0 && SkyShot < UE_ARRAY_COUNT(kShotAt) && Now - SkySwitchAt > kShotAt[SkyShot])
	{
		FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() /
			FString::Printf(TEXT("SkyShots/%s_%d.png"), bUdsSky ? TEXT("uds") : TEXT("own"), SkyShot)), false, false);
		++SkyShot;
	}
	if (bUdsSky && Now - LastFog > 0.5)
	{
		LastFog = Now;
		UpdateFogHeight();
		DriveNightSky();
	}
	HoldVisibility(DeltaTime);
	LaySnow();
}

void UTRWeatherSubsystem::LaySnow()
{
	static const FName Snowy(TEXT("Snowy"));
	static TWeakObjectPtr<UMaterialParameterCollection> Shared;
	if (!Shared.IsValid()) Shared = LoadObject<UMaterialParameterCollection>(nullptr, kMpc);
	UMaterialParameterCollectionInstance* const Values = Shared.IsValid() ? GetWorld()->GetParameterCollectionInstance(Shared.Get()) : nullptr;
	float Current = 0.f;
	if (!Values || !Values->GetScalarParameterValue(Snowy, Current)) return;
	if (!FMath::IsNearlyEqual(Current, LaidSnow, 1e-4f)) OwnSnow = Current;  // bu arada gökyüzü yazmış
	LaidSnow = FMath::Max(OwnSnow, SnowCover);
	if (LaidSnow != Current) Values->SetScalarParameterValue(Snowy, LaidSnow);
}

void UTRWeatherSubsystem::HoldVisibility(float DeltaTime)
{
	if (HeldDust < 0.01f || SeenFar <= 0.0)
	{
		for (auto& It : FogColors)
			if (UExponentialHeightFogComponent* F = It.Key.Get())
			{
				F->SetFogInscatteringColor(It.Value[0]);
				F->SetDirectionalInscatteringColor(It.Value[1]);
				F->SetSkyAtmosphereAmbientContributionColorScale(It.Value[2]);
			}
		FogColors.Empty();
	}
	if (SeenFar <= 0.0)
	{
		for (auto& It : FogLimits) if (UExponentialHeightFogComponent* F = It.Key.Get()) F->SetFogMaxOpacity(It.Value);
		FogLimits.Empty();
		HeldFar = 0.0; HeldDust = 0.f;
		return;
	}
	// Görüş katlarla algılanır: geçiş de öyle yürür.
	const double A = HeldFar <= 0.0 ? 1.0 : 1.0 - FMath::Exp(-DeltaTime / 1.5);
	HeldFar = FMath::Exp(FMath::Lerp(FMath::Loge(HeldFar > 0.0 ? HeldFar : SeenFar), FMath::Loge(SeenFar), A));
	HeldTop = FMath::Lerp(HeldTop, HazeTop, A);
	HeldDust = FMath::Lerp(HeldDust, float(FMath::Min(Dust * 1.2, 1.0)), float(A));
	// Motorun yoğunluğu binde bir/cm ve iki tabanlıdır: 3,912 / (V * 100) = yoğunluk / 1000 * ln 2.
	const float Density = 56.44 / HeldFar, Falloff = 1000.0 / (HeldTop * 100.0);
	const auto Hold = [&](AActor* Actor)
	{
		if (!Actor) return;
		TInlineComponentArray<UExponentialHeightFogComponent*> Fogs(Actor);
		for (UExponentialHeightFogComponent* F : Fogs)
		{
			if (FMath::Abs(F->FogDensity - Density) > 0.01f * Density) F->SetFogDensity(Density);
			if (FMath::Abs(F->FogHeightFalloff - Falloff) > 0.01f * Falloff) F->SetFogHeightFalloff(Falloff);
			if (F->SecondFogData.FogDensity > 0.f) F->SetSecondFogDensity(0.f);
			// Açık havanın pusu yarıda kesilir (uzak dağlar seçilsin diye); görüş kısalınca sınır kalkar, yoksa fırtınanın içinden uzaklar görünür.
			const float Limit = FogLimits.FindOrAdd(F, F->FogMaxOpacity), Open = FMath::Max(Limit, 1.f - 0.5f * FMath::SmoothStep(3000.f, 12000.f, float(HeldFar)));
			if (FMath::Abs(F->FogMaxOpacity - Open) > 0.005f) F->SetFogMaxOpacity(Open);
			if (HeldDust < 0.01f) continue;
			if (!FogColors.Contains(F))
			{
				auto& Own = FogColors.Add(F);
				Own[0] = F->FogInscatteringLuminance; Own[1] = F->DirectionalInscatteringLuminance; Own[2] = F->SkyAtmosphereAmbientContributionColorScale;
			}
			F->SetFogInscatteringColor(Dusty(F->FogInscatteringLuminance));
			F->SetDirectionalInscatteringColor(Dusty(F->DirectionalInscatteringLuminance));
			F->SetSkyAtmosphereAmbientContributionColorScale(Dusty(F->SkyAtmosphereAmbientContributionColorScale));
		}
	};
	if (bUdsSky) Hold(Uds.Get());
	else for (const TWeakObjectPtr<AActor>& A2 : OwnRig) Hold(A2.Get());
}

void UTRWeatherSubsystem::ToneDay(float Share)
{
	static TAutoConsoleVariable<float> White(TEXT("tr.weather.white"), 8400.f, TEXT("Kapalı ve yağışlı gündüz beyaz dengesi, K"), ECVF_Default);
	static TAutoConsoleVariable<float> Tint(TEXT("tr.weather.tint"), -0.04f, TEXT("Kapalı ve yağışlı gündüz beyaz dengesinin yeşil-mor payı"), ECVF_Default);
	if (!Uds.IsValid() || (!DayTone && Share < 0.01f)) return;
	if (!DayTone)
	{
		DayTone = NewObject<UPostProcessComponent>(Uds.Get());
		DayTone->bUnbound = true;
		DayTone->Priority = 100.f;
		DayTone->Settings.bOverride_WhiteTemp = DayTone->Settings.bOverride_WhiteTint = true;
		DayTone->RegisterComponent();
	}
	DayTone->bEnabled = bUdsSky && Share > 0.01f;
	DayTone->BlendWeight = Share;
	DayTone->Settings.WhiteTemp = White.GetValueOnGameThread();
	DayTone->Settings.WhiteTint = Tint.GetValueOnGameThread();
}

void UTRWeatherSubsystem::DriveNightSky()
{
	const UAISimNightSubsystem* Night = GetWorld() ? GetWorld()->GetSubsystem<UAISimNightSubsystem>() : nullptr;
	const float NightAt = CVarNightAt.GetValueOnGameThread();
	const bool bNight = Night && Night->GetSunElevation() < NightAt + 1.f;
	if (NightTone) NightTone->bEnabled = bNight;
	if (!bNight || !Uds.IsValid()) return;
	// Karanlık saatle düzenli artar: alacakaranlığın payı güneş -15 dereceye inerken söner, ay battıkça gökte yalnız yıldız ışığı kalır.
	// Göz az ışıkta rengi az seçer: yalnız koyu tonların doygunluğu iner, lamba ve pencerelerin rengi kalır.
	if (!NightTone)
	{
		NightTone = NewObject<UPostProcessComponent>(Uds.Get());
		NightTone->bUnbound = true;
		NightTone->Priority = 100.f;
		NightTone->Settings.bOverride_ColorSaturationShadows = true;
		NightTone->Settings.bOverride_ColorCorrectionShadowsMax = true;
		NightTone->Settings.ColorCorrectionShadowsMax = 0.16f;
		NightTone->RegisterComponent();
	}
	NightTone->Settings.ColorSaturationShadows = FVector4(1, 1, 1, CVarNightColor.GetValueOnGameThread());
	const float Full = FMath::Max(CVarNightMoon.GetValueOnGameThread(), 0.01f);
	const float Cover = GetExposureBoost() >= 1.2f ? 0.25f : 1.f;      // kapalı havada ay bulutun ardındadır
	const float Moon = Cover * FMath::Clamp(float(FTRGeo::GetNumber(Uds.Get(), TEXT("Moon Light Current Intensity Value"))) / (0.7f * Full), 0.f, 1.f);
	const float Dusk = 1.f - FMath::Clamp((NightAt - Night->GetSunElevation()) / (NightAt + 15.f), 0.f, 1.f);
	const float Want = FMath::Lerp(CVarNightDark.GetValueOnGameThread(), CVarNightGlow.GetValueOnGameThread(), Moon) + CVarNightDusk.GetValueOnGameThread() * FMath::Square(Dusk);
	if (FMath::IsNearlyEqual(Want, Glow, 0.03f * Want)) return;
	Glow = Want;
	FTRGeo::SetNumber(Uds.Get(), TEXT("Night Sky Glow"), Glow);
	FTRGeo::SetNumber(Uds.Get(), TEXT("Moon Light Intensity"), Full);
	CallBP(Uds.Get(), TEXT("Instant Time of Day Change"), {}, {});
	UE_LOG(LogTRWeather, Verbose, TEXT("gece göğü %.2f (ay %.2f, alacakaranlık %.2f)"), Glow, Moon, Dusk);
}

void UTRWeatherSubsystem::SetDate(int32 Year, int32 Month, int32 Day)
{
	AActor* Sun = nullptr;
	for (const TWeakObjectPtr<AActor>& A : OwnRig) if (ClassIs(A.Get(), TEXT("CesiumSunSky"))) Sun = A.Get();
	for (AActor* A : {Sun, Uds.Get()})
	{
		if (!A) continue;
		FTRGeo::SetNumber(A, TEXT("Year"), Year);
		FTRGeo::SetNumber(A, TEXT("Month"), Month);
		FTRGeo::SetNumber(A, TEXT("Day"), Day);
	}
}

void UTRWeatherSubsystem::SetPlace(double Latitude, double Longitude, double TimeZone)
{
	if (!Uds.IsValid()) return;
	FTRGeo::SetNumber(Uds.Get(), TEXT("Latitude"), Latitude);
	FTRGeo::SetNumber(Uds.Get(), TEXT("Longitude"), Longitude);
	FTRGeo::SetNumber(Uds.Get(), TEXT("Time Zone"), TimeZone);
}

void UTRWeatherSubsystem::UpdateFogHeight()
{
	UWorld* World = GetWorld();
	APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	if (!PC || !PC->PlayerCameraManager || !Uds.IsValid()) return;
	const FVector Cam = PC->PlayerCameraManager->GetCameraLocation();
	FHitResult Hit;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(TRWeatherFog), false, PC->GetPawn());
	if (!World->LineTraceSingleByObjectType(Hit, Cam, Cam - FVector(0, 0, 1.0e7), FCollisionObjectQueryParams(ECC_WorldStatic), Q)) return;
	// 8 Ekim: taban yalniz kamera altindaki kot olunca daha alcak vadiler ussel olarak (dusus 0.065: 1 km altta ~90x)
	// opak, duz, mavi bir "deniz" ile doluyordu (toros_3000). Kamera yuksekteyken taban = cevredeki en alcak zemin
	// (3/10/25 km halkalari, 8 yon; yerel dunya yatay duzlemi Cesium koku kameraya yakin oldugu icin yeterli).
	const double Agl = (Cam.Z - Hit.ImpactPoint.Z) / 100.0;
	if (Agl > 300.0)
	{
		const double Radii[] = {3.0e5, 1.0e6, 2.5e6};
		for (double R : Radii)
		{
			for (int32 k = 0; k < 8; ++k)
			{
				const double A = k * PI / 4.0;
				const FVector P(Cam.X + R * FMath::Cos(A), Cam.Y + R * FMath::Sin(A), Cam.Z + 5.0e5);
				FHitResult H2;
				if (World->LineTraceSingleByObjectType(H2, P, P - FVector(0, 0, 2.0e7), FCollisionObjectQueryParams(ECC_WorldStatic), Q)
				    && H2.ImpactPoint.Z < Hit.ImpactPoint.Z)
				{
					Hit.ImpactPoint.Z = H2.ImpactPoint.Z;
				}
			}
		}
	}
	TInlineComponentArray<UExponentialHeightFogComponent*> Fogs(Uds.Get());
	for (UExponentialHeightFogComponent* F : Fogs)
	{
		const FVector L = F->GetComponentLocation();
		if (FMath::Abs(L.Z - Hit.ImpactPoint.Z) > 500.0)   // 5 m'den fazla fark varsa tasi
			F->SetWorldLocation(FVector(L.X, L.Y, Hit.ImpactPoint.Z));
		// sakin toz: UDS yogunlugu 0.5 (dusus 0.05) -> 600-1500 m'de opak kahverengi duvar. Sakin tozda gorus birkac km:
		// yogunluk tavani (r.TR.DustCalmMaxDensity). Firtina (Sand_Dust_Storm) dokunulmaz (habub duvari gercekci).
		static IConsoleVariable* DustCap = IConsoleManager::Get().RegisterConsoleVariable(TEXT("r.TR.DustCalmMaxDensity"), 0.04f,
			TEXT("Sand_Dust_Calm'da UDS yukseklik sisi yogunluk tavani (0 = kapali)"), ECVF_Default);
		const float Cap = DustCap ? DustCap->GetFloat() : 0.f;
		if (Cap > 0.f && Preset.Contains(TEXT("Dust_Calm")) && F->FogDensity > Cap) F->SetFogDensity(Cap);
		static double LastLog = 0.0;
		if (FParse::Param(FCommandLine::Get(), TEXT("TRFogLog")) && FPlatformTime::Seconds() - LastLog > 3.0)
		{
			LastLog = FPlatformTime::Seconds();
			UE_LOG(LogTRWeather, Log, TEXT("sis: yogunluk %.4f dusus %.3f ikinci %.4f/%.3f/%.0f baslangic %.0f opaklik %.2f sacilim %s gok katkisi %s yonlu %s hacimsel %d kamera-zemin %.0f m"),
			       F->FogDensity, F->FogHeightFalloff, F->SecondFogData.FogDensity, F->SecondFogData.FogHeightFalloff,
			       F->SecondFogData.FogHeightOffset, F->StartDistance, F->FogMaxOpacity, *F->FogInscatteringLuminance.ToString(),
			       *F->SkyAtmosphereAmbientContributionColorScale.ToString(), *F->DirectionalInscatteringLuminance.ToString(),
			       F->bEnableVolumetricFog ? 1 : 0, Agl);
		}
	}
}

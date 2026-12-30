#include "AISimNight.h"

#include "Components/DirectionalLightComponent.h"
#include "TRWeather.h"
#include "Components/SkyLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Engine/PostProcessVolume.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "UObject/UObjectIterator.h"

static TAutoConsoleVariable<float> CVarNight(TEXT("r.AISim.Night"), -1.f,
	TEXT("-1: gunes yuksekliginden otomatik; 0..1: zorla (0 gunduz, 1 gece)"));
static TAutoConsoleVariable<float> CVarNightEVMin(TEXT("r.AISim.NightEVMin"), 1.0f, TEXT("Gece pozlama alt siniri (EV100)"));
static TAutoConsoleVariable<float> CVarNightEVMax(TEXT("r.AISim.NightEVMax"), 4.0f, TEXT("Gece pozlama ust siniri (EV100)"));
static TAutoConsoleVariable<float> CVarNightBias(TEXT("r.AISim.NightBias"), 0.0f, TEXT("Gece pozlama telafisi"));
// U7 (13 Ekim): gece kentler gercekte oldugundan karanlikti. NightBias yalniz sinirsiz PP hacmine yazar; gece gokyuzu
// UDS'nin kendi PP'si oldugu icin etkisizdi -> genel r.ExposureOffset (Development/editor; gece faktoruyle orantili).
static TAutoConsoleVariable<float> CVarNightExposure(TEXT("r.AISim.NightExposure"), 0.8f,
	TEXT("Gece ek pozlama (EV, r.ExposureOffset = deger x Night). 0 = kapali."));
static TAutoConsoleVariable<float> CVarNightSky(TEXT("r.AISim.NightSky"), 0.6f, TEXT("Gece gokyuzu isigi carpani (ay/sehir yansimasi dolgusu)"));
// 8 Ekim: 1 -> 2. Mod 1 gunes siddetini -3 derecede 0 yapiyordu: SkyAtmosphere sacilimi da sonuyor, alacakaranlik
// gokyuzu simsiyah (gunes -4..-7). Mod 2: yuzey isigi kanali kapanir, gokyuzu alacakaranligi kalir.
static TAutoConsoleVariable<int32> CVarSunDim(TEXT("r.AISim.SunDim"), 2, TEXT("2: ufuk altinda gunes yuzeyleri aydinlatmaz (isik kanali kapanir, gokyuzu alacakaranligi korunur); 1: siddeti sondur; 0: kapali"));
static TAutoConsoleVariable<int32> CVarWaterReflNight(TEXT("r.AISim.WaterReflNight"), 0, TEXT("1: gunes ufkun altindayken su yansimasi kapali (eski gecici cozum; kaynak M_Ocean LowSunScatter ile duzeldi)"));
static TAutoConsoleVariable<float> CVarNightFog(TEXT("r.AISim.NightFog"), 0.10f, TEXT("Gece sis sacilim parlakligi (sehir isik kirliligi, turuncu)"));

// 22 Aralik: Lumen Cesium karolarini gormez; asagi giden isinlar gok kuresinin alt yarisina duser. bLowerHemisphereIsBlack
// (editorde "Lower Hemisphere Is Solid Color") kapaliydi: orada ufuk alti mavi pus vardi -> golgedeki cepheler duz mavi.
// Zemin sekmesi: albedo x (gunes yatay aydinligi + gok) / pi, duz renk olarak.
static TAutoConsoleVariable<float> CVarGroundBounce(TEXT("r.AISim.GroundBounce"), 1.0f,
	TEXT("Gok isiginin alt yarikuresinde zemin sekmesi carpani (0 = kapali, yakalanan ufuk alti)"));

// G12a (22 Aralik): alacakaranlikta goz uyumu sahneyi gunduz gibi beyazlatiyordu (gunes -1..-6, alt sinir hemen 1 EV'ye aciliyordu).
// Gercek fotografta gok kararir, sehir isiklari one cikar. Pozlama alt siniri gunes yuksekligine gore iner; isima degerleri
// (pencere, lamba, havuz) gece pozlamasina gore ayarli oldugu icin ayni aralikta gunes/gok kisilir (DuskDim) -> isiklar okunur.
static TAutoConsoleVariable<float> CVarDuskDim(TEXT("r.AISim.DuskDim"), 1.0f, TEXT("Alacakaranlikta gok/gunes kismasi carpani (0 = kapali)"));
static TAutoConsoleVariable<float> CVarDuskEV(TEXT("r.AISim.DuskEV"), 0.0f, TEXT("Alacakaranlik pozlama alt sinirina ek EV (+ karanlik); -100 = eski davranis"));

// Alacakaranlik tonu: ACES karanlikta rengi doyuruyordu (gok lacivert-mor, golgeler kizil siyah). Goz az isikta renk ayirt edemez
// (Purkinje): genel ve golge doygunlugu iner, golge hafif maviye kayar.
static TAutoConsoleVariable<float> CVarDuskSat(TEXT("r.AISim.DuskSat"), 0.9f, TEXT("Alacakaranlik/gece genel doygunluk carpani (1 = kapali)"));
static TAutoConsoleVariable<float> CVarDuskShadowSat(TEXT("r.AISim.DuskShadowSat"), 0.5f, TEXT("Alacakaranlik/gece golge doygunluk carpani (1 = kapali)"));
static TAutoConsoleVariable<float> CVarDuskLift(TEXT("r.AISim.DuskLift"), 0.004f, TEXT("Alacakaranlik/gece golge mavi-gri kaldirma"));
static TAutoConsoleVariable<float> CVarDuskSkyLight(TEXT("r.AISim.DuskSkyLight"), 1.0f, TEXT("Alacakaranlikta gok isigi (zemin dolgusu) ek carpani (GDuskFill ile)"));
// Ozon (Chappuis bandi) alacakaranlikta yesili yutar: UE atmosferinde gok mora kayiyordu. Alacakaranlikta azalt -> turuncu ufuk.
static TAutoConsoleVariable<float> CVarDuskOzone(TEXT("r.AISim.DuskOzone"), 0.35f, TEXT("Alacakaranlikta ozon emilimi carpani (1 = kapali)"));
// Kendi bulutumuz (MI_TurkiyeCloud): ortu ve yogunluk calisma aninda; -100 = materyal degeri. Gun batimi degeri gunes +8..0 arasinda karisir.
// G12c: gunduz gok, gunesli zemine gore ~3-4 kat koyuydu (kare olcumu 0.10, gercekte ~0.3-0.5) -> gok + hava perspektifi
// parlakligi carpani; gok isigi (zemin dolgusu) ters oranla dengelenir. Mie: ufka dogru pus.
static TAutoConsoleVariable<float> CVarDaySky(TEXT("r.AISim.DaySky"), 2.2f, TEXT("Gunduz gok + hava perspektifi parlaklik carpani (1 = kapali)"));
static TAutoConsoleVariable<float> CVarDayFill(TEXT("r.AISim.DaySkyFill"), 0.35f, TEXT("DaySky artisinin gok isiginda dengelenme ussu: 1 = golge dolgusu degismez, 0 = tamami golgeye gecer"));
static TAutoConsoleVariable<float> CVarDayMie(TEXT("r.AISim.DayMie"), 1.15f, TEXT("Mie sacilim/emilim (pus) carpani (1 = seviye degeri)"));
static TAutoConsoleVariable<float> CVarCloudCover(TEXT("r.AISim.CloudCoverage"), -0.2f, TEXT("Kendi bulut ortusu (Cloud_GlobalCoverage); -100 = materyal"));
static TAutoConsoleVariable<float> CVarCloudDusk(TEXT("r.AISim.CloudDusk"), -0.15f, TEXT("Gun batimi/alacakaranlik bulut ortusu; -100 = kapali"));

namespace
{
	struct FKey2 { float X, Y; };
	template <int32 N> float EvalKeys(const FKey2 (&K)[N], float X)
	{
		if (X >= K[0].X) return K[0].Y;
		for (int32 i = 1; i < N; ++i)
			if (X >= K[i].X) return FMath::Lerp(K[i].Y, K[i - 1].Y, (X - K[i].X) / (K[i - 1].X - K[i].X));
		return K[N - 1].Y;
	}
	// Olcu: yatay aydinlik 0 derecede ~700 lx, -2 ~200, -4 ~35, -7 ~1 lx; EV + durak toplami bunu izler (gok patlamaz), kalan fark EV'den
	// alinir ki lambalar gorunsun. -3.8 derece ayni pozlamayla -6.9'dan ~5 durak parlakti (soluk Istanbul karesi).
	// gunes yuksekligi (derece) -> pozlama alt siniri (EV100) / gok kismasi (durak)
	const FKey2 GDuskMinEV[] = {{6.f, 11.f}, {4.f, 11.f}, {2.f, 9.7f}, {1.f, 8.2f}, {0.f, 6.6f}, {-1.f, 5.2f}, {-2.f, 4.2f}, {-4.f, 3.8f}, {-5.f, 3.6f}, {-6.f, 2.7f}, {-9.f, 2.f}, {-12.f, 1.f}};
	const FKey2 GDuskStops[] = {{4.f, 0.f}, {2.f, 0.9f}, {1.f, 2.2f}, {0.f, 3.4f}, {-1.f, 4.2f}, {-2.f, 4.5f}, {-4.f, 4.3f}, {-5.f, 4.1f}, {-6.f, 1.6f}, {-7.f, 0.8f}, {-9.f, 0.4f}, {-12.f, 0.f}};
	const FKey2 GDuskFill[] = {{1.f, 1.f}, {0.f, 0.7f}, {-1.f, 0.5f}, {-4.f, 1.2f}, {-5.f, 2.9f}, {-6.f, 2.5f}, {-8.f, 2.f}, {-11.f, 1.f}};      // gok isigi carpani: karanlik ucta zemin okunsun
}

bool UAISimNightSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UAISimNightSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UAISimNightSubsystem, STATGROUP_Tickables);
}

namespace
{
	/** Ultra Dynamic Sky / Weather kendi gece, gok isigi ve sis rengini surer: dokunma (TRWeather hibrit gokyuzu). */
	bool IsUdsOwned(const UActorComponent* C)
	{
		const AActor* A = C ? C->GetOwner() : nullptr;
		return A && A->GetClass()->GetName().Contains(TEXT("Ultra_Dynamic"));
	}
}

float UAISimNightSubsystem::SunElevationDeg(bool& bFound) const
{
	bFound = false;
	const UWorld* World = GetWorld();
	float Best = 0.f;
	for (TObjectIterator<UDirectionalLightComponent> It; It; ++It)
	{
		const UDirectionalLightComponent* L = *It;
		if (!IsValid(L) || L->GetWorld() != World || !L->IsVisible()) continue;
		const bool bSun = L->IsUsedAsAtmosphereSunLight();
		if (bFound && !bSun) continue;
		const FVector Dir = L->GetForwardVector();          // isik yonu (gunesten yere)
		Best = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(-Dir.Z, -1.0, 1.0)));
		bFound = true;
		if (bSun && L->GetAtmosphereSunLightIndex() == 0) break;
	}
	return Best;
}

void UAISimNightSubsystem::Tick(float DeltaTime)
{
	UWorld* World = GetWorld();
	if (!World) return;
	if (!Collection)
	{
		Collection = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Materials/MPC_AISimNight.MPC_AISimNight"));
		if (!Collection) { UE_LOG(LogTemp, Warning, TEXT("AISIMNIGHT MPC_AISimNight yok")); return; }
	}
	// ufkun altindaki gunes dikey duvarlari hala aydinlatiyor (atmosfer gecirgenligi keser ama golge yok):
	// gunes isigini -6..+1 derece arasinda sondur
	int32 NumLights = 0;
	float ElevLog = 0.f;
	for (TObjectIterator<UDirectionalLightComponent> It; It; ++It)
	{
		UDirectionalLightComponent* L = *It;
		if (!IsValid(L) || L->GetWorld() != World || !L->GetOwner() || IsUdsOwned(L)) continue;
		++NumLights;
		const FVector Dir = L->GetForwardVector();
		const float E = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(-Dir.Z, -1.0, 1.0)));
		ElevLog = E;
		FVector2f& S2 = SunValues.FindOrAdd(L);               // X gunduz siddeti, Y son yazdigimiz
		if (S2.X <= 0.f || !FMath::IsNearlyEqual(L->Intensity, S2.Y, 1e-2f)) S2.X = L->Intensity;
		if (!L->bPerPixelAtmosphereTransmittance) { L->bPerPixelAtmosphereTransmittance = true; L->MarkRenderStateDirty(); }
		const int32 Mode = CVarSunDim.GetValueOnGameThread();
		const float Dusk = FMath::Pow(2.f, -EvalKeys(GDuskStops, E) * CVarDuskDim.GetValueOnGameThread());
		const float Want = Mode == 1 ? S2.X * FMath::Square(FMath::SmoothStep(-3.f, 1.f, E)) : S2.X * Dusk;
		const bool bSurf = Mode != 2 || E > 0.3f;
		if (L->LightingChannels.bChannel0 != bSurf)
		{
			L->SetLightingChannels(bSurf, false, false);
		}
		if (!FMath::IsNearlyEqual(L->Intensity, Want, 1e-2f)) L->SetIntensity(Want);
		S2.Y = Want;
	}
	// Gunes ufkun altindayken tek katman su yansimasi (kaynagi bulunamadi: gok isigi, Lumen, SSR, alt yarikure degil)
	// pozlama acilinca denizi camgobegi parlatiyordu (alacakaranlik, ROADMAP). Histerezisle kapat/ac.
	// 23 Aralik: kaynak bulundu (motor gunesin suya giren isigina cos/Fresnel uygulamiyor, bkz. build_ocean.py SCATTER) -> varsayilan 0:
	// deniz gun batimini yansitir.
	if (NumLights > 0)
	{
		const bool bWantOff = CVarWaterReflNight.GetValueOnGameThread() != 0 && (bWaterReflOff ? ElevLog < 1.0f : ElevLog < 0.0f);
		if (bWantOff != bWaterReflOff)
		{
			bWaterReflOff = bWantOff;
			if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Water.SingleLayer.Reflection")))
				C->Set(bWantOff ? 0 : 1, ECVF_SetByCode);
		}
	}
	SunElev = NumLights > 0 ? ElevLog : 90.f;
	float Target;
	const float Forced = CVarNight.GetValueOnGameThread();
	if (Forced >= 0.f) Target = FMath::Clamp(Forced, 0.f, 1.f);
	else Target = NumLights > 0 ? (1.f - FMath::SmoothStep(-2.5f, 2.5f, ElevLog)) : 0.f;   // sokak lambalari gun batiminda yanar; -2.5 derecede tam
	LogTimer += DeltaTime;
	if (LogTimer > 5.f)
	{
		LogTimer = 0.f;
		UE_LOG(LogTemp, Display, TEXT("AISIMNIGHT elev=%.2f target=%.2f night=%.2f lights=%d mpc=%d ev=%.1f..%.1f"), ElevLog, Target, Smoothed, NumLights, Collection ? 1 : 0, LogEV.X, LogEV.Y);
	}
	Smoothed = Smoothed < 0.f ? Target : FMath::FInterpTo(Smoothed, Target, DeltaTime, 2.f);
	Night = Smoothed;
	// pozlama alt siniri gunes batmadan acilmaya baslar; otomatik pozlama gercek parlakliga uyar
	const float ExpoOpen = Forced >= 0.f ? Night : (NumLights > 0 ? 1.f - FMath::SmoothStep(-2.f, 6.f, ElevLog) : 0.f);
	UKismetMaterialLibrary::SetScalarParameterValue(World, Collection, TEXT("Night"), Night);

	{
		static IConsoleVariable* ExpOff = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ExposureOffset"));
		UTRWeatherSubsystem* const Weather = World->GetSubsystem<UTRWeatherSubsystem>();
		Overcast = FMath::FInterpTo(Overcast, Weather ? Weather->GetExposureBoost() : 0.f, DeltaTime, 0.8f);
		if (Weather) Weather->ToneDay(FMath::Clamp(Overcast / 1.5f, 0.f, 1.f) * (1.f - Night));
		const float Want = FMath::Lerp(Overcast + (Weather && !Weather->IsUdsSky() ? Weather->GetSnowLift() : 0.f), CVarNightExposure.GetValueOnGameThread(), Night);
		if (ExpOff && FMath::Abs(ExpOff->GetFloat() - Want) > 0.01f) ExpOff->Set(Want, ECVF_SetByCode);
	}
	// pozlama: gunduz degerlerini sakla, gece araligina dogru karistir
	const float EVMin = CVarNightEVMin.GetValueOnGameThread();
	const float EVMax = CVarNightEVMax.GetValueOnGameThread();
	const float NBias = CVarNightBias.GetValueOnGameThread();
	for (TActorIterator<APostProcessVolume> It(World); It; ++It)
	{
		APostProcessVolume* V = *It;
		if (!V->bUnbound) continue;
		FPostProcessSettings& S = V->Settings;
		FExposure& D = DayValues.FindOrAdd(V);
		if (D.Max == 0.f && D.Min == 0.f)
		{
			D.Min = S.AutoExposureMinBrightness;
			D.Max = S.AutoExposureMaxBrightness;
			D.Bias = S.AutoExposureBias;
		}
		S.bOverride_AutoExposureMinBrightness = S.bOverride_AutoExposureMaxBrightness = S.bOverride_AutoExposureBias = true;
		const float DuskEV = CVarDuskEV.GetValueOnGameThread();
		const float Open = FMath::Lerp(D.Min, EVMin, ExpoOpen);
		S.AutoExposureMinBrightness = (Forced >= 0.f || NumLights == 0 || DuskEV < -50.f) ? Open
			: FMath::Max(Open, FMath::Min(D.Min, EvalKeys(GDuskMinEV, ElevLog) + DuskEV));
		S.AutoExposureMaxBrightness = FMath::Max(FMath::Lerp(D.Max, EVMax, Night), S.AutoExposureMinBrightness + 0.2f);
		S.AutoExposureBias = FMath::Lerp(D.Bias, NBias, Night);

		FGrade& G = Grades.FindOrAdd(V);
		if (!G.bSet) { G.Sat = S.ColorSaturation; G.ShadowSat = S.ColorSaturationShadows; G.ShadowOff = S.ColorOffsetShadows; G.bSet = true; }
		const float A = NumLights > 0 ? 1.f - FMath::SmoothStep(-3.f, 0.5f, ElevLog) : 0.f;
		const float Sat = FMath::Lerp(1.f, CVarDuskSat.GetValueOnGameThread(), A), ShSat = FMath::Lerp(1.f, CVarDuskShadowSat.GetValueOnGameThread(), A);
		const float Lift = CVarDuskLift.GetValueOnGameThread() * A;
		S.bOverride_ColorSaturation = S.bOverride_ColorSaturationShadows = S.bOverride_ColorOffsetShadows = true;
		S.ColorSaturation = FVector4(G.Sat.X * Sat, G.Sat.Y * Sat, G.Sat.Z * Sat, G.Sat.W);
		S.ColorSaturationShadows = FVector4(G.ShadowSat.X * ShSat, G.ShadowSat.Y * ShSat, G.ShadowSat.Z * ShSat, G.ShadowSat.W);
		S.ColorOffsetShadows = G.ShadowOff + FVector4(Lift * 0.75, Lift * 0.9, Lift * 1.35, 0.0);
	}
	for (TActorIterator<APostProcessVolume> It(World); It; ++It)
		if (It->bUnbound) { LogEV = FVector2f(It->Settings.AutoExposureMinBrightness, It->Settings.AutoExposureMaxBrightness); break; }
	const float SkyMul = CVarNightSky.GetValueOnGameThread();
	for (TObjectIterator<USkyLightComponent> It; It; ++It)
	{
		USkyLightComponent* C = *It;
		if (!IsValid(C) || C->GetWorld() != World || !C->GetOwner() || IsUdsOwned(C)) continue;
		FExposure& D = DayValues.FindOrAdd(C->GetOwner());
		if (D.Max == 0.f) { D.Sky = C->Intensity; D.Max = 1.f; }
		const float DuskFill = NumLights > 0 ? EvalKeys(GDuskFill, ElevLog) * CVarDuskSkyLight.GetValueOnGameThread() : 1.f;
		const float DaySky = FMath::Lerp(1.f, CVarDaySky.GetValueOnGameThread(), NumLights > 0 ? FMath::SmoothStep(2.f, 10.f, ElevLog) : 0.f);
		const float Want = D.Sky * FMath::Lerp(1.f, SkyMul, Night) * (ElevLog < 1.f ? DuskFill : 1.f) * FMath::Pow(FMath::Max(DaySky, 0.1f), -CVarDayFill.GetValueOnGameThread());
		if (!FMath::IsNearlyEqual(C->Intensity, Want, 1e-3f)) C->SetIntensity(Want);

		FLinearColor Low = C->LowerHemisphereColor;
		bool bSolid = false;
		if (const float K = CVarGroundBounce.GetValueOnGameThread(); K > 0.f && NumLights > 0)
		{
			float Lux = 0.f;
			for (const auto& P : SunValues) if (P.Key.IsValid()) Lux = FMath::Max(Lux, P.Value.X);
			const float Sin = FMath::Max(0.f, FMath::Sin(FMath::DegreesToRadians(ElevLog)));
			// atmosfer gecirgenligi (yaklasik, optik kalinlik 0.13 / sin) ve alcak guneste sicak ton
			const float T = Sin > 0.f ? FMath::Exp(-0.13f / FMath::Max(Sin, 0.04f)) : 0.f;
			const FLinearColor Sun(1.f, FMath::Lerp(0.72f, 0.94f, FMath::Sqrt(Sin)), FMath::Lerp(0.42f, 0.86f, FMath::Sqrt(Sin)));
			const FLinearColor Albedo(0.155f, 0.140f, 0.118f);
			// kentte zeminin bir bolumu golgede: gunes payi 0.55; gok aydinligi ~ 0.12 x gunes
			const FLinearColor Lit = Sun * (Lux * Sin * T * 0.55f) + FLinearColor(0.75f, 0.9f, 1.15f) * (Lux * 0.10f * FMath::Sqrt(Sin));
			Low = FLinearColor(Albedo.R * Lit.R, Albedo.G * Lit.G, Albedo.B * Lit.B) * (K / PI);
			bSolid = Low.G > 0.f;
		}
		const FLinearColor Old = C->LowerHemisphereColor;
		if (FMath::Abs(Low.G - Old.G) > 0.03f * FMath::Max(Low.G, Old.G) || (bool)C->bLowerHemisphereIsBlack != bSolid)
		{
			C->bLowerHemisphereIsBlack = bSolid;
			C->SetLowerHemisphereColor(Low);
			C->MarkRenderStateDirty();
			UE_LOG(LogTemp, Display, TEXT("AISIMNIGHT zemin sekmesi %s (gunes %.1f derece)"), *Low.ToString(), ElevLog);
		}
	}

	for (TObjectIterator<USkyAtmosphereComponent> It; It; ++It)
	{
		USkyAtmosphereComponent* C = *It;
		if (!IsValid(C) || C->GetWorld() != World || !C->GetOwner() || IsUdsOwned(C)) continue;
		FVector2f& O = OzoneValues.FindOrAdd(C);               // X gunduz degeri, Y son yazdigimiz
		if (O.X == 0.f) O = FVector2f(C->OtherAbsorptionScale, C->OtherAbsorptionScale);
		const float A = NumLights > 0 ? 1.f - FMath::SmoothStep(-1.f, 4.f, ElevLog) : 0.f;
		const float Want = O.X * FMath::Lerp(1.f, CVarDuskOzone.GetValueOnGameThread(), A);
		if (FMath::Abs(Want - O.Y) > 0.01f * O.X) { C->SetOtherAbsorptionScale(Want); O.Y = Want; }
		const float DaySky = FMath::Lerp(1.f, CVarDaySky.GetValueOnGameThread(), NumLights > 0 ? FMath::SmoothStep(2.f, 10.f, ElevLog) : 0.f);
		if (FMath::Abs(C->SkyAndAerialPerspectiveLuminanceFactor.G - DaySky) > 0.01f)
			C->SetSkyAndAerialPerspectiveLuminanceFactor(FLinearColor(DaySky, DaySky, DaySky));
		FVector2f& M = MieValues.FindOrAdd(C);
		if (M.X == 0.f) M = FVector2f(C->MieScatteringScale, C->MieAbsorptionScale);
		float MieWant = M.X * CVarDayMie.GetValueOnGameThread(), MieShare = M.X > 0.f ? M.Y / M.X : 0.1f;
		if (AirSeen > 0.0)
		{
			// Görüş uzaklığında kontrast %2'ye iner: toplam 3,912 / V. Gazın yeşildeki payı (0,0136/km) düşülür, kalanı parçacıkların saçması ve soğurmasıdır.
			const double Up = FMath::Clamp(AirGround / 1000.0, 0.0, 4.0), Gas = 0.0136 * FMath::Exp(-Up / 8.0);
			const double Aim = FMath::Clamp((3912.0 / AirSeen - Gas) / (1.0 + MieShare) * FMath::Exp(Up / C->MieExponentialDistribution), 0.004, 2.0);
			AirMie = AirMie <= 0.0 ? Aim : FMath::Lerp(AirMie, Aim, 1.0 - FMath::Exp(-DeltaTime / 1.5));
			MieWant = float(AirMie);
		}
		else AirMie = 0.0;
		if (FMath::Abs(C->MieScatteringScale - MieWant) > 0.005f * M.X)
		{
			C->SetMieScatteringScale(MieWant);
			C->SetMieAbsorptionScale(MieWant * MieShare);
			// Yaz havasının ince tozu maviyi kırmızıdan çok saçar (dalga boyunun -1 kuvveti): uzaklar mor-gri değil, açık mavi-beyaz solar.
			C->SetMieScattering(AirSeen > 0.0 ? FLinearColor(0.85f, 1.f, 1.22f) : FLinearColor::White);
		}
	}

	// kendi bulutumuz: ortu calisma aninda (deneme + gun batimi)
	const float CovSet = CVarCloudCover.GetValueOnGameThread(), CovDusk = CVarCloudDusk.GetValueOnGameThread();
	if (CloudMid.IsValid() || CovSet > -50.f || CovDusk > -50.f)
	{
		for (TObjectIterator<UVolumetricCloudComponent> It; It && !CloudMid.IsValid(); ++It)
		{
			UVolumetricCloudComponent* C = *It;
			UMaterialInterface* M = IsValid(C) && C->GetWorld() == World && !IsUdsOwned(C) ? C->GetMaterial() : nullptr;
			if (!M || !M->GetScalarParameterValue(FHashedMaterialParameterInfo(TEXT("Cloud_GlobalCoverage")), CloudBase)) continue;
			UMaterialInstanceDynamic* D = UMaterialInstanceDynamic::Create(M, C);
			C->SetMaterial(D);
			CloudMid = D;
			CloudNow = -99.f;
		}
		if (CloudMid.IsValid())
		{
			const float Day = CovSet > -50.f ? CovSet : CloudBase;
			const float Want = CovDusk > -50.f && NumLights > 0 ? FMath::Lerp(CovDusk, Day, FMath::SmoothStep(0.f, 8.f, ElevLog)) : Day;
			if (!FMath::IsNearlyEqual(Want, CloudNow, 1e-3f)) { CloudMid->SetScalarParameterValue(TEXT("Cloud_GlobalCoverage"), Want); CloudNow = Want; }
		}
	}

	// sis: gunduz sacilim rengi mutlak parlaklik -> gece gri perde. Sehir isik kirliligi tonuna indir.
	const float FogL = CVarNightFog.GetValueOnGameThread();
	const auto* Hazy = World->GetSubsystem<UTRWeatherSubsystem>();
	for (TObjectIterator<UExponentialHeightFogComponent> It; It; ++It)
	{
		UExponentialHeightFogComponent* F = *It;
		if (!IsValid(F) || F->GetWorld() != World || IsUdsOwned(F)) continue;
		FFogDay& D = FogValues.FindOrAdd(F);
		if (!D.bSet) { D.In = F->FogInscatteringLuminance; D.Dir = F->DirectionalInscatteringLuminance; D.bSet = true; }
		const FLinearColor NightIn(FogL, FogL * 0.72f, FogL * 0.48f, 1.f);
		const FLinearColor In = Hazy ? Hazy->Dusty(FMath::Lerp(D.In, NightIn, Night)) : FMath::Lerp(D.In, NightIn, Night);
		const FLinearColor Dir = Hazy ? Hazy->Dusty(D.Dir * (1.f - Night)) : D.Dir * (1.f - Night);
		if (!In.Equals(F->FogInscatteringLuminance, 1e-4f)) F->SetFogInscatteringColor(In);
		if (!Dir.Equals(F->DirectionalInscatteringLuminance, 1e-4f)) F->SetDirectionalInscatteringColor(Dir);
	}
}

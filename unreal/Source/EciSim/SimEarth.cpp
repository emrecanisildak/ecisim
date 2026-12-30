#include "SimEarth.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/PrimitiveComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Scene.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "AISimNight.h"
#include "SimEntity.h"
#include "SimWorldSubsystem.h"
#include "TRActors.h"
#include "TRFlora.h"
#include "TRGeo.h"
#include "TRStreamingSubsystem.h"
#include "TRTraffic.h"
#include "TRWeather.h"

namespace
{
	/** x kuzey, y doğu, z yukarı. */
	FTransform NorthEastUp(AActor* Georeference, const FVector& At)
	{
		const FMatrix M = FTRGeo::EsuToUnreal(Georeference, At);
		return FTransform(FMatrix(-M.GetScaledAxis(EAxis::Y).GetSafeNormal(), M.GetScaledAxis(EAxis::X).GetSafeNormal(), M.GetScaledAxis(EAxis::Z).GetSafeNormal(), At));
	}

	/** Gölün o noktadaki yüksekliği, m. Çarpışması ecisim.ps1'deki -TRPhysics ile açılır; yoksa su bilinmez. */
	TOptional<double> WaterLevel(UWorld& World, AActor* Georeference, double Latitude, double Longitude, double Height)
	{
		static TWeakObjectPtr<AActor> Water;
		static double Next = 0;
		if (const double Now = FPlatformTime::Seconds(); !Water.IsValid() && Now > Next)
		{
			Next = Now + 2;
			TArray<AActor*> All;
			FTRGeo::GetTilesets(&World, All);
			for (AActor* T : All)
				if (FTRGeo::LayerOf(T).StartsWith(TEXT("water"))) Water = T;
		}
		if (!Water.IsValid()) return {};
		const FVector Low = FTRGeo::ToUnreal(Georeference, Longitude, Latitude, Height - 120), High = FTRGeo::ToUnreal(Georeference, Longitude, Latitude, Height + 15);
		TInlineComponentArray<UPrimitiveComponent*> Pieces(Water.Get());
		for (UPrimitiveComponent* Piece : Pieces)
			if (FHitResult Hit; Piece->IsVisible() && Piece->IsCollisionEnabled() && Piece->Bounds.GetBox().IsInsideXY(Low) && (Piece->LineTraceComponent(Hit, High, Low, FCollisionQueryParams()) || Piece->LineTraceComponent(Hit, Low, High, FCollisionQueryParams())))
				return FTRGeo::ToLonLatAlt(Georeference, Hit.ImpactPoint).Z;
		return {};
	}

	/** Tekerin ve ayağın altındaki zemin: arazi, yol, tretuvar, bahçe, pist ve apron. Çatı, balkon, ağaç ve köprü altı sayılmaz. */
	TOptional<FSimGround> DrawnGround(UWorld& World, AActor* Georeference, double Latitude, double Longitude, double Height)
	{
		enum class ELayer : uint8 { None, Ground, Road, Yard };
		static TMap<TWeakObjectPtr<AActor>, ELayer> Known;
		TArray<FHitResult> Hits;
		World.LineTraceMultiByObjectType(Hits, FTRGeo::ToUnreal(Georeference, Longitude, Latitude, Height + 15), FTRGeo::ToUnreal(Georeference, Longitude, Latitude, Height - 120),
			FCollisionObjectQueryParams(FCollisionObjectQueryParams::AllStaticObjects));
		TOptional<FSimGround> Highest;
		TArray<double, TInlineAllocator<8>> Yards;
		for (const FHitResult& Hit : Hits)
		{
			AActor* const Owner = Hit.GetActor();
			if (!Owner) continue;
			const ELayer* Kind = Known.Find(Owner);
			if (!Kind)
			{
				const FString Layer = FTRGeo::IsTileset(Owner) ? FTRGeo::LayerOf(Owner) : FString();
				Kind = &Known.Add(Owner, Layer.StartsWith(TEXT("base")) ? ELayer::Ground : Layer.StartsWith(TEXT("roads")) ? ELayer::Road : Layer.StartsWith(TEXT("facades")) || Layer.StartsWith(TEXT("airports")) ? ELayer::Yard : ELayer::None);
			}
			if (*Kind == ELayer::None) continue;
			const double Z = FTRGeo::ToLonLatAlt(Georeference, Hit.ImpactPoint).Z;
			if (*Kind != ELayer::Yard)
			{
				const FVector Up = FVector(Hit.ImpactNormal) * (Hit.ImpactNormal.Z < 0 ? -1 : 1);
				if (!Highest || Z > Highest->Height) Highest = FSimGround{Z, Up, *Kind == ELayer::Ground};
			}
			else if (FMath::Abs(Hit.ImpactNormal.Z) > 0.8) Yards.Add(Z);
		}
		// Bahçe ve tretuvar cephe, pist ve apron havalimanı katmanındadır; aynı katmanlardaki balkon ve çatılar yükseklikten ayrılır.
		if (Highest)
			for (const double Base = Highest->Height; const double Z : Yards)
				if (Z < Base + 0.6 && Z > Highest->Height) Highest = FSimGround{Z, FVector::UpVector, false};

		if (const TOptional<double> Lake = WaterLevel(World, Georeference, Latitude, Longitude, Height); Lake && (!Highest || *Lake > Highest->Height)) return FSimGround{*Lake, FVector::UpVector, false, true};
		return Highest;
	}

	FString SkyFor(const FSimWeather& W)
	{
		if (W.Rain > 0.05) return W.bThunder ? TEXT("Rain_Thunderstorm") : W.Rain > 0.35 ? TEXT("Rain") : TEXT("Rain_Light");
		if (W.Snow > 0.05) return W.Snow > 0.6 && W.Visibility < 1500 ? TEXT("Snow_Blizzard") : W.Snow > 0.3 ? TEXT("Snow") : TEXT("Snow_Light");
		if (W.Dust > 0.15) return W.Dust > 0.55 ? TEXT("Sand_Dust_Storm") : TEXT("Sand_Dust_Calm");
		if (W.Visibility < 1500) return TEXT("Foggy");
		return W.Cloud > 0.85 ? TEXT("Overcast") : W.Cloud > 0.55 ? TEXT("Cloudy") : W.Cloud > 0.15 ? TEXT("Partly_Cloudy") : TEXT("Clear_Skies");
	}

	/** Güneş bu yükseklikteyken yerel güneş saati, öğleden sonra. O yüksekliğe çıkmıyorsa öğle, inmiyorsa gece yarısı. */
	double HourFor(double HeightDeg, double Latitude, const FDateTime& Day)
	{
		const double Tilt = FMath::DegreesToRadians(-23.44 * FMath::Cos(UE_TWO_PI * (Day.GetDayOfYear() + 10) / 365.0)), Lat = FMath::DegreesToRadians(Latitude);
		const double Cos = (FMath::Sin(FMath::DegreesToRadians(HeightDeg)) - FMath::Sin(Lat) * FMath::Sin(Tilt)) / (FMath::Cos(Lat) * FMath::Cos(Tilt));
		return 12 + FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Cos, -1.0, 1.0))) / 15;
	}

	TSharedPtr<FJsonObject> Starts()
	{
		static TSharedPtr<FJsonObject> Root;
		FString Text;
		const FString File = FPaths::ProjectDir() / TEXT("Data/baslangic.json");
		if (!Root && (!FFileHelper::LoadFileToString(Text, *File) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root)))
			UE_LOG(LogTemp, Error, TEXT("başlangıç yerleri okunamadı: %s"), *File);
		return Root;
	}
}

bool FSimEarth::Find(UWorld& InWorld)
{
	World = &InWorld;
	Georeference = FTRGeo::FindGeoreference(&InWorld);
	return IsFound();
}

FString FSimEarth::Load(const FString& File)
{
	auto* Sim = World->GetSubsystem<USimWorldSubsystem>();
	FSimGlobe Globe;
	Globe.Frame = [Geo = Georeference](double Latitude, double Longitude, double Height) { return NorthEastUp(Geo.Get(), FTRGeo::ToUnreal(Geo.Get(), Longitude, Latitude, Height)); };
	Globe.Bare = [In = World](double Latitude, double Longitude, double Radius) { if (auto* Flora = In->GetSubsystem<UTRFloraSubsystem>()) Flora->Bare(Longitude, Latitude, Radius); };
	Globe.Cover = [In = World](double Latitude, double Longitude) { const auto* Flora = In->GetSubsystem<UTRFloraSubsystem>(); return Flora ? Flora->CoverAt(Longitude, Latitude) : FIntPoint(-1, 0); };
	Globe.Strip = [In = World](uint32 Fire, const FBox& Area, TFunction<bool(const FVector&)> Gone) { if (auto* Flora = In->GetSubsystem<UTRFloraSubsystem>()) Flora->Burn(Fire, Area, MoveTemp(Gone)); };
	Globe.Surface = [Geo = Georeference, In = World](double Latitude, double Longitude, double Height) { return DrawnGround(*In, Geo.Get(), Latitude, Longitude, Height); };
	if (FString Problem = Sim->LoadScenario(File, Globe); !Problem.IsEmpty()) return Problem;
	const FVector2D Center = Sim->GetCenter();
	UTRStreamingSubsystem::OnRebase().Broadcast(false);
	FTRGeo::SetOrigin(Georeference.Get(), Center.Y, Center.X, 0);
	UTRStreamingSubsystem::OnRebase().Broadcast(true);
	if (auto* Flora = World->GetSubsystem<UTRFloraSubsystem>()) Flora->SetAnchor(Center.Y, Center.X);
	return FString();
}

void FSimEarth::Adopt(ASimEntity& Entity)
{
	Entity.ApplyVisual(1);
	FTRActors::List().AddUnique(&Entity);
}

void FSimEarth::FeedSolids()
{
	auto* Flora = World->GetSubsystem<UTRFloraSubsystem>();
	auto* Sim = World->GetSubsystem<USimWorldSubsystem>();
	const double Now = FPlatformTime::Seconds();
	if (!Flora || !Sim || (Now < NextSolids && HeldSince < 0 && Sim->GetRate() <= 2)) return;
	NextSolids = Now + 0.25;
	TArray<FVector2D> Places;
	for (const ASimEntity* Entity : Sim->GetEntities())
	{
		const FString Motion = Entity->GetMotion();
		if (Motion != TEXT("ground") && Motion != TEXT("human")) continue;
		const FVector At = FTRGeo::ToLonLatAlt(Georeference.Get(), Entity->GetActorLocation());
		Places.Emplace(At.X, At.Y);
	}
	TArray<FTRSolid> Found;
	const bool bNear = Flora->CollectSolids(Places, 40 + Sim->GetRate(), 200, Found);
	if (!Found.IsEmpty()) AddSolids(*Sim, *Flora, Found);

	// Yakındaki kayalar hazır değilken simülasyon bekler: sonuç bilgisayarın hızına ve oynatma hızına bağlı kalmaz.
	const bool bWait = Now >= NoHoldUntil && (!bNear || (HeldSince >= 0 && !Sim->AreSolidsReady()));
	if (!bWait) HeldSince = -1;
	else if (HeldSince < 0) HeldSince = Now;
	else if (Now - HeldSince > 10)
	{
		UE_LOG(LogTemp, Warning, TEXT("çevredeki kayalar 10 saniyede hazırlanamadı, beklenmeden sürüyor"));
		NoHoldUntil = Now + 60, HeldSince = -1;
	}
	Sim->SetHeld(HeldSince >= 0);
}

void FSimEarth::AddSolids(USimWorldSubsystem& Sim, const UTRFloraSubsystem& Flora, const TArray<FTRSolid>& Found)
{
	FSimSolids Solids;
	for (const FTRSolidShape& S : Flora.GetSolidShapes()) Solids.Shapes.Add({S.X0, S.Y0, S.StepX, S.StepY, S.Rows, S.Columns, S.Top});
	for (const FTRSolid& S : Found) Solids.Items.Add({S.Latitude, S.Longitude, S.Turn, S.Scale, S.Shape});
	SolidCount += Found.Num();
	UE_LOG(LogTemp, Verbose, TEXT("çarpışan kaya: +%d, toplam %d"), Found.Num(), SolidCount);
	Sim.AddSolids(MoveTemp(Solids));
}

void FSimEarth::Tick()
{
	if (!IsFound() || !World.IsValid()) return;
	FeedSolids();
	const auto* Sim = World->GetSubsystem<USimWorldSubsystem>();
	auto* Weather = World->GetSubsystem<UTRWeatherSubsystem>();
	const APlayerController* Player = World->GetFirstPlayerController();
	const double Now = World->GetTimeSeconds();
	FDateTime Clock;
	if (Sim) Fronts.Tick(*World, *Georeference.Get(), *Sim);
	if (auto* Traffic = World->GetSubsystem<UTRTrafficSubsystem>(); Traffic && Sim) Traffic->SetRate(HeldSince >= 0 ? 0 : Sim->GetRate());
	if (!Sim || !Weather || !Player || !Player->PlayerCameraManager || Now < NextLook || !Sim->GetClock(Clock)) return;
	NextLook = Now + 0.5;

	const double Hour = HeldHour >= 0 ? HeldHour : Clock.GetTimeOfDay().GetTotalHours();
	if (FMath::Abs(Hour - SunHour) > 0.01)
	{
		const FVector2D Center = Sim->GetCenter();
		Weather->SetPlace(Center.X, Center.Y, Sim->GetTimeZone());
		Weather->SetDate(Clock.GetYear(), Clock.GetMonth(), Clock.GetDay());
		Weather->SetTimeOfDay(Hour);
		SunHour = Hour;
	}

	// Gökyüzü kameranın bulunduğu yerin havasıdır. Bölge sınırında gidip gelirken titremesin diye birkaç saniye beklenir.
	const bool bFirst = Sky.IsEmpty();
	const FVector At = FTRGeo::ToLonLatAlt(Georeference.Get(), Player->PlayerCameraManager->GetCameraLocation());
	FSimWeather Here = Sim->GetWeather(At.Y, At.X, At.Z);
	if (Here.Dust > 0)
	{
		// Toz yerden birkaç yüz metreye kadar yoğundur; üstüne çıkınca hava açılır.
		const double Ground = GroundUnder(Player->PlayerCameraManager->GetCameraLocation()).Get(0), Up = (Player->PlayerCameraManager->GetCameraLocation().Z - Ground) / 100, Top = 500 + 900 * Here.Dust;
		const double Clear = FMath::SmoothStep(0.8 * Top, 1.3 * Top, Up);
		Here.Dust *= 1 - Clear;
		Here.Visibility = FMath::Lerp(Here.Visibility, FMath::Max(Here.Visibility, 40000.0), Clear);
	}
	// Görüş 12 km'den kısaysa sis tam o uzaklığa göre kurulur. Açık havanın pusu sim.haze ile açılır: 1 senaryonun görüşü, daha büyüğü metre olarak görüş.
	static TAutoConsoleVariable<float> Haze(TEXT("sim.haze"), 0.f, TEXT("Açık havada pus: 0 gökyüzünün kendi pusu, 1 senaryonun görüşü, 1000 ve üstü görüş (m)"), ECVF_Default);
	const double Asked = Haze.GetValueOnGameThread(), Seen = Asked >= 1000 ? FMath::Min(Here.Visibility, Asked) : Here.Visibility;
	Weather->SetVisibility(Here.Visibility < 12000 ? Here.Visibility : 0, Here.Dust > 0.1 ? 350 + 500 * Here.Dust : Here.Rain + Here.Snow > 0.05 ? 1500 : 130, Here.Dust);
	if (auto* Night = World->GetSubsystem<UAISimNightSubsystem>())
	{
		const FVector2D Middle = Sim->GetCenter();  // bölgenin tabanı: tepelerin üstünden geçerken pus değişmesin
		Night->SetAir(Asked > 0 && Here.Visibility >= 12000 ? Seen : 0, Sim->Locate(Middle.X, Middle.Y, 0).Z / 100);
	}
	Weather->SetSnowCover(Here.SnowCover);
	const FString Wanted = SkyFor(Here);
	if (Wanted != NextSky) NextSky = Wanted, NextSkySince = Now;
	if (NextSky == Sky || (!bFirst && Now - NextSkySince < 3)) return;
	Weather->SetWeather(NextSky, bFirst ? 0 : 12);
	Sky = NextSky;
}

void FSimEarth::HoldSun(double HeightDeg)
{
	FDateTime Clock;
	auto* Sim = World.IsValid() ? World->GetSubsystem<USimWorldSubsystem>() : nullptr;
	if (!IsFound() || !Sim || !Sim->GetClock(Clock)) return;
	Sim->HoldSun(HeightDeg);
	const FVector2D Center = Sim->GetCenter();
	// Güneş saatinden bölge saatine: boylam farkı (derece başına dört dakika). Zaman denklemi birkaç dakikadır, atlanır.
	HeldHour = FMath::Fmod(HourFor(HeightDeg, Center.X, Clock) + 24 + Sim->GetTimeZone() - Center.Y / 15, 24.0);
	NextLook = 0;
}

bool FSimEarth::GetStart(const FString& Motion, FPlace& Out) const
{
	const auto* Sim = World.IsValid() ? World->GetSubsystem<USimWorldSubsystem>() : nullptr;
	const TSharedPtr<FJsonObject> Root = Starts();
	const TSharedPtr<FJsonObject>* Item = nullptr;
	if (!IsFound() || !Sim || !Root || !Root->TryGetObjectField(Motion, Item)) return false;
	FString Runway;
	if ((*Item)->TryGetStringField(TEXT("pist"), Runway))
	{
		if (!Sim->GetRunway(Runway, Out.Location, Out.Heading)) return false;
		double Ahead = 0;
		(*Item)->TryGetNumberField(TEXT("ileri_m"), Ahead);
		Out.Location = Sim->OnGround(Out.Location + FRotator(0, Out.Heading, 0).Vector() * Ahead * 100, 0);
	}
	else
	{
		Out.Location = Sim->Locate((*Item)->GetNumberField(TEXT("enlem")), (*Item)->GetNumberField(TEXT("boylam")), 0);
		Out.Heading = (*Item)->GetNumberField(TEXT("yon"));
	}
	Out.Spacing = (*Item)->GetNumberField(TEXT("aralik_m")) * 100;
	return true;
}

bool FSimEarth::GetAirStart(const FString& Motion, FPlace& Out) const
{
	const auto* Sim = World.IsValid() ? World->GetSubsystem<USimWorldSubsystem>() : nullptr;
	const TSharedPtr<FJsonObject> Root = Starts();
	const TSharedPtr<FJsonObject>*Item = nullptr, *Heights = nullptr;
	double Height = 0;
	if (!IsFound() || !Sim || !Root || !Root->TryGetObjectField(TEXT("hava"), Item) || !(*Item)->TryGetObjectField(TEXT("yukseklik_m"), Heights) || !(*Heights)->TryGetNumberField(Motion, Height)) return false;
	Out.Location = Sim->Locate((*Item)->GetNumberField(TEXT("enlem")), (*Item)->GetNumberField(TEXT("boylam")), Height);
	Out.Heading = (*Item)->GetNumberField(TEXT("yon"));
	return true;
}

FTransform FSimEarth::Place(const FPlace& At) const
{
	const auto* Sim = World.IsValid() ? World->GetSubsystem<USimWorldSubsystem>() : nullptr;
	return Sim ? Sim->Place(At.Location, At.Heading) : FTransform(FRotator(0, At.Heading, 0), At.Location);
}

void FSimEarth::KeepClear(const ASimEntity& Entity, const FVector& Focus, FVector& Eye)
{
	const UWorld* In = Entity.GetWorld();
	FHitResult Wall, Hit;
	FCollisionQueryParams Skip(NAME_None, false, &Entity);
	if (In->LineTraceSingleByObjectType(Wall, Focus, Eye, FCollisionObjectQueryParams(ECC_WorldStatic), Skip) && FTRGeo::IsTileset(Wall.GetActor()) && !FTRGeo::LayerOf(Wall.GetActor()).StartsWith(TEXT("base")))
		Eye = Focus + (Eye - Focus) * FMath::Max(0.25, Wall.Time * 0.92);
	if (In->LineTraceSingleByObjectType(Hit, Eye + FVector(0, 0, 3000), Eye - FVector(0, 0, 120), FCollisionObjectQueryParams(FCollisionObjectQueryParams::AllStaticObjects)) && Hit.ImpactPoint.Z < Focus.Z + 3000)
		Eye.Z = FMath::Max(Eye.Z, Hit.ImpactPoint.Z + 120);
}

void FSimEarth::Light(FPostProcessSettings& Out, bool bEye, double Pitch)
{
	// Lumen Cesium döşemelerini görmez: dışarıdan bakarken görüntüyü değiştirmez, 1,6 ms ister. Kabinin içi ise onunla aydınlanır.
	Out.bOverride_DynamicGlobalIlluminationMethod = Out.bOverride_ReflectionMethod = !bEye;
	Out.DynamicGlobalIlluminationMethod = EDynamicGlobalIlluminationMethod::None;
	Out.ReflectionMethod = EReflectionMethod::ScreenSpace;
	// Ekrandan yansıtma suyun üstündeki uçağı sonsuz kalın sanır, altına dikey koyu çizgiler çeker. Aşağı bakarken yansıtacağı tepeler zaten görünmez: söner.
	Out.bOverride_ScreenSpaceReflectionIntensity = !bEye;
	Out.ScreenSpaceReflectionIntensity = 100 * FMath::Clamp((FRotator::NormalizeAxis(Pitch) + 14) / 6, 0.0, 1.0);
	// Camın içeriyi yansıtması dışarıdan bakarken iyi durur; içeriden pilotun kendi kaskı görüşün ortasına düşer.
	Out.bOverride_LumenFrontLayerTranslucencyReflections = bEye;
	Out.LumenFrontLayerTranslucencyReflections = false;
	// Dışarısı parlakken göz tablayı da seçer.
	Out.bOverride_LocalExposureShadowContrastScale = bEye;
	Out.LocalExposureShadowContrastScale = 0.55f;
	// Kabinde göstergelerin çizimi karenin ekran kartı dışındaki payını uzatır: iç çözünürlük o kadar kısa süreye ayarlanır.
	static bool bWasEye = false;
	static float Usual = 0;
	if (IConsoleVariable* Budget = IConsoleManager::Get().FindConsoleVariable(TEXT("r.DynamicRes.FrameTimeBudget")); Budget && bEye != bWasEye)
	{
		if (bEye) Usual = Budget->GetFloat();
		Budget->Set(bEye ? Usual - 0.8f : Usual, ECVF_SetByGameSetting);
		bWasEye = bEye;
	}
}

TOptional<double> FSimEarth::GroundUnder(const FVector& At) const
{
	if (!IsFound() || !World.IsValid()) return {};
	const FVector Where = FTRGeo::ToLonLatAlt(Georeference.Get(), At);
	const TOptional<FSimGround> Ground = DrawnGround(*World, Georeference.Get(), Where.Y, Where.X, Where.Z);
	if (!Ground) return {};
	return FTRGeo::ToUnreal(Georeference.Get(), Where.X, Where.Y, Ground->Height).Z;
}

bool FSimEarth::IsLoaded() const
{
	const auto* Tiles = World.IsValid() ? World->GetSubsystem<UTRStreamingSubsystem>() : nullptr;
	return !Tiles || Tiles->GetMinLoadProgress() >= 99.9;
}

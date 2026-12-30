#include "SimSensorFeed.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "SimEntity.h"
#include "SimPod.h"
#include "SimWorldSubsystem.h"
#include "AISimNight.h"
#include "TRGeo.h"
#include "TRPeople.h"
#include "TRTraffic.h"
#include "TRWeather.h"
#include "UObject/UObjectIterator.h"

namespace
{
	/** Konya'nın aylık ortalama sıcaklığı, °C (Meteoroloji Genel Müdürlüğü uzun yıllar ortalamasına yakın). */
	constexpr double MonthMean[] = {-0.2, 1.3, 5.7, 11.0, 15.8, 20.2, 23.6, 23.2, 18.6, 12.5, 6.2, 1.7};

	double MeanAir(double Month)  // 1,0: ocak ortası
	{
		const double At = FMath::Fmod(Month - 1 + 12, 12.0);
		const int32 I = FMath::FloorToInt32(At);
		return 273.15 + FMath::Lerp(MonthMean[I], MonthMean[(I + 1) % 12], At - I);
	}

	/** Ultra Dynamic Weather ön ayarı: bulut, yağmur, kar, toz, görüş (m). */
	struct FPreset { const TCHAR* Name; double Cloud, Rain, Snow, Dust, Far; };
	constexpr FPreset Presets[] = {{TEXT("Clear_Skies"), 0, 0, 0, 0, 0}, {TEXT("Partly_Cloudy"), 0.3, 0, 0, 0, 0}, {TEXT("Cloudy"), 0.7, 0, 0, 0, 0}, {TEXT("Overcast"), 1, 0, 0, 0, 0}, {TEXT("Foggy"), 0.95, 0, 0, 0, 700}, {TEXT("Rain_Light"), 1, 0.25, 0, 0, 9000},
		{TEXT("Rain"), 1, 0.6, 0, 0, 5000}, {TEXT("Rain_Thunderstorm"), 1, 1, 0, 0, 3000}, {TEXT("Snow_Light"), 1, 0, 0.25, 0, 5000}, {TEXT("Snow"), 1, 0, 0.6, 0, 2500}, {TEXT("Snow_Blizzard"), 1, 0, 1, 0, 700},
		{TEXT("Sand_Dust_Calm"), 0.4, 0, 0, 0.4, 5000}, {TEXT("Sand_Dust_Storm"), 0.7, 0, 0, 1, 1200}};

	/** Isı görüntüsü 8 ve 11 bitlik geçmişte basamaklanır: kenar yumuşatma tam duyarlıkla saklar. */
	void KeepPrecision(bool bOn)
	{
		static TMap<FString, int32> Usual;
		for (const TCHAR* Name : {TEXT("r.TSR.History.R11G11B10"), TEXT("r.TemporalAA.R11G11B10History")})
			if (IConsoleVariable* Setting = IConsoleManager::Get().FindConsoleVariable(Name))
			{
				if (!Usual.Contains(Name)) Usual.Add(Name, Setting->GetInt());
				Setting->Set(bOn ? 0 : Usual[Name], ECVF_SetByConsole);
			}
	}
}

void USimSensorFeed::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	// Kamera ve araçlar yerlerini aldıktan sonra: ısı kaynakları gövdenin tam üstüne düşer.
	Handle = FWorldDelegates::OnWorldPostActorTick.AddUObject(this, &USimSensorFeed::Step);
}

void USimSensorFeed::Deinitialize()
{
	FWorldDelegates::OnWorldPostActorTick.Remove(Handle);
	SimSensor::Submit(FSimSensorFrame());
	Super::Deinitialize();
}

void USimSensorFeed::NextMode(int32 Step)
{
	constexpr int32 Count = static_cast<int32>(ESimSensor::Num);
	SimSensor::SetMode(static_cast<ESimSensor>((static_cast<int32>(SimSensor::GetMode()) + Step + Count) % Count));
}

FString USimSensorFeed::ModeName(ESimSensor Mode)
{
	constexpr const TCHAR* Names[] = {TEXT("GÜNDÜZ"), TEXT("IR BEYAZ SICAK"), TEXT("IR SİYAH SICAK"), TEXT("GECE GÖRÜŞ YEŞİL"), TEXT("GECE GÖRÜŞ BEYAZ")};
	return Names[static_cast<int32>(Mode)];
}

void USimSensorFeed::Step(UWorld* World, ELevelTick Type, float DeltaTime)
{
	if (World != GetWorld()) return;
	const ESimSensor Mode = SimSensor::GetMode();
	const APlayerController* const Player = World->GetFirstPlayerController();
	if (Mode == ESimSensor::Day || !Player || !Player->PlayerCameraManager)
	{
		if (bOn) Release();
		return;
	}
	if (!bOn)
	{
		bOn = true;
		KeepPrecision(true);
	}
	FSimSensorFrame Frame;
	Frame.Mode = Mode;
	Frame.Time = World->GetRealTimeSeconds();
	Frame.bPod = FSimPod::IsLooking();
	LookAtSky(Frame);
	if (const auto* Sim = World->GetSubsystem<USimWorldSubsystem>())
		for (const ASimEntity* Entity : Sim->GetEntities()) Frame.bGoggles |= Entity && Entity->IsEyeView();
	if (SimSensor::IsThermal(Mode))
	{
		AddBodies(Frame);
		if (const auto* Sim = World->GetSubsystem<USimWorldSubsystem>()) Sim->AddHeat(Frame);
	}
	SimSensor::Submit(MoveTemp(Frame));
}

void USimSensorFeed::Release()
{
	bOn = false;
	KeepPrecision(false);
	for (const auto& [Entity, Number] : Numbers)
		if (Entity.IsValid()) Mark(*Entity, 0);
	Numbers.Reset();
	if (auto* Traffic = GetWorld()->GetSubsystem<UTRTrafficSubsystem>()) Traffic->MarkForSensor(0);
	if (auto* People = GetWorld()->GetSubsystem<UTRPeopleSubsystem>()) People->MarkForSensor(0);
	SimSensor::Submit(FSimSensorFrame());
}

void USimSensorFeed::LookAtSky(FSimSensorFrame& Frame)
{
	UWorld* const World = GetWorld();
	const FVector Eye = World->GetFirstPlayerController()->PlayerCameraManager->GetCameraLocation();
	const double Now = World->GetRealTimeSeconds();
	const auto* Sim = World->GetSubsystem<USimWorldSubsystem>();
	if (!bSearched)
	{
		bSearched = true;
		Georeference = FTRGeo::FindGeoreference(World);
	}
	AActor* const Geo = Georeference.Get();

	if (Geo)
	{
		const FMatrix M = FTRGeo::EsuToUnreal(Geo, Eye);
		Frame.East = M.GetScaledAxis(EAxis::X).GetSafeNormal();
		Frame.North = -M.GetScaledAxis(EAxis::Y).GetSafeNormal();
		Frame.Up = M.GetScaledAxis(EAxis::Z).GetSafeNormal();
	}
	const FVector Llh = Geo ? FTRGeo::ToLonLatAlt(Geo, Eye) : FVector(Place.Y, Place.X, Eye.Z / 100);
	Place = FVector2D(Llh.Y, Llh.X);

	if (Now >= NextLook)
	{
		NextLook = Now + 0.5;
		// Güneş: görünen yönlü ışıkların en güçlüsü. Ay ikinci sıradadır.
		Sun.Reset();
		MoonLux = 0;
		for (TObjectIterator<UDirectionalLightComponent> It; It; ++It)
		{
			if (!IsValid(*It) || It->GetWorld() != World || !It->IsVisible()) continue;
			if (It->GetAtmosphereSunLightIndex() == 0 && (!Sun.IsValid() || It->Intensity > Sun->Intensity)) Sun = *It;
			else if (It->GetAtmosphereSunLightIndex() == 1 && (It->GetForwardVector() | Frame.Up) < 0) MoonLux = It->Intensity;
		}

		FHitResult Hit;
		if (!Geo) GroundZ = 0;
		else if (World->LineTraceSingleByObjectType(Hit, Eye + Frame.Up * 100, Eye - Frame.Up * 1.5e6, FCollisionObjectQueryParams(FCollisionObjectQueryParams::AllStaticObjects))) GroundZ = FTRGeo::ToLonLatAlt(Geo, Hit.ImpactPoint).Z;
		else if (GroundZ == 0) GroundZ = FMath::Min(Llh.Z, 1010.0);  // zemin yüklenene kadar ovanın yüksekliği

		FSimWeather Here = Sim ? Sim->GetWeather(Place.X, Place.Y, Llh.Z) : FSimWeather();
		if (const auto* Weather = World->GetSubsystem<UTRWeatherSubsystem>(); Weather && Geo)
			for (const FPreset& P : Presets)
				if (Weather->GetPreset() == P.Name)
				{
					Here.Cloud = FMath::Max(Here.Cloud, P.Cloud);
					Here.Rain = FMath::Max(Here.Rain, P.Rain);
					Here.Snow = FMath::Max(Here.Snow, P.Snow);
					Here.Dust = FMath::Max(Here.Dust, P.Dust);
					if (P.Far > 0) Here.Visibility = FMath::Min(Here.Visibility, P.Far);
				}
		Cloud = Here.Cloud, Rain = Here.Rain, Snow = Here.Snow, Dust = Here.Dust, SeenFar = Here.Visibility, Warmer = Here.Warmer;
		SnowCover = FMath::Max(Here.SnowCover, Here.Snow);
		Wind = FMath::Clamp(Here.Wind.Size2D() * 0.6, 1.0, 9.0);  // yere yakın hava yavaştır
	}
	Frame.Ground = Geo ? FTRGeo::ToUnreal(Geo, Llh.X, Llh.Y, GroundZ) : FVector(Eye.X, Eye.Y, 0);
	Frame.Cloud = Cloud;
	Frame.SnowCover = SnowCover;
	Frame.Wind = Wind;
	Frame.Wet = FMath::Clamp(Rain / 0.15, 0.0, 1.0);

	// Güneşin yeri ışığın kendisinden okunur; günün saati ve mevsim ondan geri bulunur.
	FVector ToSun = Sun.IsValid() ? -Sun->GetForwardVector() : FVector(0, 0, -1);
	double Height = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(ToSun | Frame.Up, -1.0, 1.0)));
	FDateTime Clock;
	const double Azimuth = FMath::RadiansToDegrees(FMath::Atan2(ToSun | Frame.East, ToSun | Frame.North));
	const bool bClock = Geo && Sim && Sim->GetClock(Clock);
	if (const auto* Night = World->GetSubsystem<UAISimNightSubsystem>(); Geo && (!Sun.IsValid() || Sun->Intensity < 20))
	{
		// Gece ve kapalı havada gökyüzü güneşin ışığını söndürüp yönünü bırakabilir: yükseklik saatten, yoksa gece bölümünden alınır.
		Height = bClock ? Sim->GetSunHeight() : Night ? Night->GetSunElevation() : -20.0;
		ToSun = (Frame.North * FMath::Cos(FMath::DegreesToRadians(Azimuth)) + Frame.East * FMath::Sin(FMath::DegreesToRadians(Azimuth))) * FMath::Cos(FMath::DegreesToRadians(Height)) + Frame.Up * FMath::Sin(FMath::DegreesToRadians(Height));
	}
	Frame.ToSun = ToSun;
	Frame.SunLux = Sun.IsValid() && Height > -0.8 ? Sun->Intensity * Sun->GetLightColor().GetLuminance() : 0;

	// Ay ışığı havada da saçılır, göğü aydınlatır. Kar ışığı göğe geri verir; bulut varsa ikisi arasında gidip gelir.
	Frame.NightGlow = (0.0006 + 0.2 * MoonLux) * (1 + SnowCover * (0.8 + 3.0 * Cloud));

	double Month = 6.5, Declination = 0;
	bool bDate = bClock;
	if (bClock) Month = Clock.GetMonth() + Clock.GetDay() / 30.0 - 0.5;
	else if (AActor* Sky = Geo ? FTRGeo::FindActorByClassName(World, TEXT("CesiumSunSky")) : nullptr)
	{
		Month = FTRGeo::GetNumber(Sky, TEXT("Month"), 6) + FTRGeo::GetNumber(Sky, TEXT("Day"), 15) / 30.0 - 0.5;
		bDate = true;
	}
	Declination = -23.44 * FMath::Cos(UE_TWO_PI * (Month * 30.4 - 20) / 365.0);
	const double Lat = FMath::DegreesToRadians(Place.X);
	const double Highest = 90 - FMath::Abs(Place.X - Declination);
	if (!bDate) Declination = FMath::Clamp(Height > Highest ? Height - 90 + Place.X : Declination, -23.44, 23.44);  // deneme sahası: güneş o yüksekliğe çıkabilsin
	const double Dec = FMath::DegreesToRadians(Declination);
	const double Angle = FMath::Acos(FMath::Clamp((FMath::Sin(FMath::DegreesToRadians(Height)) - FMath::Sin(Lat) * FMath::Sin(Dec)) / (FMath::Cos(Lat) * FMath::Cos(Dec)), -1.0, 1.0));
	const bool bMorning = Geo && Azimuth > 0;  // deneme sahasında gün hep öğleden sonradır

	FSimSurfaceInput In;
	In.Latitude = Place.X;
	In.Declination = Declination;
	In.SunHour = 12 + (bMorning ? -1 : 1) * FMath::RadiansToDegrees(Angle) / 15;
	if (bClock && FMath::Abs(Height - Sim->GetSunHeight()) < 4)
	{
		In.SunHour = FMath::Fmod(Clock.GetTimeOfDay().GetTotalHours() + (Place.Y - 15 * Sim->GetTimeZone()) / 15 + 24, 24.0);  // sabah mı akşam mı saatten bellidir
	}
	In.AirMean = MeanAir(Month);
	In.AirSwing = FMath::Lerp(4.6, 7.8, FMath::Clamp((In.AirMean - 273) / 23, 0.0, 1.0)) * (1 - 0.6 * Cloud);
	if (Snow > 0.05) In.AirMean = FMath::Min(In.AirMean, 271.5), In.AirSwing = 1.5;
	else if (Rain > 0.05) In.AirMean = FMath::Max(In.AirMean - 2, 276.0);
	// Senaryo sıcaklığı veriyorsa o anda hava o sıcaklıktadır.
	if (Warmer != 0) In.AirMean += 288.15 - 0.0065 * GroundZ + Warmer - In.AirAt(In.SunHour);
	In.Cloud = Cloud;
	In.Wind = Wind;
	In.Wet = Frame.Wet;
	In.Snow = SnowCover;
	In.Deep = FMath::Clamp(0.6 * (MeanAir(Month - 1.2) - In.AirMean) + 0.4 * (273.15 + 11.7 - In.AirMean), -12.0, 14.0);
	if (!bSolved || !In.IsNear(Solved))
	{
		Table = SolveSurfaceHeat(In);
		if (!bSolved || FMath::Abs(In.SunHour - Solved.SunHour) > 1) UE_LOG(LogTemp, Display, TEXT("ısı kamerası: hava %.1f °C, güneş %.1f°, saat %.1f, asfalt %.1f °C, toprak %.1f °C"), Table.Air - 273.15, Height, In.SunHour,
			Table.Rows[2].Shade + Table.Rows[2].Sky + Table.Rows[2].Fresh[0] + Table.Rows[2].Stored[0] - 273.15, Table.Rows[0].Shade + Table.Rows[0].Sky + Table.Rows[0].Fresh[0] + Table.Rows[0].Stored[0] - 273.15);
		Solved = In;
		bSolved = true;
	}
	Frame.Surfaces = Table;
	if (!Geo && Sun.IsValid())
	{
		// Deneme sahasında güneşin yönü sabittir: yönler, hesabın güneşi ışığınkiyle çakışacak kadar döndürülür.
		const double H = (In.SunHour - 12) * UE_DOUBLE_PI / 12, Model = FMath::RadiansToDegrees(FMath::Atan2(-FMath::Cos(Dec) * FMath::Sin(H), FMath::Cos(Lat) * FMath::Sin(Dec) - FMath::Sin(Lat) * FMath::Cos(Dec) * FMath::Cos(H)));
		const FQuat Turn(Frame.Up, FMath::DegreesToRadians(Azimuth - Model));
		Frame.North = Turn.RotateVector(Frame.North);
		Frame.East = Turn.RotateVector(Frame.East);
	}

	// Kuru havada bu bant kilometreler boyunca açıktır; sis, yağmur ve toz onu da kapatır.
	const double Haze = 3.912 / FMath::Max(SeenFar / 1000, 0.05);
	Frame.Fade = 0.055 + 0.0032 * FMath::Max(0.0, Table.Air - 273.15) + Haze * (Rain + Snow > 0.05 ? 0.75 : Dust > 0.1 ? 0.6 : SeenFar < 1500 ? 0.85 : 0.18);
}

void USimSensorFeed::Mark(ASimEntity& Entity, uint8 Number)
{
	TInlineComponentArray<UPrimitiveComponent*> Pieces(&Entity);
	for (UPrimitiveComponent* Piece : Pieces)
	{
		if (Piece->CustomDepthStencilValue != Number) Piece->SetCustomDepthStencilValue(Number);
		if (Piece->bRenderCustomDepth != (Number != 0)) Piece->SetRenderCustomDepth(Number != 0);
	}
}

void USimSensorFeed::AddBodies(FSimSensorFrame& Frame)
{
	UWorld* const World = GetWorld();
	const APlayerCameraManager& Camera = *World->GetFirstPlayerController()->PlayerCameraManager;
	const FVector Eye = Camera.GetCameraLocation(), Look = Camera.GetCameraRotation().Vector();
	const auto* Sim = World->GetSubsystem<USimWorldSubsystem>();

	for (auto It = Numbers.CreateIterator(); It; ++It)
		if (!It->Key.IsValid()) It.RemoveCurrent();
	TArray<FSimHeatBody> Shared;
	if (Sim)
		for (ASimEntity* Entity : Sim->GetEntities())
		{
			if (!Entity || !Entity->GetHeat()) continue;
			// Kendi kabininden bakarken camlar içeriyi örtmesin: o araç işaretlenmez.
			const bool bWanted = !Entity->IsEyeView() && FVector::Dist(Entity->GetActorLocation(), Eye) < 3.0e6;
			uint8* Number = Numbers.Find(Entity);
			if (!bWanted)
			{
				if (Number)
				{
					Mark(*Entity, 0);
					Numbers.Remove(Entity);
				}
				continue;
			}
			if (!Number)
			{
				TArray<uint8> Used;
				Numbers.GenerateValueArray(Used);
				uint8 Free = 1;
				while (Free <= SimStencil::LastBody && Used.Contains(Free)) ++Free;
				if (Free > SimStencil::LastBody) continue;
				Number = &Numbers.Add(Entity, Free);
			}
			Mark(*Entity, *Number);  // sonradan eklenen parçalar da işaretlensin
			FSimHeatBody& Body = Frame.Bodies.Add_GetRef(*Entity->GetHeat());
			Body.Stencil = *Number;
		}
	// Gölgeleyici tek gövdeyi numarasıyla bulur: aradaki boş numaralara boş gövde konur.
	Frame.Bodies.Sort([](const FSimHeatBody& A, const FSimHeatBody& B) { return A.Stencil < B.Stencil; });
	for (int32 I = 0; I < Frame.Bodies.Num(); ++I)
		while (Frame.Bodies[I].Stencil > I + 1)
		{
			FSimHeatBody Empty;
			Empty.Stencil = I + 1;
			Frame.Bodies.Insert(MoveTemp(Empty), I++);
		}

	if (auto* People = World->GetSubsystem<UTRPeopleSubsystem>()) People->MarkForSensor(SimStencil::Person);
	auto* Traffic = World->GetSubsystem<UTRTrafficSubsystem>();
	if (!Traffic) return;
	Traffic->MarkForSensor(SimStencil::Traffic);
	// Görüntünün ortasına en yakın araçların motoru, lastiği ve egzozu ayrı ayrı ısınır.
	TArray<TPair<double, const UTRTrafficSubsystem::FHeatCar*>> Near;
	for (const UTRTrafficSubsystem::FHeatCar& Car : Traffic->HeatCars())
	{
		const FVector To = Car.Place.GetLocation() - Eye;
		const double Far = To.Size();
		if (Far < 1 || (To | Look) < 0.3 * Far) continue;
		Near.Emplace(FMath::Acos((To | Look) / Far) * (1 + Far / 4.0e5) + Far * 2e-6, &Car);
	}
	Near.Sort([](const auto& A, const auto& B) { return A.Key < B.Key; });
	for (int32 I = 0; I < FMath::Min(Near.Num(), 40); ++I)
	{
		const UTRTrafficSubsystem::FHeatCar& Car = *Near[I].Value;
		FSimHeatBody& Body = Frame.Bodies.AddDefaulted_GetRef();
		Body.World = FTransform(Car.Place.GetRotation(), Car.Place.GetLocation(), FVector(100));
		Body.Stencil = SimStencil::Traffic;
		Body.Half = FVector3f(Car.Length * 0.5f + 0.5f, Car.Half + 0.35f, 4.5f);
		Body.Travel = FVector3f(Car.Speed, 0, 0);
		const float Front = Car.Base / 2, Side = Car.Half * 0.82f, Tyre = 0.62f * FMath::Pow(Car.Speed, 1.05f), Stop = Car.Speed < 1 ? 9 : 3;
		const bool bLong = Car.Length > 7;
		// Gerçek görüntülerde kaputun üstü az ısınır; asıl sıcak olan ızgara, tampon altı ve lastiklerdir.
		Body.Sources.Add({FVector3f(Front + 0.15f, -0.4f, bLong ? 0.95f : 0.75f), FVector3f(Front + 0.15f, 0.4f, bLong ? 0.95f : 0.75f), bLong ? 0.8f : 0.55f, 4.f + Stop});
		Body.Sources.Add({FVector3f(Front + 0.75f, -0.45f, 0.42f), FVector3f(Front + 0.75f, 0.45f, 0.42f), bLong ? 0.55f : 0.36f, 7.f + Stop});
		if (Frame.SunLux < 1)
			for (const float Y : {-0.78f, 0.78f}) Body.Sources.Add({FVector3f(Front + 0.75f, Y * Car.Half, bLong ? 0.9f : 0.66f), FVector3f(Front + 0.75f, Y * Car.Half, bLong ? 0.9f : 0.66f), 0.15f, 9});
		Body.Sources.Add({FVector3f(Front - 0.7f, 0.2f, 0.22f), FVector3f(-Car.Length / 2, 0.45f, 0.24f), 0.17f, 48});
		for (const float X : {Front, -Front})
			for (const float Y : {-Side, Side}) Body.Sources.Add({FVector3f(X, Y, 0.33f), FVector3f(X, Y, 0.33f), 0.34f, Tyre + 3});
		if (FVector::Dist(Car.Place.GetLocation(), Eye) < 12000) Body.Plumes.Add({FVector3f(-Car.Length / 2 - 0.02f, 0.45f, 0.26f), FVector3f(-1, 0, 0.05f), 0.045f, 0.8f, 90, 6});
	}
}

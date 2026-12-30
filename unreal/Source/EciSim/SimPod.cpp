#include "SimPod.h"

#include "Camera/CameraTypes.h"
#include "CanvasItem.h"
#include "Components/PoseableMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Font.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "SimEntity.h"
#include "SimSensorFeed.h"
#include "SimWorldSubsystem.h"
#include "TRGeo.h"
#include "UObject/StrongObjectPtr.h"

namespace
{
	uint64 LookedFrame = 0;
	TWeakObjectPtr<ASimEntity> Hidden;
	ESimSensor PodMode = ESimSensor::WhiteHot, OutMode = ESimSensor::Day;
	bool bPodMode = false;

	/** Kendi gövdesi görüntüye girmez: gerçek taret gövdenin dışındadır, yeri modelde yazılı değildir. */
	void Hide(APlayerController& Player, ASimEntity* Entity)
	{
		if (Hidden == Entity) return;
		if (Hidden.IsValid()) Player.HiddenActors.Remove(Hidden.Get());
		if (Entity) Player.HiddenActors.AddUnique(Entity);
		Hidden = Entity;
	}

	/**
	 * Motor gölge payını görüş açısıyla küçültür, gölge haritasının inceliği ise uzaklığa bağlı kalır: dar açıda yüzey kendini çizgi çizgi
	 * gölgeler, gölgenin kenarı basamaklanır. Pay haritanın inceliğine denk tutulur, kenar bir iki göz genişliğinde yayılır. Fov 0: olağan değerler.
	 */
	void SetShadowRoom(double Fov)
	{
		struct FKnob { const TCHAR* Name; float Most; IConsoleVariable* Setting = nullptr; float Usual = 0; };
		static FKnob Knobs[] = {{TEXT("r.Shadow.Virtual.NormalBias"), 0}, {TEXT("r.Shadow.Virtual.SMRT.TexelDitherScaleDirectional"), 5}, {TEXT("r.Shadow.Virtual.SMRT.RayCountDirectional"), 12}};
		static bool bHeld = false;
		if (!bHeld && Fov <= 0) return;
		const double Narrow = FMath::Tan(FMath::DegreesToRadians(FMath::Max(Fov, 0.1) / 2)), Zoomed = FMath::Clamp((FMath::Log2(0.577 / Narrow) - 2) / 2.5, 0.0, 1.0);
		for (FKnob& Knob : Knobs)
		{
			if (!Knob.Setting) Knob.Setting = IConsoleManager::Get().FindConsoleVariable(Knob.Name);
			if (!Knob.Setting) continue;
			if (!bHeld) Knob.Usual = Knob.Setting->GetFloat();  // görüntü kalitesi değişince bunlar da değişir
			const float Wanted = Fov <= 0 ? Knob.Usual : Knob.Most > 0 ? FMath::Max(Knob.Usual, float(FMath::RoundToInt(FMath::Lerp(double(Knob.Usual), double(Knob.Most), Zoomed)))) : FMath::Max(Knob.Usual, float(0.17 / Narrow));
			if (!FMath::IsNearlyEqual(Knob.Setting->GetFloat(), Wanted, 0.02f)) Knob.Setting->Set(Wanted, ECVF_SetByCode);
		}
		bHeld = Fov > 0;
	}

	AActor* Globe(UWorld& World)
	{
		static TWeakObjectPtr<UWorld> Searched;
		static TWeakObjectPtr<AActor> Found;
		if (Searched != &World)
		{
			Searched = &World;
			Found = FTRGeo::FindGeoreference(&World);
		}
		return Found.Get();
	}
}

bool FSimPod::Has(const ASimEntity& Entity)
{
	return Entity.HasControl(TEXT("pitch")) || Entity.IsHelicopter() || Entity.HasControl(TEXT("stick_throttle"));
}

void FSimPod::SwitchView(bool bPod)
{
	if (bPod == bPodMode) return;
	(bPodMode ? PodMode : OutMode) = SimSensor::GetMode();
	bPodMode = bPod;
	SimSensor::SetMode(bPod ? PodMode : OutMode);
}

void FSimPod::Slew(double Right, double Up)
{
	Turn += FVector2D(Right, Up);
}

void FSimPod::Aim(const FVector& Ahead, double InFov)
{
	WantedAhead = Ahead, FixedFov = InFov, bWantAim = true, WantedTarget = nullptr, bReady = false;
}

void FSimPod::Follow(ASimEntity* Entity, double InFov)
{
	WantedTarget = Entity, FixedFov = InFov, bWantAim = false, bReady = false;
}

FVector FSimPod::EyeOf(const ASimEntity& Entity) const
{
	// Burnun altı: gözün hizasının önünde, gövdenin alt yüzünde.
	const FTransform Body = Entity.GetDrawnBody();
	const FVector Seat = Entity.GetCamera().Eye;
	return Body.TransformPosition(FVector(Seat.X + 30, 0, FMath::Min(Seat.Z - 130, -40.0)));
}

bool FSimPod::Ground(UWorld& World, const FVector& Eye, const FVector& Ray, FVector& Out) const
{
	FHitResult Hit;
	if (World.LineTraceSingleByObjectType(Hit, Eye, Eye + Ray * 6.0e6, FCollisionObjectQueryParams(FCollisionObjectQueryParams::AllStaticObjects)))
	{
		Out = Hit.ImpactPoint;
		return true;
	}
	// Çarpışması yüklenmemiş uzak zemin: aracın altındaki düzlem.
	const double Down = -(Ray | UpNow);
	if (Down < 0.004 || !Owner.IsValid()) return false;
	const double High = FMath::Max(Owner->GetReadout(TEXT("radar_altitude"), Owner->GetReadout(TEXT("height"))), 1.0) * 100;
	Out = Eye + Ray * FMath::Min(High / Down, 6.0e6);
	return true;
}

void FSimPod::See(APlayerController& Player, ASimEntity& Entity, FMinimalViewInfo& Out, double DeltaTime)
{
	UWorld& World = *Entity.GetWorld();
	AActor* const Geo = Globe(World);
	const FVector Eye = EyeOf(Entity);
	UpNow = Geo ? FTRGeo::EsuToUnreal(Geo, Eye).GetScaledAxis(EAxis::Z).GetSafeNormal() : FVector::ZAxisVector;
	const FVector Nose = Entity.GetDrawnBody().GetUnitAxis(EAxis::X), Level2D = FVector::VectorPlaneProject(Nose, UpNow).GetSafeNormal(UE_SMALL_NUMBER, FVector::XAxisVector), Side = UpNow ^ Level2D;
	if (Owner != &Entity) bReady = false;
	Owner = &Entity;
	if (!bReady)
	{
		bReady = true;
		bLocked = bOnGround = false;
		Target = nullptr;
		if (FixedFov <= 0) Level = 0, Fov = Fovs[0];
		Way = (Level2D - UpNow * 0.12).GetSafeNormal();
		if (WantedTarget.IsValid())
		{
			Target = WantedTarget;
			bLocked = true;
		}
		else if (bWantAim)
		{
			const double High = FMath::Max(Entity.GetReadout(TEXT("radar_altitude"), Entity.GetReadout(TEXT("height"))), 0.0) * 100;
			Point = Eye + Level2D * WantedAhead.X * 100 + Side * WantedAhead.Y * 100 + UpNow * (WantedAhead.Z * 100 - High);
			bLocked = bOnGround = true;
		}
	}

	const double Now = World.GetRealTimeSeconds();
	const double Wanted = FixedFov > 0 ? FixedFov : Fovs[Level];
	Fov = FMath::Exp(FMath::Lerp(FMath::Loge(Fov), FMath::Loge(Wanted), FixedFov > 0 ? 1.0 : 1 - FMath::Exp(-9 * DeltaTime)));

	if (!Turn.IsNearlyZero())
	{
		// Elle çevirme hedefi bırakır; bırakınca o anki yer tutulur.
		const double Scale = FMath::DegreesToRadians(Fov / 24.0);
		const FVector Across = (UpNow ^ Way).GetSafeNormal();
		Way = FQuat(UpNow, Turn.X * Scale).RotateVector(FQuat(Across, -Turn.Y * Scale).RotateVector(Way)).GetSafeNormal();
		Turn = FVector2D::ZeroVector;
		SlewedAt = Now;
		if (Target.IsValid()) bLocked = false;
		Target = nullptr;
		bOnGround = Ground(World, Eye, Way, Point);
	}
	if (bWantLock)
	{
		bWantLock = false;
		if (Target.IsValid()) Target = nullptr, bLocked = false;
		else
		{
			// Artıya en yakın varlık, görüşün onda birinden uzak değilse hedeftir.
			double Best = FMath::DegreesToRadians(Fov) * 0.12;
			for (ASimEntity* Other : World.GetSubsystem<USimWorldSubsystem>()->GetEntities())
			{
				if (!Other || Other == &Entity) continue;
				const double Off = FMath::Acos(FMath::Clamp((Other->GetActorLocation() - Eye).GetSafeNormal() | Way, -1.0, 1.0));
				if (Off < Best) Best = Off, Target = Other;
			}
			bLocked = Target.IsValid() || !bLocked;
			if (!Target.IsValid()) bOnGround = Ground(World, Eye, Way, Point);
		}
	}
	if (Target.IsValid())
	{
		Point = Target->GetMesh() ? FVector(Target->GetMesh()->Bounds.Origin) : Target->GetActorLocation();
		bOnGround = true;
	}
	else if (!bOnGround) bOnGround = Ground(World, Eye, Way, Point);
	if (bOnGround) Way = (Point - Eye).GetSafeNormal(UE_SMALL_NUMBER, Way);

	// Taretin sınırı: yukarı 30°, tam aşağıya kadar.
	double Height = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(Way | UpNow, -1.0, 1.0)));
	if (Height > 30 || Height < -89)
	{
		const FVector Flat = FVector::VectorPlaneProject(Way, UpNow).GetSafeNormal(UE_SMALL_NUMBER, Level2D);
		Height = FMath::Clamp(Height, -89.0, 30.0);
		Way = Flat * FMath::Cos(FMath::DegreesToRadians(Height)) + UpNow * FMath::Sin(FMath::DegreesToRadians(Height));
		bOnGround = false;
	}
	Azimuth = FMath::RadiansToDegrees(FMath::Atan2(Way | Side, Way | Level2D));
	Elevation = Height;
	Range = bOnGround ? FVector::Dist(Point, Eye) / 100 : 0;
	bGeo = Geo && bOnGround;
	if (bGeo)
	{
		const FVector Llh = FTRGeo::ToLonLatAlt(Geo, Point);
		Latitude = Llh.Y, Longitude = Llh.X, Altitude = Llh.Z;
	}
	else Altitude = Point.Z / 100;

	// Dengeleme kusursuz değildir: birkaç mikroradyan titrer; dar açıda seçilir.
	Shake += DeltaTime;
	const double Tremble = 7e-6 * FMath::Clamp(Entity.GetVelocity().Size() / 5000, 0.3, 1.6);
	const FVector Across = (UpNow ^ Way).GetSafeNormal();
	const FVector Shaken = (Way + Across * Tremble * (FMath::Sin(Shake * 41) + 0.7 * FMath::Sin(Shake * 97.3)) + UpNow * Tremble * (FMath::Sin(Shake * 53.1) + 0.7 * FMath::Sin(Shake * 118.9))).GetSafeNormal();

	Out.Location = Eye;
	Out.Rotation = FRotationMatrix::MakeFromXZ(Shaken, UpNow).Rotator();
	Out.FOV = Fov;
	SetShadowRoom(Fov);
	Hide(Player, &Entity);
	LookedFrame = GFrameCounter;

	// Çevre (trafik, yaya, ağaç) kameranın değil, baktığı yerin yakınına kurulur: dar açı uzağı yaklaştırır.
	if (Geo && bOnGround)
	{
		const double Close = FMath::Clamp(Range * FMath::Tan(FMath::DegreesToRadians(Fov / 2)) / 0.767, 25.0, 3000.0);
		FTRGeo::SetFocus(Range > Close ? Point - Way * Close * 100 + UpNow * 100 : Eye, Out.Rotation);
	}
	else FTRGeo::ClearFocus();
}

void FSimPod::Stop(APlayerController& Player)
{
	if (LookedFrame == 0) return;
	LookedFrame = 0;
	SetShadowRoom(0);
	Hide(Player, nullptr);
	FTRGeo::ClearFocus();
}

bool FSimPod::IsLooking()
{
	return LookedFrame != 0 && GFrameCounter - LookedFrame < 3;
}

void FSimPod::Draw(UCanvas& Canvas, const ASimEntity& Entity) const
{
	const ESimSensor Mode = SimSensor::GetMode();
	const double W = Canvas.SizeX, H = Canvas.SizeY, U = H / 1080, X = W / 2, Y = H / 2;
	// Çizgiler görüntünün kutbuna göre: siyah sıcakta da, beyaz sıcakta da seçilsin diye koyu kenarlı açık çizgi.
	const FLinearColor Ink = SimSensor::IsNight(Mode) ? FLinearColor(0.75f, 1, 0.8f, 0.95f) : FLinearColor(0.93f, 0.97f, 0.93f, 0.95f), Edge(0, 0, 0, 0.55f);
	const auto Line = [&](double X1, double Y1, double X2, double Y2)
	{
		for (const auto& [Color, Thick] : {TPair<FLinearColor, double>(Edge, 3.4), TPair<FLinearColor, double>(Ink, 1.6)})
		{
			FCanvasLineItem Item(FVector2D(X1, Y1), FVector2D(X2, Y2));
			Item.SetColor(Color);
			Item.LineThickness = FMath::Max(1.0, Thick * U);
			Item.BlendMode = SE_BLEND_Translucent;
			Canvas.DrawItem(Item);
		}
	};
	static const TStrongObjectPtr<UFont> Font(LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto")));
	const auto Write = [&](const FString& Text, double At, double Row, double Size = 15)
	{
		FCanvasTextItem Item(FVector2D(At, Row), FText::FromString(Text), FSlateFontInfo(Font.Get(), FMath::Max(7, FMath::RoundToInt32(Size * U)), TEXT("Bold")), Ink);
		Item.bOutlined = true;
		Item.OutlineColor = FLinearColor(0, 0, 0, 0.75f);
		Canvas.DrawItem(Item);
	};

	// Artı: ortası açık.
	const double Gap = 16 * U, Long = 92 * U;
	Line(X - Long, Y, X - Gap, Y), Line(X + Gap, Y, X + Long, Y), Line(X, Y - Long, X, Y - Gap), Line(X, Y + Gap, X, Y + Long);
	// Bir sonraki dar açının köşeleri.
	if (FixedFov <= 0 && Level < Levels - 1)
	{
		const double Bx = W / 2 * FMath::Tan(FMath::DegreesToRadians(Fovs[Level + 1] / 2)) / FMath::Tan(FMath::DegreesToRadians(Fov / 2)), By = Bx * H / W, L = 26 * U;
		for (const double Sx : {-1.0, 1.0})
			for (const double Sy : {-1.0, 1.0})
			{
				Line(X + Sx * Bx, Y + Sy * By, X + Sx * (Bx - L), Y + Sy * By);
				Line(X + Sx * Bx, Y + Sy * By, X + Sx * Bx, Y + Sy * (By - L));
			}
	}
	if (bLocked)
	{
		// Kilit: hedefin çevresinde kutu, yerde köşesiz küçük kare.
		double Half = 24 * U;
		if (Target.IsValid() && Target->GetMesh()) Half = FMath::Clamp(Target->GetMesh()->Bounds.SphereRadius / 100 / FMath::Max(Range, 1.0) / FMath::Tan(FMath::DegreesToRadians(Fov / 2)) * W / 2 * 0.75, 20 * U, H * 0.36);
		Line(X - Half, Y - Half, X + Half, Y - Half), Line(X + Half, Y - Half, X + Half, Y + Half), Line(X + Half, Y + Half, X - Half, Y + Half), Line(X - Half, Y + Half, X - Half, Y - Half);
	}

	// Taretin yönü: gövdeye göre küçük gösterge.
	const double Ax = W - 118 * U, Ay = 132 * U, R = 46 * U, A = FMath::DegreesToRadians(Azimuth);
	for (int32 I = 0; I < 36; ++I)
	{
		const double B = I * UE_TWO_PI / 36, C = B + UE_TWO_PI / 36;
		Line(Ax + R * FMath::Sin(B), Ay - R * FMath::Cos(B), Ax + R * FMath::Sin(C), Ay - R * FMath::Cos(C));
	}
	Line(Ax, Ay, Ax + R * FMath::Sin(A), Ay - R * FMath::Cos(A));
	Line(Ax, Ay - R, Ax, Ay - R - 9 * U);

	const double Left = 34 * U, Row = 25 * U;
	Write(USimSensorFeed::ModeName(Mode), Left, 58 * U, 17);
	Write(FString::Printf(TEXT("%s  %.1f°   %.0f×"), Fov > 10 ? TEXT("GENİŞ") : Fov > 2.5 ? TEXT("ORTA") : TEXT("DAR"), Fov, FMath::Tan(FMath::DegreesToRadians(12.0)) / FMath::Tan(FMath::DegreesToRadians(Fov / 2))), Left, 58 * U + Row);
	Write(Target.IsValid() ? TEXT("HEDEF KİLİDİ") : bLocked ? TEXT("NOKTA KİLİDİ") : bOnGround ? TEXT("YER DENGELİ") : TEXT("SERBEST"), Left, 58 * U + 2 * Row);
	if (SimSensor::IsThermal(Mode))
		if (const auto* Feed = Entity.GetWorld()->GetSubsystem<USimSensorFeed>()) Write(FString::Printf(TEXT("HAVA %+.0f °C"), Feed->GetAir() - 273.15), Left, 58 * U + 3 * Row);

	const double Low = H - 74 * U;
	Write(Entity.GetDisplayName(), Left, Low - 4 * Row);
	Write(FString::Printf(TEXT("YÜK  %.0f m"), FMath::Max(0.0, Entity.GetReadout(TEXT("radar_altitude"), Entity.GetReadout(TEXT("height"))))), Left, Low - 3 * Row);
	Write(FString::Printf(TEXT("HIZ  %.0f km/sa"), Entity.GetVelocity().Size() * 0.036), Left, Low - 2 * Row);
	FDateTime Clock;
	const auto* Sim = Entity.GetWorld()->GetSubsystem<USimWorldSubsystem>();
	if (Sim->GetClock(Clock)) Write(Clock.ToString(TEXT("%d.%m.%Y  %H:%M:%S")), Left, Low - Row);
	else Write(FString::Printf(TEXT("T+%06.1f"), Sim->GetSimTime()), Left, Low - Row);

	const double Right = W - 330 * U;
	if (Range > 0) Write(Range < 10000 ? FString::Printf(TEXT("MESAFE  %.0f m"), Range) : FString::Printf(TEXT("MESAFE  %.1f km"), Range / 1000), Right, Low - 4 * Row);
	Write(FString::Printf(TEXT("YAN %+.1f°   YÜKSELİŞ %+.1f°"), Azimuth, Elevation), Right, Low - 3 * Row);
	if (bGeo)
	{
		Write(FString::Printf(TEXT("%.5f° K   %.5f° D"), Latitude, Longitude), Right, Low - 2 * Row);
		Write(FString::Printf(TEXT("RAKIM  %.0f m"), Altitude), Right, Low - Row);
	}
	if (Target.IsValid()) Write(FString::Printf(TEXT("%.0f km/sa"), Target->GetVelocity().Size() * 0.036), X + 110 * U, Y - 34 * U, 13);
}

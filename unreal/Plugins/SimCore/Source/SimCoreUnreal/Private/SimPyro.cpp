#include "SimPyro.h"

#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"

using namespace SimBridge;

namespace
{
	constexpr int32 MaxBodies = 140, MaxClouds = 160, MaxSparks = 220, MaxDusts = 320, MaxBlasts = 10, MaxLights = 6, MaxScars = 32;
	constexpr double SmokeRange = 900000;  // cm; daha uzaktaki fişeğin dumanı çizilmez, kendisi görünür
	constexpr double Gravity = 981;        // cm/s²

	/** Patlamanın türüne göre değişen yanları. */
	struct FStyle
	{
		double Fire;     // ateşin süresi, yarıçapın karekökü başına s
		double Rise;     // bulutun yükselişi, yarıçap cinsinden
		double Grow;     // zamanla büyümesi
		double Throw;    // toprağı savurması
		double Life;     // s
		FLinearColor Soot;
	};
	const FStyle Styles[] = {
		{0.13, 1.7, 0.50, 1.0, 60, FLinearColor(0.160f, 0.142f, 0.122f)},   // patlayıcı: kısa parlama, boz duman, fışkıran toprak
		{1.10, 6.0, 0.36, 0.45, 75, FLinearColor(0.058f, 0.054f, 0.051f)},  // yakıt: yuvarlanarak yükselen ateş topu, kara is
		{0.00, 0.0, 0.20, 0.55, 22, FLinearColor(0.300f, 0.260f, 0.200f)}};  // çarpma: yalnızca toz

	double Fade(double From, double To, double At) { return FMath::SmoothStep(From, To, At); }

	/** Şok cephesinin yarıçapı, m: başta sesten hızlıdır, sonra ses hızında yayılır. */
	double Front(double Size, double T) { return 343 * T + 1.5 * Size * (1 - FMath::Exp(-T / (0.012 * FMath::Sqrt(Size)))); }
	/** Cephenin verilen uzaklığa vardığı an, s. */
	double Arrival(double Size, double Radius)
	{
		double From = 0, To = Radius / 343;
		for (int32 I = 0; I < 18; ++I) (Front(Size, (From + To) / 2) < Radius ? From : To) = (From + To) / 2;
		return To;
	}
}

// --- Atış ---

void FSimPyro::Flare(const FLaunch& From)
{
	if (Bodies.Num() >= MaxBodies) Bodies.RemoveAt(0);
	FBody& B = Bodies.AddDefaulted_GetRef();
	B.At = From.At;
	B.Velocity = From.Velocity + Random.VRand() * Random.FRandRange(50, 320);
	B.Wind = From.Wind;
	B.Floor = From.Floor + 15;
	B.Slow = Random.FRandRange(0.7, 1.05) * 1e-4;
	B.Burn = Random.FRandRange(3.3, 4.4);
	B.Candela = Random.FRandRange(48000, 72000);
	B.Glow = 5;
	B.Tone = 0.86;
	B.Width = 20;
	B.Grow = Random.FRandRange(62, 88);
	B.Opacity = 0.92;
	B.Last = Random.FRandRange(17, 24);
	B.Seed = Random.FRandRange(0.01, 0.99);
	B.Owner = From.Owner;
	// Kovanın ağzındaki duman: ilki parlayıp dağılır, ötekiler izin başında öbek olarak asılı kalır.
	Puffs.Add({From.At, FMath::Lerp(From.Wind, From.Velocity, 0.25), From.Wind, 0, 0.55, 25, 150, 0.6, 0.8, 7, Random.FRandRange(0.01, 0.99)});
	for (int32 I = 0; I < 3; ++I)
		Puffs.Add({From.At, FMath::Lerp(From.Wind, From.Velocity, 0.03 + 0.09 * I) + Random.VRand() * 260, From.Wind, 0, Random.FRandRange(4, 8), 60, Random.FRandRange(320, 560), 0.62, 0.84, 2.2, Random.FRandRange(0.01, 0.99), From.Owner});
}

void FSimPyro::Chaff(const FLaunch& From)
{
	// Demet bir anda durmaz: ağır tutamlar biraz daha gider, bulut uçuş yönünde uzar.
	for (int32 I = 0; I < 3; ++I)
	{
		if (Clouds.Num() >= MaxClouds) Clouds.RemoveAt(0);
		Clouds.Add({From.At, From.Velocity + Random.VRand() * 420, From.Wind, 0, Random.FRandRange(11, 17), Random.FRandRange(0.01, 0.99), From.Owner, 9.5 / (1 + 0.85 * I), Random.FRandRange(0.6, 0.85), (From.Velocity - From.Wind).GetSafeNormal()});
	}
	Puffs.Add({From.At, FMath::Lerp(From.Wind, From.Velocity, 0.2), From.Wind, 0, 0.7, 20, 110, 0.35, 0.55, 0, Random.FRandRange(0.01, 0.99)});
}

void FSimPyro::Canister(const FLaunch& From, double Flight)
{
	if (Bodies.Num() >= MaxBodies) Bodies.RemoveAt(0);
	FBody& B = Bodies.AddDefaulted_GetRef();
	B.At = From.At;
	B.Velocity = From.Velocity;
	B.Wind = From.Wind;
	B.Floor = From.Floor;
	B.Slow = 1e-6;
	B.Burn = Flight;
	B.Candela = 60;
	B.Tone = 0.85;
	B.Width = 12;
	B.Grow = 55;
	B.Opacity = 0.55;
	B.Last = 3.5;
	B.Seed = Random.FRandRange(0.01, 0.99);
	B.bFlare = false;
	Puffs.Add({From.At, FMath::Lerp(From.Wind, From.Velocity, 0.3), From.Wind, 0, 0.9, 30, 190, 0.7, 0.75, 4, Random.FRandRange(0.01, 0.99)});
}

void FSimPyro::Hang(const FSimWorldState& State, double Now, double Alpha)
{
	for (const simcore::Effect& E : State.World->Effects())
	{
		if (E.kind != simcore::Effect::Kind::Illumination) continue;
		const double Age = Now - E.start;
		FBody* B = Bodies.FindByPredicate([&](const FBody& One) { return One.Lantern == E.number; });
		if (!B && Age >= E.duration) continue;
		// Paraşütün altında ağır ağır sallanır.
		const double Swing = 260 * FMath::Min(1.0, 0.35 + FMath::Exp(-Age / 20)), T = Age + (Alpha - 1) * simcore::World::kStep;
		const FVector At = State.Place(E.position, {}).GetLocation() + FVector(FMath::Sin(T * 1.25 + E.number), FMath::Cos(T * 1.02 + 2.0 * E.number), 0) * Swing;
		if (!B)
		{
			if (Bodies.Num() >= MaxBodies) Bodies.RemoveAt(0);
			B = &Bodies.AddDefaulted_GetRef();
			B->Lantern = E.number;
			B->At = At;
			B->Candela = 700000;
			B->Glow = 3;
			B->Tone = 0.82;
			B->Width = 40;
			B->Grow = 95;
			B->Opacity = 0.5;
			B->Last = 34;
			B->Seed = Random.FRandRange(0.01, 0.99);
			const simcore::Vec3 Wind = State.World->Weather() ? State.World->Weather()->At(E.position, Now).wind : State.World->GetEnvironment().wind;
			B->Wind = State.Place(E.position + simcore::Vec3{Wind.x, Wind.y, 0}, {}).GetLocation() - State.Place(E.position, {}).GetLocation();
		}
		B->Velocity = B->Wind - FVector(0, 0, 450);
		B->Held = At;
		B->Burn = E.duration;
	}
}

void FSimPyro::Trace(uint32 Owner, const FVector& At, const FVector& Right, const FVector& Up, double Span, double Power)
{
	FWake& W = Wakes.FindOrAdd(Owner);
	W.Span = Span;
	W.Power = Power;
	if (W.Slices.IsEmpty() || FVector::DistSquared(W.Slices.Last().At, At) > FMath::Square(FMath::Max(800.0, Span * 0.6))) W.Slices.Add({At, Right, Up, 0});
}

FVector FSimPyro::Turn(uint32 Owner, const FVector& At) const
{
	const FWake* W = Wakes.Find(Owner);
	if (!W || W->Slices.IsEmpty()) return FVector::ZeroVector;
	int32 Best = 0;
	double Nearest = MAX_dbl;
	for (int32 I = 0; I < W->Slices.Num(); ++I)
		if (const double D = FVector::DistSquared(W->Slices[I].At, At); D < Nearest) Nearest = D, Best = I;
	if (Nearest > FMath::Square(3 * W->Span)) return FVector::ZeroVector;
	const FSlice& S = W->Slices[Best];
	// Kanat uçlarından çıkan iki dönüş birbirine 0,785 açıklık uzaktadır; ikisi birlikte alçalır ve zamanla söner.
	const double Half = 0.393 * W->Span, Sink = W->Power / (UE_TWO_PI * 2 * Half), Core = 0.06 * W->Span;
	const FVector From = At - S.At;
	const double X = From | S.Right, Z = (From | S.Up) + Sink * S.Age;
	double Side = 0, Rise = 0;
	for (const double Way : {-1.0, 1.0})
	{
		const double Dx = X - Way * Half, R2 = Dx * Dx + Z * Z;
		const double Rate = W->Power / UE_TWO_PI * (1 - FMath::Exp(-R2 / (Core * Core))) / FMath::Max(R2, 1.0);
		// Sağdaki dıştan yukarı, içten aşağı döner; soldaki aynasıdır.
		Side += -Way * Rate * Z;
		Rise += Way * Rate * Dx;
	}
	return (S.Right * Side + S.Up * Rise) * FMath::Exp(-S.Age / 14);
}

// --- Hareket ---

void FSimPyro::Step(FBody& B, double Flow, double EyeDistance)
{
	for (FPoint& P : B.Points)
	{
		P.Age += Flow;
		P.At += (B.Wind + P.Drift + (B.Owner && P.Age < 11 ? Turn(B.Owner, P.At) : FVector::ZeroVector)) * Flow;
	}
	B.Points.RemoveAll([&](const FPoint& P) { return P.Age > B.Last; });

	const double Spacing = FMath::Max(110.0, EyeDistance * 0.012);
	for (double Left = Flow; Left > 1e-6;)
	{
		const double H = FMath::Min(Left, 0.02);
		Left -= H;
		B.Age += H;
		FVector Through = B.Velocity - B.Wind;
		if (B.Lantern)
		{
			// Yeri çekirdekten gelir; iz için iki kare arası doldurulur.
			B.At = FMath::Lerp(B.At, B.Held, Left > 1e-6 ? H / (H + Left) : 1.0);
		}
		else
		{
		// Yandıkça hafifler, hava onu daha çabuk durdurur.
		Through /= 1 + B.Slow * (1 + FMath::Min(B.Age / B.Burn, 1.0)) * Through.Size() * H;
		B.Velocity = B.Wind + Through - FVector(0, 0, Gravity * H);
		B.At += B.Velocity * H;
		if (B.At.Z < B.Floor)
		{
			B.At.Z = B.Floor;
			B.Velocity = FVector::ZeroVector;
		}
		}
		if (B.Age > B.Burn) continue;
		const double Strength = (B.bFlare ? FMath::Min(B.Age / 0.05, 1.0) : FMath::Square(1 - B.Age / B.Burn)) * Random.FRandRange(0.85, 1.0);
		if (B.Points.Num() > 1 && FVector::Dist(B.Points[B.Points.Num() - 2].At, B.At) < Spacing && B.Points.Last().Age - Left < 0.35)
		{
			B.Along += FVector::Dist(B.Points.Last().At, B.At) / 100;
			FPoint& Tip = B.Points.Last();  // ucu parçayla birlikte ilerler
			Tip.At = B.At;
			Tip.Along = B.Along;
			Tip.Age = FMath::Min(Tip.Age, Left);
			continue;
		}
		if (!B.Points.IsEmpty()) B.Along += FVector::Dist(B.Points.Last().At, B.At) / 100;
		// Çalkantı komşu noktaları birlikte sürükler: iz kırılmadan dalgalanır.
		B.Drift = FMath::Lerp(B.Drift, Random.VRand() * 75, FMath::Min(0.35, Spacing / 900));
		B.Points.Add({B.At, Through * 0.02 + B.Drift + FVector(0, 0, 22), Left, Strength, B.Along});
	}

	// Yaşlanan izin aralıkları seyreltilir: genişlemiş dumanda fark edilmez.
	if ((B.Tidied += Flow) < 0.6) return;
	B.Tidied = 0;
	for (int32 I = B.Points.Num() - 3; I > 0; I -= 2)
		if (B.Points[I].Age > 1.5 && FVector::Dist(B.Points[I - 1].At, B.Points[I + 1].At) < 1.7 * (B.Width + B.Grow * FMath::Sqrt(B.Points[I].Age))) B.Points.RemoveAt(I);
}

// --- Çizim ---

bool FSimPyro::Prepare(UWorld& World)
{
	if (Holder.IsValid()) return true;
	if (bMissing) return false;
	const auto Load = [this](const TCHAR* Name)
	{
		auto* Look = LoadObject<UMaterialInterface>(nullptr, Name, nullptr, LOAD_NoWarn | LOAD_Quiet);
		bMissing |= Look == nullptr;
		return Look;
	};
	UMaterialInterface* const Trail = Load(TEXT("/Game/AssetStore/Ana/M_Fisek.M_Fisek"));
	UMaterialInterface* const Flakes = Load(TEXT("/Game/AssetStore/Ana/M_Folyo.M_Folyo"));
	UMaterialInterface* const Halo = Load(TEXT("/Game/AssetStore/Ana/M_Hale.M_Hale"));
	BlastLook = Load(TEXT("/Game/AssetStore/Ana/M_Patlama.M_Patlama"));
	ScarLook = Load(TEXT("/Game/AssetStore/Ana/M_Yanik.M_Yanik"));
	MoverLook = Load(TEXT("/Game/AssetStore/Ana/M_DumanHizi.M_DumanHizi"));
	WaveLook = Load(TEXT("/Game/AssetStore/Ana/M_Sok.M_Sok"));
	ClodLook = Load(TEXT("/Game/AssetStore/Ana/M_Kesek.M_Kesek"));
	ClodShape = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Bitki/SM_tas_a.SM_tas_a"), nullptr, LOAD_NoWarn | LOAD_Quiet);  // bitki örtüsü aktarılmadıysa topaksız kalır
	if (bMissing)
	{
		UE_LOG(LogSimCore, Warning, TEXT("fişek ve patlama malzemeleri yok; önce `ecisim.ps1 aktar` çalıştırın"));
		return false;
	}
	FActorSpawnParameters How;
	How.ObjectFlags |= RF_Transient;
	AActor* const Actor = World.SpawnActor<AActor>(How);
	if (!Actor) return false;
	Holder = Actor;
	auto* Root = NewObject<USceneComponent>(Actor);
	Actor->SetRootComponent(Root);
	Root->RegisterComponent();
	Smoke.Create(*Actor, *Root, *Trail);
	Foil.Create(*Actor, *Root, *Flakes, 1);
	Halos.Create(*Actor, *Root, *Halo, 2);
	Volumes.Reset();
	Movers.Reset();
	Waves.Reset();
	Lights.Reset();
	Stores.Reset();
	Reserve(0);
	WarmClods = ClodShape ? MakeClods() : nullptr;
	if (WarmClods) WarmClods->AddInstance(FTransform::Identity);
	WarmMark = NewObject<UDecalComponent>(Actor);
	WarmMark->SetDecalMaterial(ScarLook);
	WarmMark->DecalSize = FVector(1);
	WarmMark->FadeScreenSize = 0;
	WarmMark->SetUsingAbsoluteLocation(true);
	WarmMark->SetupAttachment(Root);
	WarmMark->RegisterComponent();
	Warm = 90;  // gölgelendiriciler arka planda yüklenir, ilk karelerde henüz hazır olmayabilir
	return true;
}

void FSimPyro::WarmUp(const FTransform& Tiny, TArray<FSimSprite>& Trails, TArray<FSimSprite>& Flakes, TArray<FSimSprite>& Bright)
{
	// Ekran kartı bir malzemeyi ilk çizildiği karede hazırlar ve kare takılır. Hepsi açılışta göz önünde, seçilmeyecek kadar küçük çizilir.
	--Warm;
	for (TArray<FSimSprite>* Set : {&Trails, &Flakes, &Bright}) Set->Add({Tiny, {}, 1});
	if (Blasts.IsEmpty())
		for (UStaticMeshComponent* Mesh : {Volumes[0], Movers[0], Waves[0]})
		{
			Mesh->SetWorldTransform(Tiny);
			Mesh->SetVisibility(Warm > 0);
		}
	WarmMark->SetWorldLocation(Tiny.GetLocation());
	if (WarmClods) WarmClods->SetWorldTransform(Tiny);
	if (Warm > 0) return;
	WarmMark->DestroyComponent();
	if (WarmClods) WarmClods->DestroyComponent();
	WarmMark = nullptr;
	WarmClods = nullptr;
}

void FSimPyro::Clear(const FSimWorldState* State)
{
	if (State && State->Globe.Bare) State->Globe.Bare(0, 0, 0);
	if (AActor* Actor = Holder.Get()) Actor->Destroy();
	Holder = nullptr;
	Bodies.Empty();
	Puffs.Empty();
	Clouds.Empty();
	Dusts.Empty();
	Sparks.Empty();
	Blasts.Empty();
	Shapes.Empty();
	Scars.Empty();
	Wakes.Empty();
	Volumes.Empty();
	Movers.Empty();
	Waves.Empty();
	Lights.Empty();
	Sky = nullptr;
	Stores.Empty();
	LastBurst = State && !State->World->Bursts().empty() ? State->World->Bursts().back().number : 0;
}

FSimPyro::FCounts FSimPyro::Count() const
{
	FCounts C{0, Clouds.Num(), Blasts.Num(), Stores.Num(), Scars.Num(), 0, 0, Drawn};
	for (const FDust& D : Dusts) C.Dusts += D.Age > 0;
	for (const UStaticMeshComponent* W : Waves) C.Waves += W->IsVisible();
	for (const FBody& B : Bodies) C.Flares += B.bFlare && B.Age < B.Burn;
	return C;
}

void FSimPyro::Start(const FSimWorldState& State, double Now)
{
	const auto& Bursts = State.World->Bursts();
	if (Bursts.empty()) return;
	if (Bursts.back().number < LastBurst) LastBurst = 0;  // dünya yeniden kuruldu
	for (const simcore::Burst& Event : Bursts)
	{
		if (Event.number <= LastBurst) continue;
		LastBurst = Event.number;
		FBlast B;
		B.Kind = Event.kind == simcore::Burst::Kind::Fuel ? 1 : Event.kind == simcore::Burst::Kind::Impact ? 2 : 0;
		B.Start = Event.time;
		B.Size = Event.size;
		B.bGround = Event.on_ground;
		B.Seed = Random.FRandRange(0.05, 0.95);
		B.At = State.Place(Event.position, {}).GetLocation();
		B.Wind = FVector::ZeroVector;
		TFunction<double(double, double)> Level = [](double, double) { return 0.0; };  // çevredeki zeminin patlama yerine göre yüksekliği, cm
		if (State.Run)
		{
			const simcore::Geodetic Where = State.Run->Where().frame.ToGeodetic(Event.position);
			if (B.bGround && State.Globe.Surface)
				if (const TOptional<FSimGround> Ground = State.Globe.Surface(Where.latitude, Where.longitude, Event.position.z))
				{
					B.At = State.Globe.Frame(Where.latitude, Where.longitude, Ground->Height).GetLocation();
					B.bWater = Ground->bWater;
					B.Dust = Ground->bLoose || B.bWater ? 1 : 0.45;
					// Çevre sekiz yönde iki uzaklıkta ölçülür, arası doldurulur.
					TArray<double> Heights;
					const double Step = 2.6 * B.Size, North = 1 / 111320.0, East = North / FMath::Max(FMath::Cos(FMath::DegreesToRadians(Where.latitude)), 0.1);
					const FTransform Here = State.Globe.Frame(Where.latitude, Where.longitude, Ground->Height);
					for (int32 Ring = 1; Ring <= 2; ++Ring)
						for (int32 Way = 0; Way < 8; ++Way)
						{
							const FVector2D To = FVector2D(FMath::Cos(Way * UE_PI / 4), FMath::Sin(Way * UE_PI / 4)) * Step * Ring;
							const FVector Flat = Here.TransformVectorNoScale(FVector(1, 0, 0)), Side = Here.TransformVectorNoScale(FVector(0, 1, 0));
							// Sahnenin ekseninden enlem ve boylama: küçük uzaklıkta düzlem yeter.
							const double Along = (To.X * Flat.X + To.Y * Flat.Y), Across = (To.X * Side.X + To.Y * Side.Y);
							const TOptional<FSimGround> At = State.Globe.Surface(Where.latitude + Along * North, Where.longitude + Across * East, Ground->Height + 3);
							Heights.Add(At ? FMath::Clamp(At->Height - Ground->Height, -1.5 * Step * Ring, 1.5 * Step * Ring) * 100 : 0);
						}
					Level = [Heights, Step](double X, double Y)
					{
						const double R = FMath::Min(FMath::Sqrt(X * X + Y * Y) / (100 * Step), 2.0), Turn = FMath::Frac(FMath::Atan2(Y, X) / UE_TWO_PI + 1) * 8;
						const int32 A = FMath::FloorToInt32(Turn) % 8, C = (A + 1) % 8;
						const double F = Turn - FMath::FloorToInt32(Turn), In = FMath::Lerp(Heights[A], Heights[C], F), Out = FMath::Lerp(Heights[8 + A], Heights[8 + C], F);
						return R < 1 ? In * R : FMath::Lerp(In, Out, R - 1);
					};
				}
			if (State.World->Weather() && State.Globe.Frame)
			{
				const simcore::WeatherSample Air = State.World->Weather()->At(Event.position, Now);
				const simcore::Vec3 Wind = Air.wind;
				B.Damp = FMath::Clamp(FMath::Max3(Air.rain * 2, Air.wetness, 1 - Air.visibility / 9000), 0.0, 1.0) * (1 - Air.dust);
				if (B.bGround && !B.bWater) B.Dust *= 1 - 0.85 * FMath::Max(Air.wetness, Air.snow);  // ıslak ve karlı yerden toz kalkmaz
				B.Wind = State.Globe.Frame(Where.latitude, Where.longitude, Where.height).TransformVectorNoScale(FVector(Wind.x, -Wind.y, Wind.z)) * 100;
			}
		}
		const FStyle& Style = Styles[B.Kind];
		if (B.bWater) B.Damp = FMath::Max(B.Damp, 0.6);
		if (B.bGround) Strike(B, Level);
		if (B.bGround && !B.bWater && B.Kind != 2 && State.Run && State.Globe.Bare)
		{
			const simcore::Geodetic Where = State.Run->Where().frame.ToGeodetic(Event.position);
			State.Globe.Bare(Where.latitude, Where.longitude, B.Size * (B.Kind == 1 ? 1.35 : 1.6));
		}
		if (Now - B.Start > Style.Life) continue;
		if (Blasts.Num() >= MaxBlasts) Blasts.RemoveAt(0);
		Blasts.Add(B);
		if (B.Kind == 2) continue;

		// Savrulan parçalar arkalarında duman bırakır.
		const double Fastest = 3.4 * FMath::Sqrt(9.81 * B.Size) * 100;
		for (int32 I = B.Size < 2 ? 5 : 13; I > 0; --I)
		{
			const double Around = Random.FRandRange(0, UE_TWO_PI), Up = B.bGround ? Random.FRandRange(0.35, 0.98) : Random.FRandRange(-0.6, 0.95), Flat = FMath::Sqrt(1 - Up * Up);
			if (Bodies.Num() >= MaxBodies) Bodies.RemoveAt(0);
			FBody& P = Bodies.AddDefaulted_GetRef();
			P.At = B.At + FVector(0, 0, B.bGround ? 30 : 0);
			P.Velocity = FVector(FMath::Cos(Around) * Flat, FMath::Sin(Around) * Flat, Up) * Fastest * Random.FRandRange(0.45, 1.25);
			P.Wind = B.Wind;
			P.Floor = B.bGround ? B.At.Z : -UE_BIG_NUMBER;
			P.Slow = Random.FRandRange(0.2, 0.7) * 1e-4;
			P.Burn = Random.FRandRange(1.0, 2.2) * FMath::Clamp(FMath::Sqrt(B.Size / 6), 0.5, 1.7);
			P.Candela = B.Kind == 1 ? 2500 : 900;
			P.Glow = B.Kind == 1 ? 2.5 : 1.2;
			P.Tone = B.Kind == 1 ? 0.06 : 0.22;
			P.Width = B.Size * 5;
			P.Grow = B.Size * Random.FRandRange(7, 13);
			P.Opacity = 0.75;
			P.Last = Random.FRandRange(3, 6);
			P.Seed = Random.FRandRange(0.01, 0.99);
			P.bFlare = false;
		}
	}
}

UInstancedStaticMeshComponent* FSimPyro::MakeClods()
{
	auto* Clods = NewObject<UInstancedStaticMeshComponent>(Holder.Get());
	Clods->SetStaticMesh(ClodShape);
	for (int32 I = 0; I < ClodShape->GetStaticMaterials().Num(); ++I) Clods->SetMaterial(I, ClodLook);
	Clods->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Clods->SetUsingAbsoluteLocation(true);
	Clods->SetUsingAbsoluteRotation(true);
	Clods->SetUsingAbsoluteScale(true);
	Clods->SetupAttachment(Holder->GetRootComponent());
	Clods->SetCullDistances(30000, 45000);
	Clods->bReceivesDecals = false;
	Clods->RegisterComponent();
	return Clods;
}

void FSimPyro::Strike(const FBlast& B, const TFunction<double(double, double)>& Level)
{
	const double R = B.Size;
	const auto Round = [this](double Radius) { const double A = Random.FRandRange(0, UE_TWO_PI); return FVector2D(FMath::Cos(A), FMath::Sin(A)) * Radius; };

	// Cephe geçtikçe yerin tozu kalkar: yakında kalın, uzakta ince bir tabaka. Önce dışa savrulur, sonra asılı kalıp rüzgârla gider.
	const int32 Rolls = B.Dust <= 0 ? 0 : FMath::RoundToInt32((B.Kind == 0 ? 62 : B.Kind == 1 ? 40 : 10) * FMath::Clamp(FMath::Sqrt(R / 6), 0.5, 1.4));
	for (int32 I = 0; I < Rolls; ++I)
	{
		const double U = (I + Random.FRand()) / Rolls, Far = R * (1.1 + (B.Kind == 0 ? 5.4 : B.Kind == 1 ? 3.2 : 0.8) * FMath::Pow(U, 0.85));
		const FVector2D At = Round(Far * 100), Way = At.GetSafeNormal();
		if (Dusts.Num() >= MaxDusts) Dusts.RemoveAt(0);
		FDust& D = Dusts.AddDefaulted_GetRef();
		D.At = B.At + FVector(At, Level(At.X, At.Y));
		D.Push = FVector(Way * (300 + 1100 * (1 - U)) * FMath::Sqrt(R / 8), 0);
		D.Wind = B.Wind * 0.45;
		D.Age = -Arrival(R, Far);
		D.Life = Random.FRandRange(32, 75) * (B.Kind == 2 ? 0.4 : 1);
		D.From = 100 * R * 0.45;
		D.To = 100 * R * Random.FRandRange(0.75, 1.25) * (1.15 - 0.45 * U);
		D.Rise = FMath::Sqrt(R) * Random.FRandRange(22, 60) * (1.1 - 0.8 * U);
		D.Opacity = B.Dust * (0.62 - 0.40 * U) * (B.Kind == 0 ? 1 : 0.75);
		D.Seed = Random.FRandRange(0.01, 0.99);
		D.bSpray = B.bWater;
	}
	if (B.bWater || B.Kind == 2) return;

	if (Scars.Num() >= MaxScars)
	{
		if (Scars[0].Mark) Scars[0].Mark->DestroyComponent();
		if (Scars[0].Clods) Scars[0].Clods->DestroyComponent();
		Scars.RemoveAt(0);
	}
	FScar& Scar = Scars.Add_GetRef({B.At, B.Start, R * (B.Kind == 1 ? 1.15 : 0.95), B.Seed, B.Kind});
	// Leke savrulan toprağın vardığı yere kadar uzanır; çukuru patlayıcıda derin, yakıtta sığdır.
	const double Reach = R * (B.Kind == 1 ? 2.5 : 3.0), Pit = B.Kind == 1 ? 0.22 : 0.42;  // m; çukurun yarıçapı R cinsinden
	auto* Mark = NewObject<UDecalComponent>(Holder.Get());
	auto* Look = UMaterialInstanceDynamic::Create(ScarLook, Mark);
	Look->SetVectorParameterValue(TEXT("Hal"), FLinearColor(0.97f * static_cast<float>(FMath::Min(B.Dust + 0.4, 1.0)), static_cast<float>(B.Seed), B.Kind == 1 ? 1.f : 0.35f, static_cast<float>(Pit * R / Reach)));
	Mark->SetDecalMaterial(Look);
	Mark->DecalSize = FVector(300 + 60 * R, Reach * 100, Reach * 100);
	Mark->FadeScreenSize = 0.002f;
	Mark->SetUsingAbsoluteLocation(true);
	Mark->SetUsingAbsoluteRotation(true);
	Mark->SetupAttachment(Holder->GetRootComponent());
	Mark->SetWorldLocationAndRotation(B.At, FRotator(-90, B.Seed * 360, 0));
	Mark->RegisterComponent();
	Scar.Mark = Mark;

	if (!ClodShape || B.Dust < 0.5) return;
	UInstancedStaticMeshComponent* const Clods = MakeClods();
	const double Whole = FMath::Max(ClodShape->GetBounds().SphereRadius, 1.0);
	TArray<FTransform> Places;
	for (int32 I = FMath::RoundToInt32((B.Kind == 0 ? 90 : 26) * FMath::Clamp(R / 8, 0.4, 1.6)); I > 0; --I)
	{
		// Çoğu kenara yığılır, küçükleri daha uzağa gider.
		const double U = FMath::Square(Random.FRand()), Far = R * Pit * (0.95 + 4.2 * U), Big = R * FMath::Lerp(1.1, 6.0, FMath::Pow(Random.FRand(), 3.0)) * (1 - 0.6 * U);  // m; cm
		const FVector2D At = Round(Far * 100);
		Places.Emplace(FRotator(Random.FRandRange(-180, 180), Random.FRandRange(-180, 180), Random.FRandRange(-180, 180)), B.At + FVector(At, Level(At.X, At.Y) + 0.15 * Big), FVector(Big / Whole) * FVector(1, Random.FRandRange(0.7, 1), Random.FRandRange(0.55, 0.9)));
	}
	Clods->AddInstances(Places, false, true);
	Scar.Clods = Clods;
}

void FSimPyro::DrawDust(double Flow, const FVector& Eye, TArray<FSimSprite>& Out)
{
	for (int32 I = Dusts.Num() - 1; I >= 0; --I)
	{
		FDust& D = Dusts[I];
		if ((D.Age += Flow) >= D.Life) { Dusts.RemoveAt(I); continue; }
		if (D.Age <= 0) continue;
		const double T = D.Age, Share = T / D.Life, Wide = D.From + (D.To - D.From) * (1 - FMath::Exp(-T / 1.1)) + 26 * T;
		D.At += (D.Push * FMath::Exp(-1.5 * T) + D.Wind * FMath::Min(T / 3, 1.0) + FVector(0, 0, D.Rise * FMath::Exp(-T / 5))) * Flow;
		const FVector At = D.At + FVector(0, 0, Wide * 0.12), ToEye = Eye - At;
		const double Far = ToEye.SizeSquared();
		if (Far > FMath::Square(600000.0)) continue;
		// Tabaka yatıktır: yandan basık, tepeden yuvarlak görünür.
		const double Above = FMath::Abs(ToEye.GetSafeNormal().Z), Flat = FMath::Lerp(0.42 + 0.25 * Share, 1.0, Above);
		const double Thick = D.Opacity * FMath::SmoothStep(0.0, 1.3, T) * FMath::Pow(1 - Share, 1.2) * (bHeat ? 0.3 : 1);
		const FQuat Face = FRotationMatrix::MakeFromZX(ToEye, FVector::UpVector ^ ToEye).ToQuat();
		Out.Add({FTransform(Face, At, FVector(Wide / 100, Wide * Flat / 100, 1)),
			{static_cast<float>(Thick), 0, 0, static_cast<float>(Share), 0, D.bSpray ? 3.95f : 2.95f, static_cast<float>(-D.Seed), 0, 0, static_cast<float>(Wide / 100)}, Far});
	}
}

void FSimPyro::DrawWave(int32 Slot, const FBlast& B, double Age)
{
	// Güç uzaklıkla azalır. Buğu ancak nemli havada, su üstünde belirir.
	const double Radius = Front(B.Size, Age), Push = (B.Kind == 0 ? 1.0 : 0.5) * FMath::Min(1.0, FMath::Pow(3.2 * B.Size / Radius, 1.15));
	const bool bShow = B.Kind != 2 && Push > 0.03 && Age < 2.5 && !bHeat;
	if (Waves[Slot]->IsVisible() != bShow) Waves[Slot]->SetVisibility(bShow);
	if (!bShow) return;
	const double Thick = 0.22 * B.Size + 0.012 * Radius;
	Waves[Slot]->SetWorldTransform(FTransform(FQuat::Identity, B.At, FVector(2.12 * (Radius + 0.2 * Thick))));  // çok yüzlü küre cephenin içinde kalmasın
	CastChecked<UMaterialInstanceDynamic>(Waves[Slot]->GetMaterial(0))->SetVectorParameterValue(TEXT("Cephe"), FLinearColor(Radius * 100, Thick * 100, Push, B.Damp * FMath::Exp(-FMath::Square((Radius / B.Size - 5) / 3.5))));
	CastChecked<UMaterialInstanceDynamic>(Waves[Slot]->GetMaterial(0))->SetVectorParameterValue(TEXT("Yerde"), FLinearColor(B.bGround ? B.Dust * FMath::Min(1.0, FMath::Pow(4.5 * B.Size / Radius, 1.6)) : 0, B.bWater ? 1 : 0, B.Seed, 0));
}

void FSimPyro::Update(UWorld& World, const FSimWorldState& State, double Alpha, double Flow, double Dark)
{
	const double Now = Clock = State.World->Time();
	bHeat = SimSensor::IsThermal(SimSensor::GetMode());
	bDay = SimSensor::GetMode() == ESimSensor::Day;
	const APlayerController* Player = World.GetFirstPlayerController();
	if (!Player || !Player->PlayerCameraManager || !Prepare(World)) return;  // malzemeler baştan yüklenir: ilk patlama kareyi bekletmesin
	Hang(State, Now, Alpha);
	const bool bIdle = Bodies.IsEmpty() && Puffs.IsEmpty() && Clouds.IsEmpty() && Dusts.IsEmpty() && Blasts.IsEmpty() && Stores.IsEmpty() && Drawn == 0 && Warm <= 0;
	if (bIdle && State.World->Falling().empty() && (State.World->Bursts().empty() || State.World->Bursts().back().number == LastBurst)) return;
	TRACE_CPUPROFILER_EVENT_SCOPE(SimPyro);
	const FSimGlare Glare(*Player->PlayerCameraManager, Dark);
	const FVector Eye = Glare.Eye;
	const double Pixel = 2 * FMath::Tan(FMath::DegreesToRadians(Player->PlayerCameraManager->GetFOVAngle() / 2)) / 1920;  // rad

	Start(State, Now);
	for (auto It = Wakes.CreateIterator(); It; ++It)
	{
		for (FSlice& S : It->Value.Slices) S.Age += Flow;
		It->Value.Slices.RemoveAll([](const FSlice& S) { return S.Age > 14; });
		if (It->Value.Slices.IsEmpty()) It.RemoveCurrent();
	}

	TArray<FSimSprite> Trails, Bright, Flakes;
	Lit.Reset();
	for (int32 I = Bodies.Num() - 1; I >= 0; --I)
	{
		FBody& B = Bodies[I];
		const double Distance = FVector::Dist(B.At, Eye);
		Step(B, Flow, Distance);
		if (B.Age > B.Burn && B.Points.IsEmpty()) { Bodies.RemoveAt(I); continue; }
		if (Distance < SmokeRange) DrawTrail(B, Eye, Pixel, Trails);
		if (B.Age >= B.Burn) continue;

		// Yanış: tutuşurken kısa bir parlama, sonunda sönme; aradaki titreme çalkantıdandır.
		const double T = B.Age, Flicker = 1 + 0.12 * FMath::Sin(T * 71 + B.Seed * 40) + 0.09 * FMath::Sin(T * 113 + B.Seed * 90);
		const double Power = B.Candela * FMath::Min(T / 0.06, 1.0) * (1 + 0.6 * FMath::Exp(-T / 0.25)) * FMath::Min((B.Burn - T) / (0.25 * B.Burn), 1.0) * Flicker;
		const FVector Through = B.Velocity - B.Wind, Back = -Through.GetSafeNormal();
		const FLinearColor Color = B.bFlare ? FLinearColor(1, 0.80f, 0.50f) : FLinearColor(1, 0.45f, 0.12f);
		Glare.Add(Bright, B.At, Power, Color);
		if (B.bFlare && !bHeat && Distance < 120000)
		{
			// Alevin gövdesi: hızlıyken uzar. Fotoğraflarda bir buçuk, iki metre kadardır.
			const double Speed = Through.Size() / 100, Left = FMath::Min((B.Burn - T) / (0.25 * B.Burn), 1.0), Long = (0.8 + 0.0075 * FMath::Min(Speed, 180.0)) * FMath::Min(T / 0.08, 1.0) * FMath::Sqrt(FMath::Max(Left, 0.05)), Wide = 0.46 * FMath::Sqrt(FMath::Max(Left, 0.05)) * (1 + 0.12 * (Flicker - 1) * 8);
			const FVector ToEye = Eye - B.At, Along = Speed > 1 ? -Back : FVector::UpVector;
			const double Side = FMath::Sqrt(FMath::Max(1 - FMath::Square((Along | ToEye) / Distance), 0.0));  // uçuş yönünden bakılınca kısalır
			if (Side > 0.05 && Long > 0.05)
				Trails.Add({FTransform(FRotationMatrix::MakeFromXZ(Along, ToEye).ToQuat(), B.At + Along * (12 - 50 * Long), FVector(Long, Wide, 1)),
					{14, 0, static_cast<float>(-T * 3.5 - B.Seed * 20), 0, 0, -1, static_cast<float>(B.Seed), 0, 0, static_cast<float>(Wide)}, FMath::Square(FMath::Max(Distance - 100, 1.0))});
		}
		if (Distance < 60000 && B.bFlare)
		{
			// Alevin kuyruğu: hızlıyken uzun, durunca kısa
			const FVector Tail = Back * (40 + 0.016 * Through.Size());
			Glare.Add(Bright, B.At, Power * 0.05, FLinearColor(1, 0.58f, 0.22f), Tail);
			Glare.Add(Bright, B.At, Power * 0.10, FLinearColor(1, 0.72f, 0.36f), Tail * 0.4);
			for (double Owed = Flow * 34 + Random.FRand(); Owed >= 1 && Sparks.Num() < MaxSparks; --Owed)
				Sparks.Add({B.At, FMath::Lerp(B.Wind, B.Velocity, 0.35) + Random.VRand() * Random.FRandRange(150, 900), 0, Random.FRandRange(0.12, 0.5), Power * 0.0012});
		}
		if (Dark > 0.03) Lit.Add({B.At, Power, B.Lantern ? 180000.0 : B.bFlare ? 16000.0 : 5000.0, Color, B.Lantern != 0});
		else if (B.bFlare && Distance < 20000) Lit.Add({B.At, 6 * Power, 2200, Color});  // gündüz yalnızca yanından geçtiği gövdeyi boyar
	}
	for (int32 I = Sparks.Num() - 1; I >= 0; --I)
	{
		FSpark& S = Sparks[I];
		if ((S.Age += Flow) >= S.Life) { Sparks.RemoveAtSwap(I); continue; }
		S.Velocity *= FMath::Exp(-3.5 * Flow);
		S.Velocity.Z -= Gravity * Flow;
		S.At += S.Velocity * Flow;
		Glare.Add(Bright, S.At, S.Candela * FMath::Square(1 - S.Age / S.Life), FLinearColor(1, 0.52f, 0.16f));
	}
	for (int32 I = Puffs.Num() - 1; I >= 0; --I)
	{
		FPuff& P = Puffs[I];
		if ((P.Age += Flow) >= P.Life) { Puffs.RemoveAtSwap(I); continue; }
		P.Velocity = P.Wind + (P.Velocity - P.Wind) * FMath::Exp(-6 * Flow);
		P.At += (P.Velocity + (P.Owner ? Turn(P.Owner, P.At) : FVector::ZeroVector)) * Flow;
		const double T = P.Age / P.Life, Far = FVector::DistSquared(Eye, P.At);
		if (Far > FMath::Square(SmokeRange)) continue;
		const FQuat Face = FRotationMatrix::MakeFromZ(Eye - P.At).ToQuat() * FQuat(FVector::ZAxisVector, P.Seed * 6);
		Trails.Add({FTransform(Face, P.At, FVector(FMath::Lerp(P.From, P.To, FMath::Sqrt(T)) / 100)),
			{static_cast<float>(P.Opacity * (1 - T)), 0, 0, static_cast<float>(T), static_cast<float>(P.Glow * FMath::Exp(-P.Age / 0.07)), static_cast<float>(P.Tone), static_cast<float>(-P.Seed), 0, 0, static_cast<float>(FMath::Lerp(P.From, P.To, FMath::Sqrt(T)) / 100)}, Far});
	}
	for (int32 I = Clouds.Num() - 1; I >= 0; --I)
	{
		FCloud& C = Clouds[I];
		if ((C.Age += Flow) >= C.Life) { Clouds.RemoveAt(I); continue; }
		// Folyo çok hafiftir: hava onu neredeyse atıldığı yerde durdurur, sonra ağır ağır iner.
		C.Velocity = C.Wind + (C.Velocity - C.Wind) * FMath::Exp(-C.Slow * Flow);
		C.At += (C.Velocity + Turn(C.Owner, C.At) - FVector(0, 0, 40)) * Flow;
		const double T = C.Age / C.Life, Far = FVector::DistSquared(Eye, C.At), Size = C.Scale * (0.8 + 10 * (1 - FMath::Exp(-C.Age / 1.1)) + 0.5 * C.Age);  // m
		if (Far > FMath::Square(SmokeRange)) continue;
		const double Long = 1 + 0.8 * FMath::Abs(FMath::Sin(FMath::Acos(FMath::Clamp((Eye - C.At).GetSafeNormal() | C.Along, -1.0, 1.0))));
		const FQuat Face = FRotationMatrix::MakeFromZX(Eye - C.At, C.Along + 0.35 * FVector(FMath::Sin(C.Seed * 40), FMath::Cos(C.Seed * 40), FMath::Sin(C.Seed * 90))).ToQuat();
		const double Thick = FMath::Min(C.Age / 0.06, 1.0) * FMath::Pow(1 - T, 0.8) * FMath::Min(1.0, FMath::Square(5.5 / Size) + 0.35);
		Flakes.Add({FTransform(Face, C.At, FVector(Size * Long, Size, Size)), {static_cast<float>(Thick), static_cast<float>(Size), static_cast<float>(C.Age), static_cast<float>(C.Seed), static_cast<float>(Long)}, Far});
	}

	DrawDust(Flow, Eye, Trails);
	for (int32 I = Blasts.Num() - 1; I >= 0; --I)
		if (Now - Blasts[I].Start > Styles[Blasts[I].Kind].Life) Blasts.RemoveAt(I);
	Shapes.Reset();
	for (int32 I = 0; I < Blasts.Num(); ++I)
	{
		const FBlast& B = Blasts[I];
		const double Age = FMath::Max(Now + (Alpha - 1) * simcore::World::kStep - B.Start, 0.0), Root = FMath::Sqrt(B.Size), Area = FMath::Square(B.Size / 8);
		DrawBlast(I, B, Age, Dark);
		DrawWave(I, B, Age);
		if (B.Kind == 2) continue;
		const double Flash = (B.Kind == 0 ? 7e6 : 2e6) * Area * FMath::Exp(-Age / (0.035 * Root)), Fire = 1.3e6 * Area * FMath::Exp(-FMath::Square(Age / (Styles[B.Kind].Fire * Root)));
		const FVector Middle = B.At + FVector(0, 0, B.Size * 60);
		if (const double Seen = Flash * FMath::Exp(-FMath::Square(Age / (0.05 * Root))); Seen > 2e5) Glare.Add(Bright, Middle, Seen, FLinearColor(1, 0.88f, 0.70f));  // duman kapanınca parıltı görünmez
		if (Flash + Fire > 1000) Lit.Add({Middle, Flash + Fire, 6500 * B.Size, FMath::Lerp(FLinearColor(1, 0.42f, 0.12f), FLinearColor(1, 0.85f, 0.62f), static_cast<float>(Flash / (Flash + Fire)))});
	}
	for (int32 I = Blasts.Num(); I < Volumes.Num(); ++I)
		for (UStaticMeshComponent* Mesh : {Volumes[I], Movers[I], Waves[I]}) if (Mesh->IsVisible()) Mesh->SetVisibility(false);

	DrawStores(State, Alpha);
	Drawn = Trails.Num() + Bright.Num() + Flakes.Num();
	if (Warm > 0) WarmUp(FTransform(FQuat::Identity, Eye + Player->PlayerCameraManager->GetCameraRotation().Vector() * 300, FVector(0.004)), Trails, Flakes, Bright);
	Smoke.Draw(Trails);
	Foil.Draw(Flakes);
	Halos.Draw(Bright);
	Light(Eye, Dark);
}

void FSimPyro::AddHeat(FSimSensorFrame& Frame) const
{
	const APlayerCameraManager* const Camera = Holder.IsValid() ? Holder->GetWorld()->GetFirstPlayerController()->PlayerCameraManager.Get() : nullptr;
	if (!Camera) return;
	const FVector Eye = Camera->GetCameraLocation(), Look = Camera->GetCameraRotation().Vector();
	for (const FBody& B : Bodies)
	{
		constexpr int32 Most = 110;
		const FVector To = B.At - Eye;
		if (Frame.Fires.Num() >= Most || (To | Look) < -5000) continue;
		const bool bBurns = B.Age < B.Burn;
		const double Left = bBurns ? FMath::Min((B.Burn - B.Age) / (0.25 * B.Burn), 1.0) : 0;
		// Yanan parçanın kendisi: fişek magnezyum alevidir, savrulan parça akkor metal ve is.
		if (bBurns)
		{
			const FVector Back = -(B.Velocity - B.Wind).GetSafeNormal() * (B.bFlare ? 60 + 0.022 * (B.Velocity - B.Wind).Size() : 60);
			FSimHeatFire& Head = Frame.Fires.AddDefaulted_GetRef();
			Head.From = B.At;
			Head.To = B.At + Back;
			Head.FromRadius = (B.bFlare ? 0.34f : 0.14f) * static_cast<float>(FMath::Sqrt(FMath::Max(Left, 0.05)));
			Head.ToRadius = Head.FromRadius * 0.6f;
			Head.FromRise = B.bFlare ? 1500 : 650 * Left + 60;
			Head.ToRise = 0.35f * Head.FromRise;
			Head.ToCover = 0.5f;
			Head.bGlare = true;
		}
		// Taze duman bir iki saniyede havanın sıcaklığına iner.
		double Hot = B.bFlare ? 150 : 45;
		const FPoint* Before = nullptr;
		for (int32 I = B.Points.Num() - 1; I >= 0 && Frame.Fires.Num() < Most; --I)
		{
			const FPoint& P = B.Points[I];
			if (Before && P.Age < 2.6 && Before->Age < 1.8 && (P.Age - Before->Age > 0.07 + 0.14 * Before->Age || I == 0 || B.Points[I - 1].Age > 2.6))
			{
				const auto Rise = [Hot](double Age) { return static_cast<float>(Hot * FMath::Exp(-Age / 0.22) + 0.12 * Hot * FMath::Exp(-Age / 0.9)); };
				const auto Cover = [&B](double Age) { return static_cast<float>(0.8 * B.Opacity * FMath::Exp(-Age / 0.8)); };
				FSimHeatFire& Tail = Frame.Fires.AddDefaulted_GetRef();
				Tail.From = Before->At;
				Tail.To = P.At;
				Tail.FromRadius = (B.Width + B.Grow * FMath::Sqrt(Before->Age)) / 200;
				Tail.ToRadius = (B.Width + B.Grow * FMath::Sqrt(P.Age)) / 200;
				Tail.FromRise = Rise(Before->Age);
				Tail.ToRise = Rise(P.Age);
				Tail.FromCover = Cover(Before->Age) * Before->Strength;
				Tail.ToCover = Cover(P.Age) * P.Strength;
				Before = &P;
			}
			if (!Before) Before = &P;
			if (P.Age > 2.6) break;
		}
	}
	Frame.Blasts = Shapes;
	for (const FScar& S : Scars)
	{
		const double T = FMath::Max(Clock - S.Start, 0.0);
		const float Rise = S.Kind == 1 ? 95 * FMath::Exp(-T / 45) + 15 * FMath::Exp(-T / 420) : 42 * FMath::Exp(-T / 30) + 6 * FMath::Exp(-T / 300);
		if (Rise > 0.3f) Frame.Scars.Add({S.At, static_cast<float>(S.Size), Rise, static_cast<float>(S.Seed)});
	}
	UTexture* Noise = nullptr;
	if (BlastLook && !Shapes.IsEmpty() && BlastLook->GetTextureParameterValue(TEXT("Gurultu"), Noise) && Noise) Frame.Noise = Noise->TextureReference.TextureReferenceRHI;
}

void FSimPyro::DrawTrail(const FBody& B, const FVector& Eye, double Pixel, TArray<FSimSprite>& Out) const
{
	const auto Look = [&](const FPoint& P) { return B.Opacity * P.Strength * FMath::Pow(1 - P.Age / B.Last, 0.8); };
	for (int32 I = 1; I < B.Points.Num(); ++I)
	{
		const FPoint &A = B.Points[I - 1], &C = B.Points[I];
		const FVector Middle = (A.At + C.At) / 2, Along = C.At - A.At, ToEye = Eye - Middle;
		const double Length = Along.Size(), Distance = ToEye.Size(), Age = (A.Age + C.Age) / 2;
		// Isı bandında duman daha saydamdır; tazesi sıcaktır, onu ısı kamerası kendi çizer.
		const double Veil = bHeat ? 0.45 * Fade(0.3, 2.0, Age) : 1;
		if (Veil < 0.01) continue;
		if (Length < 1 || Distance < 1) continue;
		double Width = B.Width + B.Grow * FMath::Sqrt(Age);
		// Bir pikselden ince iz titremesin: genişletilir, aynı oranda soluklaşır.
		const double Least = 1.6 * Pixel * Distance, Thin = FMath::Min(1.0, Width / Least);
		Width = FMath::Max(Width, Least);
		const double Glow = B.Age < B.Burn ? B.Glow * (FMath::Exp(-Age / 0.05) + 0.10 * FMath::Exp(-Age / 0.45)) : 0;
		// İzin boyuna bakılınca şerit incelir; orada yerini göze dönük yumaklar alır.
		const double Down = FMath::Abs(Along | ToEye) / (Length * Distance), Ball = Fade(0.90, 0.985, Down), Strip = 1 - Fade(0.94, 0.995, Down);
		const float Data[] = {static_cast<float>(Look(A) * Thin * Veil), static_cast<float>(Look(C) * Thin * Veil), 0, static_cast<float>(Age / B.Last), static_cast<float>(Glow), static_cast<float>(B.Tone), static_cast<float>(B.Seed)};
		const float Wide = static_cast<float>(Width / 100);
		if (Strip > 0.02)
		{
			// Dilim iki ucundan komşusunun üstüne taşar.
			const double Over = FMath::Min(0.35 * Width, 0.45 * Length), Whole = Length + 2 * Over;
			FSimSprite& S = Out.Add_GetRef({FTransform(FRotationMatrix::MakeFromXZ(Along, ToEye).ToQuat(), Middle, FVector(Whole / 100, Width * 1.25 / 100, 1)), {}, Distance * Distance});
			for (int32 K = 0; K < 7; ++K) S.Data[K] = Data[K];
			S.Data[0] *= Strip;
			S.Data[1] *= Strip;
			S.Data[2] = A.Along - Over / 100;
			S.Data[7] = 2 * Over / Whole;
			S.Data[8] = C.Along + Over / 100;
			S.Data[9] = Wide;
		}
		if (Ball > 0.02)
		{
			FSimSprite& S = Out.Add_GetRef({FTransform(FRotationMatrix::MakeFromZ(ToEye).ToQuat() * FQuat(FVector::ZAxisVector, I * 2.4), Middle, FVector(Width * 1.35 / 100)), {}, Distance * Distance});
			for (int32 K = 0; K < 7; ++K) S.Data[K] = Data[K];
			S.Data[0] = (Data[0] + Data[1]) / 2 * Ball * 0.75;
			S.Data[6] = -FMath::Frac(B.Seed + I * 0.371) - 0.01;
			S.Data[9] = Wide;
		}
	}
}

void FSimPyro::Reserve(int32 Slot)
{
	AActor* const Actor = Holder.Get();
	const auto Make = [Actor](const TCHAR* Shape)
	{
		auto* Made = NewObject<UStaticMeshComponent>(Actor);
		Made->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Shape));
		Made->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Made->SetCastShadow(false);
		Made->SetTranslucentSortPriority(-1);
		Made->SetUsingAbsoluteLocation(true);
		Made->SetUsingAbsoluteRotation(true);
		Made->SetUsingAbsoluteScale(true);
		Made->SetupAttachment(Actor->GetRootComponent());
		return Made;
	};
	while (Volumes.Num() <= Slot)
	{
		Volumes.Add(Make(TEXT("/Engine/BasicShapes/Cube.Cube")));
		Volumes.Last()->SetMaterial(0, UMaterialInstanceDynamic::Create(BlastLook, Volumes.Last()));
		Volumes.Last()->RegisterComponent();
		Movers.Add(Make(TEXT("/Engine/BasicShapes/Sphere.Sphere")));
		Movers.Last()->SetMaterial(0, MoverLook);
		Movers.Last()->RegisterComponent();
		Waves.Add(Make(TEXT("/Engine/BasicShapes/Sphere.Sphere")));
		Waves.Last()->SetMaterial(0, UMaterialInstanceDynamic::Create(WaveLook, Waves.Last()));
		Waves.Last()->SetTranslucentSortPriority(-2);
		Waves.Last()->RegisterComponent();
	}
}

void FSimPyro::DrawBlast(int32 Slot, const FBlast& B, double Age, double Dark)
{
	Reserve(Slot);
	UStaticMeshComponent& Mesh = *Volumes[Slot];
	auto& Look = *CastChecked<UMaterialInstanceDynamic>(Mesh.GetMaterial(0));
	const FStyle& Style = Styles[B.Kind];

	// Uzunluklar metre. Ateş topu bir anda açılır, sonra içine hava alarak büyür ve yükselir.
	const double R = B.Size, Root = FMath::Sqrt(R), T = Age, Share = T / Style.Life;
	const double Cloud = B.Kind == 2 ? 0 : R * (1 - FMath::Exp(-(T + 0.012) / (0.06 * Root))) + Style.Grow * R * 0.55 * FMath::Sqrt(T);
	const double Speed = 0.95 * FMath::Sqrt(9.81 * R), High = Style.Rise * R, Lifted = High > 0 ? High * (1 - FMath::Exp(-T * Speed / High)) : 0;
	const double Top = (B.bGround ? 0.45 * R : 0) + Lifted;
	const FVector2D Blown = FVector2D(B.Wind) / 100 * T, Low = Blown * 0.45;
	const double Torn = 1.25 * Fade(0.30, 1.1, Share), Gone = 1 - Fade(0.70, 1.0, Share);

	const bool bDust = B.bGround && B.Dust > 0;
	const double Fastest = Style.Throw * 3.1 * FMath::Sqrt(9.81 * R), Flight = 2.3 * Fastest / 9.81;
	const double Thrown = bDust && T < Flight ? 1 : 0, Slowed = (1 - FMath::Exp(-0.35 * T)) / 0.35 + 0.02, Dropped = 0.42 * 9.81 * T * T;
	const double Skirt = R * (0.9 + 1.9 * (1 - FMath::Exp(-T / (0.28 * Root))) + 0.18 * FMath::Sqrt(T)), SkirtHigh = R * (0.24 + 0.17 * FMath::Sqrt(T));
	const double Stem = B.Kind == 2 ? 0 : (B.Kind == 1 ? 0.40 : 0.66) * R * (1 + 0.16 * FMath::Sqrt(T));

	FBox Box(EForceInit::ForceInit);
	if (Cloud > 0) Box += FBox::BuildAABB(FVector(Blown.X, Blown.Y, Top), FVector(1.45 * Cloud));
	double Column = 0, ColumnWide = 0;
	if (bDust)
	{
		ColumnWide = FMath::Max3(Skirt * 1.35, Stem * 2.2, Thrown * Fastest * Slowed * 0.85);
		Column = FMath::Max3(Cloud > 0 ? Top : 0, SkirtHigh * 2, Thrown * FMath::Max(Fastest * Slowed * 1.25 - Dropped, 0.0));
		Box += FBox(FVector(FMath::Min(Low.X, Blown.X) - ColumnWide, FMath::Min(Low.Y, Blown.Y) - ColumnWide, -2), FVector(FMath::Max(Low.X, Blown.X) + ColumnWide, FMath::Max(Low.Y, Blown.Y) + ColumnWide, Column));
	}
	if (!Box.IsValid) return;
	const FVector Middle = Box.GetCenter(), Half = Box.GetExtent();
	Mesh.SetWorldTransform(FTransform(FQuat::Identity, B.At + Middle * 100, Half * 2));
	if (Mesh.IsVisible() == bHeat) Mesh.SetVisibility(!bHeat);
	Movers[Slot]->SetWorldTransform(FTransform(FQuat::Identity, B.At + FVector(Blown.X, Blown.Y, Top) * 100, FVector(2.2 * FMath::Max(Cloud, 0.01))));
	// Bu küre derinliğe de yazar: ısı ve gece görüş kamerası onu katı bir yüzey sanır.
	if (const bool bMove = bDay && Cloud > 0; Movers[Slot]->IsVisible() != bMove) Movers[Slot]->SetVisibility(bMove);

	const double Burning = Style.Fire > 0 ? 1.08 * FMath::Exp(-FMath::Pow(T / (Style.Fire * Root), 1.35)) : 0, Fire = Burning > 0.12 ? Burning : 0;
	FSimHeatBlast& Shape = Shapes.AddDefaulted_GetRef();
	Shape.Middle = B.At + Middle * 100;
	Shape.Half = FVector4f(FVector3f(Half), 0);
	Shape.Spot = FVector4f(FVector3f(-Middle), 0);
	Shape.Top = FVector4f(Blown.X, Blown.Y, Top, Cloud);
	Shape.State = FVector4f(1.3 * (1 - FMath::Exp(-T / (0.9 * Root))), Torn, B.Seed, R);
	Shape.Low = FVector4f(Low.X, Low.Y, Column, ColumnWide);
	Shape.Stem = FVector4f(bDust && Lifted > 0.1 * R ? Stem * Fade(0.0, 0.9, Lifted / R) : 0, 0.75 * FMath::Exp(-T / (0.6 * Style.Life)), Lifted * 0.8, 0);
	Shape.Skirt = FVector4f(bDust ? Skirt : 0, SkirtHigh, B.Dust * (B.Kind == 1 ? 0.55 : 0.8) * FMath::Exp(-T / (0.50 * Style.Life)), 0);
	Shape.Throw = FVector4f(Thrown * Fastest, B.Dust * (1 - Fade(0.45, 1.0, T / FMath::Max(Flight, 0.1))), Slowed, Dropped);
	const double Dilute = Cloud > 0 ? FMath::Pow(R / FMath::Max(Cloud, R), 1.7) : 0;
	Shape.Soot = 9.0 / R * Dilute * Gone;
	Shape.Dust = 5.5 / R * Gone * (1 - 0.6 * Share);
	Shape.Fire = Fire;
	// Ateş söndükten sonra bulut önce hızlı, sonra yavaş soğur; toz yalnızca ilk anda ılıktır.
	const double Late = FMath::Max(T - 0.6 * Style.Fire * Root, 0.0);
	Shape.SootRise = B.Kind == 1 ? 210 * FMath::Exp(-Late / (0.8 * Root)) + 42 * FMath::Exp(-Late / (4.5 * Root)) : B.Kind == 0 ? 190 * FMath::Exp(-Late / (0.45 * Root)) + 26 * FMath::Exp(-Late / (3 * Root)) : 0;
	Shape.DustRise = (B.Kind == 2 ? 3 : 14) * FMath::Exp(-T / (0.7 * Root)) + 0.8;
	if (bHeat) return;
	const TPair<const TCHAR*, FVector4f> Values[] = {{TEXT("Yari"), Shape.Half}, {TEXT("Yer"), Shape.Spot}, {TEXT("Tepe"), Shape.Top}, {TEXT("Durum"), Shape.State}, {TEXT("Alt"), Shape.Low}, {TEXT("Sap"), Shape.Stem}, {TEXT("Etek"), Shape.Skirt}, {TEXT("Fis"), Shape.Throw}};
	for (const auto& [Name, V] : Values) Look.SetVectorParameterValue(Name, FLinearColor(V));
	Look.SetVectorParameterValue(TEXT("Yog"), FLinearColor(Shape.Soot, Shape.Dust, 0, 0));
	Look.SetVectorParameterValue(TEXT("Is"), Style.Soot);
	Look.SetVectorParameterValue(TEXT("Toz"), B.bWater ? FLinearColor(0.78f, 0.84f, 0.86f) : FLinearColor(0.40f, 0.34f, 0.26f));
	Look.SetVectorParameterValue(TEXT("Ates"), FLinearColor(Fire, 1.5e5 * (1 + 2 * FMath::Exp(-T / (0.03 * Root))), 0.62, Fire));
}

void FSimPyro::DrawStores(const FSimWorldState& State, double Alpha)
{
	const auto& Falling = State.World->Falling();
	for (auto It = Stores.CreateIterator(); It; ++It)
		if (std::none_of(Falling.begin(), Falling.end(), [&](const simcore::FallingStore& F) { return F.number == It->Key; }))
		{
			for (UStaticMeshComponent* Part : It->Value) Part->DestroyComponent();
			It.RemoveCurrent();
		}
	for (const simcore::FallingStore& F : Falling)
	{
		TArray<UStaticMeshComponent*>* Parts = Stores.Find(F.number);
		const bool bTank = F.store.burst <= 0;
		// Boyu kütlesinden kestirilir: dolu bir gövde için küp kökle büyür. Depo daha uzun ve daha hafiftir.
		const double Long = FMath::Clamp((bTank ? 0.62 : 0.36) * FMath::Pow(F.store.mass, 1.0 / 3), 0.5, 5.5), Wide = Long / (bTank ? 7.0 : 7.8);
		if (!Parts)
		{
			if (Stores.Num() >= 24) continue;
			Parts = &Stores.Add(F.number);
			UMaterialInstanceDynamic* const Paint = UMaterialInstanceDynamic::Create(LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")), Holder.Get());
			Paint->SetVectorParameterValue(TEXT("Color"), bTank ? FLinearColor(0.28f, 0.29f, 0.30f) : FLinearColor(0.075f, 0.085f, 0.055f));
			const auto Part = [&](const TCHAR* Shape, const FTransform& Place)
			{
				auto* Made = NewObject<UStaticMeshComponent>(Holder.Get());
				Made->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), Shape, Shape)));
				Made->SetMaterial(0, Paint);
				Made->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Made->SetupAttachment(Parts->IsEmpty() ? Holder->GetRootComponent() : (*Parts)[0]);
				Made->SetRelativeTransform(Place);
				if (!Parts->IsEmpty()) Made->SetUsingAbsoluteScale(true);
				Made->RegisterComponent();
				Parts->Add(Made);
			};
			Part(TEXT("Sphere"), FTransform(FQuat::Identity, FVector::ZeroVector, FVector(Long, Wide, Wide)));
			for (const double Roll : {45.0, -45.0}) Part(TEXT("Cube"), FTransform(FRotator(0, 0, Roll).Quaternion(), FVector(-38, 0, 0), FVector(Long * 0.17, Wide * (bTank ? 1.5 : 1.9), 0.012)));
		}
		// Burnu gittiği yöne döner.
		const simcore::Vec3 At = F.store.position + F.store.velocity * ((Alpha - 1) * simcore::World::kStep);
		const FTransform Here = State.Place(At, {}), Next = State.Place(At + F.store.velocity * 0.1, {});
		(*Parts)[0]->SetWorldLocationAndRotation(Here.GetLocation(), FRotationMatrix::MakeFromX(Next.GetLocation() - Here.GetLocation()).ToQuat());
	}
}

void FSimPyro::Light(const FVector& Eye, double Dark)
{
	// Gözün en çok fark edeceği ışıklar yanar.
	Lit.Sort([&](const FLit& A, const FLit& B) { return A.Candela / (1e8 + FVector::DistSquared(A.At, Eye)) > B.Candela / (1e8 + FVector::DistSquared(B.At, Eye)); });
	// Gökte asılı fişeğin en etkilisi ayrı bir ışıktır: gölgeleri fişek sallandıkça gezinir. Gölgeli ışık pahalıdır, bir tane yeter.
	const int32 Above = Lit.IndexOfByPredicate([](const FLit& L) { return L.bSky; });
	if (Above != INDEX_NONE && !Sky)
	{
		Sky = NewObject<UPointLightComponent>(Holder.Get());
		Sky->SetIntensityUnits(ELightUnits::Candelas);
		Sky->SetCastShadows(true);
		Sky->SetSpecularScale(0.4f);
		Sky->SetSourceRadius(15);
		Sky->SetUsingAbsoluteLocation(true);
		Sky->SetupAttachment(Holder->GetRootComponent());
		Sky->RegisterComponent();
	}
	if (Sky && Sky->IsVisible() != (Above != INDEX_NONE)) Sky->SetVisibility(Above != INDEX_NONE);
	if (Above != INDEX_NONE)
	{
		Sky->SetWorldLocation(Lit[Above].At);
		Sky->SetAttenuationRadius(Lit[Above].Range);
		Sky->SetLightColor(Lit[Above].Color);
		Sky->SetIntensity(Lit[Above].Candela * FMath::Pow(0.25, Dark));
		Lit.RemoveAt(Above);
	}
	const int32 Count = FMath::Min(Lit.Num(), MaxLights);
	while (Lights.Num() < Count)
	{
		auto* Made = NewObject<UPointLightComponent>(Holder.Get());
		Made->SetIntensityUnits(ELightUnits::Candelas);
		Made->SetCastShadows(false);
		Made->SetSpecularScale(0.3f);
		Made->SetSourceRadius(20);
		Made->SetUsingAbsoluteLocation(true);
		Made->SetupAttachment(Holder->GetRootComponent());
		Made->RegisterComponent();
		Lights.Add(Made);
	}
	for (int32 I = 0; I < Lights.Num(); ++I)
	{
		if (Lights[I]->IsVisible() != (I < Count)) Lights[I]->SetVisibility(I < Count);
		if (I >= Count) continue;
		Lights[I]->SetWorldLocation(Lit[I].At);
		Lights[I]->SetAttenuationRadius(Lit[I].Range);
		Lights[I]->SetLightColor(Lit[I].Color);
		// Gece göz karanlığa alışkındır (SimBurners.cpp): aynı ışık her yeri bembeyaz yapmasın.
		Lights[I]->SetIntensity(Lit[I].Candela * FMath::Pow(0.02, Dark));
	}
}

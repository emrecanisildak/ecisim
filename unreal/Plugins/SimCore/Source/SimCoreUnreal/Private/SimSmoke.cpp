#include "SimSmoke.h"

#include "Components/DecalComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"

using namespace SimBridge;

namespace
{
	constexpr int32 MaxShown = 8, MaxLights = 4, MaxEmbers = 160, MaxScreens = 12, MaxFields = 6;
	constexpr double ScreenFade = 45, ScreenLife = 60;  // s
}

void FSimSmoke::Screen(const FVector& At, const FVector& Forward, const FVector& Wind, int32 Count, double Delay)
{
	int32 Mine = 0;
	for (const FSource& S : Sources) Mine += S.Number == 0;
	if (Mine >= MaxScreens) Sources.RemoveAt(Sources.IndexOfByPredicate([](const FSource& S) { return S.Number == 0; }));
	FSource& S = Sources.AddDefaulted_GetRef();
	S.Kind = EKind::Screen;
	S.At = At;
	S.Wind = FVector2D(Wind) / 100;
	S.Way = FVector2D(Forward).GetSafeNormal();
	S.Color = FLinearColor(0.90f, 0.90f, 0.89f);
	S.Start = Clock + Delay;
	S.Duration = ScreenLife;
	S.Size = 30;
	S.Count = FMath::Max(Count, 2);
	S.Seed = Random.FRandRange(0.05, 0.95);
}

bool FSimSmoke::Prepare(UWorld& World)
{
	if (Holder.IsValid()) return true;
	if (bMissing) return false;
	const auto Load = [this](const TCHAR* Name)
	{
		auto* Found = LoadObject<UMaterialInterface>(nullptr, Name, nullptr, LOAD_NoWarn | LOAD_Quiet);
		bMissing |= Found == nullptr;
		return Found;
	};
	Look = Load(TEXT("/Game/AssetStore/Ana/M_Sutun.M_Sutun"));
	ScarLook = Load(TEXT("/Game/AssetStore/Ana/M_Yanik.M_Yanik"));
	FieldLook = Load(TEXT("/Game/AssetStore/Ana/M_Aniz.M_Aniz"));
	UMaterialInterface* const Halo = Load(TEXT("/Game/AssetStore/Ana/M_Hale.M_Hale"));
	UMaterialInterface* const Tongue = Load(TEXT("/Game/AssetStore/Ana/M_AnizAlevi.M_AnizAlevi"));
	if (bMissing)
	{
		UE_LOG(LogSimCore, Warning, TEXT("duman malzemesi yok; önce `ecisim.ps1 aktar` çalıştırın"));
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
	Halos.Create(*Actor, *Root, *Halo, 2);
	Flames.Create(*Actor, *Root, *Tongue, 1);
	Volumes.Reset();
	Lights.Reset();
	for (int32 I = 0; I < MaxShown; ++I)
	{
		auto* Made = NewObject<UStaticMeshComponent>(Actor);
		Made->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
		Made->SetMaterial(0, UMaterialInstanceDynamic::Create(Look, Made));
		Made->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Made->SetCastShadow(false);
		Made->SetVisibility(false);
		Made->SetTranslucentSortPriority(-10 - I);  // en yakını en son çizilir, patlama ve fişek onun önündedir
		Made->SetUsingAbsoluteLocation(true);
		Made->SetUsingAbsoluteRotation(true);
		Made->SetUsingAbsoluteScale(true);
		Made->SetupAttachment(Root);
		Made->RegisterComponent();
		Volumes.Add(Made);
	}
	Warm = 90;  // SimPyro.cpp: gölgelendirici ilk dumanda değil açılışta hazırlansın
	return true;
}

void FSimSmoke::Clear()
{
	Fields.Empty();
	if (AActor* Actor = Holder.Get()) Actor->Destroy();
	Holder = nullptr;
	Volumes.Empty();
	Lights.Empty();
	Sources.Empty();
	Shapes.Empty();
	Embers.Empty();
	Drawn = 0;
}

FSimSmoke::FCounts FSimSmoke::Count() const
{
	FCounts C{Sources.Num(), Shapes.Num(), 0, Embers.Num(), Fields.Num()};
	for (const TUniquePtr<FSimField>& F : Fields) C.Tongues += F->Tongues(), C.Burnt = FMath::Max(C.Burnt, F->BurntShare());
	for (const UPointLightComponent* L : Lights) C.Lights += L->IsVisible();
	return C;
}

/** Çekirdekteki etkilerle eşitlenir; yeni gelenin rüzgârı ve çizilen zemini bir kez sorulur. */
void FSimSmoke::Collect(const FSimWorldState& State, double Now)
{
	const auto& Effects = State.World->Effects();
	for (int32 I = Sources.Num() - 1; I >= 0; --I)
	{
		FSource& S = Sources[I];
		const bool bGone = S.Number == 0 ? Now > S.Start + S.Duration + ScreenFade || Now < S.Start - 5
			: std::none_of(Effects.begin(), Effects.end(), [&](const simcore::Effect& E) { return E.number == S.Number && E.start == S.Start; });
		if (!bGone) continue;
		if (S.Mark) S.Mark->DestroyComponent();
		Sources.RemoveAt(I);
	}
	Fields.RemoveAll([Now](const TUniquePtr<FSimField>& F) { return Now < F->Start(); });  // sahne başa döndü
	for (const simcore::Effect& E : Effects)
	{
		if (E.kind == simcore::Effect::Kind::Illumination) continue;
		if (E.kind == simcore::Effect::Kind::Field)
		{
			if (Fields.ContainsByPredicate([&](const TUniquePtr<FSimField>& F) { return F->Number() == E.number; })) continue;
			if (Fields.Num() >= MaxFields) Fields.RemoveAt(0);
			Fields.Add(MakeUnique<FSimField>(*Holder, *FieldLook, State, E, Random.FRandRange(0.05, 0.95)));
			continue;
		}
		FSource* S = Sources.FindByPredicate([&](const FSource& One) { return One.Number == E.number; });
		const bool bNew = !S;
		if (bNew)
		{
			S = &Sources.AddDefaulted_GetRef();
			S->Kind = E.kind == simcore::Effect::Kind::Fire ? EKind::Fire : E.kind == simcore::Effect::Kind::Signal ? EKind::Signal : E.kind == simcore::Effect::Kind::Whirl ? EKind::Whirl : EKind::Screen;
			S->Number = E.number;
			S->Start = E.start;
			S->Size = E.size;
			S->Seed = Random.FRandRange(0.05, 0.95);
			S->Color = S->Kind == EKind::Fire ? FLinearColor(0.034f, 0.031f, 0.029f) : S->Kind == EKind::Whirl ? FLinearColor(0.60f, 0.47f, 0.34f)
				: S->Kind == EKind::Screen ? FLinearColor(0.90f, 0.90f, 0.89f) : FLinearColor(E.color.x, E.color.y, E.color.z);
		}
		S->Duration = E.duration;
		const bool bMoves = S->Kind == EKind::Whirl;
		if (!bNew && !bMoves && (S->bGround || Now - S->Asked < 1)) continue;
		if (bNew || bMoves) S->At = FVector(State.Place(E.position + simcore::Vec3{0, 0, S->Raise}, {}).GetLocation());
		if (!State.Run || !State.Globe.Frame)
		{
			const simcore::Vec3 Wind = State.World->GetEnvironment().wind;
			S->Wind = FVector2D(Wind.x, -Wind.y);
			S->Way = FVector2D(FMath::Cos(FMath::DegreesToRadians(E.heading)), FMath::Sin(FMath::DegreesToRadians(E.heading)));
			S->bGround = true;
			continue;
		}
		const simcore::Geodetic Where = State.Run->Where().frame.ToGeodetic(E.position);
		const FTransform Frame = State.Globe.Frame(Where.latitude, Where.longitude, Where.height);
		if (bNew || Now - S->Asked >= 1)
		{
			S->Asked = Now;
			if (State.World->Weather())
			{
				const simcore::Vec3 Wind = State.World->Weather()->At(E.position, Now).wind;
				S->Wind = FVector2D(Frame.TransformVectorNoScale(FVector(Wind.x, -Wind.y, 0)));
			}
			const double Way = FMath::DegreesToRadians(E.heading + State.Run->Where().frame.Convergence(E.position));
			S->Way = FVector2D(Frame.TransformVectorNoScale(FVector(FMath::Cos(Way), FMath::Sin(Way), 0))).GetSafeNormal();
			if (State.Globe.Surface)
				if (const TOptional<FSimGround> Ground = State.Globe.Surface(Where.latitude, Where.longitude, E.position.z))
				{
					S->bGround = true;
					S->Raise = Ground->Height - E.position.z;
					S->At = State.Globe.Frame(Where.latitude, Where.longitude, Ground->Height).GetLocation();
				}
		}
		if (S->Kind != EKind::Fire || !S->bGround || S->Mark) continue;
		// Yanan yerin altı istir, çevresindeki ot gider.
		if (State.Globe.Bare) State.Globe.Bare(Where.latitude, Where.longitude, S->Size * 1.3);
		auto* Mark = NewObject<UDecalComponent>(Holder.Get());
		auto* Paint = UMaterialInstanceDynamic::Create(ScarLook, Mark);
		Paint->SetVectorParameterValue(TEXT("Hal"), FLinearColor(0.97f, static_cast<float>(S->Seed), 1, 0.03f));
		Mark->SetDecalMaterial(Paint);
		Mark->DecalSize = FVector(200 + 40 * S->Size, S->Size * 230, S->Size * 230);
		Mark->FadeScreenSize = 0.002f;
		Mark->SetUsingAbsoluteLocation(true);
		Mark->SetUsingAbsoluteRotation(true);
		Mark->SetupAttachment(Holder->GetRootComponent());
		Mark->SetWorldLocationAndRotation(S->At, FRotator(-90, S->Seed * 360, 0));
		Mark->RegisterComponent();
		S->Mark = Mark;
	}
}

/** Biçimin sayıları (SimPlume.ush) ve onu saran kutu. Henüz başlamadıysa ya da dağıldıysa false. */
bool FSimSmoke::Describe(const FSource& S, double Age, FSimHeatPlumeCloud& Out) const
{
	if (Age <= 0) return false;
	const FVector2D Wind = S.Wind.Size() < 0.6 ? FVector2D(0.6, 0) : S.Wind;
	const double Speed = Wind.Size(), R = S.Size;
	double Rise = 0, Calm = 20, Grow = 0.2, Dense = 1, Flame = 0, Life = 60;
	FBox Box(EForceInit::ForceInit);
	const auto Column = [&]
	{
		// SimPlume.ush içindeki eksenin aynısı: kutu dumanın bugünkü boyunu sarar.
		const FVector2D Way = Wind / Speed;
		for (int32 I = 0; I <= 8; ++I)
		{
			const double First = FMath::Max(Age - S.Duration, 0.0), T = FMath::Lerp(First, FMath::Max(FMath::Min(Age, Life), First), I / 8.0);
			const double Along = Speed * (T - 1.6 * (1 - FMath::Exp(-T / 3.2))), Up = Rise * Calm * (1 - FMath::Exp(-T / Calm)) + (0.06 * Rise + 0.12) * T, Wide = (R + Grow * (Up + 0.42 * Along)) * 1.75;
			Box += FBox::BuildAABB(FVector(Way.X * Along, Way.Y * Along, Up), FVector(Wide));
		}
		return Age < S.Duration + Life;
	};
	bool bLeft = true;
	switch (S.Kind)
	{
	case EKind::Fire:
		// Büyük ateş dumanını daha hızlı ve daha yükseğe iter.
		Rise = 4.2 + 2.1 * FMath::Sqrt(R);
		Calm = 15 + 2.5 * R;
		Grow = 0.19;
		Dense = 5.2 / R;
		Flame = 1.5 + 1.75 * R;
		Life = 105;
		bLeft = Column();
		if (Age < S.Duration + 2) Box += FBox(FVector(-1.6 * R, -1.6 * R, -1), FVector(1.6 * R, 1.6 * R, Flame * 1.8));
		break;
	case EKind::Signal:
		Rise = 1.5;
		Calm = 9;
		Grow = 0.23;
		Dense = 14;
		Life = 42;
		bLeft = Column();
		break;
	case EKind::Screen:
	{
		const double Share = R / 32, Wide = Share * (2.0 + 8.2 * (1 - FMath::Exp(-Age / 3.4)) + 0.55 * FMath::Sqrt(Age)) * 1.75;
		const FVector2D Gone = Wind * 0.75 * Age;
		Dense = 1.1 / Share;
		Life = ScreenFade;
		Box = FBox(FVector(Gone.X - R * 1.15 - Wide, Gone.Y - R * 1.15 - Wide, -4), FVector(Gone.X + R * 1.15 + Wide, Gone.Y + R * 1.15 + Wide, Wide * 1.6 + 4));
		bLeft = Age < S.Duration + Life;
		break;
	}
	case EKind::Whirl:
	{
		const double High = 15 * R, Lean = 0.10 * Speed * High + 1.6 * R, Wide = 3.6 * R;
		Dense = 0.80 / R;
		const FVector2D Way = Wind / Speed * Lean;
		Box = FBox(FVector(FMath::Min(Way.X, 0.0) - Wide, FMath::Min(Way.Y, 0.0) - Wide, -1), FVector(FMath::Max(Way.X, 0.0) + Wide, FMath::Max(Way.Y, 0.0) + Wide, High * 1.15));
		bLeft = Age < S.Duration;
		break;
	}
	}
	if (!bLeft) return false;
	Box.Min.Z = FMath::Max(Box.Min.Z, -6.0);  // yerin altını adımlamaya gerek yok
	const FVector Middle = Box.GetCenter();
	Out.Middle = S.At + Middle * 100;
	Out.Half = FVector4f(FVector3f(Box.GetExtent()), 0);
	Out.Spot = FVector4f(FVector3f(-Middle), 0);
	Out.K0 = FVector4f(S.Kind == EKind::Screen ? 1 : S.Kind == EKind::Whirl ? 2 : 0, Age, S.Duration, S.Seed);
	Out.K1 = FVector4f(Wind.X, Wind.Y, Rise, Calm);
	Out.K2 = FVector4f(R, Grow, Dense, Flame);
	Out.K3 = FVector4f(Life, S.Way.X, S.Way.Y, S.Count);
	// Isı bandında is görünen ışıktakinden saydamdır; işaret dumanı ve sis bombası ise soğuktur.
	Out.Rise = S.Kind == EKind::Fire ? 260 : S.Kind == EKind::Signal ? 26 : S.Kind == EKind::Screen ? 4 * FMath::Exp(-Age / 8) : 1.5;
	Out.Veil = S.Kind == EKind::Fire ? 0.55 : S.Kind == EKind::Signal ? 0.18 : S.Kind == EKind::Screen ? 0.45 : 0.6;
	return true;
}

void FSimSmoke::Light(int32& Lamps, const FVector& At, double Candela, double Reach, double Wide, double Dark)
{
	if (Lamps >= MaxLights) return;
	while (Lights.Num() <= Lamps)
	{
		auto* Made = NewObject<UPointLightComponent>(Holder.Get());
		Made->SetIntensityUnits(ELightUnits::Candelas);
		Made->SetCastShadows(false);
		Made->SetSpecularScale(0.3f);
		Made->SetUsingAbsoluteLocation(true);
		Made->SetupAttachment(Holder->GetRootComponent());
		Made->RegisterComponent();
		Lights.Add(Made);
	}
	UPointLightComponent& Lamp = *Lights[Lamps++];
	if (!Lamp.IsVisible()) Lamp.SetVisibility(true);
	Lamp.SetWorldLocation(At);
	Lamp.SetAttenuationRadius(Reach);
	Lamp.SetSourceRadius(Wide);
	Lamp.SetLightColor(FLinearColor(1, 0.46f, 0.14f));
	Lamp.SetIntensity(Candela * FMath::Pow(0.02, Dark));  // SimPyro.cpp: gece göz karanlığa alışkındır
}

void FSimSmoke::Burn(const FSource& S, double Age, double Flow, double Dark, const FSimGlare& Glare, TArray<FSimSprite>& Bright, int32& Lamps)
{
	const double Power = FMath::SmoothStep(0.0, 4.0, Age) * (1 - FMath::SmoothStep(S.Duration - 6, S.Duration + 1.5, Age));
	if (Power < 0.01) return;
	const double T = Age + S.Seed * 50, Flicker = 1 + 0.10 * FMath::Sin(T * 9.1) + 0.08 * FMath::Sin(T * 14.7 + 1) + 0.07 * FMath::Sin(T * 23.3 + 2), High = 1.5 + 1.75 * S.Size;
	const double Candela = 15000 * FMath::Square(S.Size) * Power * Flicker, Distance = FVector::Dist(Glare.Eye, S.At);
	const FVector Middle = S.At + FVector(S.Wind.X * 8, S.Wind.Y * 8, High * 45);
	const FLinearColor Color(1, 0.46f, 0.14f);
	if (Distance > 30000) Glare.Add(Bright, Middle, Candela * 0.35, Color);  // uzakta alevin kendisi bir pikselden küçüktür
	if (Dark > 0.03 && Distance < 400000)  // gölgeler ve parıltı kıpırdasın
		Light(Lamps, Middle + FVector(0, 0, High * 25) + 14 * S.Size * FVector(FMath::Sin(T * 7), FMath::Sin(T * 8.3 + 1), 0), Candela, 5000 + 3600 * S.Size, 60 * S.Size, Dark);
	if (Distance > 40000) return;
	for (double Owed = Flow * 16 * FMath::Sqrt(S.Size) * Power + Random.FRand(); Owed >= 1 && Embers.Num() < MaxEmbers; --Owed)
	{
		const double Turn = Random.FRandRange(0, UE_TWO_PI), Out = FMath::Sqrt(Random.FRand()) * 0.8 * S.Size * 100;
		Embers.Add({S.At + FVector(FMath::Cos(Turn) * Out, FMath::Sin(Turn) * Out, High * Random.FRandRange(15, 70)),
			FVector(S.Wind.X * 70, S.Wind.Y * 70, 0) + FVector(Random.FRandRange(-90, 90), Random.FRandRange(-90, 90), Random.FRandRange(260, 620) * FMath::Sqrt(FMath::Max(S.Size / 3, 0.4))), 0, Random.FRandRange(0.7, 2.6), 0.03 * FMath::Pow(12.0, Random.FRand())});
	}
}

void FSimSmoke::Update(UWorld& World, const FSimWorldState& State, double Alpha, double Flow, double Dark)
{
	Clock = State.World->Time();
	const APlayerController* Player = World.GetFirstPlayerController();
	if (!Player || !Player->PlayerCameraManager || !Prepare(World)) return;
	if (Sources.IsEmpty() && Fields.IsEmpty() && State.World->Effects().empty() && Drawn == 0 && Embers.IsEmpty() && Warm <= 0) return;
	TRACE_CPUPROFILER_EVENT_SCOPE(SimSmoke);
	Collect(State, Clock);
	const bool bHeat = SimSensor::IsThermal(SimSensor::GetMode());
	const FSimGlare Glare(*Player->PlayerCameraManager, Dark);
	const double Now = Clock + (Alpha - 1) * simcore::World::kStep;
	Eye = Glare.Eye;

	struct FSeen { FSimHeatPlumeCloud Shape; const FSource* Source = nullptr; const FSimField* Field = nullptr; double Far = 0; };
	TArray<FSeen> Seen;
	TArray<FSimSprite> Bright, Fire;
	int32 Lamps = 0;
	HeatField = 0;
	double Nearest = 0;
	for (const TUniquePtr<FSimField>& F : Fields)
	{
		F->Update(State, Now);
		TArray<FSimField::FLamp> Clusters;
		TArray<FVector> Sparks;
		F->Flames(Glare, Dark, Fire, Bright, Clusters, Sparks);
		for (int32 I = 0; I < Clusters.Num(); ++I)
		{
			const double T = Now * 1.0 + I * 11.3, Flicker = 1 + 0.09 * FMath::Sin(T * 8.3) + 0.07 * FMath::Sin(T * 13.9 + 1) + 0.05 * FMath::Sin(T * 21.7 + 2);
			Light(Lamps, Clusters[I].At + 30 * FVector(FMath::Sin(T * 6.1), FMath::Sin(T * 7.7 + 1), 0), Clusters[I].Candela * Flicker, 9000, 350, Dark);
		}
		for (const FVector& At : Sparks)
			if (Flow > 0 && Embers.Num() < MaxEmbers)
				Embers.Add({At, FVector(F->SmokeWind() * 70, 0) + FVector(Random.FRandRange(-90, 90), Random.FRandRange(-90, 90), Random.FRandRange(200, 480)), 0, Random.FRandRange(0.7, 2.4), 0.015 * FMath::Pow(8.0, Random.FRand())});
		FSeen One;
		One.Field = F.Get();
		if (!F->Describe(One.Shape)) continue;
		One.Far = FMath::Max(FVector::Dist(Glare.Eye, F->Middle()) - One.Shape.Half.X * 100, 0.0);
		if (One.Far < 2000000) Seen.Add(One);
	}
	for (const FSource& S : Sources)
	{
		FSeen One;
		One.Source = &S;
		if (S.Kind == EKind::Fire) Burn(S, Now - S.Start, Flow, Dark, Glare, Bright, Lamps);
		if (!Describe(S, Now - S.Start, One.Shape)) continue;
		One.Far = FVector::Dist(Glare.Eye, S.At);
		if (One.Far > (S.Kind == EKind::Fire ? 3000000 : 800000)) continue;
		Seen.Add(One);
	}
	Seen.Sort([](const FSeen& A, const FSeen& B) { return A.Far < B.Far; });
	if (Seen.Num() > MaxShown) Seen.SetNum(MaxShown);
	for (int32 I = Lamps; I < Lights.Num(); ++I) if (Lights[I]->IsVisible()) Lights[I]->SetVisibility(false);

	for (const TUniquePtr<FSimField>& F : Fields)
		if (const double Far = FVector::Dist(Glare.Eye, F->Middle()); F->IsReady() && (HeatField == 0 || Far < Nearest)) HeatField = F->Number(), Nearest = Far;

	Shapes.Reset();
	for (int32 I = 0; I < Volumes.Num(); ++I)
	{
		UStaticMeshComponent& Mesh = *Volumes[I];
		const bool bShow = I < Seen.Num() && !bHeat;
		if (Warm > 0 && I == 0 && Seen.IsEmpty())
		{
			Mesh.SetWorldTransform(FTransform(FQuat::Identity, Glare.Eye + Player->PlayerCameraManager->GetCameraRotation().Vector() * 300, FVector(0.004)));
			Mesh.SetVisibility(--Warm > 0);
			continue;
		}
		if (I < Seen.Num() && (!Seen[I].Field || Seen[I].Field->Number() == HeatField)) Shapes.Add(Seen[I].Shape);
		if (Mesh.IsVisible() != bShow) Mesh.SetVisibility(bShow);
		if (!bShow) continue;
		const FSimHeatPlumeCloud& P = Seen[I].Shape;
		const FSource* const S = Seen[I].Source;
		Mesh.SetWorldTransform(FTransform(FQuat::Identity, P.Middle, FVector(P.Half.X, P.Half.Y, P.Half.Z) * 2));
		auto& Paint = *CastChecked<UMaterialInstanceDynamic>(Mesh.GetMaterial(0));
		const TPair<const TCHAR*, FVector4f> Values[] = {{TEXT("Yari"), P.Half}, {TEXT("Yer"), P.Spot}, {TEXT("K0"), P.K0}, {TEXT("K1"), P.K1}, {TEXT("K2"), P.K2}, {TEXT("K3"), P.K3}};
		for (const auto& [Name, V] : Values) Paint.SetVectorParameterValue(Name, FLinearColor(V));
		if (!S)
		{
			Paint.SetTextureParameterValue(TEXT("Genis"), Seen[I].Field->Wide());
			Paint.SetTextureParameterValue(TEXT("Varis"), Seen[I].Field->Fine());
			Paint.SetVectorParameterValue(TEXT("Renk"), Seen[I].Field->SmokeColor());
			Paint.SetVectorParameterValue(TEXT("Parla"), FLinearColor(6.0e4f, static_cast<float>(FMath::Lerp(0.03, 0.40, Dark)), 0, 0));
			continue;
		}
		Paint.SetVectorParameterValue(TEXT("Renk"), S->Color);
		const bool bBurns = S->Kind == EKind::Fire && Now < S->Start + S->Duration;
		Paint.SetVectorParameterValue(TEXT("Parla"), FLinearColor(bBurns ? 6.0e4f : 0, bBurns ? static_cast<float>(FMath::Lerp(0.05, 0.55, Dark) * FMath::SmoothStep(0.0, 4.0, Now - S->Start)) : 0, 0, 0));
	}

	for (int32 I = Embers.Num() - 1; I >= 0; --I)
	{
		FEmber& E = Embers[I];
		if ((E.Age += Flow) >= E.Life) { Embers.RemoveAtSwap(I); continue; }
		E.Velocity += Random.VRand() * FMath::Min(900 * Flow, 200.0);
		E.Velocity.Z += (140 - E.Velocity.Z * 0.35) * Flow;
		E.At += E.Velocity * Flow;
		Glare.Add(Bright, E.At, E.Candela * FMath::Square(1 - E.Age / E.Life), FLinearColor(1, 0.42f, 0.10f));
	}
	if (bHeat) Fire.Reset();
	if (Warm > 0 && Fire.IsEmpty()) Fire.Add({FTransform(FQuat::Identity, Glare.Eye + Player->PlayerCameraManager->GetCameraRotation().Vector() * 300, FVector(0.001)), {0.5f, 1, 6, 1, 1, 1}, 0});
	Drawn = Bright.Num() + Shapes.Num() + Fire.Num();
	Halos.Draw(Bright);
	Flames.Draw(Fire);
}

void FSimSmoke::AddHeat(FSimSensorFrame& Frame) const
{
	Frame.Smokes = Shapes;
	for (const FSource& S : Sources)
	{
		if (S.Kind != EKind::Fire) continue;
		const double Age = Clock - S.Start, Left = FMath::SmoothStep(0.0, 20.0, Age) * (Age < S.Duration ? 1 : FMath::Exp(-(Age - S.Duration) / 160));
		if (Left > 0.01) Frame.Scars.Add({S.At, static_cast<float>(S.Size * 1.15), static_cast<float>(230 * Left), static_cast<float>(S.Seed)});
	}
	for (const TUniquePtr<FSimField>& F : Fields)
		if (F->Number() == HeatField) F->AddHeat(Frame, Eye);
	UTexture* Noise = nullptr;
	if (Look && !Shapes.IsEmpty() && !Frame.Noise && Look->GetTextureParameterValue(TEXT("Gurultu"), Noise) && Noise) Frame.Noise = Noise->TextureReference.TextureReferenceRHI;
}

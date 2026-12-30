#include "TRTraffic.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/CommandLine.h"
#include "TRFetch.h"
#include "TRGeo.h"
#include "TRPeople.h"
#include "TRPlates.h"
#include "TRRenderSettings.h"
#include "TRActors.h"
#include "TRStreamingSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogTRTraffic, Log, All);

static TAutoConsoleVariable<float> CVarTraffic(TEXT("tr.traffic"), -1.f,
	TEXT("Akan trafik yogunluk carpani. 0 kapali, 1 varsayilan. < 0: TRRenderSettings.TrafficDensity."));
static bool GTrafficDump = false;
static FAutoConsoleCommand CmdTrafficDump(TEXT("tr.traffic.dump"), TEXT("Trafik durumunu gunluge yazar."),
	FConsoleCommandDelegate::CreateLambda([] { GTrafficDump = true; }));

namespace
{
	constexpr int32 kTrafZoom = 13;
	constexpr double kTrafA = 6378137.0, kTrafF = 1.0 / 298.257223563, kTrafE2 = kTrafF * (2.0 - kTrafF);
	constexpr float kMinGap = 2.0f, kHeadway = 1.35f, kAccel = 1.7f, kBrake = 2.3f;
	constexpr double kCycle = 46.0;
	constexpr int32 kGlassCm = 6000;       // yakindaki saydam cam; uzagi modelin kendi ortulu cami cizer (Araclar/arac_aktar.py YAKIN_CAM)

	FVector ToEcef(double LonDeg, double LatDeg, double H)
	{
		const double Lo = FMath::DegreesToRadians(LonDeg), La = FMath::DegreesToRadians(LatDeg);
		const double N = kTrafA / FMath::Sqrt(1.0 - kTrafE2 * FMath::Square(FMath::Sin(La)));
		return FVector((N + H) * FMath::Cos(La) * FMath::Cos(Lo), (N + H) * FMath::Cos(La) * FMath::Sin(Lo), (N * (1.0 - kTrafE2) + H) * FMath::Sin(La));
	}

	/** ECEF -> (dogu, guney, yukari) cercevesi; EsuToUnreal ile ayni eksen sirasi. */
	FMatrix EcefToEsu(double LonDeg, double LatDeg, const FVector& O)
	{
		const double Lo = FMath::DegreesToRadians(LonDeg), La = FMath::DegreesToRadians(LatDeg);
		const double SL = FMath::Sin(La), CL = FMath::Cos(La), SO = FMath::Sin(Lo), CO = FMath::Cos(Lo);
		const FVector E(-SO, CO, 0.0), S(SL * CO, SL * SO, -CL), U(CL * CO, CL * SO, SL);
		// satir vektoru duzeni: p' = p * M
		return FMatrix(FPlane(E.X, S.X, U.X, 0), FPlane(E.Y, S.Y, U.Y, 0), FPlane(E.Z, S.Z, U.Z, 0),
		               FPlane(-(O | E), -(O | S), -(O | U), 1));
	}

	/** km serit basina arac (yogunluk carpani 1) */
	float PerKm(uint8 Rank)
	{
		switch (Rank)
		{
		case 9: return 12.f;
		case 8: return 16.f;
		case 7: return 26.f;       // ana arter, 40-50 km/s'te ~1200 arac/saat/serit
		case 6: return 18.f;
		case 5: return 10.f;
		case 4: return 2.0f;
		default: return 0.4f;
		}
	}

	template <typename T> T Take(const uint8*& P)
	{
		T V;
		FMemory::Memcpy(&V, P, sizeof(T));
		P += sizeof(T);
		return V;
	}

	struct FBodyDef { const TCHAR* Name; float Len, Base, Front, Share, Wheel; };
	// boy, dingil acikligi, on aks -> on tampon, pay, teker yaricapi (Data/filo.json, Araclar/arac_uret.py)
	const FBodyDef kBodies[] = {
#include "TRTrafficFleet.inl"
	};
}

TArray<FString> UTRTrafficSubsystem::FleetNames()
{
	TArray<FString> Out;
	for (const FBodyDef& D : kBodies) Out.Add(D.Name);
	return Out;
}

FString UTRTrafficSubsystem::FleetMeshPath(const FString& Name)
{
	return FString::Printf(TEXT("/Game/Trafik/SM_%s.SM_%s"), *Name, *Name);
}

FString UTRTrafficSubsystem::FleetGlassPath(const FString& Name)
{
	return FString::Printf(TEXT("/Game/Trafik/SM_%s_cam.SM_%s_cam"), *Name, *Name);
}

FVector UTRTrafficSubsystem::FLink::At(float T) const
{
	const double U = 1.0 - T;
	return A * (U * U * U) + B * (3.0 * U * U * T) + C * (3.0 * U * T * T) + D * ((double)T * T * T);
}

bool UTRTrafficSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UTRTrafficSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UTRTrafficSubsystem, STATGROUP_Tickables);
}

void UTRTrafficSubsystem::Deinitialize()
{
	Clear();
	Super::Deinitialize();
}

void UTRTrafficSubsystem::Clear()
{
	Lanes.Empty();
	LaneIds.Empty();
	Tiles.Empty();
	Axis.Empty();
	OnLane.Empty();
	AtNode.Empty();
	for (FCar& C : Cars) C.bActive = false;
	Active = 0;
	bFirstFill = true;
}

bool UTRTrafficSubsystem::Setup()
{
	if (Holder) return true;
	if (bTried) return false;
	bTried = true;
	UWorld* World = GetWorld();
	FActorSpawnParameters SP;
	SP.ObjectFlags |= RF_Transient;
	Holder = World->SpawnActor<AActor>(SP);
	if (!Holder) return false;
	USceneComponent* Root = NewObject<USceneComponent>(Holder);
	Root->SetMobility(EComponentMobility::Movable);
	Holder->SetRootComponent(Root);
	Root->RegisterComponent();
	const int32 Max = FMath::Clamp(GetDefault<UTRRenderSettings>()->TrafficMaxCars, 0, 2000);
	int32 First = 0;
	for (const FBodyDef& D : kBodies)
	{
		const FString Path = FleetMeshPath(D.Name);
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path);
		if (!Mesh) { UE_LOG(LogTRTraffic, Warning, TEXT("arac mesh'i yok: %s"), *Path); continue; }
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Holder);
		C->SetStaticMesh(Mesh);
		C->SetMobility(EComponentMobility::Movable);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetNumCustomDataFloats(4);          // 0 renk/plaka, 1 isik, 2 surucu, 3 teker acisi
		C->SetupAttachment(Root);
		C->RegisterComponent();
		FBody B;
		B.Comp = C;
		B.Len = D.Len; B.Base = D.Base; B.Front = D.Front; B.Wheel = FMath::Max(D.Wheel, 0.2f);
		B.First = First;
		B.Num = FMath::Max(1, FMath::RoundToInt(Max * D.Share));
		TArray<FTransform> Zero;
		Zero.Init(FTransform(FQuat::Identity, FVector(0, 0, -5.0e5), FVector(0.01)), B.Num);
		C->AddInstances(Zero, false, false);
		// ornekler eklendikten SONRA: dizi ornek sayisiyla ayni boyda degilse hareket vektoru yazilmaz (TSR iz birakir)
		C->SetHasPerInstancePrevTransforms(true);
		if (FTransform Test; !C->GetInstancePrevTransform(0, Test)) UE_LOG(LogTRTraffic, Warning, TEXT("onceki donusum yok: %s"), D.Name);
		for (int32 i = 0; i < B.Num; ++i)
		{
			FCar Car;
			Car.Seed = Rng.FRand();
			Car.Factor = Rng.FRandRange(0.86f, 1.14f);
			C->SetCustomDataValue(i, 0, 34.f + Car.Seed, false);
			C->SetCustomDataValue(i, 2, 1.f, false);
			Cars.Add(MoveTemp(Car));
			CarBody.Add(Bodies.Num());
		}
		if (UStaticMesh* GlassMesh = LoadObject<UStaticMesh>(nullptr, *FleetGlassPath(D.Name)))
		{
			UInstancedStaticMeshComponent* G = NewObject<UInstancedStaticMeshComponent>(Holder);
			G->SetStaticMesh(GlassMesh);
			G->SetMobility(EComponentMobility::Movable);
			G->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			G->SetCanEverAffectNavigation(false);
			G->SetCastShadow(false);
			G->SetCullDistances(0, kGlassCm);
			G->SetupAttachment(Root);
			G->RegisterComponent();
			G->AddInstances(Zero, false, false);
			G->SetHasPerInstancePrevTransforms(true);
			B.Glass = G;
			Comps.Add(G);
		}
		First += B.Num;
		Comps.Add(C);
		B.Half = FMath::Clamp(Mesh->GetBounds().BoxExtent.Y * 0.01, 0.3, 1.4);
		Bodies.Add(B);
	}
	UE_LOG(LogTRTraffic, Log, TEXT("trafik hazir: %d arac yuvasi, %d model"), Cars.Num(), Bodies.Num());
	return Bodies.Num() > 0;
}

void UTRTrafficSubsystem::Parse(const FIntPoint& Tile, const TArray<uint8>& B)
{
	if (B.Num() < 8 || FMemory::Memcmp(B.GetData(), "TRL1", 4) != 0) { UE_LOG(LogTRTraffic, Warning, TEXT("serit dosyasi bozuk: %d-%d"), Tile.X, Tile.Y); return; }
	const uint8* P = B.GetData() + 4;
	const uint8* End = B.GetData() + B.Num();
	const uint32 N = Take<uint32>(P);
	for (uint32 i = 0; i < N && P + 24 <= End; ++i)
	{
		const uint64 Id = Take<uint64>(P);
		FLane L;
		L.Node = Take<uint64>(P);
		L.Rank = Take<uint8>(P);
		L.Speed = Take<uint8>(P) * 0.25f;
		L.Flags = Take<uint8>(P);
		L.Head = Take<uint8>(P);
		const uint16 Np = Take<uint16>(P);
		const uint8 Ns = Take<uint8>(P);
		Take<uint8>(P);
		if (P + Ns * 9 + Np * 12 > End || Np < 2) return;
		for (int32 k = 0; k < Ns; ++k) { const uint64 S = Take<uint64>(P); L.Succ.Emplace(S, Take<uint8>(P)); }
		L.P.Reserve(Np);
		L.S.Reserve(Np);
		for (int32 k = 0; k < Np; ++k)
		{
			const double Lon = Take<int32>(P) * 1e-7, Lat = Take<int32>(P) * 1e-7;
			L.P.Add(ToEcef(Lon, Lat, Take<float>(P)));
			L.S.Add(k == 0 ? 0.f : L.S[k - 1] + (float)FVector::Dist(L.P[k], L.P[k - 1]));
		}
		L.Len = L.S.Last();
		L.Tile = Tile;
		if (L.Len < 0.3f) continue;
		if (L.Node && (L.Flags & 1))
		{
			const FVector& E = L.P.Last();
			const FIntVector Cell(FMath::FloorToInt32(E.X / 150.0), FMath::FloorToInt32(E.Y / 150.0), FMath::FloorToInt32(E.Z / 150.0));
			const float Deg = L.Head * (360.f / 256.f);
			float& Ax = Axis.FindOrAdd(Cell, -float(L.Rank) * 1000.f - 1.f);
			// en yuksek sirali yolun yonu eksen olur (kume icinde ilk gelen)
			if (Ax < 0.f || L.Rank * 1000.f > FMath::FloorToFloat(Ax / 1000.f) * 1000.f) Ax = L.Rank * 1000.f + Deg;
		}
		Lanes.Add(Id, MoveTemp(L));
		LaneIds.Add(Id);
	}
}

void UTRTrafficSubsystem::LoadTiles(const FVector& Ecef, double Lon, double Lat)
{
	const UTRStreamingSubsystem* Stream = GetWorld()->GetSubsystem<UTRStreamingSubsystem>();
	if (!Stream || Stream->LayerUrl(TEXT("")).IsEmpty()) return;
	const double N = double(1 << kTrafZoom);
	const double R = GetDefault<UTRRenderSettings>()->TrafficRadiusM + 150.0;
	const double DLon = R / (111320.0 * FMath::Cos(FMath::DegreesToRadians(Lat))), DLat = R / 110574.0;
	auto Xt = [N](double Lo) { return (int32)FMath::FloorToDouble((Lo + 180.0) / 360.0 * N); };
	auto Yt = [N](double La)
	{
		const double A = FMath::DegreesToRadians(La);
		return (int32)FMath::FloorToDouble((1.0 - FMath::Loge(FMath::Tan(A) + 1.0 / FMath::Cos(A)) / PI) / 2.0 * N);
	};
	const FIntPoint Lo(Xt(Lon - DLon), Yt(Lat + DLat)), Hi(Xt(Lon + DLon), Yt(Lat - DLat));
	// uzak karolari birak
	bool bDrop = false;
	for (auto It = Tiles.CreateIterator(); It; ++It)
	{
		const FIntPoint& K = It.Key();
		if (K.X < Lo.X - 1 || K.X > Hi.X + 1 || K.Y < Lo.Y - 1 || K.Y > Hi.Y + 1) { It.RemoveCurrent(); bDrop = true; }
	}
	if (bDrop)
	{
		for (auto It = Lanes.CreateIterator(); It; ++It) if (!Tiles.Contains(It.Value().Tile)) It.RemoveCurrent();
		Lanes.GetKeys(LaneIds);
		for (FCar& C : Cars) if (C.bActive && (!Lanes.Contains(C.Lane) || (C.bOnLink && !Lanes.Contains(C.Next)))) { C.bActive = false; --Active; }
	}
	for (int32 X = Lo.X; X <= Hi.X; ++X)
	{
		for (int32 Y = Lo.Y; Y <= Hi.Y; ++Y)
		{
			const FIntPoint K(X, Y);
			if (Tiles.Contains(K)) continue;
			Tiles.Add(K, 0);
			TWeakObjectPtr<UTRTrafficSubsystem> Self(this);
			FTRFetch::GetBytes(Stream->LayerUrl(FString::Printf(TEXT("traffic/13/%d-%d.bin"), X, Y)), [Self, K](bool bOk, TArray<uint8>&& B)
			{
				UTRTrafficSubsystem* T = Self.Get();
				if (!T) return;
				int32* St = T->Tiles.Find(K);
				if (!St || *St != 0) return;
				*St = bOk ? 1 : -1;
				if (bOk) T->Parse(K, B);
			});
		}
	}
}

FVector UTRTrafficSubsystem::PointAt(const FLane& L, float S) const
{
	if (S <= 0.f) return L.P[0];
	if (S >= L.Len) return L.P.Last();
	const int32 i = FMath::Clamp(Algo::UpperBound(L.S, S), 1, L.S.Num() - 1);
	const float D = FMath::Max(L.S[i] - L.S[i - 1], 1e-3f);
	return FMath::Lerp(L.P[i - 1], L.P[i], (double)((S - L.S[i - 1]) / D));
}

bool UTRTrafficSubsystem::MakeLink(const FLane& L, uint64 NextId, FLink& Out) const
{
	const FLane* N = Lanes.Find(NextId);
	if (!N) return false;
	const FVector A = L.P.Last(), D = N->P[0];
	const FVector D0 = (A - PointAt(L, L.Len - FMath::Min(4.f, L.Len))).GetSafeNormal(), D1 = (PointAt(*N, FMath::Min(4.f, N->Len)) - D).GetSafeNormal();
	const double Dist = FVector::Dist(A, D);
	const double Cos = FMath::Clamp(D0 | D1, -1.0, 1.0);
	Out.TurnDeg = (float)FMath::RadiansToDegrees(FMath::Acos(Cos));
	const FVector Up = A.GetSafeNormal();
	if ((FVector::CrossProduct(D0, D1) | Up) < 0.0) Out.TurnDeg = -Out.TurnDeg;     // + sola
	const double K = Dist * (0.33 + 0.12 * FMath::Clamp(FMath::Abs(Out.TurnDeg) / 90.0, 0.0, 1.0));
	Out.A = A; Out.B = A + D0 * K; Out.C = D - D1 * K; Out.D = D;
	float Len = 0.f;
	FVector Q = A;
	for (int32 i = 1; i <= 8; ++i) { const FVector R = Out.At(i / 8.f); Len += (float)FVector::Dist(Q, R); Q = R; }
	Out.Len = FMath::Max(Len, 0.05f);
	return true;
}

void UTRTrafficSubsystem::PickNext(FCar& C, const FLane& L)
{
	C.Next = 0;
	int32 Sum = 0;
	for (const auto& S : L.Succ) if (Lanes.Contains(S.Key)) Sum += S.Value;
	if (Sum <= 0) return;
	int32 R = Rng.RandRange(0, Sum - 1);
	for (const auto& S : L.Succ)
	{
		if (!Lanes.Contains(S.Key)) continue;
		R -= S.Value;
		if (R < 0) { if (MakeLink(L, S.Key, C.Link)) C.Next = S.Key; return; }
	}
}

bool UTRTrafficSubsystem::RedLight(const FLane& L) const
{
	if (!L.Node || !(L.Flags & 1) || L.Len < 24.f) return false;          // kavsak kumesinin ici: bosalt
	const FVector& E = L.P.Last();
	const FIntVector Cell(FMath::FloorToInt32(E.X / 150.0), FMath::FloorToInt32(E.Y / 150.0), FMath::FloorToInt32(E.Z / 150.0));
	const float* Ax = Axis.Find(Cell);
	const float Ref = Ax ? FMath::Fmod(*Ax, 1000.f) : 0.f;
	float D = FMath::Fmod(FMath::Abs(L.Head * (360.f / 256.f) - Ref), 180.f);
	D = FMath::Min(D, 180.f - D);
	const bool bMain = D < 45.f;
	const double T = FMath::Fmod(Clock + (GetTypeHash(Cell) % 1000) * 0.046, kCycle);
	return bMain ? T > 26.0 : (T < 29.0 || T > 43.0);
}

bool UTRTrafficSubsystem::Blocked(int32 Idx, const FCar& C, const FLane& L, float ToEnd) const
{
	const TArray<int32>* Near = L.Node ? AtNode.Find(L.Node) : nullptr;
	if (!Near || !C.Next) return false;
	const bool bPrio = (L.Flags & 2) != 0;
	const float MyTta = ToEnd / FMath::Max(C.V, 1.5f);
	for (int32 j : *Near)
	{
		if (j == Idx) continue;
		const FCar& O = Cars[j];
		if (O.Lane == C.Lane || !O.Next) continue;
		const FLane* OL = Lanes.Find(O.Lane);
		if (!OL) continue;
		// Yollar yakinlasiyor mu (paralel ve karsilikli duz gecis serbest)?
		bool bCross = false;
		for (int32 a = 1; a < 6 && !bCross; ++a)
			for (int32 b = 1; b < 6 && !bCross; ++b)
				bCross = FVector::DistSquared(C.Link.At(a / 6.f), O.Link.At(b / 6.f)) < 2.4 * 2.4;
		if (!bCross) continue;
		if (O.bOnLink)
		{
			if (O.S < O.Link.Len - 1.f) return true;
			continue;
		}
		if (C.Wait > 7.f && O.Wait < C.Wait) continue;                    // uzun bekleyen gecer
		const float OEnd = OL->Len - O.S;
		if (OEnd > 45.f || RedLight(*OL) || (O.V < 0.3f && O.Wait < C.Wait)) continue;
		const bool bOPrio = (OL->Flags & 2) != 0;
		const float OTta = OEnd / FMath::Max(O.V, 1.5f);
		if (bPrio != bOPrio) { if (!bPrio && OTta < MyTta + 4.f) return true; continue; }
		const float MyTurn = FMath::Abs(C.Link.TurnDeg), OTurn = FMath::Abs(O.Link.TurnDeg);
		if (FMath::Abs(MyTurn - OTurn) > 25.f) { if (MyTurn > OTurn && OTta < MyTta + 4.f) return true; continue; }
		if (OTta < MyTta - 0.05f || (FMath::IsNearlyEqual(OTta, MyTta, 0.05f) && j < Idx)) return true;
	}
	return false;
}

FVector UTRTrafficSubsystem::PathPoint(const FCar& C) const
{
	if (C.bOnLink) return C.Link.At(FMath::Clamp(C.S / C.Link.Len, 0.f, 1.f));
	const FLane* L = Lanes.Find(C.Lane);
	return L ? PointAt(*L, C.S) : C.Front;
}

void UTRTrafficSubsystem::FindObstacles(const FVector& Cam)
{
	Obstacles.Reset();
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const FVector Eye = FTRGeo::GetViewLocation(*PC);
	const double Reach = (GetDefault<UTRRenderSettings>()->TrafficRadiusM + 150.0) * 100.0;   // trafik bundan uzakta yok
	const FVector Up = Cam.GetSafeNormal();
	for (const TWeakObjectPtr<AActor>& Other : FTRActors::List())
	{
		if (!Other.IsValid() || FVector::DistSquared(Other->GetActorLocation(), Eye) > FMath::Square(Reach)) continue;
		FKnown& K = Known.FindOrAdd(Other);
		if (!K.Box.IsValid || K.Box.GetExtent().X < 10.0) K.Box = Other->CalculateComponentsBoundingBoxInLocalSpace(true);
		// Uzun arac tek nokta degildir: govde boyunca en cok 1 m arayla nokta. W: yana dogru yari genislik + 35 cm gecis payi.
		const FVector Mid = K.Box.IsValid ? K.Box.GetCenter() : FVector::ZeroVector, Ext = K.Box.IsValid ? K.Box.GetExtent() : FVector::ZeroVector;
		const double Half = FMath::Clamp(Ext.X - 60.0, 0.0, 1500.0), Wide = FMath::Clamp(Ext.Y * 0.01, 0.3, 2.0) + 0.35;
		const int32 Count = FMath::CeilToInt32(Half / 100.0), First = Obstacles.Num();
		for (int32 k = -Count; k <= Count; ++k)
		{
			const FVector P = FTRGeo::ToLonLatAlt(Geo.Get(), Other->GetActorTransform().TransformPosition(FVector(Mid.X + (Count ? Half * k / Count : 0.0), Mid.Y, 0.0)));
			Obstacles.Add(FVector4(ToEcef(P.X, P.Y, P.Z), Wide));
		}
		// Arac buraya yeni kondu ya da senaryo hizli ilerliyor: yerinde duran trafik kalkar, yoksa ic ice gorunurler.
		const FVector Here(Obstacles[First + Count]);
		if ((Here - K.Last).SizeSquared() > FMath::Square(FMath::Clamp(70.0 * GetWorld()->GetDeltaSeconds(), 1.5, 30.0)))
			for (FCar& C : Cars)
				if (C.bActive && IsTaken(C.Front, C.Rear, Up, First, 1.5)) { C.bActive = false; --Active; }
		K.Last = Here;
		// Denetim: -LogCmds="LogTRTraffic Verbose" ile araca giren trafik yazilir.
		if (UE_LOG_ACTIVE(LogTRTraffic, Verbose))
			for (int32 c = 0; c < Cars.Num(); ++c)
				if (const FCar& C = Cars[c]; C.bActive && IsTaken(C.Front, C.Rear, Up, First, Bodies[CarBody[c]].Half - 0.35))
				{
					const FVector Fwd = (C.Front - C.Rear).GetSafeNormal(), D = Here - C.Front;
					UE_LOG(LogTRTraffic, Verbose, TEXT("cakisma: %s kutu %s +- %s, W %.2f, nokta %d; arac ileri %.1f yan %.1f yukari %.1f, hiz %.1f, donus %d"), *Other->GetName(), *Mid.ToCompactString(), *Ext.ToCompactString(),
					       Wide, 2 * Count + 1, D | Fwd, D | (Up ^ Fwd), D | Up, C.V, C.bOnLink ? 1 : 0);
				}
	}
	for (auto It = Known.CreateIterator(); It; ++It) if (!It.Key().IsValid()) It.RemoveCurrent();
	if (const UTRPeopleSubsystem* Ppl = GetWorld()->GetSubsystem<UTRPeopleSubsystem>())       // karsiya gecen yaya
		for (const FVector& P : Ppl->Crossing()) Obstacles.Add(FVector4(P, 1.05));
	Obstacles.Add(FVector4(Cam - Up * 1.3, 1.05));                         // yerdeki kamera (surucu goz yuksekligi)
}

bool UTRTrafficSubsystem::IsTaken(const FVector& Front, const FVector& Rear, const FVector& Up, int32 First, double Margin) const
{
	for (int32 k = First; k < Obstacles.Num(); ++k)
	{
		const FVector O(Obstacles[k]), D = O - Front;
		const double High = D | Up;            // serit yuksekligi ile cizilen zemin ayni degildir: yukseklik ayri bakilir
		if (FMath::Abs(High) < 5.0 && FMath::PointDistToSegmentSquared(O - Up * High, Front, Rear) < FMath::Square(Obstacles[k].W + Margin)) return true;
	}
	return false;
}

void UTRTrafficSubsystem::Drive(float Dt)
{
	OnLane.Reset();
	AtNode.Reset();
	for (int32 i = 0; i < Cars.Num(); ++i)
	{
		FCar& C = Cars[i];
		if (!C.bActive) continue;
		const FLane* L = Lanes.Find(C.Lane);
		if (!L) { C.bActive = false; --Active; continue; }
		OnLane.FindOrAdd(C.bOnLink ? C.Next : C.Lane).Add(i);
		if (L->Node && (C.bOnLink || L->Len - C.S < 45.f)) AtNode.FindOrAdd(L->Node).Add(i);
	}
	auto Pos = [this](int32 i) { const FCar& C = Cars[i]; return C.bOnLink ? C.S - C.Link.Len : C.S; };
	for (auto& P : OnLane) P.Value.Sort([&Pos](int32 A, int32 B) { return Pos(A) < Pos(B); });

	for (auto& P : OnLane)
	{
		const FLane& L = Lanes[P.Key];
		for (int32 k = 0; k < P.Value.Num(); ++k)
		{
			const int32 i = P.Value[k];
			FCar& C = Cars[i];
			const FBody& Bd = Bodies[CarBody[i]];
			const float S = Pos(i);
			float V0 = L.Speed * C.Factor;
			float Gap = 1e6f, Vl = V0;
			auto Lead = [&](float G, float V) { if (G < Gap) { Gap = G; Vl = V; } };
			auto Tail = [this](int32 j) { const FBody& B = Bodies[CarBody[j]]; return B.Len - B.Front; };   // on aks -> arka tampon
			if (k + 1 < P.Value.Num())
			{
				const int32 j = P.Value[k + 1];
				Lead(Pos(j) - S - Bd.Front - Tail(j), Cars[j].V);
			}
			const float ToEnd = L.Len - S;
			bool bHold = false;
			if (!C.bOnLink)
			{
				if (!C.Next && ToEnd < 80.f && L.Succ.Num()) PickNext(C, L);
				if (C.Next && ToEnd < 70.f)
				{
					// donus hizi: merkezcil ivme ~2.2 m/s2
					const float Turn = FMath::Abs(C.Link.TurnDeg);
					if (Turn > 12.f)
					{
						const float R = C.Link.Len / FMath::DegreesToRadians(Turn);
						const float Vt = FMath::Clamp(FMath::Sqrt(2.2f * R), 3.0f, V0);
						V0 = FMath::Min(V0, FMath::Sqrt(Vt * Vt + 2.f * 1.6f * FMath::Max(ToEnd, 0.f)));
					}
					if (const TArray<int32>* Q = OnLane.Find(C.Next); Q && Q->Num() && k + 1 >= P.Value.Num())
						Lead(ToEnd + C.Link.Len + Pos((*Q)[0]) - Bd.Front - Tail((*Q)[0]), Cars[(*Q)[0]].V);
					const float StopD = C.V * C.V / (2.f * 3.2f);
					if (ToEnd > 0.5f && ToEnd > StopD - 1.f && ((RedLight(L)) || (ToEnd < 30.f && Blocked(i, C, L, ToEnd))))
					{
						bHold = true;
						Lead(ToEnd - Bd.Front + 0.6f + kMinGap, 0.f);
					}
				}
			}
			else
			{
				const float Turn = FMath::Abs(C.Link.TurnDeg);
				if (Turn > 12.f) V0 = FMath::Min(V0, FMath::Clamp(FMath::Sqrt(2.2f * C.Link.Len / FMath::DegreesToRadians(Turn)), 3.0f, V0));
			}
			const FVector Fwd = (C.Front - C.Rear).GetSafeNormal();
			// Engel, aracin burnunun dogrultusunda degil izleyecegi yolda aranir: donuste de durur.
			const FVector Up = C.Front.GetSafeNormal();
			TArray<FVector4, TInlineAllocator<64>> Near;
			for (const FVector4& O : Obstacles)
				if (const FVector D = FVector(O) - C.Front; D.SizeSquared() < 45.0 * 45.0 && FMath::Abs(D | Up) < 5.0) Near.Add(O);
			FVector Way = Fwd, Last = C.Front;
			for (float Ahead = 0.f; Near.Num() && Ahead < 42.f; Ahead += 1.5f)
			{
				const float At = S + Ahead;
				FVector Q;
				if (C.bOnLink && At < 0.f) Q = C.Link.At(FMath::Clamp((At + C.Link.Len) / C.Link.Len, 0.f, 1.f));
				else if (At <= L.Len) Q = PointAt(L, At);
				else if (!C.bOnLink && C.Next && At < L.Len + C.Link.Len) Q = C.Link.At((At - L.Len) / C.Link.Len);
				else break;
				if (Ahead > 0.f && FVector::DistSquared(Q, Last) > 0.01) Way = (Q - Last).GetSafeNormal();
				Last = Q;
				bool bShut = false;
				for (const FVector4& O : Near)
				{
					const FVector D = FVector(O) - Q;
					const double X = D | Way;
					if (FMath::Abs(X) < 0.8 && (D - Way * X - Up * (D | Up)).SizeSquared() < FMath::Square(O.W + Bd.Half)) { bShut = true; break; }
				}
				if (bShut) { Lead(Ahead - Bd.Front - 1.2f, 0.f); break; }
			}
			// IDM
			const float Dv = C.V - Vl;
			const float Want = kMinGap + FMath::Max(0.f, C.V * kHeadway + C.V * Dv / (2.f * FMath::Sqrt(kAccel * kBrake)));
			const float G = FMath::Max(Gap, 0.1f);
			float A = kAccel * (1.f - FMath::Pow(C.V / FMath::Max(V0, 0.5f), 4.f) - (Gap < 1e5f ? FMath::Square(Want / G) : 0.f));
			A = FMath::Clamp(A, -7.f, kAccel);
			C.A = FMath::FInterpTo(C.A, A, Dt, 6.f);
			C.V = FMath::Max(0.f, C.V + C.A * Dt);
			if (Gap < 0.4f) C.V = 0.f;
			C.Wait = (C.V < 0.4f && bHold) ? C.Wait + Dt : (C.V > 2.f ? 0.f : C.Wait);
			C.S += C.V * Dt;
		}
	}
	// serit / gecis degisimi ve aks noktalari
	for (int32 i = 0; i < Cars.Num(); ++i)
	{
		FCar& C = Cars[i];
		if (!C.bActive) continue;
		for (int32 g = 0; g < 4; ++g)
		{
			if (C.bOnLink)
			{
				if (C.S < C.Link.Len) break;
				C.S -= C.Link.Len;
				C.Lane = C.Next;
				C.bOnLink = false;
				C.Next = 0;
				C.Wait = 0.f;
			}
			else
			{
				const FLane* L = Lanes.Find(C.Lane);
				if (!L) { C.bActive = false; --Active; break; }
				if (C.S < L->Len) break;
				if (!C.Next) PickNext(C, *L);
				if (!C.Next) { C.bActive = false; --Active; break; }      // cikmaz / veri siniri
				C.S -= L->Len;
				C.bOnLink = true;
			}
		}
		if (!C.bActive) continue;
		C.PrevFront = C.Front;
		C.PrevRear = C.Rear;
		C.Front = PathPoint(C);
		const FBody& Bd = Bodies[CarBody[i]];
		C.Roll = FMath::Fmod(C.Roll + C.V * Dt / Bd.Wheel, 2.f * PI);
		C.Rear = C.Front - (C.Front - C.Rear).GetSafeNormal() * Bd.Base;     // arka aks onu izler (traktris)
	}
}

void UTRTrafficSubsystem::Populate(const FVector& Cam, const FVector& View, float Dt)
{
	const UTRRenderSettings* St = GetDefault<UTRRenderSettings>();
	const double R = St->TrafficRadiusM;
	const float K = CVarTraffic.GetValueOnGameThread() >= 0.f ? CVarTraffic.GetValueOnGameThread() : St->TrafficDensity;
	for (FCar& C : Cars) if (C.bActive && FVector::DistSquared(C.Front, Cam) > FMath::Square(R + 80.0)) { C.bActive = false; --Active; }
	// yaricaptaki serit agirliklari
	TArray<TPair<uint64, float>> Pool;
	float Sum = 0.f;
	for (const uint64 Id : LaneIds)
	{
		const FLane& L = Lanes[Id];
		if (FVector::DistSquared(L.P[L.P.Num() / 2], Cam) > FMath::Square(R + L.Len * 0.5)) continue;
		const float W = L.Len * 0.001f * PerKm(L.Rank) * K;
		Sum += W;
		Pool.Emplace(Id, Sum);
	}
	Target = FMath::Min(FMath::RoundToInt(Sum), Cars.Num());
	if (Pool.IsEmpty()) return;
	int32 Budget = bFirstFill ? Target : 6;
	const int32 Tries = Budget * 4;            // sabit: Budget dongude azaliyor (ilk dolum hedefin %60'inda kaliyordu)
	for (int32 t = 0; t < Tries && Active < Target && Budget > 0; ++t)
	{
		const float Pick = Rng.FRand() * Sum;
		const int32 q = FMath::Clamp(Algo::LowerBoundBy(Pool, Pick, [](const TPair<uint64, float>& P) { return P.Value; }), 0, Pool.Num() - 1);
		const uint64 Id = Pool[q].Key;
		const FLane& L = Lanes[Id];
		if (L.Len < 8.f) continue;
		const float S = Rng.FRandRange(3.f, L.Len - 1.f);
		const FVector P = PointAt(L, S);
		const double D = FVector::Dist(P, Cam);
		if (D > R) continue;
		if (!bFirstFill)
		{
			const bool bSeen = ((P - Cam).GetSafeNormal() | View) > 0.45;
			if (D < (bSeen ? FMath::Min(R * 0.72, 420.0) : 90.0)) continue;    // gorus icinde belirmesin
		}
		else if (D < 12.0) continue;
		bool bFree = true;
		if (const TArray<int32>* Q = OnLane.Find(Id))
			for (int32 j : *Q) if (Cars[j].bActive && !Cars[j].bOnLink && FMath::Abs(Cars[j].S - S) < 13.f) { bFree = false; break; }
		if (!bFree || IsTaken(P, PointAt(L, FMath::Max(S - 4.f, 0.f)), Cam.GetSafeNormal(), 0, 3.0)) continue;
		int32 Slot = INDEX_NONE;
		const int32 Start = Rng.RandRange(0, Cars.Num() - 1);
		for (int32 n = 0; n < Cars.Num(); ++n) if (!Cars[(Start + n * 7919) % Cars.Num()].bActive) { Slot = (Start + n * 7919) % Cars.Num(); break; }
		if (Slot == INDEX_NONE) break;
		if (Bodies[CarBody[Slot]].Len > 7.f && (L.Rank < 6 || L.Len < 25.f)) continue;     // otobus / kamyon yalniz ana yolda
		FCar& C = Cars[Slot];
		C.Lane = Id;
		C.Next = 0;
		C.bOnLink = false;
		C.S = S;
		C.V = L.Speed * 0.75f;
		C.A = C.Wait = 0.f;
		C.Front = P;
		C.Rear = PointAt(L, S - Bodies[CarBody[Slot]].Base);
		if (FVector::DistSquared(C.Front, C.Rear) < 1.0) C.Rear = C.Front - (PointAt(L, S + 2.f) - C.Front).GetSafeNormal() * Bodies[CarBody[Slot]].Base;
		C.PrevFront = C.Front;
		C.PrevRear = C.Rear;
		C.bActive = true;
		Bodies[CarBody[Slot]].Comp->SetCustomDataValue(Slot - Bodies[CarBody[Slot]].First, 0, TRPlates::Encode(PlateIl, C.Seed), false);      // plaka: bulunulan il
		++Active;
		--Budget;
		OnLane.FindOrAdd(Id).Add(Slot);
	}
	if (bFirstFill && Active > 0) bFirstFill = false;
}

void UTRTrafficSubsystem::MarkForSensor(uint8 Stencil)
{
	if (Marked == Stencil || Bodies.IsEmpty()) return;
	Marked = Stencil;
	if (!Marked) Warm.Reset();
	for (const FBody& B : Bodies)
	{
		B.Comp->SetCustomDepthStencilValue(Stencil);
		B.Comp->SetRenderCustomDepth(Stencil != 0);
	}
}

void UTRTrafficSubsystem::Draw(const FVector& Cam)
{
	AActor* G = Geo.Get();
	const FVector Llh = FTRGeo::ToLonLatAlt(G, Cam);
	const FVector O = ToEcef(Llh.X, Llh.Y, Llh.Z);
	// Cesium'un ESU cercevesi santimetre: ECEF (m) -> ESU (m) -> x100 -> Unreal (cm)
	const FMatrix M = EcefToEsu(Llh.X, Llh.Y, O) * FScaleMatrix(100.0) * FTRGeo::EsuToUnreal(G, Cam);
	const FVector Up = M.TransformVector(O.GetSafeNormal()).GetSafeNormal();
	// bilesen her kare tasinirsa ilkelin onceki donusumu kamera hareketini araclara ekler; yalniz uzaklasinca (float hassasiyeti)
	if (FVector::DistSquared(Holder->GetActorLocation(), Cam) > FMath::Square(2.0e5)) Holder->SetActorLocation(Cam);
	const bool bLights = Night > 0.25f;
	Beams.Reset();
	Warm.Reset();
	for (int32 b = 0; b < Bodies.Num(); ++b)
	{
		const FBody& B = Bodies[b];
		TArray<FTransform> Now, Prev;
		Now.Reserve(B.Num);
		Prev.Reserve(B.Num);
		auto Make = [&](const FVector& F, const FVector& R)
		{
			const FVector Uf = M.TransformPosition(F), Ur = M.TransformPosition(R);
			const FVector X = (Uf - Ur).GetSafeNormal();
			return FTransform(FRotationMatrix::MakeFromXZ(X, Up).ToQuat(), Uf - X * (B.Base * 50.0));
		};
		for (int32 i = 0; i < B.Num; ++i)
		{
			FCar& C = Cars[B.First + i];
			if (!C.bActive)
			{
				const FTransform Z(FQuat::Identity, Cam - Up * 5.0e5, FVector(0.01));   // sifir olcek Nanite'ta tam boy ciziliyor
				Now.Add(Z);
				Prev.Add(Z);
				continue;
			}
			Now.Add(Make(C.Front, C.Rear));
			if (Marked) Warm.Add({Now.Last(), B.Len, B.Base, float(B.Half), C.V});
			Prev.Add(Make(C.PrevFront, C.PrevRear));
			const float Li = C.A < -1.0f || C.V < 0.3f ? 2.f : (bLights ? 1.f : 0.f);
			if (bLights && FVector::DistSquared(C.Front, O) < FMath::Square(130.0))
			{
				const FVector Uf = M.TransformPosition(C.Front), X = (Uf - M.TransformPosition(C.Rear)).GetSafeNormal();
				Beams.Emplace(FRotationMatrix::MakeFromX((X - Up * 0.035).GetSafeNormal()).ToQuat(), Uf + X * 90.0 + Up * 68.0);
			}
			if (Li != C.Light) { C.Light = Li; B.Comp->SetCustomDataValue(i, 1, Li, false); }
			if (C.V > 0.01f && FVector::DistSquared(C.Front, O) < FMath::Square(120.0)) B.Comp->SetCustomDataValue(i, 3, C.Roll, false);      // uzakta donus secilmez
		}
		// render state dirty DEGIL: her kare yeni proxy = TSR gecmisi ve golge onbellegi kaybi. Ornek farki yeterli.
		B.Comp->BatchUpdateInstancesTransforms(0, Now, Prev, true, false, true);
		B.Comp->MarkRenderInstancesDirty();
		if (!B.Glass) continue;
		B.Glass->BatchUpdateInstancesTransforms(0, Now, Prev, true, false, true);
		B.Glass->MarkRenderInstancesDirty();
	}
}

void UTRTrafficSubsystem::Tick(float DeltaTime)
{
	UWorld* World = GetWorld();
	const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	if (!PC || !PC->PlayerCameraManager) return;
	const UTRRenderSettings* St = GetDefault<UTRRenderSettings>();
	static const float CmdK = [] { float V = -1.f; FParse::Value(FCommandLine::Get(), TEXT("-TRTraffic="), V); return V; }();
	if (CmdK >= 0.f && CVarTraffic.GetValueOnGameThread() < 0.f) CVarTraffic->Set(CmdK, ECVF_SetByCode);
	const float K = CVarTraffic.GetValueOnGameThread() >= 0.f ? CVarTraffic.GetValueOnGameThread() : St->TrafficDensity;
	if (!Geo.IsValid()) Geo = FTRGeo::FindGeoreference(World);
	if (!Geo.IsValid()) return;
	FVector Cam;
	FRotator Rot;
	FTRGeo::GetView(*PC, Cam, Rot);
	const FVector Llh = FTRGeo::ToLonLatAlt(Geo.Get(), Cam);
	if (K <= 0.f || !Setup())
	{
		if (Holder && !bHidden) { bHidden = true; Holder->SetActorHiddenInGame(true); Clear(); }
		return;
	}
	const FVector Ecef = ToEcef(Llh.X, Llh.Y, Llh.Z);
	const double T0 = FPlatformTime::Seconds();
	Clock += DeltaTime;
	FindObstacles(Ecef);
	if (Clock >= NextPopulate)
	{
		NextPopulate = Clock + 0.25;
		LoadTiles(Ecef, Llh.X, Llh.Y);
		PlateIl = TRPlates::Nearest(Llh.X, Llh.Y);
		// irtifa: en yakin seride gore
		double Best = 1e18, Agl = 1e9;
		for (const uint64 Id : LaneIds)
		{
			const FLane& L = Lanes[Id];
			const double D = FVector::DistSquared(L.P[0], Ecef);
			if (D < Best) { Best = D; Agl = (Ecef - L.P[0]) | Ecef.GetSafeNormal(); }
		}
		const bool bHide = Agl > St->TrafficMaxAglM || Best > FMath::Square(St->TrafficRadiusM + 2000.0);
		if (bHide != bHidden) { bHidden = bHide; Holder->SetActorHiddenInGame(bHide); if (bHide) { for (FCar& C : Cars) C.bActive = false; Active = 0; bFirstFill = true; } }
		if (!bHidden && FVector::Dist(AnchorEcef, Ecef) > St->TrafficRadiusM * 0.8) { bFirstFill = true; }     // isinlanma / ilk gorus
		AnchorEcef = Ecef;
		if (UMaterialParameterCollection* Mpc = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Materials/MPC_AISimNight.MPC_AISimNight")))
			Night = UKismetMaterialLibrary::GetScalarParameterValue(World, Mpc, TEXT("Night"));
		if (!bHidden)
		{
			const AActor* G = Geo.Get();
			const FVector Ahead = FTRGeo::ToLonLatAlt(Geo.Get(), Cam + Rot.Vector() * 10000.0);
			Populate(Ecef, (ToEcef(Ahead.X, Ahead.Y, Ahead.Z) - Ecef).GetSafeNormal(), DeltaTime);
			(void)G;
		}
	}
	if (bHidden) return;
	const float Dt = FMath::Min(DeltaTime, 0.1f);
	if (Dt > 0.f) Drive(Dt);
	Draw(Cam);
	DriveMs = FMath::Lerp(DriveMs, (float)((FPlatformTime::Seconds() - T0) * 1000.0), 0.05f);
	static double NextLog = 0.0;
	if (GTrafficDump || FPlatformTime::Seconds() > NextLog)
	{
		if (GTrafficDump)
		{
			// kameraya gore ileri / sag / yukari (m), hiz, serit sinifi: yerlesim denetimi
			const FVector A = FTRGeo::ToLonLatAlt(Geo.Get(), Cam + Rot.Vector() * 10000.0);
			const FVector Up = Ecef.GetSafeNormal();
			const FVector Fw = FVector::VectorPlaneProject(ToEcef(A.X, A.Y, A.Z) - Ecef, Up).GetSafeNormal();
			const FVector Rt = Fw ^ Up;
			for (const FCar& C : Cars)
			{
				if (!C.bActive || FVector::DistSquared(C.Front, Ecef) > FMath::Square(160.0)) continue;
				const FVector D = C.Front - Ecef;
				const FLane* L = Lanes.Find(C.Lane);
				UE_LOG(LogTRTraffic, Log, TEXT("TRCAR ileri %7.1f sag %6.1f yukari %5.1f hiz %4.1f ivme %5.1f sinif %d %s"), D | Fw, D | Rt, D | Up, C.V, C.A,
				       L ? L->Rank : -1, C.bOnLink ? TEXT("kavsakta") : TEXT(""));
			}
		}
		GTrafficDump = false;
		NextLog = FPlatformTime::Seconds() + 20.0;
		float V = 0.f;
		int32 Stop = 0;
		for (const FCar& C : Cars) if (C.bActive) { V += C.V; Stop += C.V < 0.3f; }
		UE_LOG(LogTRTraffic, Log, TEXT("trafik: %d / %d arac, %d serit, ort hiz %.1f m/s, duran %d, oyun is parcacigi %.2f ms"), Active, Target,
		       Lanes.Num(), Active ? V / Active : 0.f, Stop, DriveMs);
	}
}

TArray<TWeakObjectPtr<AActor>>& FTRActors::List()
{
	static TArray<TWeakObjectPtr<AActor>> All;
	return All;
}

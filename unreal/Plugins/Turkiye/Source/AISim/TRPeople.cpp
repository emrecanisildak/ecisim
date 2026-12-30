#include "TRPeople.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/CommandLine.h"
#include "TRFetch.h"
#include "TRGeo.h"
#include "TRRenderSettings.h"
#include "TRStreamingSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogTRPeople, Log, All);

static TAutoConsoleVariable<float> CVarPeople(TEXT("tr.people"), -1.f,
	TEXT("Yaya yogunluk carpani. 0 kapali, 1 varsayilan. < 0: TRRenderSettings.PeopleDensity."));

namespace
{
	constexpr int32 kPplZoom = 13;
	constexpr double kPplA = 6378137.0, kPplF = 1.0 / 298.257223563, kPplE2 = kPplF * (2.0 - kPplF);
	constexpr float kPplCell = 8.f;

	static FVector PplToEcef(double LonDeg, double LatDeg, double H)
	{
		const double Lo = FMath::DegreesToRadians(LonDeg), La = FMath::DegreesToRadians(LatDeg);
		const double N = kPplA / FMath::Sqrt(1.0 - kPplE2 * FMath::Square(FMath::Sin(La)));
		return FVector((N + H) * FMath::Cos(La) * FMath::Cos(Lo), (N + H) * FMath::Cos(La) * FMath::Sin(Lo), (N * (1.0 - kPplE2) + H) * FMath::Sin(La));
	}

	static FMatrix PplEcefToEsu(double LonDeg, double LatDeg, const FVector& O)
	{
		const double Lo = FMath::DegreesToRadians(LonDeg), La = FMath::DegreesToRadians(LatDeg);
		const double SL = FMath::Sin(La), CL = FMath::Cos(La), SO = FMath::Sin(Lo), CO = FMath::Cos(Lo);
		const FVector E(-SO, CO, 0.0), S(SL * CO, SL * SO, -CL), U(CL * CO, CL * SO, SL);
		return FMatrix(FPlane(E.X, S.X, U.X, 0), FPlane(E.Y, S.Y, U.Y, 0), FPlane(E.Z, S.Z, U.Z, 0), FPlane(-(O | E), -(O | S), -(O | U), 1));
	}

	static FIntVector PplCell(const FVector& P) { return FIntVector(FMath::FloorToInt32(P.X / kPplCell), FMath::FloorToInt32(P.Y / kPplCell), FMath::FloorToInt32(P.Z / kPplCell)); }

	template <typename T> static T PplTake(const uint8*& P)
	{
		T V;
		FMemory::Memcpy(&V, P, sizeof(T));
		P += sizeof(T);
		return V;
	}

	struct FPplKind { const TCHAR* Name; float Height, Stride, Share; bool bChild; };
	static const FPplKind PplKinds[] = {
#include "TRPeopleFleet.inl"
	};
}

bool UTRPeopleSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const { return WorldType == EWorldType::Game || WorldType == EWorldType::PIE; }

TStatId UTRPeopleSubsystem::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UTRPeopleSubsystem, STATGROUP_Tickables); }

void UTRPeopleSubsystem::Deinitialize()
{
	Clear();
	Super::Deinitialize();
}

void UTRPeopleSubsystem::Clear()
{
	Paths.Empty();
	Ends.Empty();
	Tiles.Empty();
	Near.Empty();
	OnRoad.Empty();
	for (FPed& C : Peds) C.bActive = false;
	Active = 0;
	bFirstFill = true;
}

bool UTRPeopleSubsystem::Setup()
{
	if (Holder) return Comps.Num() > 0;
	if (bTried) return false;
	bTried = true;
	for (const FPplKind& K : PplKinds)
		for (int32 l = 0; l < 3; ++l)
		{
			UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Trafik/Yaya/SM_%s_%d.SM_%s_%d"), K.Name, l, K.Name, l));
			if (!M) { UE_LOG(LogTRPeople, Warning, TEXT("yaya modeli yok: %s %d (ecisim.ps1 trafik)"), K.Name, l); return false; }
			Meshes.Add(M);
		}
	FActorSpawnParameters SP;
	SP.ObjectFlags |= RF_Transient;
	Holder = GetWorld()->SpawnActor<AActor>(SP);
	if (!Holder) return false;
	USceneComponent* Root = NewObject<USceneComponent>(Holder);
	Root->SetMobility(EComponentMobility::Movable);
	Holder->SetRootComponent(Root);
	Root->RegisterComponent();
	const int32 Max = FMath::Clamp(GetDefault<UTRRenderSettings>()->PeopleMax, 0, 400);
	float Sum = 0.f;
	int32 T = 0;
	for (int32 i = 0; i < Max; ++i)
	{
		// paylara gore belirli dagilim (tur sirasi rastgele degil: her turden en az biri)
		const float U = (i + 0.5f) / Max;
		while (T < UE_ARRAY_COUNT(PplKinds) - 1 && U > Sum + PplKinds[T].Share) Sum += PplKinds[T++].Share;
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Holder);
		C->SetMobility(EComponentMobility::Movable);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetCanEverAffectNavigation(false);
		C->SetBoundsScale(1.5f);                      // kollar / bacaklar dinlenme kutusunun disina cikar
		C->SetVisibility(false);
		C->SetupAttachment(Root);
		C->SetUsingAbsoluteLocation(true);
		C->SetUsingAbsoluteRotation(true);
		C->RegisterComponent();
		Comps.Add(C);
		FPed P;
		P.Type = T;
		P.Seed = Rng.FRand();
		P.Pos = P.A = P.B = FVector::ZeroVector;
		P.Fwd = FVector::ForwardVector;
		Peds.Add(P);
	}
	UE_LOG(LogTRPeople, Log, TEXT("yaya hazir: %d kisi, %d model"), Peds.Num(), Meshes.Num());
	return Peds.Num() > 0;
}

void UTRPeopleSubsystem::AddEnds(int32 Id, const FPath& P)
{
	Ends.FindOrAdd(PplCell(P.P[0])).Add(Id * 2);
	Ends.FindOrAdd(PplCell(P.P.Last())).Add(Id * 2 + 1);
}

void UTRPeopleSubsystem::Parse(const FIntPoint& Tile, const TArray<uint8>& B)
{
	if (B.Num() < 8 || FMemory::Memcmp(B.GetData(), "TRW1", 4) != 0) { UE_LOG(LogTRPeople, Warning, TEXT("kaldirim dosyasi bozuk: %d-%d"), Tile.X, Tile.Y); return; }
	const uint8* P = B.GetData() + 4;
	const uint8* End = B.GetData() + B.Num();
	const uint32 N = PplTake<uint32>(P);
	for (uint32 i = 0; i < N && P + 6 <= End; ++i)
	{
		FPath L;
		L.Flags = PplTake<uint8>(P);
		L.Dens = PplTake<uint8>(P) * 0.1f;
		L.Half = PplTake<uint8>(P) * 0.05f;
		PplTake<uint8>(P);
		const uint16 Np = PplTake<uint16>(P);
		if (P + Np * 12 > End || Np < 2) return;
		for (int32 k = 0; k < Np; ++k)
		{
			const double Lon = PplTake<int32>(P) * 1e-7, Lat = PplTake<int32>(P) * 1e-7;
			L.P.Add(PplToEcef(Lon, Lat, PplTake<float>(P)));
			L.S.Add(k == 0 ? 0.f : L.S[k - 1] + (float)FVector::Dist(L.P[k], L.P[k - 1]));
		}
		L.Len = L.S.Last();
		L.Tile = Tile;
		if (L.Len < 1.5f) continue;
		const int32 Id = NextId++;
		AddEnds(Id, L);
		Paths.Add(Id, MoveTemp(L));
	}
}

void UTRPeopleSubsystem::LoadTiles(double Lon, double Lat)
{
	const UTRStreamingSubsystem* Stream = GetWorld()->GetSubsystem<UTRStreamingSubsystem>();
	if (!Stream || Stream->LayerUrl(TEXT("")).IsEmpty()) return;
	const double N = double(1 << kPplZoom);
	const double R = GetDefault<UTRRenderSettings>()->PeopleRadiusM + 60.0;
	const double DLon = R / (111320.0 * FMath::Cos(FMath::DegreesToRadians(Lat))), DLat = R / 110574.0;
	auto Xt = [N](double Lo) { return (int32)FMath::FloorToDouble((Lo + 180.0) / 360.0 * N); };
	auto Yt = [N](double La)
	{
		const double Q = FMath::DegreesToRadians(La);
		return (int32)FMath::FloorToDouble((1.0 - FMath::Loge(FMath::Tan(Q) + 1.0 / FMath::Cos(Q)) / PI) / 2.0 * N);
	};
	const FIntPoint Lo(Xt(Lon - DLon), Yt(Lat + DLat)), Hi(Xt(Lon + DLon), Yt(Lat - DLat));
	bool bDrop = false;
	for (auto It = Tiles.CreateIterator(); It; ++It)
	{
		const FIntPoint& K = It.Key();
		if (K.X < Lo.X - 1 || K.X > Hi.X + 1 || K.Y < Lo.Y - 1 || K.Y > Hi.Y + 1) { It.RemoveCurrent(); bDrop = true; }
	}
	if (bDrop)
	{
		for (auto It = Paths.CreateIterator(); It; ++It) if (!Tiles.Contains(It.Value().Tile)) It.RemoveCurrent();
		Ends.Reset();
		for (const auto& P : Paths) AddEnds(P.Key, P.Value);
		for (FPed& C : Peds) if (C.bActive && (!Paths.Contains(C.Path) || (C.bLink && !Paths.Contains(C.Next)))) { C.bActive = false; --Active; }
	}
	for (int32 X = Lo.X; X <= Hi.X; ++X)
		for (int32 Y = Lo.Y; Y <= Hi.Y; ++Y)
		{
			const FIntPoint K(X, Y);
			if (Tiles.Contains(K)) continue;
			Tiles.Add(K, 0);
			TWeakObjectPtr<UTRPeopleSubsystem> Self(this);
			FTRFetch::GetBytes(Stream->LayerUrl(FString::Printf(TEXT("walks/13/%d-%d.bin"), X, Y)), [Self, K](bool bOk, TArray<uint8>&& B)
			{
				UTRPeopleSubsystem* T = Self.Get();
				if (!T) return;
				int32* St = T->Tiles.Find(K);
				if (!St || *St != 0) return;
				*St = bOk ? 1 : -1;
				if (bOk) T->Parse(K, B);
			});
		}
}

FVector UTRPeopleSubsystem::At(const FPath& P, float S, float Lat, FVector* Tangent) const
{
	auto Raw = [&P](float Q)
	{
		if (Q <= 0.f) return P.P[0];
		if (Q >= P.Len) return P.P.Last();
		const int32 i = FMath::Clamp(Algo::UpperBound(P.S, Q), 1, P.S.Num() - 1);
		return FMath::Lerp(P.P[i - 1], P.P[i], (double)((Q - P.S[i - 1]) / FMath::Max(P.S[i] - P.S[i - 1], 1e-3f)));
	};
	const FVector C = Raw(S), Up = C.GetSafeNormal();
	const FVector T = (Raw(S + 0.9f) - Raw(S - 0.9f)).GetSafeNormal();
	if (Tangent) *Tangent = T;
	return C + FVector::CrossProduct(T, Up).GetSafeNormal() * Lat;        // + saga
}

bool UTRPeopleSubsystem::PickNext(FPed& C, const FPath& P)
{
	const FVector E = C.Dir > 0 ? P.P.Last() : P.P[0];
	FVector H;
	At(P, C.Dir > 0 ? P.Len : 0.f, 0.f, &H);
	H *= C.Dir;
	const FIntVector Q = PplCell(E);
	const int32 Mine = C.Path * 2 + (C.Dir > 0 ? 1 : 0);
	float Sum = 0.f;
	int32 Best = -1;
	bool bRoad = false;
	for (int32 X = -2; X <= 2; ++X) for (int32 Y = -2; Y <= 2; ++Y) for (int32 Z = -2; Z <= 2; ++Z)
	{
		const TArray<int32>* L = Ends.Find(Q + FIntVector(X, Y, Z));
		if (!L) continue;
		for (const int32 K : *L)
		{
			if (K == Mine) continue;
			const FPath& O = Paths[K / 2];
			const FVector G = ((K & 1) ? O.P.Last() : O.P[0]) - E;
			const float D = (float)G.Size();
			if (D > 15.f) continue;
			FVector H2;
			At(O, (K & 1) ? O.Len : 0.f, 0.f, &H2);
			if (K & 1) H2 = -H2;
			const float Turn = (float)(H | H2);
			float W = 0.f;
			if (D < 4.5f) W = Turn > 0.6f ? 5.f : (Turn > -0.3f ? 2.5f : 0.f);             // ayni kaldirim / kose
			else if ((G | H) > 0.9 * D && Turn > 0.85f) W = 3.f;                             // yan sokagi duz gec
			if (W <= 0.f) continue;
			Sum += W;
			if (Rng.FRand() * Sum < W) { Best = K; bRoad = D >= 4.5f; }
		}
	}
	if (Best < 0) return false;
	const FPath& O = Paths[Best / 2];
	C.Next = Best / 2;
	C.NextDir = (Best & 1) ? -1 : 1;
	const float L2 = FMath::Clamp(FMath::Abs(C.Lat), 0.f, FMath::Max(O.Half - 0.3f, 0.f)) * C.NextDir;
	C.A = C.Pos;
	C.B = At(O, C.NextDir > 0 ? 0.f : O.Len, L2);
	C.LatGoal = L2;
	C.LinkLen = FMath::Max((float)FVector::Dist(C.A, C.B), 0.05f);
	C.LinkS = 0.f;
	C.bLink = true;
	C.bRoad = bRoad;
	return true;
}

void UTRPeopleSubsystem::Walk(float Dt)
{
	OnRoad.Reset();
	for (FPed& C : Peds)
	{
		if (!C.bActive || C.Clip != 0) continue;
		const FPath* P = Paths.Find(C.Path);
		if (!P) { C.bActive = false; --Active; continue; }
		FVector Want = C.Fwd;
		float Ds = C.V * Dt;
		if (!C.bLink)
		{
			C.S += Ds * C.Dir;
			C.Lat = FMath::FInterpConstantTo(C.Lat, C.LatGoal, Dt, 0.35f);
			if (C.S > P->Len || C.S < 0.f)
			{
				C.S = FMath::Clamp(C.S, 0.f, P->Len);
				if (!PickNext(C, *P)) { C.Dir = -C.Dir; C.LatGoal = -C.LatGoal; }          // cikmaz: geri don
			}
			if (!C.bLink)
			{
				FVector T;
				C.Pos = At(*P, C.S, C.Lat, &T);
				Want = T * C.Dir;
			}
		}
		else
		{
			C.LinkS += Ds;
			const float t = FMath::Min(C.LinkS / C.LinkLen, 1.f);
			C.Pos = FMath::Lerp(C.A, C.B, (double)t);
			if (C.LinkLen > 0.3f) Want = (C.B - C.A).GetSafeNormal();
			if (C.bRoad)                                      // kaldirimdan inis / cikis
			{
				const float M = FMath::Min(C.LinkS, C.LinkLen - C.LinkS);
				C.Pos -= C.Pos.GetSafeNormal() * 0.14 * FMath::SmoothStep(0.5f, 0.9f, M);
				if (M > -0.5f) OnRoad.Add(C.Pos);
			}
			if (t >= 1.f)
			{
				C.Path = C.Next;
				C.Dir = C.NextDir;
				C.bLink = C.bRoad = false;
				C.Lat = C.LatGoal;
				const FPath* O = Paths.Find(C.Path);
				if (!O) { C.bActive = false; --Active; continue; }
				C.S = C.Dir > 0 ? 0.f : O->Len;
			}
		}
		C.Fwd = FMath::VInterpNormalRotationTo(C.Fwd, Want, Dt, 190.f);
	}
}

void UTRPeopleSubsystem::Start(FPed& C, int32 Slot, uint8 Clip)
{
	const FPplKind& K = PplKinds[C.Type];
	C.Clip = Clip;
	C.bLink = C.bRoad = false;
	C.V = Clip == 0 ? K.Stride * Rng.FRandRange(0.85f, 1.02f) : 0.f;          // klip 0.94 cevrim / s ile kaydedilmis: ~1.4 m/s
	C.Lod = -1;
	C.bActive = true;
	++Active;
	UStaticMeshComponent* M = Comps[Slot];
	M->SetCustomPrimitiveDataFloat(0, Clip);
	M->SetCustomPrimitiveDataFloat(1, Rng.FRand());
	M->SetCustomPrimitiveDataFloat(2, Clip == 0 ? C.V / K.Stride : (Clip == 1 ? 0.142f : (Clip == 2 ? 0.1f : 0.124f)));
	M->SetCustomPrimitiveDataFloat(3, Rng.FRand());
}

void UTRPeopleSubsystem::Populate(const FVector& Cam, const FVector& View)
{
	const UTRRenderSettings* St = GetDefault<UTRRenderSettings>();
	const double R = St->PeopleRadiusM;
	const float K = (CVarPeople.GetValueOnGameThread() >= 0.f ? CVarPeople.GetValueOnGameThread() : St->PeopleDensity) * FMath::Lerp(1.f, 0.4f, Night);
	for (FPed& C : Peds) if (C.bActive && FVector::DistSquared(C.Pos, Cam) > FMath::Square(R + 25.0)) { C.bActive = false; --Active; }
	TArray<TPair<int32, float>> Pool;
	float Sum = 0.f;
	for (const auto& It : Paths)
	{
		const FPath& P = It.Value;
		if (FVector::DistSquared(P.P[P.P.Num() / 2], Cam) > FMath::Square(R + P.Len * 0.5)) continue;
		if (FMath::Min(FVector::DistSquared(P.P[0], Cam), FVector::DistSquared(P.P.Last(), Cam)) > FMath::Square(R) && P.Len < R) continue;
		Sum += P.Len * 0.01f * P.Dens * K;
		Pool.Emplace(It.Key, Sum);
	}
	Target = FMath::Min(FMath::RoundToInt(Sum), Peds.Num());
	if (Pool.IsEmpty()) return;
	int32 Budget = bFirstFill ? Target : 3;
	const int32 Tries = Budget * 5;
	auto Free = [this]() -> int32
	{
		const int32 S0 = Rng.RandRange(0, Peds.Num() - 1);
		for (int32 n = 0; n < Peds.Num(); ++n) { const int32 i = (S0 + n * 37) % Peds.Num(); if (!Peds[i].bActive) return i; }
		return INDEX_NONE;
	};
	for (int32 t = 0; t < Tries && Active < Target && Budget > 0; ++t)
	{
		const float Pick = Rng.FRand() * Sum;
		const int32 q = FMath::Clamp(Algo::LowerBoundBy(Pool, Pick, [](const TPair<int32, float>& P) { return P.Value; }), 0, Pool.Num() - 1);
		const FPath& P = Paths[Pool[q].Key];
		const float S = Rng.FRandRange(0.5f, P.Len - 0.5f);
		const bool bStill = P.Len > 6.f && Rng.FRand() < 0.27f;
		const float Room = FMath::Max3(P.Half - 0.55f, FMath::Min(P.Half - 0.32f, 0.25f), 0.f);     // kenarda esya var (build_street_props.py)
		const float Inner = (P.Flags & 1) ? -Room : Room;                              // bina tarafi
		const int8 Dir = Rng.FRand() < 0.5f ? -1 : 1;
		const float Lat = bStill ? Inner : Dir * Room * Rng.FRandRange(0.15f, 0.9f);     // sagdan yuru
		FVector T;
		const FVector Pt = At(P, S, Lat, &T);
		const double D = FVector::Dist(Pt, Cam);
		if (D > R || D < 3.5) continue;
		if (!bFirstFill && D < (((Pt - Cam).GetSafeNormal() | View) > 0.4 ? R * 0.75 : 25.0)) continue;    // gorus icinde belirmesin
		bool bFree = true;
		for (const FPed& O : Peds) if (O.bActive && FVector::DistSquared(O.Pos, Pt) < 1.4 * 1.4) { bFree = false; break; }
		if (!bFree) continue;
		const int32 Slot = Free();
		if (Slot == INDEX_NONE) break;
		FPed& C = Peds[Slot];
		const FVector Up = Pt.GetSafeNormal(), Side = FVector::CrossProduct(T, Up).GetSafeNormal();
		C.Path = Pool[q].Key;
		C.S = S;
		C.Dir = Dir;
		C.Lat = C.LatGoal = Lat;
		C.Pos = Pt;
		if (!bStill) { C.Fwd = T * Dir; Start(C, Slot, 0); --Budget; continue; }
		const float U = Rng.FRand();
		const FVector Out = (P.Flags & 1) ? Side : -Side;                                // bina tarafindan yola
		C.Fwd = (Out + T * Rng.FRandRange(-0.9f, 0.9f)).GetSafeNormal();
		if (U < 0.55f && Active + 1 < Target && !PplKinds[C.Type].bChild)                       // iki kisi konusuyor
		{
			const int32 S2 = [&] { C.bActive = true; const int32 f = Free(); C.bActive = false; return f; }();
			if (S2 != INDEX_NONE && S + 1.0f < P.Len)
			{
				FPed& O = Peds[S2];
				O.Path = C.Path;
				O.S = S + 0.95f;
				O.Lat = O.LatGoal = Lat;
				O.Pos = At(P, O.S, Lat);
				C.Fwd = (T + Out * 0.25).GetSafeNormal();
				O.Fwd = (-T + Out * 0.25).GetSafeNormal();
				Start(O, S2, Rng.FRand() < 0.5f ? 1 : 2);
				Start(C, Slot, 2);
				Budget -= 2;
				continue;
			}
		}
		Start(C, Slot, U < 0.8f ? 3 : 1);
		--Budget;
	}
	if (bFirstFill && Active > 0) bFirstFill = false;
}

void UTRPeopleSubsystem::MarkForSensor(uint8 Stencil)
{
	if (Marked == Stencil || Comps.IsEmpty()) return;
	Marked = Stencil;
	for (UStaticMeshComponent* C : Comps)
	{
		C->SetCustomDepthStencilValue(Stencil);
		C->SetRenderCustomDepth(Stencil != 0);
	}
}

void UTRPeopleSubsystem::Draw(const FVector& Cam, const FVector& CamEcef)
{
	AActor* G = Geo.Get();
	const FVector Llh = FTRGeo::ToLonLatAlt(G, Cam);
	const FMatrix M = PplEcefToEsu(Llh.X, Llh.Y, PplToEcef(Llh.X, Llh.Y, Llh.Z)) * FScaleMatrix(100.0) * FTRGeo::EsuToUnreal(G, Cam);
	const FVector Up = M.TransformVector(CamEcef.GetSafeNormal()).GetSafeNormal();
	for (int32 i = 0; i < Peds.Num(); ++i)
	{
		FPed& C = Peds[i];
		UStaticMeshComponent* K = Comps[i];
		if (!C.bActive)
		{
			if (K->IsVisible()) K->SetVisibility(false);
			continue;
		}
		const float D = (float)FVector::Dist(C.Pos, CamEcef);
		const float N0 = C.Lod == 0 ? 11.f : 9.f, N1 = C.Lod >= 0 && C.Lod < 2 ? 40.f : 35.f;
		const int32 L = D < N0 ? 0 : (D < N1 ? 1 : 2);
		if (L != C.Lod) { C.Lod = L; K->SetStaticMesh(Meshes[C.Type * 3 + L]); }
		const FVector Fw = FVector::VectorPlaneProject(M.TransformVector(C.Fwd), Up).GetSafeNormal();
		K->SetWorldLocationAndRotation(M.TransformPosition(C.Pos), FRotationMatrix::MakeFromYZ(Fw, Up).ToQuat());     // model +Y'ye bakar
		if (!K->IsVisible()) { K->SetVisibility(true); K->ResetSceneVelocity(); }
	}
}

void UTRPeopleSubsystem::Tick(float DeltaTime)
{
	UWorld* World = GetWorld();
	const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	if (!PC || !PC->PlayerCameraManager) return;
	const UTRRenderSettings* St = GetDefault<UTRRenderSettings>();
	static const float CmdK = [] { float V = -1.f; FParse::Value(FCommandLine::Get(), TEXT("-TRPeople="), V); return V; }();
	if (CmdK >= 0.f && CVarPeople.GetValueOnGameThread() < 0.f) CVarPeople->Set(CmdK, ECVF_SetByCode);
	const float K = CVarPeople.GetValueOnGameThread() >= 0.f ? CVarPeople.GetValueOnGameThread() : St->PeopleDensity;
	if (!Geo.IsValid()) Geo = FTRGeo::FindGeoreference(World);
	if (!Geo.IsValid()) return;
	if (K <= 0.f || !Setup())
	{
		if (Holder && !bHidden) { bHidden = true; Holder->SetActorHiddenInGame(true); Clear(); }
		return;
	}
	FVector Cam;
	FRotator Rot;
	FTRGeo::GetView(*PC, Cam, Rot);
	const FVector Llh = FTRGeo::ToLonLatAlt(Geo.Get(), Cam);
	const FVector Ecef = PplToEcef(Llh.X, Llh.Y, Llh.Z);
	const double T0 = FPlatformTime::Seconds();
	Clock += DeltaTime;
	if (Clock >= NextPopulate)
	{
		NextPopulate = Clock + 0.4;
		LoadTiles(Llh.X, Llh.Y);
		double Best = 1e18, Agl = 1e9;
		for (const auto& It : Paths)
		{
			const double D = FVector::DistSquared(It.Value.P[0], Ecef);
			if (D < Best) { Best = D; Agl = (Ecef - It.Value.P[0]) | Ecef.GetSafeNormal(); }
		}
		const bool bHide = Agl > St->PeopleMaxAglM || Best > FMath::Square(1500.0);
		if (bHide != bHidden)
		{
			bHidden = bHide;
			Holder->SetActorHiddenInGame(bHide);
			if (bHide) { for (FPed& C : Peds) C.bActive = false; Active = 0; bFirstFill = true; }
		}
		if (!bHidden)
		{
			if (FVector::Dist(AnchorEcef, Ecef) > St->PeopleRadiusM * 0.6) bFirstFill = true;       // isinlanma / ilk gorus
			AnchorEcef = Ecef;
			if (UMaterialParameterCollection* Mpc = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Materials/MPC_AISimNight.MPC_AISimNight")))
				Night = UKismetMaterialLibrary::GetScalarParameterValue(World, Mpc, TEXT("Night"));
			const FVector Ahead = FTRGeo::ToLonLatAlt(Geo.Get(), Cam + Rot.Vector() * 10000.0);
			Populate(Ecef, (PplToEcef(Ahead.X, Ahead.Y, Ahead.Z) - Ecef).GetSafeNormal());
		}
	}
	if (bHidden) return;
	Walk(FMath::Min(DeltaTime, 0.1f));
	Draw(Cam, Ecef);
	Ms = FMath::Lerp(Ms, (float)((FPlatformTime::Seconds() - T0) * 1000.0), 0.05f);
	static double NextLog = 0.0;
	if (FPlatformTime::Seconds() > NextLog)
	{
		NextLog = FPlatformTime::Seconds() + 20.0;
		int32 Still = 0;
		for (const FPed& C : Peds) if (C.bActive && C.Clip) ++Still;
		UE_LOG(LogTRPeople, Log, TEXT("yaya: %d / %d kisi, %d hat, duran %d, yolu gecen %d, oyun is parcacigi %.2f ms"), Active, Target, Paths.Num(), Still, OnRoad.Num(), Ms);
	}
}

#include "TRBuildings.h"

#include "Async/Async.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "TRFetch.h"
#include "TRGeo.h"
#include "TRStreamingSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogTRBuildings, Log, All);

static TAutoConsoleVariable<int32> CVarBuildings(TEXT("tr.buildings"), 1, TEXT("AssetStore binaları: 0 gizli, 1 görünür."));

namespace
{
	constexpr double kBldA = 6378137.0, kBldF = 1.0 / 298.257223563, kBldE2 = kBldF * (2.0 - kBldF);
	constexpr int32 kBldPerTick = 6;        // karede eklenen model

	struct FBldFrame
	{
		FVector P, E, S, U;                 // ECEF (m)
		FBldFrame(double LonDeg, double LatDeg, double H)
		{
			const double Lo = FMath::DegreesToRadians(LonDeg), La = FMath::DegreesToRadians(LatDeg);
			const double SL = FMath::Sin(La), CL = FMath::Cos(La), SO = FMath::Sin(Lo), CO = FMath::Cos(Lo);
			const double N = kBldA / FMath::Sqrt(1.0 - kBldE2 * SL * SL);
			P = FVector((N + H) * CL * CO, (N + H) * CL * SO, (N * (1.0 - kBldE2) + H) * SL);
			E = FVector(-SO, CO, 0.0);
			S = FVector(SL * CO, SL * SO, -CL);
			U = FVector(CL * CO, CL * SO, SL);
		}
		FVector Local(const FVector& V) const { return FVector(V | E, V | S, V | U); }
	};
}

bool UTRBuildingsSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const { return WorldType == EWorldType::Game || WorldType == EWorldType::PIE; }

TStatId UTRBuildingsSubsystem::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UTRBuildingsSubsystem, STATGROUP_Tickables); }

TSharedPtr<UTRBuildingsSubsystem::FCity> UTRBuildingsSubsystem::Parse(const TArray<uint8>& B)
{
	const uint8* P = B.GetData();
	const uint8* const End = P + B.Num();
	bool bOk = true;
	auto Take = [&P, End, &bOk](void* To, int64 Size)
	{
		if (!bOk || End - P < Size) { bOk = false; FMemory::Memzero(To, Size); return; }
		FMemory::Memcpy(To, P, Size);
		P += Size;
	};
	uint32 Magic = 0, NumModels = 0, Num = 0;
	Take(&Magic, 4);
	Take(&NumModels, 4);
	if (!bOk || Magic != 0x414E4942 || NumModels > 4096) return nullptr;          // "BINA"
	TSharedPtr<FCity> City = MakeShared<FCity>();
	City->Models.SetNum(NumModels);
	for (FModel& M : City->Models)
	{
		uint8 L = 0;
		ANSICHAR Name[256] = {};
		Take(&L, 1);
		Take(Name, L);
		M.Name = ANSI_TO_TCHAR(Name);
	}
	Take(&Num, 4);
	constexpr int64 Row = 44;
	if (!bOk || End - P != Num * Row || Num == 0) return nullptr;
	double Lon0 = 0.0, Lat0 = 0.0;
	FMemory::Memcpy(&Lon0, P + 8, 8);
	FMemory::Memcpy(&Lat0, P + 16, 8);
	City->Center = FVector(Lon0, Lat0, 0.0);
	const FBldFrame O(Lon0, Lat0, 0.0);
	for (uint32 i = 0; i < Num; ++i)
	{
		uint32 Model;
		float Seed, H, Yaw, S[3];
		double Lon, Lat;
		Take(&Model, 4); Take(&Seed, 4); Take(&Lon, 8); Take(&Lat, 8); Take(&H, 4); Take(&Yaw, 4); Take(S, 12);
		if (Model >= NumModels) return nullptr;
		const FBldFrame F(Lon, Lat, H);
		const double Q = FMath::DegreesToRadians((double)Yaw), C = FMath::Cos(Q), Z = FMath::Sin(Q);
		const FMatrix R(O.Local(F.E * C - F.S * Z), O.Local(F.E * Z + F.S * C), O.Local(F.U), FVector::ZeroVector);        // x uzun kenar, y sağı
		City->Models[Model].Places.Emplace(R.ToQuat(), O.Local(F.P - O.P) * 100.0, FVector(S[0], S[1], S[2]));
		City->Models[Model].Seeds.Add(Seed);
	}
	City->Num = Num;
	return City;
}

void UTRBuildingsSubsystem::AddModel(const FModel& M)
{
	if (M.Places.IsEmpty()) return;
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Bina/SM_%s.SM_%s"), *M.Name, *M.Name));
	if (!Mesh) { UE_LOG(LogTRBuildings, Warning, TEXT("bina modeli yok: %s (ecisim.ps1 bina)"), *M.Name); return; }
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Holder);
	C->SetStaticMesh(Mesh);
	C->SetMobility(EComponentMobility::Movable);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCanEverAffectNavigation(false);
	C->bAffectDistanceFieldLighting = false;
	C->bAffectDynamicIndirectLighting = false;
	C->SetNumCustomDataFloats(1);               // 0 bina tohumu: sıva rengi, yanan pencereler
	C->SetupAttachment(Holder->GetRootComponent());
	C->RegisterComponent();
	C->AddInstances(M.Places, false, false);
	for (int32 i = 0; i < M.Seeds.Num(); ++i) C->SetCustomDataValue(i, 0, M.Seeds[i], false);
	C->MarkRenderInstancesDirty();
	Added += M.Places.Num();
}

void UTRBuildingsSubsystem::Tick(float DeltaTime)
{
	UWorld* World = GetWorld();
	if (State == EState::None || !World) return;
	if (State == EState::Idle)
	{
		const UTRStreamingSubsystem* Stream = World->GetSubsystem<UTRStreamingSubsystem>();
		if (!Geo.IsValid()) Geo = FTRGeo::FindGeoreference(World);
		if (!Geo.IsValid() || !Stream || Stream->LayerUrl(TEXT("")).IsEmpty()) return;
		State = EState::Loading;
		TWeakObjectPtr<UTRBuildingsSubsystem> Self(this);
		FTRFetch::GetBytes(Stream->LayerUrl(TEXT("binalar/yerler.bin")), [Self](bool bOk, TArray<uint8>&& B)
		{
			if (!Self.IsValid()) return;
			if (!bOk) { Self->State = EState::None; UE_LOG(LogTRBuildings, Log, TEXT("bina yerleri yok; dünya kendi binalarıyla çizilir")); return; }
			Async(EAsyncExecution::ThreadPool, [Self, Bytes = MoveTemp(B)]
			{
				TSharedPtr<FCity> C = Parse(Bytes);
				AsyncTask(ENamedThreads::GameThread, [Self, C]
				{
					if (!Self.IsValid()) return;
					Self->City = C;
					Self->State = C ? EState::Building : EState::None;
					if (!C) UE_LOG(LogTRBuildings, Error, TEXT("binalar/yerler.bin bozuk"));
				});
			});
		});
		return;
	}
	if (State == EState::Loading || !Geo.IsValid()) return;
	if (!Holder)
	{
		FActorSpawnParameters SP;
		SP.ObjectFlags |= RF_Transient;
		Holder = World->SpawnActor<AActor>(SP);
		if (!Holder) return;
		USceneComponent* Root = NewObject<USceneComponent>(Holder);
		Root->SetMobility(EComponentMobility::Movable);
		Holder->SetRootComponent(Root);
		Root->RegisterComponent();
	}
	if (World->GetTimeSeconds() >= NextCheck)       // dünya merkezi taşınınca bütün şehir tek dönüşümle taşınır
	{
		NextCheck = World->GetTimeSeconds() + 0.25;
		AActor* G = Geo.Get();
		const FMatrix M = FTRGeo::EsuToUnreal(G, FTRGeo::ToUnreal(G, City->Center.X, City->Center.Y, City->Center.Z));
		if (!M.Equals(Frame, 1e-6))
		{
			Frame = M;
			Holder->SetActorTransform(FTransform(M));
		}
		Holder->SetActorHiddenInGame(CVarBuildings.GetValueOnGameThread() == 0);
	}
	if (State != EState::Building) return;
	const double T0 = FPlatformTime::Seconds();
	for (int32 i = 0; i < kBldPerTick && Next < City->Models.Num(); ++i) { AddModel(City->Models[Next]); City->Models[Next++] = FModel(); }
	if (Next < City->Models.Num()) return;
	State = EState::Ready;
	UE_LOG(LogTRBuildings, Log, TEXT("bina: %d / %d yerde, %d model; son adım %.1f ms"), Added, City->Num, City->Models.Num(), (FPlatformTime::Seconds() - T0) * 1000.0);
}

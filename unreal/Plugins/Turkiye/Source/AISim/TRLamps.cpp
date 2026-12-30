#include "TRLamps.h"

#include "AISimNight.h"
#include "Async/Async.h"
#include "Components/SpotLightComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "TRFetch.h"
#include "TRGeo.h"
#include "TRStreamingSubsystem.h"
#include "TRTraffic.h"

DEFINE_LOG_CATEGORY_STATIC(LogTRLamps, Log, All);

static TAutoConsoleVariable<int32> CVarLamps(TEXT("tr.lamps"), 64, TEXT("Gerçek ışık veren en yakın sokak lambası sayısı. 0: kapalı, yalnız ışık havuzları."));
static TAutoConsoleVariable<float> CVarLampRange(TEXT("tr.lamps.range"), 240.f, TEXT("Gerçek ışığın en uzak mesafesi, m."));
static TAutoConsoleVariable<float> CVarLampLux(TEXT("tr.lamps.lux"), 12.f, TEXT("Sokak lambasının tam altındaki aydınlık, lüks."));
static TAutoConsoleVariable<int32> CVarLampShadows(TEXT("tr.lamps.shadows"), 2, TEXT("Gölge düşüren en yakın lamba sayısı."));
static TAutoConsoleVariable<int32> CVarHeadlights(TEXT("tr.headlights"), 10, TEXT("Farı yolu aydınlatan en yakın trafik aracı sayısı."));
static TAutoConsoleVariable<float> CVarHeadlightCd(TEXT("tr.headlights.cd"), 1500.f, TEXT("Araç başına far gücü, kandela."));

namespace
{
	constexpr double kLampCell = 0.0025;      // derece
	constexpr float kLampFade = 0.7f;         // ışık bu oranda sönmeye başlar; malzemelerdeki (lamba_malzemesi.py) ile aynı

	FIntPoint LampCell(double Lon, double Lat) { return FIntPoint(FMath::FloorToInt32(Lon / kLampCell), FMath::FloorToInt32(Lat / kLampCell)); }

	/** Işık rengi M_LampPool ile aynı semt karmasından: 1,2 km gözde sodyum ya da LED, göz sınırında yumuşak geçiş. */
	FLinearColor LampColor(const FVector& P, float Height, float Tone)
	{
		if (Tone > 0.5f) return Tone > 1.5f ? FLinearColor(0.93f, 0.97f, 1.f) : FLinearColor(1.f, 0.76f, 0.46f);
		const float Share = Height > 9.2f ? 0.1f : (Height > 7.8f ? 0.3f : 0.4f);
		const FVector2f G(float(P.X / 120000.0 - 0.5), float(P.Y / 120000.0 - 0.5)), I(FMath::Floor(G.X), FMath::Floor(G.Y));
		const FVector2f T(FMath::SmoothStep(0.45f, 0.55f, G.X - I.X), FMath::SmoothStep(0.45f, 0.55f, G.Y - I.Y));
		float Led = 0.f;
		for (int32 q = 0; q < 4; ++q)
		{
			const float Ox = float(q & 1), Oy = float(q >> 1);
			const float Mix = FMath::Frac(FMath::Sin((I.X + Ox) * 7.13f + (I.Y + Oy) * 3.91f) * 9731.7f);
			if (Mix < Share) Led += (Ox > 0.f ? T.X : 1.f - T.X) * (Oy > 0.f ? T.Y : 1.f - T.Y);
		}
		FLinearColor C = FMath::Lerp(FLinearColor(1.f, 0.62f, 0.30f), FLinearColor(1.f, 0.88f, 0.72f), Led);
		return C * (0.828f / C.GetLuminance());
	}
}

bool UTRLampSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const { return WorldType == EWorldType::Game || WorldType == EWorldType::PIE; }

TStatId UTRLampSubsystem::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UTRLampSubsystem, STATGROUP_Tickables); }

void UTRLampSubsystem::Load()
{
	const UTRStreamingSubsystem* Stream = GetWorld()->GetSubsystem<UTRStreamingSubsystem>();
	const FString Url = Stream ? Stream->LayerUrl(TEXT("lambalar.bin")) : FString();
	if (Url.IsEmpty()) return;
	bAsked = true;
	TWeakObjectPtr<UTRLampSubsystem> Self(this);
	FTRFetch::GetBytes(Url, [Self](bool bOk, TArray<uint8>&& Bytes)
	{
		uint32 Count = 0;
		if (bOk && Bytes.Num() >= 8 && FMemory::Memcmp(Bytes.GetData(), "LAMB", 4) == 0) FMemory::Memcpy(&Count, Bytes.GetData() + 4, 4);
		if (Count == 0 || uint64(Bytes.Num()) != 8 + uint64(Count) * sizeof(FLamp))
		{
			UE_LOG(LogTRLamps, Warning, TEXT("lamba dosyası yok ya da bozuk (sim-host/tools/lamba.py)"));
			return;
		}
		Async(EAsyncExecution::ThreadPool, [Self, Count, Bytes = MoveTemp(Bytes)]
		{
			TSharedPtr<FField> F = MakeShared<FField>();
			F->Lamps.SetNumUninitialized(Count);
			FMemory::Memcpy(F->Lamps.GetData(), Bytes.GetData() + 8, Count * sizeof(FLamp));
			F->Lamps.Sort([](const FLamp& A, const FLamp& B)
			{
				const FIntPoint P = LampCell(A.Lon, A.Lat), Q = LampCell(B.Lon, B.Lat);
				return P.X != Q.X ? P.X < Q.X : P.Y < Q.Y;
			});
			for (int32 i = 0; i < F->Lamps.Num(); ++i)
			{
				FIntPoint& C = F->Cells.FindOrAdd(LampCell(F->Lamps[i].Lon, F->Lamps[i].Lat), FIntPoint(i, 0));
				++C.Y;
			}
			AsyncTask(ENamedThreads::GameThread, [Self, F]
			{
				if (UTRLampSubsystem* T = Self.Get()) { T->Field = F; UE_LOG(LogTRLamps, Log, TEXT("%d lamba ve projektör"), F->Lamps.Num()); }
			});
		});
	});
}

bool UTRLampSubsystem::Setup()
{
	if (Holder) return true;
	FActorSpawnParameters SP;
	SP.ObjectFlags |= RF_Transient;
	Holder = GetWorld()->SpawnActor<AActor>(SP);
	if (!Holder) return false;
	USceneComponent* Root = NewObject<USceneComponent>(Holder);
	Root->SetMobility(EComponentMobility::Movable);
	Holder->SetRootComponent(Root);
	Root->RegisterComponent();
	return true;
}

USpotLightComponent* UTRLampSubsystem::MakeLight(float Inner, float Outer)
{
	USpotLightComponent* L = NewObject<USpotLightComponent>(Holder);
	L->SetMobility(EComponentMobility::Movable);
	L->IntensityUnits = ELightUnits::Candelas;
	L->Intensity = 0.f;
	L->InnerConeAngle = Inner;
	L->OuterConeAngle = Outer;
	L->SourceRadius = 12.f;
	L->CastShadows = false;
	L->VolumetricScatteringIntensity = 0.f;
	L->SetVisibility(false);
	L->SetupAttachment(Holder->GetRootComponent());
	L->SetUsingAbsoluteLocation(true);
	L->SetUsingAbsoluteRotation(true);
	L->RegisterComponent();
	return L;
}

void UTRLampSubsystem::Drive(const FVector& Cam)
{
	const int32 Most = Night > 0.25f ? FMath::Clamp(CVarHeadlights.GetValueOnGameThread(), 0, 32) : 0;
	const UTRTrafficSubsystem* Traffic = GetWorld()->GetSubsystem<UTRTrafficSubsystem>();
	TArray<TPair<float, int32>> Near;
	for (int32 i = 0; Most > 0 && Traffic && i < Traffic->Headlights().Num(); ++i)
		Near.Emplace(float(FVector::Dist(Cam, Traffic->Headlights()[i].GetLocation())), i);
	Near.Sort([](const TPair<float, int32>& P, const TPair<float, int32>& Q) { return P.Key < Q.Key; });
	while (Beams.Num() < FMath::Min(Near.Num(), Most))
	{
		USpotLightComponent* L = MakeLight(1.f, 21.f);
		L->SetLightColor(FLinearColor(1.f, 0.93f, 0.82f), false);
		L->SetAttenuationRadius(4200.f);
		Beams.Add(L);
	}
	const float Edge = Near.Num() > Most && Most > 0 ? Near[Most].Key : 13000.f;
	for (int32 i = 0; i < Beams.Num(); ++i)
	{
		const float Power = i < Near.Num() && i < Most ? CVarHeadlightCd.GetValueOnGameThread() * Night * (1.f - FMath::SmoothStep(kLampFade * Edge, Edge, Near[i].Key)) : 0.f;
		const bool bOn = Power > 1.f;
		if (bOn)
		{
			const FTransform& T = Traffic->Headlights()[Near[i].Value];
			Beams[i]->SetWorldLocationAndRotation(T.GetLocation(), T.GetRotation());
			Beams[i]->SetIntensity(Power);
		}
		if (Beams[i]->IsVisible() != bOn) Beams[i]->SetVisibility(bOn);
	}
}

void UTRLampSubsystem::Place(int32 Slot, int32 Lamp)
{
	FSlot& S = Slots[Slot];
	USpotLightComponent* L = Lights[Slot];
	const FLamp& P = Field->Lamps[Lamp];
	const FVector At = FTRGeo::ToUnreal(Geo.Get(), P.Lon, P.Lat, P.Ground + P.Height - 0.3);
	if (S.Lamp == Lamp && FVector::DistSquared(S.At, At) < 1.0) return;
	const FVector Down = (FTRGeo::ToUnreal(Geo.Get(), P.Lon, P.Lat, P.Ground) - At).GetSafeNormal();
	if (S.Lamp != Lamp)
	{
		S.Power = -1.f;
		L->SetLightColor(LampColor(At, P.Height, P.Tone), false);
		L->SetAttenuationRadius(P.Height * 340.f);
		L->SetInnerConeAngle(P.Tone > 0.5f ? 58.f : 25.f);      // projektör geniş açar
	}
	S.Lamp = Lamp;
	S.At = At;
	L->SetWorldLocationAndRotation(At, Down.Rotation());
}

void UTRLampSubsystem::Choose(const FVector& Cam)
{
	const int32 Most = FMath::Clamp(CVarLamps.GetValueOnGameThread(), 0, 256);
	const double Range = FMath::Max(CVarLampRange.GetValueOnGameThread(), 30.f);
	while (Lights.Num() < Most) { Lights.Add(MakeLight(25.f, 76.f)); Slots.AddDefaulted(); }
	const FVector Llh = FTRGeo::ToLonLatAlt(Geo.Get(), Cam);
	const double KLat = 110574.0, KLon = 111320.0 * FMath::Cos(FMath::DegreesToRadians(Llh.Y));
	const FIntPoint A = LampCell(Llh.X - Range / KLon, Llh.Y - Range / KLat), B = LampCell(Llh.X + Range / KLon, Llh.Y + Range / KLat);
	TArray<TPair<float, int32>> Near;
	for (int32 x = A.X; x <= B.X; ++x)
		for (int32 y = A.Y; y <= B.Y; ++y)
		{
			const FIntPoint* C = Field->Cells.Find(FIntPoint(x, y));
			for (int32 i = C ? C->X : 0, End = C ? C->X + C->Y : 0; i < End; ++i)
			{
				const FLamp& L = Field->Lamps[i];
				const double D = FVector((L.Lon - Llh.X) * KLon, (L.Lat - Llh.Y) * KLat, L.Ground + L.Height - Llh.Z).Size();
				if (D < Range) Near.Emplace(float(D), i);
			}
		}
	Near.Sort([](const TPair<float, int32>& P, const TPair<float, int32>& Q) { return P.Key < Q.Key; });
	Wanted = 100.f * (Near.Num() > Most ? (Most > 0 ? Near[Most].Key : 0.f) : float(Range));
	Near.SetNum(FMath::Min(Near.Num(), Most));

	// Yanan lamba yerinde kalır, boşalan ışık yeni lambaya geçer.
	TMap<int32, int32> Order;
	for (int32 i = 0; i < Near.Num(); ++i) Order.Add(Near[i].Value, i);
	TArray<int32> Free;
	const int32 Shadows = CVarLampShadows.GetValueOnGameThread();
	for (int32 s = 0; s < Slots.Num(); ++s)
	{
		int32 Rank = INDEX_NONE;
		if (Slots[s].Lamp == INDEX_NONE || !Order.RemoveAndCopyValue(Slots[s].Lamp, Rank)) { Free.Add(s); continue; }
		Place(s, Slots[s].Lamp);
		if (Lights[s]->CastShadows != (Rank < Shadows)) Lights[s]->SetCastShadows(Rank < Shadows);
	}
	for (const TPair<int32, int32>& It : Order)
	{
		const int32 s = Free.Pop();
		Place(s, It.Key);
		if (Lights[s]->CastShadows != (It.Value < Shadows)) Lights[s]->SetCastShadows(It.Value < Shadows);
	}
	for (int32 s : Free) Slots[s].Lamp = INDEX_NONE;
}

void UTRLampSubsystem::Dim()
{
	FVector Cam;
	FRotator Rot;
	GetWorld()->GetFirstPlayerController()->GetPlayerViewPoint(Cam, Rot);
	const float Lux = CVarLampLux.GetValueOnGameThread();
	for (int32 s = 0; s < Slots.Num(); ++s)
	{
		FSlot& S = Slots[s];
		float Power = 0.f;
		if (S.Lamp != INDEX_NONE && Reach > 0.f)
		{
			const FLamp& L = Field->Lamps[S.Lamp];
			Power = Lux * L.Share * L.Height * L.Height * Night * (1.f - FMath::SmoothStep(kLampFade * Reach, Reach, float(FVector::Dist(Cam, S.At))));
		}
		if (FMath::IsNearlyEqual(Power, S.Power, 0.01f * FMath::Max(S.Power, 1.f))) continue;
		S.Power = Power;
		const bool bOn = Power > 0.5f;
		if (bOn) Lights[s]->SetIntensity(Power);
		if (Lights[s]->IsVisible() != bOn) Lights[s]->SetVisibility(bOn);
	}
}

void UTRLampSubsystem::Tick(float DeltaTime)
{
	UWorld* World = GetWorld();
	const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	const UAISimNightSubsystem* Sky = World ? World->GetSubsystem<UAISimNightSubsystem>() : nullptr;
	if (!PC || !Sky) return;
	Night = FMath::Clamp(Sky->GetNight(), 0.f, 1.f);
	if (Night < 0.02f && Reach <= 0.f) return;
	if (!Geo.IsValid()) Geo = FTRGeo::FindGeoreference(World);
	if (!Geo.IsValid()) return;
	if (!bAsked) Load();
	if (!Field || !Setup()) return;
	FVector Cam;
	FRotator Rot;
	PC->GetPlayerViewPoint(Cam, Rot);
	Drive(Cam);
	const double Now = World->GetRealTimeSeconds();
	if (Now >= Next)
	{
		Next = Now + 0.25;
		if (Night < 0.02f) Wanted = 0.f;
		else Choose(Cam);
	}
	// Daralırken hemen, genişlerken yavaş: ışığı olmayan yerde havuz sönük kalmasın.
	Reach = Wanted < Reach ? Wanted : FMath::FInterpTo(Reach, Wanted, DeltaTime, 4.f);
	Dim();
	if (!Collection) Collection = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Materials/MPC_AISimNight.MPC_AISimNight"));
	if (Collection) UKismetMaterialLibrary::SetScalarParameterValue(World, Collection, TEXT("LampNear"), Reach);
}

#include "EciSimGameMode.h"

#include "EciSimPlayerController.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "SimEntity.h"
#include "SimHud.h"
#include "SimWorldSubsystem.h"
#include "TestCourse.h"

AEciSimGameMode::AEciSimGameMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = nullptr;
	PlayerControllerClass = AEciSimPlayerController::StaticClass();
	HUDClass = ASimHud::StaticClass();
}

void AEciSimGameMode::StartPlay()
{
	if (Earth.Find(*GetWorld()))
	{
		GAreScreenMessagesEnabled = false;  // motorun uyarıları görüntünün üstüne yazılmasın; günlükte dururlar
		FString File = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../scenarios/serbest.json"));
		FParse::Value(FCommandLine::Get(), TEXT("SimSenaryo="), File);  // senaryonun varlıkları çevrede kendi görevini sürdürür
		if (const FString Problem = Earth.Load(File); !Problem.IsEmpty()) UE_LOG(LogTemp, Error, TEXT("dünya kurulamadı: %s"), *Problem);
		for (ASimEntity* Entity : GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetEntities()) FSimEarth::Adopt(*Entity);
	}
	else Course = GetWorld()->SpawnActor<ATestCourse>();
	Super::StartPlay();  // oyuncu ilk aracını kendisi ister
}

void AEciSimGameMode::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	Earth.Tick();
}

void AEciSimGameMode::SetSun(double HeightDeg)
{
	if (Course) Course->SetSun(HeightDeg);
	else Earth.HoldSun(HeightDeg);
}

FSimEarth::FPlace AEciSimGameMode::GetAirStart(bool bHelicopter) const
{
	FSimEarth::FPlace Place;
	if (!Earth.GetAirStart(bHelicopter ? TEXT("helicopter") : TEXT("fixed_wing"), Place)) Place.Location = FVector(ATestCourse::RunwayX, ATestCourse::RunwayY, bHelicopter ? 30000 : 150000);
	return Place;
}

ASimEntity* AEciSimGameMode::Bring(const FSimTypeInfo& Type, const ASimEntity* Current)
{
	auto* Sim = GetWorld()->GetSubsystem<USimWorldSubsystem>();
	for (ASimEntity* Entity : Sim->GetEntities())
		if (Entity->GetTypeId() == Type.Id) return Entity;

	// Modellerin hepsi birden belleğe sığmaz: en eskisi sahneden kalkar.
	for (int32 I = Parked.Num() - 1; I >= 0; --I)
		if (!Parked[I].Entity.IsValid()) Parked.RemoveAt(I);
	while (Parked.Num() >= Kept)
	{
		const int32 Oldest = Parked[0].Entity == Current ? 1 : 0;
		Parked[Oldest].Entity->Destroy();
		Parked.RemoveAt(Oldest);
		GEngine->ForceGarbageCollection(true);
	}
	FSimSpawn Spawn;
	Spawn.Type = Type.Id;
	Spawn.bEngineOn = true;
	if (Type.Motion == TEXT("fixed_wing") || Type.Motion == TEXT("helicopter")) Spawn.Fuel = 0.5;
	FSimEarth::FPlace Place;
	const bool bEarth = Earth.GetStart(Type.Motion, Place);
	if (bEarth) Spawn.Heading = Place.Heading;
	const auto Locate = [&](int32 Slot) -> FVector
	{
		if (bEarth) return Sim->OnGround(Place.Location + FRotator(0, Place.Heading, 0).Vector() * Place.Spacing * Slot, 0);
		if (Type.Motion == TEXT("fixed_wing")) return FVector(ATestCourse::RunwayX + 6000 + 10000.0 * Slot, ATestCourse::RunwayY, 0);  // pistte arka arkaya
		if (Type.Motion == TEXT("helicopter")) return FVector(ATestCourse::PadX + 5000.0 * Slot, ATestCourse::PadY, 0);
		if (Type.Motion == TEXT("ground")) return FVector(-2800.0 * Slot, 270, 0);
		return FVector(1000, 700 + 200.0 * Slot, 0);
	};
	// Kullanılan araç konduğu yerde kalmaz: yalnız sıra numarasına değil, orada bir şey durup durmadığına da bakılır.
	const double Apart = 0.75 * FVector::Dist2D(Locate(0), Locate(1));
	const auto IsFree = [&](int32 Slot)
	{
		if (Parked.ContainsByPredicate([&](const FParked& P) { return P.Slot == Slot; })) return false;
		const FVector At = bEarth ? Earth.Place({Locate(Slot), Place.Heading}).GetLocation() : Locate(Slot);
		for (const ASimEntity* Other : Sim->GetEntities())
			if (Other && FVector::Dist(Other->GetActorLocation(), At) < Apart) return false;
		return true;
	};
	int32 Slot = 0;
	while (Slot < 50 && !IsFree(Slot)) ++Slot;
	Spawn.Location = Locate(Slot);
	ASimEntity* Entity = Sim->SpawnEntity(Spawn);
	if (!Entity) return nullptr;
	if (Entity->IsHelicopter()) Entity->Seat(TEXT("pilot"), 90);
	Entity->SeatCrew(80);
	AEciSimPlayerController::Park(*Entity);
	if (GetEarth()) FSimEarth::Adopt(*Entity);
	Parked.Add({Entity, Slot});
	return Entity;
}

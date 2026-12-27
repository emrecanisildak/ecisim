#include "EciSimGameMode.h"

#include "EciSimPlayerController.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "SimEntity.h"
#include "SimHud.h"
#include "SimWorldSubsystem.h"
#include "TestCourse.h"

AEciSimGameMode::AEciSimGameMode()
{
	DefaultPawnClass = nullptr;
	PlayerControllerClass = AEciSimPlayerController::StaticClass();
	HUDClass = ASimHud::StaticClass();
}

void AEciSimGameMode::StartPlay()
{
	GetWorld()->SpawnActor<ATestCourse>();
	Super::StartPlay();  // oyuncu ilk aracını kendisi ister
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
	int32 Slot = 0;
	while (Parked.ContainsByPredicate([&](const FParked& P) { return P.Slot == Slot; })) ++Slot;

	FSimSpawn Spawn;
	Spawn.Type = Type.Id;
	Spawn.bEngineOn = true;
	if (Type.Motion == TEXT("fixed_wing"))  // pistte arka arkaya
	{
		Spawn.Location = FVector(ATestCourse::RunwayX + 6000 + 10000.0 * Slot, ATestCourse::RunwayY, 0);
		Spawn.Fuel = 0.5;
	}
	else if (Type.Motion == TEXT("helicopter"))
	{
		Spawn.Location = FVector(ATestCourse::PadX + 5000.0 * Slot, ATestCourse::PadY, 0);
		Spawn.Fuel = 0.5;
	}
	else if (Type.Motion == TEXT("ground")) Spawn.Location = FVector(-2800.0 * Slot, 270, 0);
	else Spawn.Location = FVector(1000, 700 + 200.0 * Slot, 0);
	ASimEntity* Entity = Sim->SpawnEntity(Spawn);
	if (!Entity) return nullptr;
	if (Entity->IsHelicopter()) Entity->Seat(TEXT("pilot"), 90);
	Entity->SeatCrew(80);
	AEciSimPlayerController::Park(*Entity);
	Parked.Add({Entity, Slot});
	return Entity;
}

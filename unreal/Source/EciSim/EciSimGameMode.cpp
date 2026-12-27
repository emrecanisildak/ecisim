#include "EciSimGameMode.h"

#include "EciSimPlayerController.h"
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
	auto* Sim = GetWorld()->GetSubsystem<USimWorldSubsystem>();
	int32 Cars = 0, Aircraft = 0, Helicopters = 0;
	for (const FString& Type : Sim->GetEntityTypes())
	{
		FSimSpawn Spawn;
		Spawn.Type = Type;
		Spawn.Location = FVector(-1200.0 * (Cars / 2), Cars % 2 ? -270 : 270, 0);
		Spawn.bEngineOn = true;
		ASimEntity* Entity = Sim->SpawnEntity(Spawn);
		if (!Entity) continue;
		if (!Entity->HasModel()) { Entity->Destroy(); continue; }
		if (Entity->HasControl(TEXT("pitch")))
		{
			// Uçak piste alınır; birden çok uçak arka arkaya dizilir.
			Entity->Destroy();
			Spawn.Location = FVector(ATestCourse::RunwayX + 6000 + 4000.0 * Aircraft++, ATestCourse::RunwayY, 0);
			Spawn.Fuel = 0.5;
			Entity = Sim->SpawnEntity(Spawn);
		}
		else if (Entity->IsHelicopter())
		{
			Entity->Destroy();
			Spawn.Location = FVector(ATestCourse::PadX, ATestCourse::PadY + 4000.0 * Helicopters++, 0);
			Spawn.Fuel = 0.5;
			Entity = Sim->SpawnEntity(Spawn);
			Entity->Seat(TEXT("pilot"), 90);
		}
		else if (Entity->HasControl(TEXT("steer"))) ++Cars;
		else { Entity->Destroy(); continue; }
		Entity->SeatCrew(80);
		AEciSimPlayerController::Park(*Entity);
	}
	Super::StartPlay();
}

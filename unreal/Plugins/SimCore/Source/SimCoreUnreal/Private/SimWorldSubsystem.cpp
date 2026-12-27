#include "SimWorldSubsystem.h"

#include "Engine/World.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "SimCoreBridge.h"
#include "SimEntity.h"

DEFINE_LOG_CATEGORY(LogSimCore);
IMPLEMENT_MODULE(FDefaultModuleImpl, SimCoreUnreal);

using namespace SimBridge;

bool USimWorldSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

void USimWorldSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	const FString Data = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../sim-core/data"));
	try
	{
		TPimplPtr<FSimWorldState> New = MakePimpl<FSimWorldState>();
		New->Library = std::make_shared<simcore::EntityLibrary>(std::vector<std::filesystem::path>{*Data});
		New->World = std::make_unique<simcore::World>(New->Library);
		New->World->SetThreads(FMath::Clamp(FPlatformMisc::NumberOfCores() - 2, 1, 8));
		State = MoveTemp(New);
	}
	catch (const std::exception& Error)
	{
		UE_LOG(LogSimCore, Error, TEXT("Çekirdek başlatılamadı: %s"), UTF8_TO_TCHAR(Error.what()));
	}
}

void USimWorldSubsystem::Deinitialize()
{
	Entities.Empty();
	State.Reset();
	Super::Deinitialize();
}

TStatId USimWorldSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(USimWorldSubsystem, STATGROUP_Tickables);
}

void USimWorldSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!State) return;

	// Uzun takılmada geriden yetişmeye çalışmak kareyi daha da uzatır; simülasyon yavaşlar, bozulmaz.
	Pending += FMath::Min(static_cast<double>(DeltaTime), 0.25);
	while (Pending >= simcore::World::kStep)
	{
		try
		{
			for (ASimEntity* Entity : Entities) Entity->StepPilot(simcore::World::kStep);
			State->World->Step();
		}
		catch (const std::exception& Error)
		{
			UE_LOG(LogSimCore, Error, TEXT("Simülasyon durdu: %s"), UTF8_TO_TCHAR(Error.what()));
			Entities.Empty();
			State.Reset();
			return;
		}
		Pending -= simcore::World::kStep;
		for (ASimEntity* Entity : Entities) Entity->PushPacket();
	}
	const double Alpha = Pending / simcore::World::kStep;
	for (ASimEntity* Entity : Entities) Entity->ApplyVisual(Alpha);
}

ASimEntity* USimWorldSubsystem::SpawnEntity(const FSimSpawn& Spawn)
{
	if (!State) return nullptr;
	TPimplPtr<FSimEntityState> New = MakePimpl<FSimEntityState>();
	New->Start = {ToCore(Spawn.Location), Spawn.Heading, Spawn.Speed, Spawn.bEngineOn, Spawn.Fuel};
	try
	{
		New->Id = State->World->Spawn(ToCore(Spawn.Type), ToCore(Spawn.Fit), New->Start);
	}
	catch (const std::exception& Error)
	{
		UE_LOG(LogSimCore, Error, TEXT("'%s' sahneye konamadı: %s"), *Spawn.Type, UTF8_TO_TCHAR(Error.what()));
		return nullptr;
	}
	ASimEntity* Entity = GetWorld()->SpawnActor<ASimEntity>();
	Entity->Bind(*State, MoveTemp(New));
	Entities.Add(Entity);
	return Entity;
}

void USimWorldSubsystem::Unregister(ASimEntity* Entity)
{
	Entities.Remove(Entity);
}

TArray<ASimEntity*> USimWorldSubsystem::GetEntities() const
{
	return ObjectPtrDecay(Entities);
}

TArray<FString> USimWorldSubsystem::GetEntityTypes() const
{
	TArray<FString> Types;
	if (!State) return Types;
	for (const std::string& Id : State->Library->List("entities"))
	{
		try
		{
			if (!State->Library->Entity(Id)->IsAbstract()) Types.Add(ToUnreal(Id));
		}
		catch (const std::exception& Error)
		{
			UE_LOG(LogSimCore, Error, TEXT("%s"), UTF8_TO_TCHAR(Error.what()));
		}
	}
	return Types;
}

TArray<FSimTypeInfo> USimWorldSubsystem::GetCatalogue() const
{
	TArray<FSimTypeInfo> All;
	for (const FString& Type : GetEntityTypes())
	{
		const simcore::DefinitionPtr Definition = State->Library->Entity(ToCore(Type));
		const std::string* const Name = Definition->Has("display_name") ? Definition->At("display_name").get_ptr<const std::string*>() : nullptr;
		All.Add({Type, Name ? ToUnreal(*Name) : Type, ToUnreal(Definition->Family()), Definition->Has("autopilot")});
	}
	return All;
}

double USimWorldSubsystem::GetSimTime() const
{
	return State ? State->World->Time() : 0;
}

#include "SimWorldSubsystem.h"

#include "ImageUtils.h"
#include "SimRoads.h"

#include "Async/Async.h"
#include "DrawDebugHelpers.h"
#include "Engine/World.h"
#include "HAL/PlatformTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "SimCoreBridge.h"
#include "SimEntity.h"
#include "SimPyro.h"
#include "SimSmoke.h"

DEFINE_LOG_CATEGORY(LogSimCore);
IMPLEMENT_MODULE(FDefaultModuleImpl, SimCoreUnreal);

using namespace SimBridge;

namespace
{
	TAutoConsoleVariable<int32> CVarSolids(TEXT("sim.solids"), 0, TEXT("1: çekirdeğin çarpıştırdığı kayalar kara araçlarının ve kişilerin çevresinde noktayla çizilir."));

	void DrawSolids(UWorld& World, const FSimWorldState& State)
	{
		if (!State.Solids) return;
		for (const simcore::EntityId Id : State.World->Ids())
		{
			const simcore::Entity& Entity = State.World->Get(Id);
			const std::string& Family = Entity.GetDefinition().Family();
			if (Family != "ground" && Family != "human") continue;
			const simcore::Vec3 Mid = Entity.GetState().position;
			const FTransform Place = State.Place(Mid, {});
			for (double X = -14; X <= 14; X += 0.25)
				for (double Y = -14; Y <= 14; Y += 0.25)
				{
					const double Top = State.Solids->Support({Mid.x + X, Mid.y + Y, 1e4}, 0.01, 0), Ground = State.World->Around(Id).terrain->Sample(Mid.x + X, Mid.y + Y).height;
					if (Top > Ground + 0.05) DrawDebugPoint(&World, Place.TransformPosition(SimBridge::ToUnreal(simcore::Vec3{X, Y, Top - Mid.z})), 5, Top > Ground + 0.45 ? FColor::Red : FColor::Yellow, false, -1);
				}
		}
	}

	// Senaryo yazmadan denemek için: sim.patlat yakit 8 300 0 0
	FAutoConsoleCommandWithWorldAndArgs CmdBurst(TEXT("sim.patlat"), TEXT("patlayici, yakit veya carpma; yarıçap (m); x y z (m, sahnenin ekseninde). sil: görünenleri kaldırır."), FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		const auto* Sim = World ? World->GetSubsystem<USimWorldSubsystem>() : nullptr;
		if (!Sim || !Sim->GetState() || Args.IsEmpty()) return;
		if (Args[0] == TEXT("sil")) return Sim->GetPyro()->Clear(Sim->GetState());
		if (Args.Num() < 5) return;
		const simcore::Burst::Kind Kind = Args[0] == TEXT("yakit") ? simcore::Burst::Kind::Fuel : Args[0] == TEXT("carpma") ? simcore::Burst::Kind::Impact : simcore::Burst::Kind::Blast;
		Sim->GetState()->World->Explode(ToCore(FVector(FCString::Atod(*Args[2]), FCString::Atod(*Args[3]), FCString::Atod(*Args[4])) * 100), FMath::Clamp(FCString::Atod(*Args[1]), 0.5, 60.0), Kind);
	}));

	// sim.etki yangin 4 120 0 0 600: tür, boy (m), x y z (m, sahnenin ekseninde), süre (s), işaret dumanında renk (0-1 üç sayı)
	FAutoConsoleCommandWithWorldAndArgs CmdEffect(TEXT("sim.etki"), TEXT("yangin, isaret, perde, aydinlatma, hortum veya aniz; boy (m); x y z (m, sahnenin ekseninde); süre (s); renk (0-1, üç sayı), anızda ateşlenen çizgi (m) ve hız (m/s). sil: hepsini kaldırır."), FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		const auto* Sim = World ? World->GetSubsystem<USimWorldSubsystem>() : nullptr;
		if (!Sim || !Sim->GetState() || Args.IsEmpty()) return;
		if (Args[0] == TEXT("sil"))
		{
			Sim->GetState()->World->ClearEffects();
			return Sim->GetSmoke()->Clear();
		}
		const int32 Kind = TArray<FString>{TEXT("yangin"), TEXT("isaret"), TEXT("perde"), TEXT("aydinlatma"), TEXT("hortum"), TEXT("aniz")}.Find(Args[0]);
		if (Kind == INDEX_NONE || Args.Num() < 5) return;
		const auto Number = [&](int32 I, double Default) { return Args.IsValidIndex(I) ? FCString::Atod(*Args[I]) : Default; };
		simcore::Effect E;
		E.kind = static_cast<simcore::Effect::Kind>(Kind);
		const bool bField = E.kind == simcore::Effect::Kind::Field;
		E.size = FMath::Clamp(Number(1, 3), 0.2, bField ? 400.0 : 80.0);
		E.position = ToCore(FVector(Number(2, 0), Number(3, 0), Number(4, 0)) * 100);
		E.duration = FMath::Clamp(Number(5, 120), 1.0, 1e5);
		if (bField) E.width = FMath::Clamp(Number(6, 40), 0.0, 200.0), E.speed = FMath::Clamp(Number(7, 0), 0.0, 5.0);
		else E.color = {Number(6, 0.95), Number(7, 0.3), Number(8, 0.03)};
		Sim->GetState()->World->Begin(E);
	}));

	FAutoConsoleCommandWithWorldAndArgs CmdWind(TEXT("sim.ruzgar"), TEXT("senaryosuz sahnede rüzgârın estiği yön: ileri ve sağa hızı, m/s"), FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		const auto* Sim = World ? World->GetSubsystem<USimWorldSubsystem>() : nullptr;
		if (Sim && Sim->GetState() && !Sim->GetState()->Run && Args.Num() >= 2) Sim->GetState()->World->SetWind({FMath::Clamp(FCString::Atod(*Args[0]), -40.0, 40.0), -FMath::Clamp(FCString::Atod(*Args[1]), -40.0, 40.0), 0});
	}));

	int32 Threads() { return FMath::Clamp(FPlatformMisc::NumberOfCores() - 2, 1, 8); }
}

bool USimWorldSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

void USimWorldSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	Pyro = MakePimpl<FSimPyro>();
	Smoke = MakePimpl<FSimSmoke>();
	const FString Data = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../sim-core/data"));
	// Model düzenleyicinin yazdıkları ayrı köktedir; hazır türlerin üstüne yazamazlar.
	const FString Own = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../models"));
	std::vector<std::filesystem::path> Roots{*Data};
	if (FPaths::DirectoryExists(Own)) Roots.emplace_back(*Own);
	try
	{
		TPimplPtr<FSimWorldState> New = MakePimpl<FSimWorldState>();
		New->Library = std::make_shared<simcore::EntityLibrary>(Roots);
		New->Own = std::make_unique<simcore::World>(New->Library);
		New->World = New->Own.get();
		New->World->SetThreads(Threads());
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
	Pyro.Reset();
	Smoke.Reset();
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

	std::shared_ptr<simcore::SolidMap> Part;
	while (State->NewSolids->Dequeue(Part))
	{
		if (!State->Solids) State->World->SetObstacles(State->Solids = std::make_shared<simcore::SolidMap>());
		State->Solids->Merge(*Part);
		--State->SolidsOnWay;
	}

	// Uzun takılmada geriden yetişmeye çalışmak kareyi daha da uzatır; simülasyon yavaşlar, bozulmaz.
	if (!bHeld) Pending += FMath::Min(static_cast<double>(DeltaTime), 0.25) * Rate;
	const double Began = FPlatformTime::Seconds();
	// Görüntü yalnızca son iki adımın arasını kullanır; aradaki adımların durumu okunmaz.
	const auto PushAll = [this]
	{
		TRACE_CPUPROFILER_EVENT_SCOPE(SimPackets);
		for (ASimEntity* Entity : Entities) Entity->PushPacket();
	};
	bool bBehind = false;
	while (Pending >= simcore::World::kStep)
	{
		if (Rate > 1 && FPlatformTime::Seconds() - Began > 0.05)
		{
			Pending = 0;
			break;
		}
		try
		{
			TRACE_CPUPROFILER_EVENT_SCOPE(SimStep);
			for (ASimEntity* Entity : Entities) Entity->StepPilot(simcore::World::kStep);
			if (State->Run) State->Run->Step();
			else State->World->Step();
		}
		catch (const std::exception& Error)
		{
			UE_LOG(LogSimCore, Error, TEXT("Simülasyon durdu: %s"), UTF8_TO_TCHAR(Error.what()));
			Entities.Empty();
			State.Reset();
			return;
		}
		Pending -= simcore::World::kStep;
		bBehind = Pending >= 2 * simcore::World::kStep;
		if (!bBehind) PushAll();
	}
	if (bBehind) PushAll();
	TRACE_CPUPROFILER_EVENT_SCOPE(SimVisuals);
	const double Alpha = Pending / simcore::World::kStep;
	for (ASimEntity* Entity : Entities) Entity->ApplyVisual(Alpha);
	const double Flow = bHeld ? 0 : DeltaTime * Rate, Dark = FMath::Clamp((2 - GetSunHeight()) / 8, 0.0, 1.0);
	Pyro->Update(*GetWorld(), *State, Alpha, Flow, Dark);
	Smoke->Update(*GetWorld(), *State, Alpha, Flow, Dark);
	if (CVarSolids.GetValueOnGameThread() != 0) DrawSolids(*GetWorld(), *State);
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

FString USimWorldSubsystem::LoadScenario(const FString& File, const FSimGlobe& Globe)
{
	if (!State) return TEXT("çekirdek başlatılamadı");
	check(Entities.IsEmpty());
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *File)) return FString::Printf(TEXT("dosya açılamadı: %s"), *File);
	try
	{
		const simcore::Json Scenario = simcore::Json::parse(ToCore(Text));
		const FString Region = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../sim-host/regions") / ToUnreal(Scenario.at("region").get<std::string>()));
		TPimplPtr<FSimWorldState> New = MakePimpl<FSimWorldState>();
		New->Library = State->Library;
		New->Run = std::make_unique<simcore::ScenarioRun>(Scenario, simcore::Region::Load(*Region), New->Library);
		New->World = &New->Run->GetWorld();
		New->World->SetThreads(Threads());
		New->Globe = Globe;
		Pyro->Clear(nullptr);
		Smoke->Clear();
		if (Globe.Bare) Globe.Bare(0, 0, 0);
		State = MoveTemp(New);
		RegionDir = Region;
	}
	catch (const std::exception& Error)
	{
		return UTF8_TO_TCHAR(Error.what());
	}
	Pending = 0;
	LoadMap();
	for (const simcore::ScenarioRun::Actor& Actor : State->Run->Actors())
	{
		TPimplPtr<FSimEntityState> One = MakePimpl<FSimEntityState>();
		One->Id = Actor.entity;
		One->Actor = &Actor;
		ASimEntity* Entity = GetWorld()->SpawnActor<ASimEntity>();
		Entity->Bind(*State, MoveTemp(One));
		Entities.Add(Entity);
	}
	return FString();
}

void USimWorldSubsystem::AddSolids(FSimSolids&& Solids)
{
	if (!State || !State->Run || Solids.Items.IsEmpty()) return;
	const simcore::Region& Region = State->Run->Where();
	++State->SolidsOnWay;
	Async(EAsyncExecution::ThreadPool, [Solids = MoveTemp(Solids), Map = Region.frame, Terrain = Region.terrain, Queue = State->NewSolids]
	{
		std::vector<simcore::SolidMap::Shape> Shapes;
		for (const FSimSolids::FShape& S : Solids.Shapes)
			Shapes.push_back({S.X0, S.Y0, S.StepX, S.StepY, static_cast<std::size_t>(S.Rows), static_cast<std::size_t>(S.Columns), {S.Top.begin(), S.Top.end()}});
		const auto Part = std::make_shared<simcore::SolidMap>();
		for (const FSimSolids::FItem& Item : Solids.Items)
		{
			simcore::Vec3 At = Map.ToWorld({Item.Latitude, Item.Longitude, 0});
			At.z = Terrain->Sample(At.x, At.y).height;
			// Doğu, güney, yukarı -> harita ekseni (kuzey, batı, yukarı); harita kuzeyi gerçek kuzeyden biraz döner.
			const double Off = simcore::DegToRad(Map.Convergence(At)), Cos = std::cos(Off), Sin = std::sin(Off);
			simcore::Mat3 Axes;
			for (int32 K = 0; K < 3; ++K)
			{
				const FVector V = Item.Turn.RotateVector(FVector(K == 0, K == 1, K == 2) * Item.Scale[K]);
				Axes.m[0][K] = -V.Y * Cos + V.X * Sin;
				Axes.m[1][K] = -V.Y * Sin - V.X * Cos;
				Axes.m[2][K] = V.Z;
			}
			Part->Add(Shapes[Item.Shape], At, Axes);
		}
		Queue->Enqueue(Part);
	});
}

bool USimWorldSubsystem::AreSolidsReady() const { return !State || State->SolidsOnWay == 0; }

void USimWorldSubsystem::LoadMap()
{
	const simcore::Region& Region = State->Run->Where();
	Map.Center = FVector2D::ZeroVector;
	Map.Half = Region.half_size;
	Map.Image = FPaths::FileExists(RegionDir / TEXT("harita.jpg")) ? FImageUtils::ImportFileAsTexture2D(RegionDir / TEXT("harita.jpg")) : nullptr;  // sim-host/tools/harita.py
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *(RegionDir / TEXT("roads.json")))) return;
	try
	{
		const simcore::Json File = simcore::Json::parse(ToCore(Text));
		const auto Roads = MakeShared<FSimRoads>();
		TMap<FString, int32> Known;
		for (const simcore::Json& Road : File.at("roads"))
		{
			FSimRoads::FPiece Piece;
			Piece.Class = Road.at("c").get<uint8>();
			if (const auto Name = Road.find("n"); Name != Road.end() && Name->is_string())
			{
				const FString Words = ToUnreal(Name->get<std::string>());
				int32& Index = Known.FindOrAdd(Words, INDEX_NONE);
				if (Index == INDEX_NONE) Index = Roads->Names.Add(Words);
				Piece.Name = Index;
			}
			bool bFirst = true;
			for (const simcore::Json& Point : Road.at("p"))
			{
				const simcore::Vec3 At = Region.frame.ToWorld({Point.at(0).get<double>(), Point.at(1).get<double>(), 0});
				Piece.A = Piece.B;
				Piece.B = FVector2f(static_cast<float>(At.x), static_cast<float>(-At.y));
				if (bFirst) { bFirst = false; continue; }
				const int32 Index = Roads->Pieces.Add(Piece);
				const FBox2f Box(FVector2f::Min(Piece.A, Piece.B), FVector2f::Max(Piece.A, Piece.B));
				for (int32 X = FMath::FloorToInt32(Box.Min.X / FSimRoads::Cell); X <= FMath::FloorToInt32(Box.Max.X / FSimRoads::Cell); ++X)
					for (int32 Y = FMath::FloorToInt32(Box.Min.Y / FSimRoads::Cell); Y <= FMath::FloorToInt32(Box.Max.Y / FSimRoads::Cell); ++Y) Roads->Cells.FindOrAdd({X, Y}).Add(Index);
			}
		}
		Map.Roads = Roads;
	}
	catch (const std::exception& Error)
	{
		UE_LOG(LogSimCore, Warning, TEXT("yollar okunamadı: %s"), UTF8_TO_TCHAR(Error.what()));
	}
}

FString USimWorldSubsystem::GetScenarioName() const { return State && State->Run ? ToUnreal(State->Run->Name()) : FString(); }

bool USimWorldSubsystem::GetClock(FDateTime& Out) const
{
	if (!State || !State->Run) return false;
	const simcore::Clock Now = State->Run->Now();
	Out = FDateTime(Now.year, Now.month, Now.day) + FTimespan::FromHours(Now.hour);
	return true;
}

double USimWorldSubsystem::GetSunHeight() const { return State && State->Run ? State->Run->SunNow() : 60; }

void USimWorldSubsystem::HoldSun(double HeightDeg)
{
	if (State && State->Run) State->Run->HoldSun(HeightDeg);
}

namespace
{
	FSimWeather ToWeather(const simcore::WeatherSample& At)
	{
		return {At.cloud_cover, At.rain, At.snowfall, At.visibility, At.thunder, At.snow, FVector(At.wind.x, -At.wind.y, At.wind.z), At.dust, At.cloud_base, At.temperature_offset};
	}
}

FSimWeather USimWorldSubsystem::GetWeather(double Latitude, double Longitude, double Height) const
{
	if (!State || !State->Run || !State->World->Weather()) return {};
	return ToWeather(State->World->Weather()->At(State->Run->Where().frame.ToWorld({Latitude, Longitude, Height}), State->World->Time()));
}

FSimWeather USimWorldSubsystem::GetGeneralWeather() const
{
	const simcore::ZonedWeather* Zoned = State && State->Run && State->World->Weather() ? State->World->Weather()->Zoned() : nullptr;
	return Zoned ? ToWeather(Zoned->General()) : FSimWeather();
}

TArray<FSimWeatherZone> USimWorldSubsystem::GetWeatherZones() const
{
	TArray<FSimWeatherZone> Out;
	const simcore::ZonedWeather* Zoned = State && State->Run && State->World->Weather() ? State->World->Weather()->Zoned() : nullptr;
	if (!Zoned) return Out;
	for (const simcore::ZonedWeather::Zone& Zone : Zoned->Zones())
	{
		FSimWeatherZone& Z = Out.AddDefaulted_GetRef();
		const simcore::Vec3 Moved = Zone.drift * State->World->Time();
		const auto Add = [&](const simcore::Vec3& At)
		{
			const simcore::Geodetic Where = State->Run->Where().frame.ToGeodetic(At + Moved);
			Z.Border.Emplace(Where.latitude, Where.longitude);
		};
		if (Zone.polygon.size() >= 3) for (const simcore::Vec3& Corner : Zone.polygon) Add(Corner);
		else for (int32 I = 0; I < 24; ++I) Add(Zone.center + simcore::Vec3{Zone.radius * FMath::Cos(UE_TWO_PI * I / 24), Zone.radius * FMath::Sin(UE_TWO_PI * I / 24), 0});
		simcore::Vec3 Middle = Zone.center;
		if (Zone.polygon.size() >= 3)
		{
			Middle = {};
			for (const simcore::Vec3& Corner : Zone.polygon) Middle += Corner * (1.0 / Zone.polygon.size());
		}
		else Z.Radius = Zone.radius;
		Middle += Moved;
		Z.Ground = State->Run->Where().Ground(Middle.x, Middle.y);
		Z.Edge = Zone.edge;
		Z.Top = Zone.top;
		Z.Weather = ToWeather(Zone.weather);
	}
	return Out;
}

FVector2D USimWorldSubsystem::GetCenter() const
{
	if (!State || !State->Run) return FVector2D::ZeroVector;
	const simcore::Geodetic At = State->Run->Where().frame.ToGeodetic({});
	return FVector2D(At.latitude, At.longitude);
}

double USimWorldSubsystem::GetTimeZone() const { return State && State->Run ? State->Run->Where().time_zone : 0; }

FVector USimWorldSubsystem::Locate(double Latitude, double Longitude, double Above) const
{
	return State && State->Run ? OnGround(ToUnreal(State->Run->Where().frame.ToWorld({Latitude, Longitude, 0})), Above) : FVector::ZeroVector;
}

FVector USimWorldSubsystem::OnGround(const FVector& Location, double Above) const
{
	const simcore::Vec3 At = ToCore(Location);
	return FVector(Location.X, Location.Y, ((State && State->Run ? State->Run->Where().Ground(At.x, At.y) : 0) + Above) * 100);
}

void USimWorldSubsystem::AddHeat(FSimSensorFrame& Frame) const
{
	if (State && Pyro) Pyro->AddHeat(Frame);
	if (State && Smoke) Smoke->AddHeat(Frame);
}

FTransform USimWorldSubsystem::Place(const FVector& Location, double Heading) const
{
	const FQuat Turned = FRotator(0, Heading, 0).Quaternion();
	if (!State) return FTransform(Turned, Location);
	FTransform At = State->Place(ToCore(Location), {});
	At.SetRotation(At.GetRotation() * Turned);
	return At;
}

bool USimWorldSubsystem::GetRunway(const FString& Name, FVector& OutLocation, double& OutHeading) const
{
	if (!State || !State->Run) return false;
	const auto& Runways = State->Run->Where().runways;
	const auto Found = Runways.find(ToCore(Name));
	if (Found == Runways.end()) return false;
	OutLocation = ToUnreal(Found->second.threshold);
	OutHeading = Found->second.heading;
	return true;
}

double USimWorldSubsystem::GetSimTime() const
{
	return State ? State->World->Time() : 0;
}

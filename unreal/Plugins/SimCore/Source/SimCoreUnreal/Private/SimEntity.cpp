#include "SimEntity.h"

#include "Components/PoseableMeshComponent.h"
#include "Engine/World.h"
#include "SimCoreBridge.h"
#include "SimWorldSubsystem.h"

using namespace SimBridge;

ASimEntity::ASimEntity()
{
	PrimaryActorTick.bCanEverTick = false;  // USimWorldSubsystem adımlar
	Body = CreateDefaultSubobject<USceneComponent>(TEXT("Body"));
	RootComponent = Body;
	Mesh = CreateDefaultSubobject<UPoseableMeshComponent>(TEXT("Mesh"));
	Mesh->bReceivesDecals = false;  // yerdeki patlama izi üstünden geçen aracı boyamasın
	Mesh->SetupAttachment(Body);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	AutoPossessAI = EAutoPossessAI::Disabled;
}

void ASimEntity::Bind(FSimWorldState& World, TPimplPtr<FSimEntityState>&& InState)
{
	State = MoveTemp(InState);
	State->World = &World;
	State->Previous = State->Current = State->Entity().Packet();
	LoadVisual();
	PushPacket();
	State->Previous = State->Current;
	ApplyVisual(1);
}

void ASimEntity::EndPlay(const EEndPlayReason::Type Reason)
{
	Unbind();
	Super::EndPlay(Reason);
}

void ASimEntity::Destroyed()
{
	Unbind();
	Super::Destroyed();
}

void ASimEntity::Unbind()
{
	USimWorldSubsystem* Subsystem = GetWorld()->GetSubsystem<USimWorldSubsystem>();
	if (State && Subsystem && Subsystem->GetState())
	{
		Subsystem->Unregister(this);
		State->World->World->Remove(State->Id);
	}
	State.Reset();
}

// --- Komutlar ve okunan değerler ---

FString ASimEntity::Send(const FString& Control, double Value, const FString& Text)
{
	return State ? Reason(State->Entity().Send({ToCore(Control), Value, ToCore(Text)})) : TEXT("varlık bağlı değil");
}

bool ASimEntity::HasControl(const FString& Control) const
{
	if (!State) return false;
	const std::string Name = ToCore(Control);
	for (const simcore::ControlInfo& Info : State->Entity().Controls())
		if (Info.name == Name) return true;
	return false;
}

double ASimEntity::GetReadout(const FString& Name, double Default) const
{
	const simcore::Readout* Found = State ? State->Current.Find(ToCore(Name)) : nullptr;
	return Found ? Found->value : Default;
}

FString ASimEntity::SendEngines(const FString& Control, double Value)
{
	if (HasControl(Control)) return Send(Control, Value);
	FString Reason = Send(Control + TEXT("_1"), Value);
	for (int32 I = 2; HasControl(FString::Printf(TEXT("%s_%d"), *Control, I)); ++I)
		if (const FString Next = Send(FString::Printf(TEXT("%s_%d"), *Control, I), Value); Reason.IsEmpty()) Reason = Next;
	return Reason;
}

double ASimEntity::GetEngines(const FString& Name) const
{
	if (HasReadout(Name)) return GetReadout(Name);
	double Sum = 0;
	int32 Count = 0;
	while (HasReadout(FString::Printf(TEXT("%s_%d"), *Name, Count + 1))) Sum += GetReadout(FString::Printf(TEXT("%s_%d"), *Name, ++Count));
	return Count ? Sum / Count : 0;
}

FString ASimEntity::GetReadoutText(const FString& Name) const
{
	const simcore::Readout* Found = State ? State->Current.Find(ToCore(Name)) : nullptr;
	return Found ? ToUnreal(Found->text) : FString();
}

bool ASimEntity::HasReadout(const FString& Name) const
{
	return State && State->Current.Find(ToCore(Name));
}

FString ASimEntity::Attach(const FString& Mount, const FString& Equipment)
{
	if (!State) return TEXT("varlık bağlı değil");
	try
	{
		const FString Result = Reason(State->Entity().Attach(ToCore(Mount), ToCore(Equipment)));
		State->Current = State->Entity().Packet();
		UpdateMountedParts();
		return Result;
	}
	catch (const std::exception& Error)
	{
		return UTF8_TO_TCHAR(Error.what());
	}
}

FString ASimEntity::Detach(const FString& Mount)
{
	if (!State) return TEXT("varlık bağlı değil");
	const FString Result = Reason(State->Entity().Detach(ToCore(Mount)));
	State->Current = State->Entity().Packet();
	UpdateMountedParts();
	return Result;
}

FString ASimEntity::AttachDefaults()
{
	if (!State) return TEXT("varlık bağlı değil");
	FString Result;
	for (const simcore::FitItem& Item : State->World->Library->ResolveFit(State->Entity().GetDefinition()))
		if (!State->Entity().Find(Item.mount)) Result += Attach(ToUnreal(Item.mount), ToUnreal(Item.equipment));
	return Result;
}

TArray<FSimEquipment> ASimEntity::GetEquipment() const
{
	TArray<FSimEquipment> Out;
	if (State)
		for (const auto& Item : State->Current.equipment)
			Out.Add({ToUnreal(Item.mount), ToUnreal(Item.equipment), UTF8_TO_TCHAR(ToString(Item.state))});
	return Out;
}

TArray<FString> ASimEntity::GetFits() const
{
	TArray<FString> Fits;
	if (!State) return Fits;
	Fits.Add(FString());
	for (const std::string& Fit : State->World->Library->List("fits"))
	{
		try
		{
			State->World->Library->ResolveFit(State->Entity().GetDefinition(), Fit);
			Fits.Add(ToUnreal(Fit));
		}
		catch (const std::exception&)
		{
			// Paket başka bir türün takma noktalarını kullanıyor.
		}
	}
	return Fits;
}

FString ASimEntity::AttachFit(const FString& Fit)
{
	if (!State) return TEXT("varlık bağlı değil");
	if (!State->Entity().GetState().on_ground) return TEXT("ekipman yalnızca yerde takılır");
	try
	{
		const simcore::Fit Items = State->World->Library->ResolveFit(State->Entity().GetDefinition(), ToCore(Fit));
		for (const FSimEquipment& Item : GetEquipment()) Detach(Item.Mount);
		FString Result;
		for (const simcore::FitItem& Item : Items) Result += Attach(ToUnreal(Item.mount), ToUnreal(Item.equipment));
		return Result;
	}
	catch (const std::exception& Error)
	{
		return UTF8_TO_TCHAR(Error.what());
	}
}

int32 ASimEntity::Jettison()
{
	if (!State || (!HasControl(TEXT("pitch")) && !IsHelicopter())) return 0;
	const int32 Count = IsHelicopter() ? simcore::HelicopterApi(State->Entity()).EmergencyJettison() : simcore::PilotApi(State->Entity()).EmergencyJettison();
	State->Current = State->Entity().Packet();
	UpdateMountedParts();
	return Count;
}

FString ASimEntity::Seat(const FString& SeatName, double MassKg)
{
	return State ? Reason(State->Entity().Seat(ToCore(SeatName), MassKg)) : TEXT("varlık bağlı değil");
}

FString ASimEntity::SeatCrew(double MassKg)
{
	bool bFound = false;
	if (State && State->Entity().GetDefinition().Has("seats"))
		for (const simcore::Json& Item : State->Entity().GetDefinition().At("seats"))
		{
			if (!Item.at("crew").get<bool>()) continue;
			bFound = true;
			const std::string Name = Item.at("name").get<std::string>();
			const simcore::SeatInfo* Info = State->Entity().FindSeat(Name);
			if (Info && Info->occupied) continue;
			if (const FString Reason = Seat(ToUnreal(Name), MassKg); !Reason.IsEmpty()) return Reason;
		}
	return bFound ? FString() : TEXT("mürettebat koltuğu yok");
}

void ASimEntity::ResetToStart()
{
	if (State) StartFrom(State->Start);
}

void ASimEntity::PlaceAt(const FVector& Location, double Heading, double Speed)
{
	if (!State) return;
	simcore::StartState Start = State->Start;
	Start.position = ToCore(Location);
	Start.heading_deg = Heading;
	Start.speed = Speed;
	Start.engine_on = true;
	StartFrom(Start);
}

void ASimEntity::LaunchFromStart(double HeightM, double Speed)
{
	if (State) PlaceAt(SimBridge::ToUnreal(State->Start.position) + FVector(0, 0, HeightM * 100), State->Start.heading_deg, Speed);
}

void ASimEntity::StartFrom(const simcore::StartState& Start)
{
	State->Pilot.reset();
	State->Entity().Reset(Start, State->World->World->GetEnvironment());
	if (State->World->Run) State->World->Run->ForgetLights(State->Id);
	PushPacket();
	PushPacket();  // eski konumdan yenisine ara değer hesaplanmasın
}

FString ASimEntity::GetTypeId() const
{
	return State ? ToUnreal(State->Entity().GetDefinition().Id()) : FString();
}

FString ASimEntity::GetMotion() const { return State ? ToUnreal(State->Entity().GetDefinition().Family()) : FString(); }

TArray<FString> ASimEntity::GetTypeChain() const
{
	TArray<FString> Chain;
	if (State)
		for (const std::string& Id : State->Entity().GetDefinition().Lineage()) Chain.Insert(ToUnreal(Id), 0);
	return Chain;
}

FString ASimEntity::GetDisplayName() const
{
	return State ? ToUnreal(State->Entity().GetDefinition().At("display_name").get<std::string>()) : FString();
}

FString ASimEntity::GetScenarioId() const { return State && State->Actor ? ToUnreal(State->Actor->id) : FString(); }
FString ASimEntity::GetCallSign() const { return State && State->Actor ? ToUnreal(State->Actor->name) : FString(); }
FString ASimEntity::GetSide() const { return State && State->Actor ? ToUnreal(State->Actor->side) : FString(); }
FString ASimEntity::GetTask() const { return State && State->Actor && State->Actor->mission ? ToUnreal(State->Actor->mission->Status()) : FString(); }

// --- Manevra pilotu ---

bool ASimEntity::IsHelicopter() const
{
	return HasControl(TEXT("collective"));
}

simcore::HelicopterPilot* ASimEntity::Pilot()
{
	if (State && !State->Pilot && IsHelicopter()) State->Pilot = std::make_unique<simcore::HelicopterPilot>(State->Entity());
	return State ? State->Pilot.get() : nullptr;
}

void ASimEntity::Hover(double Height)
{
	if (auto* P = Pilot()) P->Hover(Height);
}

void ASimEntity::Cruise(double Speed, double Altitude, double Heading)
{
	if (auto* P = Pilot()) P->Cruise(Speed, Altitude, Heading);
}

void ASimEntity::Guide(double Forward, double Right, double Climb, double Turn)
{
	if (auto* P = Pilot()) P->Guide(Forward, Right, Climb, Turn);
}

void ASimEntity::Land()
{
	if (auto* P = Pilot()) P->Land();
}

void ASimEntity::Autorotate()
{
	if (auto* P = Pilot()) P->Autorotate();
}

void ASimEntity::ReleasePilot()
{
	if (State && State->Pilot) State->Pilot->Release();
}

void ASimEntity::HoldTrim()
{
	if (auto* P = Pilot()) P->Api().HoldTrim();
}

FString ASimEntity::GetManoeuvre() const
{
	using EKind = simcore::HelicopterPilot::Manoeuvre;
	switch (State && State->Pilot ? State->Pilot->Current() : EKind::Idle)
	{
	case EKind::Hover: return TEXT("askı");
	case EKind::Cruise: return TEXT("seyir");
	case EKind::Guide: return TEXT("yönlendirme");
	case EKind::Land: return TEXT("iniş");
	case EKind::Autorotate: return TEXT("motorsuz iniş");
	default: return TEXT("yok");
	}
}

void ASimEntity::StepPilot(double Dt)
{
	if (State && State->Pilot) State->Pilot->Update(Dt);
}

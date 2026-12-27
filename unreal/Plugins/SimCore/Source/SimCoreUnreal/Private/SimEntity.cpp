#include "SimEntity.h"

#include "Animation/AnimSequence.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "SimCoreBridge.h"
#include "SimWorldSubsystem.h"

using namespace SimBridge;

ASimEntity::ASimEntity()
{
	PrimaryActorTick.bCanEverTick = false;  // USimWorldSubsystem adımlar
	Body = CreateDefaultSubobject<USceneComponent>(TEXT("Body"));
	RootComponent = Body;
	Mesh = CreateDefaultSubobject<UPoseableMeshComponent>(TEXT("Mesh"));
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
	if (State && State->Entity().GetDefinition().Has("seats"))
		for (const simcore::Json& Item : State->Entity().GetDefinition().At("seats"))
			if (Item.at("crew").get<bool>()) return Seat(ToUnreal(Item.at("name").get<std::string>()), MassKg);
	return TEXT("mürettebat koltuğu yok");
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

void ASimEntity::StartFrom(const simcore::StartState& Start)
{
	State->Pilot.reset();
	State->Entity().Reset(Start, State->World->World->GetEnvironment());
	PushPacket();
	PushPacket();  // eski konumdan yenisine ara değer hesaplanmasın
}

FString ASimEntity::GetTypeId() const
{
	return State ? ToUnreal(State->Entity().GetDefinition().Id()) : FString();
}

FString ASimEntity::GetDisplayName() const
{
	return State ? ToUnreal(State->Entity().GetDefinition().At("display_name").get<std::string>()) : FString();
}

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

// --- Görüntü ---

FTransform ASimEntity::GetDrawnBody() const
{
	if (!State || State->RestPose.IsEmpty() || Mesh->BoneSpaceTransforms.IsEmpty()) return GetActorTransform();
	const FTransform Moved = Mesh->GetRelativeTransform().Inverse() * State->RestPose[0].Inverse() * Mesh->BoneSpaceTransforms[0] * Mesh->GetRelativeTransform();
	return Moved * GetActorTransform();
}

void ASimEntity::PushPacket()
{
	State->Previous = MoveTemp(State->Current);
	State->Current = State->Entity().Packet();
	for (FSimEntityState::FDriver& Driver : State->Drivers)
	{
		Driver.Previous = Driver.Current;
		if (const simcore::Readout* Found = State->Current.Find(Driver.Readout))
		{
			const double Value = Driver.From == Driver.To ? Found->value : FMath::Clamp((Found->value - Driver.From) / (Driver.To - Driver.From), 0.0, 1.0);
			Driver.Current = Value * Driver.Scale + Driver.Bias;
		}
	}
	for (FSimEntityState::FClip& Clip : State->Clips)
	{
		Clip.Previous = Clip.Current;
		if (const simcore::Readout* Found = State->Current.Find(Clip.Readout)) Clip.Current = FMath::Clamp((Found->value - Clip.From) / (Clip.To - Clip.From), 0.0, 1.0);
	}
	if (State->Previous.equipment.size() != State->Current.equipment.size()) UpdateMountedParts();
}

void ASimEntity::ApplyVisual(double Alpha)
{
	const simcore::State& A = State->Previous.state;
	const simcore::State& B = State->Current.state;
	SetActorLocationAndRotation(FMath::Lerp(ToUnreal(A.position), ToUnreal(B.position), Alpha),
		FQuat::Slerp(ToUnreal(A.orientation), ToUnreal(B.orientation), Alpha));

	TArray<FTransform>& Pose = Mesh->BoneSpaceTransforms;
	if ((State->Drivers.IsEmpty() && State->Clips.IsEmpty()) || Pose.Num() != State->RestPose.Num()) return;
	for (const FSimEntityState::FDriver& Driver : State->Drivers) Pose[Driver.Bone] = State->RestPose[Driver.Bone];
	for (const FSimEntityState::FClip& Clip : State->Clips)
	{
		const double Time = FMath::Lerp(Clip.Previous, Clip.Current, Alpha);
		for (int32 I = 0; I < Clip.Bones.Num(); ++I)
		{
			const TArray<FTransform>& Samples = Clip.Samples[I];
			const double At = Time * (Samples.Num() - 1);
			const int32 First = FMath::Clamp(FMath::FloorToInt32(At), 0, Samples.Num() - 2);
			Pose[Clip.Bones[I]].Blend(Samples[First], Samples[First + 1], static_cast<float>(At - First));
		}
	}
	for (const FSimEntityState::FDriver& Driver : State->Drivers)
	{
		FTransform& Bone = Pose[Driver.Bone];
		if (Driver.bRotate)
		{
			// Açı ±π'de başa sarar; ara değer kısa yoldan hesaplanır.
			const double Angle = Driver.Previous + Alpha * FMath::UnwindRadians(Driver.Current - Driver.Previous);
			Bone.SetRotation(Bone.GetRotation() * FQuat(Driver.Axis, Angle));
		}
		else
		{
			Bone.AddToTranslation(Driver.Axis * (FMath::Lerp(Driver.Previous, Driver.Current, Alpha) * 100.0));
		}
	}
	for (const auto& [Mount, Bones] : State->MountBones)
	{
		const bool bFitted = State->Entity().Find(ToCore(Mount)) != nullptr;
		for (const int32 Bone : Bones) Pose[Bone].SetScale3D(bFitted ? FVector::OneVector : FVector(UE_KINDA_SMALL_NUMBER));
	}
	for (const FSimEntityState::FAttachment& Item : State->Attachments)
	{
		const simcore::Readout* Found = State->Current.Find(Item.Readout);
		const double Share = Found ? (Found->value - Item.From) / (Item.To - Item.From) : 0;
		Item.Mesh->SetVisibility(Share > 0);
		if (Share > 0) Item.Mesh->SetRelativeScale3D(FVector(0.35 + 0.65 * FMath::Min(Share, 1.0), 1, 1));
	}
	Mesh->MarkRefreshTransformDirty();
	Mesh->RefreshBoneTransforms();
}

void ASimEntity::UpdateMountedParts()
{
	for (const auto& [Mount, Materials] : State->MountMaterials)
	{
		const bool bFitted = State->Entity().Find(ToCore(Mount)) != nullptr;
		for (const int32 Material : Materials) Mesh->ShowMaterialSection(Material, 0, bFitted, 0);
	}
}

namespace
{
	TSharedPtr<FJsonObject> ReadVisuals()
	{
		FString Text;
		TSharedPtr<FJsonObject> Root;
		if (FFileHelper::LoadFileToString(Text, *(FPaths::ProjectDir() / TEXT("Data/visuals.json"))))
			FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root);
		return Root;
	}

	FVector ReadVector(const FJsonObject& Object, const TCHAR* Name)
	{
		const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
		if (!Object.TryGetArrayField(Name, Values) || Values->Num() != 3) return FVector::ZeroVector;
		return FVector((*Values)[0]->AsNumber(), (*Values)[1]->AsNumber(), (*Values)[2]->AsNumber());
	}
}

bool ASimEntity::HasModel() const { return Mesh->GetSkinnedAsset() != nullptr; }

void ASimEntity::VisualProblem(const FString& Text)
{
	VisualProblems.Add(Text);
	UE_LOG(LogSimCore, Warning, TEXT("visuals.json, %s: %s"), *GetTypeId(), *Text);
}

void ASimEntity::LoadClips(const FJsonObject& Visual, const FJsonObject& Rig)
{
	const TArray<TSharedPtr<FJsonValue>>* Items = nullptr;
	const TSharedPtr<FJsonObject>* Assets = nullptr;
	if (!Rig.TryGetArrayField(TEXT("clips"), Items)) return;
	if (!Visual.TryGetObjectField(TEXT("clips"), Assets)) return VisualProblem(TEXT("iskelet klip istiyor, türde 'clips' yok"));

	const FReferenceSkeleton& Skeleton = Mesh->GetSkinnedAsset()->GetRefSkeleton();
	for (const TSharedPtr<FJsonValue>& Value : *Items)
	{
		const FJsonObject& Item = *Value->AsObject();
		const FString Name = Item.GetStringField(TEXT("clip"));
		const TSharedPtr<FJsonObject>* Asset = nullptr;
		if (!(*Assets)->TryGetObjectField(Name, Asset)) { VisualProblem(FString::Printf(TEXT("'%s' klibi türde yazılmamış"), *Name)); continue; }
		const FString Path = (*Asset)->GetStringField(TEXT("anim"));
		const UAnimSequence* Sequence = LoadObject<UAnimSequence>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Sequence) { VisualProblem(FString::Printf(TEXT("'%s' yok; önce `ecisim.ps1 aktar` çalıştırın"), *Path)); continue; }

		FSimEntityState::FClip Clip;
		const FString Readout = Item.GetStringField(TEXT("readout"));
		Clip.Readout = ToCore(Readout);
		Clip.From = Item.GetNumberField(TEXT("from"));
		Clip.To = Item.GetNumberField(TEXT("to"));
		if (!State->Current.Find(Clip.Readout)) { VisualProblem(FString::Printf(TEXT("durum paketinde '%s' yok"), *Readout)); continue; }

		double RestAt = 0;
		Item.TryGetNumberField(TEXT("rest_at"), RestAt);
		TArray<FString> Only;
		Item.TryGetStringArrayField(TEXT("bones"), Only);
		const FReferenceSkeleton& Source = Sequence->GetSkeleton()->GetReferenceSkeleton();
		constexpr int32 SampleCount = 31;
		for (int32 Bone = 0; Bone < Skeleton.GetNum(); ++Bone)
		{
			const FName BoneName = Skeleton.GetBoneName(Bone);
			const int32 SourceBone = Source.FindBoneIndex(BoneName);
			if (SourceBone == INDEX_NONE || (!Only.IsEmpty() && !Only.Contains(BoneName.ToString()))) continue;
			const auto At = [&](double Share)
			{
				FTransform Sample;
				Sequence->GetBoneTransform(Sample, FSkeletonPoseBoneIndex(SourceBone), FAnimExtractContext(Sequence->GetPlayLength() * Share), false);
				return Sample;
			};
			// Klip dosyası bazı kemikleri (kapaklar) modelden farklı bir başlangıçtan sayar. Bu yüzden klibin yalnızca,
			// modelin çizildiği konuma denk gelen andan bu yana yaptığı hareket kullanılır.
			const FTransform ToModel = At(RestAt).Inverse() * State->RestPose[Bone];
			TArray<FTransform> Samples;
			bool bMoves = false;
			for (int32 I = 0; I < SampleCount; ++I)
			{
				Samples.Add(At(I / (SampleCount - 1.0)) * ToModel);
				bMoves |= !Samples.Last().Equals(Samples[0], 0.001);
			}
			if (!bMoves) continue;
			Clip.Bones.Add(Bone);
			Clip.Samples.Add(MoveTemp(Samples));
		}
		if (Clip.Bones.IsEmpty() || (!Only.IsEmpty() && Clip.Bones.Num() != Only.Num()))
			VisualProblem(FString::Printf(TEXT("'%s' klibinde beklenen kemikler oynamıyor (%d)"), *Name, Clip.Bones.Num()));
		State->Clips.Add(MoveTemp(Clip));
	}
}

void ASimEntity::LoadAttachments(const FJsonObject& Visual)
{
	const TArray<TSharedPtr<FJsonValue>>* Items = nullptr;
	if (!Visual.TryGetArrayField(TEXT("attachments"), Items)) return;
	for (const TSharedPtr<FJsonValue>& Value : *Items)
	{
		const FJsonObject& Item = *Value->AsObject();
		const FString Path = Item.GetStringField(TEXT("mesh")), Bone = Item.GetStringField(TEXT("bone"));
		UStaticMesh* Asset = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Asset) { VisualProblem(FString::Printf(TEXT("'%s' yok; önce `ecisim.ps1 aktar` çalıştırın"), *Path)); continue; }
		if (Mesh->GetBoneIndex(*Bone) == INDEX_NONE) { VisualProblem(FString::Printf(TEXT("modelde '%s' kemiği yok"), *Bone)); continue; }
		auto* Part = NewObject<UStaticMeshComponent>(this);
		Part->SetStaticMesh(Asset);
		const FString Material = Item.GetStringField(TEXT("material"));
		if (UMaterialInterface* Look = LoadObject<UMaterialInterface>(nullptr, *Material, nullptr, LOAD_NoWarn | LOAD_Quiet))
			for (int32 I = 0; I < Part->GetNumMaterials(); ++I) Part->SetMaterial(I, Look);
		else VisualProblem(FString::Printf(TEXT("'%s' yok; önce `ecisim.ps1 aktar` çalıştırın"), *Material));
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetCastShadow(false);
		Part->SetupAttachment(Mesh);
		// Parça modelin ekseninde çizilmiştir; kemiğin yalnızca yeri kullanılır.
		Part->SetRelativeLocation(Mesh->GetBoneTransformByName(*Bone, EBoneSpaces::ComponentSpace).GetLocation() + ReadVector(Item, TEXT("offset_m")) * 100.0);
		Part->SetVisibility(false);
		Part->RegisterComponent();
		State->Attachments.Add({ToCore(Item.GetStringField(TEXT("readout"))), Item.GetNumberField(TEXT("from")), Item.GetNumberField(TEXT("to")), Part});
	}
}

void ASimEntity::LoadVisual()
{
	const auto Problem = [this](const FString& Text) { VisualProblem(Text); };

	const TSharedPtr<FJsonObject> Root = ReadVisuals();
	const TSharedPtr<FJsonObject>*Types = nullptr, *Rigs = nullptr, *Visual = nullptr, *Rig = nullptr;
	if (!Root || !Root->TryGetObjectField(TEXT("types"), Types) || !Root->TryGetObjectField(TEXT("rigs"), Rigs))
		return Problem(TEXT("dosya okunamadı"));
	if (!(*Types)->TryGetObjectField(GetTypeId(), Visual))
	{
		// Fiziği hazır, modeli henüz seçilmemiş türler listede açıkça durur.
		TArray<FString> Waiting;
		if (Root->TryGetStringArrayField(TEXT("waiting_for_model"), Waiting) && Waiting.Contains(GetTypeId())) return;
		return Problem(TEXT("bu türün modeli yazılmamış"));
	}

	const FString Path = (*Visual)->GetStringField(TEXT("mesh"));
	USkeletalMesh* Asset = LoadObject<USkeletalMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Asset) return Problem(FString::Printf(TEXT("'%s' yok; önce `ecisim.ps1 aktar` çalıştırın"), *Path));
	Mesh->SetSkinnedAssetAndUpdate(Asset);
	Mesh->SetRelativeLocation(ReadVector(**Visual, TEXT("offset_m")) * 100.0);

	const FReferenceSkeleton& Skeleton = Asset->GetRefSkeleton();
	State->RestPose = Skeleton.GetRefBonePose();
	if (!(*Rigs)->TryGetObjectField((*Visual)->GetStringField(TEXT("rig")), Rig)) return Problem(TEXT("'rig' bulunamadı"));
	for (const TSharedPtr<FJsonValue>& Value : (*Rig)->GetArrayField(TEXT("bones")))
	{
		const FJsonObject& Item = *Value->AsObject();
		FSimEntityState::FDriver Driver;
		Driver.BoneName = Item.GetStringField(TEXT("bone"));
		Driver.ReadoutName = Item.GetStringField(TEXT("readout"));
		Driver.Readout = ToCore(Driver.ReadoutName);
		Driver.Bone = Skeleton.FindBoneIndex(*Driver.BoneName);
		Driver.bRotate = Item.HasField(TEXT("rotate"));
		const FVector Axis = ReadVector(Item, Driver.bRotate ? TEXT("rotate") : TEXT("move")).GetSafeNormal();
		Item.TryGetNumberField(TEXT("scale"), Driver.Scale);
		Item.TryGetNumberField(TEXT("bias"), Driver.Bias);
		Item.TryGetNumberField(TEXT("from"), Driver.From);
		Item.TryGetNumberField(TEXT("to"), Driver.To);
		if (Driver.Bone == INDEX_NONE) { Problem(FString::Printf(TEXT("modelde '%s' kemiği yok"), *Driver.BoneName)); continue; }
		if (!State->Current.Find(Driver.Readout)) { Problem(FString::Printf(TEXT("durum paketinde '%s' yok"), *Driver.ReadoutName)); continue; }
		if (Axis.IsZero()) { Problem(FString::Printf(TEXT("'%s' için 'rotate' veya 'move' ekseni gerekli"), *Driver.BoneName)); continue; }

		// Eksen dosyada gövdeye göre yazılır; dönmede kemiğin, kaymada üst kemiğin eksenine çevrilir.
		FQuat Frame = FQuat::Identity;
		for (int32 Bone = Driver.bRotate ? Driver.Bone : Skeleton.GetParentIndex(Driver.Bone); Bone != INDEX_NONE; Bone = Skeleton.GetParentIndex(Bone))
			Frame = State->RestPose[Bone].GetRotation() * Frame;
		Driver.Axis = Frame.UnrotateVector(Axis);
		State->Drivers.Add(MoveTemp(Driver));
	}

	LoadClips(**Visual, **Rig);
	LoadAttachments(**Visual);
	const TSharedPtr<FJsonObject>* CameraJson = nullptr;
	if ((*Visual)->TryGetObjectField(TEXT("camera"), CameraJson))
	{
		Camera.Distance = (*CameraJson)->GetNumberField(TEXT("distance_m")) * 100;
		Camera.Height = (*CameraJson)->GetNumberField(TEXT("height_m")) * 100;
		Camera.Side = (*CameraJson)->GetNumberField(TEXT("side_m")) * 100;
		Camera.Focus = ReadVector(**CameraJson, TEXT("focus_m")) * 100;
		Camera.Eye = ReadVector(**CameraJson, TEXT("eye_m")) * 100;
		(*CameraJson)->TryGetNumberField(TEXT("eye_pitch_deg"), Camera.EyePitch);
	}

	const auto MaterialIndex = [&](const FString& Name)
	{
		const int32 Index = Asset->GetMaterials().IndexOfByPredicate([&](const FSkeletalMaterial& M) { return M.MaterialSlotName.ToString() == Name; });
		if (Index == INDEX_NONE) Problem(FString::Printf(TEXT("modelde '%s' malzemesi yok"), *Name));
		return Index;
	};
	TArray<FString> Hidden;
	(*Visual)->TryGetStringArrayField(TEXT("hidden_materials"), Hidden);
	for (const FString& Name : Hidden)
		if (const int32 Index = MaterialIndex(Name); Index != INDEX_NONE) Mesh->ShowMaterialSection(Index, 0, false, 0);

	const TSharedPtr<FJsonObject>* Mounted = nullptr;
	if ((*Visual)->TryGetObjectField(TEXT("mount_bones"), Mounted))
		for (const auto& Pair : (*Mounted)->Values)
			for (const TSharedPtr<FJsonValue>& Name : Pair.Value->AsArray())
			{
				const int32 Bone = Skeleton.FindBoneIndex(*Name->AsString());
				if (Bone == INDEX_NONE) Problem(FString::Printf(TEXT("modelde '%s' kemiği yok"), *Name->AsString()));
				else State->MountBones.FindOrAdd(FString(Pair.Key)).Add(Bone);
			}
	if ((*Visual)->TryGetObjectField(TEXT("mount_materials"), Mounted))
		for (const auto& Pair : (*Mounted)->Values)
		{
			TArray<int32>& Indices = State->MountMaterials.Add(FString(Pair.Key));
			for (const TSharedPtr<FJsonValue>& Name : Pair.Value->AsArray())
				if (const int32 Index = MaterialIndex(Name->AsString()); Index != INDEX_NONE) Indices.Add(Index);
		}
	UpdateMountedParts();
}

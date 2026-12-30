// ASimEntity'nin görüntü tarafı: model, kemikler, klipler ve bölümler (SimVisual.h) visuals.json'dan kurulur.
#include "Animation/AnimSequence.h"
#include "Components/PoseableMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "SimEntity.h"
#include "SimVisual.h"
#include "SimWorldSubsystem.h"

using namespace SimBridge;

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
	const double Dt = static_cast<double>(State->Current.step - State->Previous.step) * simcore::World::kStep;
	for (FSimEntityState::FDriver& Driver : State->Drivers)
	{
		Driver.Previous = Driver.Current;
		if (const simcore::Readout* Found = State->Current.Find(Driver.Readout))
		{
			const double Value = Driver.From == Driver.To ? Found->value : FMath::Clamp((Found->value - Driver.From) / (Driver.To - Driver.From), 0.0, 1.0);
			Driver.Current = Value * Driver.Scale + Driver.Bias;
			if (Driver.bIntegrate)
			{
				// Yeniden başlatmada adım sayacı geri gidebilir; büyük sıçramalar dönmeye katılmaz.
				const simcore::Readout* Gate = Driver.While.empty() ? nullptr : State->Current.Find(Driver.While);
				const double Wanted = Gate && Gate->value == 0 ? 0 : Driver.Current;
				Driver.Rate += (Wanted - Driver.Rate) * (1 - FMath::Exp(-Dt / 1.5));
				Driver.Current = Driver.Previous + Driver.Rate * FMath::Clamp(Dt, 0.0, 0.1);
				if (Driver.bRotate && FMath::Abs(Driver.Current) > 1000) { Driver.Current -= FMath::Sign(Driver.Current) * UE_TWO_PI * 100; Driver.Previous = Driver.Current; }
			}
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
	const FTransform At = PlaceBody(A, B, Alpha);
	State->Turn = At.GetRotation() * FQuat::Slerp(ToUnreal(A.orientation), ToUnreal(B.orientation), Alpha).Inverse();
	SetActorLocationAndRotation(At.GetLocation(), At.GetRotation());

	if (Mesh->BoneSpaceTransforms.Num() != State->RestPose.Num() || State->RestPose.IsEmpty()) return;
	const auto* Sim = GetWorld()->GetSubsystem<USimWorldSubsystem>();
	const double Sun = Sim->GetSunHeight(), Now = GetWorld()->GetTimeSeconds();
	if (const FSimWorldState& World = *State->World; World.Run && Now >= State->NextAir)
	{
		State->NextAir = Now + 1;
		const simcore::Geodetic Where = World.Run->Where().frame.ToGeodetic(B.position);
		const FSimWeather Air = Sim->GetWeather(Where.latitude, Where.longitude, Where.height);
		State->Wet = FMath::Clamp(Air.Rain / 0.15, 0.0, 1.0);
		State->Snow = Air.SnowCover;
		if (World.Globe.Frame) State->Wind = World.Globe.Frame(Where.latitude, Where.longitude, Where.height).TransformVectorNoScale(Air.Wind) * 100;
		State->Damp = FMath::Clamp(0.7 * Air.Cloud + Air.Rain + Air.Snow + (Air.Visibility < 5000 ? 0.5 : 0), 0.0, 1.0);
	}
	const FSimVisualContext Context{*this, *State, *Mesh, Alpha, GetWorld()->GetDeltaSeconds(), GetWorld()->GetDeltaSeconds() * Sim->GetRate(), FMath::Clamp((2 - Sun) / 8, 0.0, 1.0), State->Ground, State->Wet, State->Snow, State->Damp, State->Wind};
	{
		TRACE_CPUPROFILER_EVENT_SCOPE(SimPose);
		ApplyPose(Alpha);
		for (const TUniquePtr<FSimVisualPart>& Part : State->Parts) Part->Pose(Context, Mesh->BoneSpaceTransforms);
	}
	{
		TRACE_CPUPROFILER_EVENT_SCOPE(SimBones);
		Mesh->MarkRefreshTransformDirty();
		Mesh->RefreshBoneTransforms();
	}
	TRACE_CPUPROFILER_EVENT_SCOPE(SimParts);
	for (const TUniquePtr<FSimVisualPart>& Part : State->Parts) Part->Update(Context);
}

FTransform ASimEntity::PlaceBody(const simcore::State& A, const simcore::State& B, double Alpha)
{
	const FQuat Turned = FQuat::Slerp(ToUnreal(A.orientation), ToUnreal(B.orientation), Alpha);
	const FSimWorldState& World = *State->World;
	simcore::Vec3 At = A.position + (B.position - A.position) * Alpha;
	State->Ground.bKnown = false;
	if (World.Run && World.Globe.Surface)
	{
		// Çizilen zemin ile çekirdeğin 50 m aralıklı arazisi birebir aynı değildir: yere yakınken çizilene oturur, yükseldikçe fark söner.
		const double Ground = World.Run->Where().Ground(At.x, At.y), Above = At.z - Ground;
		if (Above < 80)
		{
			const simcore::Geodetic Where = World.Run->Where().frame.ToGeodetic(At);
			if (const TOptional<FSimGround> Drawn = World.Globe.Surface(Where.latitude, Where.longitude, At.z))
			{
				FSimSurface& G = State->Ground;
				G.Loose = FMath::Lerp(G.Loose, Drawn->bLoose ? 1.0 : 0.0, 1 - FMath::Exp(-4.0 * GetWorld()->GetDeltaSeconds()));
				G.bKnown = true;
				G.bWater = Drawn->bWater;
				G.Normal = Drawn->Normal;
				G.At = World.Globe.Frame(Where.latitude, Where.longitude, Drawn->Height).GetLocation();
				const double Wanted = FMath::Clamp(Drawn->Height - Ground, -15.0, 15.0);
				State->Lift = State->bLifted ? FMath::Lerp(State->Lift, Wanted, 1 - FMath::Exp(-6.0 * GetWorld()->GetDeltaSeconds())) : Wanted;
				State->bLifted = true;
			}
		}
		At.z += State->Lift * (1 - FMath::SmoothStep(10.0, 80.0, Above));
	}
	FTransform Placed = World.Place(At, {});
	Placed.SetRotation(Placed.GetRotation() * Turned);
	return Placed;
}

void ASimEntity::ApplyPose(double Alpha)
{
	TArray<FTransform>& Pose = Mesh->BoneSpaceTransforms;
	for (const FSimEntityState::FDriver& Driver : State->Drivers) Pose[Driver.Bone] = State->RestPose[Driver.Bone];
	for (const FSimEntityState::FClip& Clip : State->Clips)
		for (const int32 Bone : Clip.Bones) Pose[Bone] = State->RestPose[Bone];
	for (const FSimEntityState::FClip& Clip : State->Clips)
	{
		const double Time = FMath::Lerp(Clip.Previous, Clip.Current, Alpha);
		for (int32 I = 0; I < Clip.Bones.Num(); ++I)
		{
			const TArray<FTransform>& Samples = Clip.Samples[I];
			const double At = Time * (Samples.Num() - 1);
			const int32 First = FMath::Clamp(FMath::FloorToInt32(At), 0, Samples.Num() - 2);
			FTransform Move;
			Move.Blend(Samples[First], Samples[First + 1], static_cast<float>(At - First));
			FTransform& Bone = Pose[Clip.Bones[I]];
			Bone = Clip.bOnTop ? Bone * Move : Move;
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
	for (int32 I = 0; I < State->ExtraBodies.Num() && I < static_cast<int32>(State->Current.bodies.size()); ++I)
	{
		// Ek gövde dünyada kendi yerindedir; modelde ana gövdenin kemiğine bağlı olduğundan ona göre yazılır.
		const simcore::BodyPose& B = State->Current.bodies[I];
		const simcore::BodyPose& A = I < static_cast<int32>(State->Previous.bodies.size()) ? State->Previous.bodies[I] : B;
		const FTransform World = PlaceBody(A.state, B.state, Alpha);
		Pose[State->ExtraBodies[I].Bone] = State->ExtraBodies[I].FromBody * World.GetRelativeTransform(Mesh->GetComponentTransform()) * State->RestPose[0].Inverse();
	}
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
	// Türü iki dosyadan hangisi yazıyorsa onu okur: elle kurulanlar visuals.json'da, üretilenler visuals_kutuphane.json'dadır.
	TSharedPtr<FJsonObject> ReadVisuals(const FString& Type)
	{
		TSharedPtr<FJsonObject> First;
		for (const TCHAR* Name : {TEXT("Data/visuals.json"), TEXT("Data/visuals_kutuphane.json")})
		{
			FString Text;
			TSharedPtr<FJsonObject> Root;
			const TSharedPtr<FJsonObject>* Types = nullptr;
			if (!FFileHelper::LoadFileToString(Text, *(FPaths::ProjectDir() / Name)) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root)) return nullptr;
			if (!First) First = Root;
			if (Root->TryGetObjectField(TEXT("types"), Types) && (*Types)->HasField(Type)) return Root;
		}
		return First;
	}
}

bool ASimEntity::HasModel() const { return Mesh->GetSkinnedAsset() != nullptr; }

void ASimEntity::Keep(UObject* Object) { Kept.Add(Object); }

FVector ASimEntity::GetVelocity() const { return State ? State->Turn.RotateVector(ToUnreal(State->Current.state.velocity)) : FVector::ZeroVector; }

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

		// Duruşu ortada olan klip (amortisör), aynı kemiği oynatan önceki klibin (iniş takımı) üstüne yalnız kendi hareketini ekler.
		double RestAt = 0;
		Clip.bOnTop = Item.TryGetNumberField(TEXT("rest_at"), RestAt);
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
				const FTransform Sample = At(I / (SampleCount - 1.0)) * ToModel;
				Samples.Add(Clip.bOnTop ? State->RestPose[Bone].Inverse() * Sample : Sample);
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

const FSimHeatBody* ASimEntity::GetHeat() const
{
	return State ? State->Heat : nullptr;
}

void ASimEntity::LoadVisual()
{
	const auto Problem = [this](const FString& Text) { VisualProblem(Text); };

	// Kullanıcının türettiği türün kendi görünümü yoksa türediği türünki kullanılır.
	const std::vector<std::string>& Lineage = State->Entity().GetDefinition().Lineage();
	FString Type = GetTypeId();
	TSharedPtr<FJsonObject> Root = ReadVisuals(Type);
	for (int32 I = static_cast<int32>(Lineage.size()) - 1; I >= 0; --I)
	{
		const TSharedPtr<FJsonObject> Found = ReadVisuals(ToUnreal(Lineage[I]));
		const TSharedPtr<FJsonObject>* Listed = nullptr;
		if (!Found || !Found->TryGetObjectField(TEXT("types"), Listed) || !(*Listed)->HasField(ToUnreal(Lineage[I]))) continue;
		Type = ToUnreal(Lineage[I]);
		Root = Found;
		break;
	}
	const TSharedPtr<FJsonObject>*Types = nullptr, *Rigs = nullptr, *Visual = nullptr, *Rig = nullptr;
	if (!Root || !Root->TryGetObjectField(TEXT("types"), Types) || !Root->TryGetObjectField(TEXT("rigs"), Rigs))
		return Problem(TEXT("dosya okunamadı"));
	if (!(*Types)->TryGetObjectField(Type, Visual))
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
	Mesh->SetRelativeLocation(SimJson::Vector(**Visual, TEXT("offset_m")) * 100.0);
	Mesh->SetRelativeRotation(FRotator(0, SimJson::Number(**Visual, TEXT("yaw_deg")), 0));
	Mesh->SetRelativeScale3D(FVector(SimJson::Number(**Visual, TEXT("scale"), 1)));

	const FReferenceSkeleton& Skeleton = Asset->GetRefSkeleton();
	State->RestPose = Skeleton.GetRefBonePose();
	const TSharedPtr<FJsonObject>* Offsets = nullptr;
	if ((*Visual)->TryGetObjectField(TEXT("bone_offsets_m"), Offsets))
		for (const auto& Pair : (*Offsets)->Values)
		{
			const FString Name(Pair.Key);
			const int32 Bone = Skeleton.FindBoneIndex(*Name);
			if (Bone == INDEX_NONE) { Problem(FString::Printf(TEXT("modelde '%s' kemiği yok"), *Name)); continue; }
			FQuat Up = FQuat::Identity;  // kayma dosyada model ekseninde yazılır
			for (int32 I = Skeleton.GetParentIndex(Bone); I != INDEX_NONE; I = Skeleton.GetParentIndex(I)) Up = State->RestPose[I].GetRotation() * Up;
			State->RestPose[Bone].AddToTranslation(Up.UnrotateVector(SimJson::Vector(**Offsets, *Name) * 100));
			Mesh->BoneSpaceTransforms[Bone] = State->RestPose[Bone];
		}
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
		const FVector Axis = SimJson::Vector(Item, Driver.bRotate ? TEXT("rotate") : TEXT("move")).GetSafeNormal();
		Item.TryGetNumberField(TEXT("scale"), Driver.Scale);
		Item.TryGetNumberField(TEXT("bias"), Driver.Bias);
		Item.TryGetNumberField(TEXT("from"), Driver.From);
		Item.TryGetNumberField(TEXT("to"), Driver.To);
		Driver.bIntegrate = SimJson::Flag(Item, TEXT("integrate"));
		Driver.While = ToCore(SimJson::Text(Item, TEXT("while")));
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

	SimJson::Each(**Rig, TEXT("bodies"), [&](const FJsonObject& Item)
	{
		const FString Name = SimJson::Text(Item, TEXT("bone"));
		const int32 Bone = Skeleton.FindBoneIndex(*Name);
		if (Bone == INDEX_NONE || Skeleton.GetParentIndex(Bone) != 0) return Problem(FString::Printf(TEXT("'%s' kök kemiğe bağlı bir kemik değil"), *Name));
		if (State->ExtraBodies.Num() >= static_cast<int32>(State->Current.bodies.size())) return Problem(TEXT("pakette bu kadar ek gövde yok"));
		State->ExtraBodies.Add({Bone, State->RestPose[Bone] * State->RestPose[0] * FTransform(-SimJson::Vector(Item, TEXT("origin_m")) * 100)});
		Mesh->SetBoundsScale(3);  // ek gövde ana gövdeden uzaklaşabilir
	});
	LoadClips(**Visual, **Rig);
	const TSharedPtr<FJsonObject>* CameraJson = nullptr;
	if ((*Visual)->TryGetObjectField(TEXT("camera"), CameraJson))
	{
		Camera.Distance = (*CameraJson)->GetNumberField(TEXT("distance_m")) * 100;
		Camera.Height = (*CameraJson)->GetNumberField(TEXT("height_m")) * 100;
		Camera.Side = (*CameraJson)->GetNumberField(TEXT("side_m")) * 100;
		Camera.Focus = SimJson::Vector(**CameraJson, TEXT("focus_m")) * 100;
		Camera.Eye = SimJson::Vector(**CameraJson, TEXT("eye_m")) * 100;
		(*CameraJson)->TryGetNumberField(TEXT("eye_pitch_deg"), Camera.EyePitch);
		(*CameraJson)->TryGetNumberField(TEXT("eye_fov_deg"), Camera.EyeFov);
	}

	const FSimVisualLoader Loader{*this, *State, *Mesh, **Visual, **Rig, Problem};
	for (const FString& Name : SimJson::Names(**Visual, TEXT("hidden_materials")))
		if (const int32 Index = Loader.MaterialSlot(Name); Index != INDEX_NONE) Mesh->ShowMaterialSection(Index, 0, false, 0);

	for (const FString& Name : SimJson::Names(**Visual, TEXT("hidden_bones")))
	{
		const int32 Bone = Skeleton.FindBoneIndex(*Name);
		if (Bone == INDEX_NONE) Problem(FString::Printf(TEXT("modelde '%s' kemiği yok"), *Name));
		else
		{
			State->RestPose[Bone].SetScale3D(FVector(UE_KINDA_SMALL_NUMBER));
			Mesh->BoneSpaceTransforms[Bone] = State->RestPose[Bone];
		}
	}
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
				if (const int32 Index = Loader.MaterialSlot(Name->AsString()); Index != INDEX_NONE) Indices.Add(Index);
		}
	UpdateMountedParts();
	for (const auto Make : {&MakeSimParts, &MakeSimLamps, &MakeSimDisplays, &MakeSimMirrors, &MakeSimBurners, &MakeSimEffects, &MakeSimWash, &MakeSimVapors, &MakeSimBlurs, &MakeSimTracks, &MakeSimDecoys, &MakeSimHeat, &MakeSimPerson, &MakeSimCrew})
		if (TUniquePtr<FSimVisualPart> Part = Make(Loader)) State->Parts.Add(MoveTemp(Part));
}

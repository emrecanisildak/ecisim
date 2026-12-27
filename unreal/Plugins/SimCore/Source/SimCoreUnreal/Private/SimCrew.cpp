// Araçta oturanlar: çekirdekte dolu olan koltukta bir kişi görünür. Elleri direksiyonu veya lövyeyi, ayakları pedalları izler
// (Design.md 14.6). Kişinin modeli visuals.json'daki kendi türünden alınır.
#include "Camera/PlayerCameraManager.h"
#include "Components/PoseableMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "SimHuman.h"
#include "SimVisual.h"

namespace
{
	class FSimCrew final : public FSimVisualPart
	{
	public:
		explicit FSimCrew(const FSimVisualLoader& Loader)
		{
			Loader.Each(TEXT("crew"), [&](const FJsonObject& Item)
			{
				// İskelet koltuğu ve elleri, tür o koltukta kimin oturduğunu yazar.
				const FString SeatName = SimJson::Text(Item, TEXT("seat"));
				const TSharedPtr<FJsonObject>* Chosen = nullptr;
				const FString Path = SimJson::Text(Item, TEXT("mesh"), Loader.Visual.TryGetObjectField(TEXT("crew_mesh"), Chosen) ? *SimJson::Text(**Chosen, *SeatName) : TEXT(""));
				auto* Asset = LoadObject<USkeletalMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
				if (!Asset) return Loader.Problem(FString::Printf(TEXT("'%s' yok; önce `ecisim.ps1 aktar` çalıştırın"), *Path));
				auto Model = FSimHumanModel::Get(*Asset);
				const FString Name = SimJson::Text(Item, TEXT("clip"));
				const FSimHumanClip* Clip = Model->Clip(Name);
				if (!Clip) return Loader.Problem(FString::Printf(TEXT("'%s' klibi yok"), *Name));

				TUniquePtr<FSitter> S = MakeUnique<FSitter>(Model);
				S->Clip = Clip;
				S->Seat = SimBridge::ToCore(SeatName);
				S->Clock = FMath::FRandRange(0.0, 20.0);
				S->Recline = SimJson::Number(Item, TEXT("recline_deg"));
				// Parmaklar tutan bir elin klibinden alınır, gövde oturma klibinden.
				if (const FString Grip = SimJson::Text(Item, TEXT("grip_clip")); !Grip.IsEmpty())
				{
					S->Grip = Model->Clip(Grip);
					if (!S->Grip) Loader.Problem(FString::Printf(TEXT("'%s' klibi yok"), *Grip));
					const int32 Hands[] = {Model->Bone(TEXT("L Hand")), Model->Bone(TEXT("R Hand"))};
					for (const int32 Up : Model->Parents) S->Fingers.Add(Up != INDEX_NONE && (Up == Hands[0] || Up == Hands[1] || S->Fingers[Up]));
				}
				const TSharedPtr<FJsonObject>* Look = nullptr;
				if (Item.TryGetObjectField(TEXT("look"), Look))
				{
					S->Look = Loader.Signal(**Look);
					S->LookScale = SimJson::Number(**Look, TEXT("scale"), 1);
				}
				const double Scale = SimJson::Number(Item, TEXT("scale"), 1);
				for (const FString& Slot : SimJson::Names(Item, TEXT("head_gear")))
					if (const int32 Index = Asset->GetMaterials().IndexOfByPredicate([&](const FSkeletalMaterial& M) { return M.MaterialSlotName == *Slot; }); Index != INDEX_NONE) S->HeadGear.Add(Index);
				S->Mesh = NewObject<UPoseableMeshComponent>(&Loader.Owner);
				S->Mesh->SetSkinnedAssetAndUpdate(Asset);
				S->Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				S->Mesh->SetVisibility(false);
				// Kişinin kalça kemiği verilen yere oturur, yüzü aracın önüne bakar.
				S->Out.Set(*Clip, 0);
				const FQuat Facing = FRotator(0, SimJson::Number(Item, TEXT("yaw_deg")) - 90, 0).Quaternion();
				const FVector Hip = S->Out.InModel(Model->Bone(TEXT("Pelvis"))).GetTranslation();
				Loader.Place(*S->Mesh, SimJson::Text(Item, TEXT("bone")), FTransform(Facing, SimJson::Vector(Item, TEXT("at_m")) * 100 - Facing.RotateVector(Hip) * Scale, FVector(Scale)));

				SimJson::Each(Item, TEXT("reach"), [&](const FJsonObject& Reach)
				{
					FLimb Limb;
					const FString Which = SimJson::Text(Reach, TEXT("limb"));  // sag_el, sol_el, sag_ayak, sol_ayak
					const TCHAR* Side = Which.StartsWith(TEXT("sol")) ? TEXT("L") : TEXT("R");
					Limb.bLeft = *Side == TEXT('L');
					Limb.bHand = Which.EndsWith(TEXT("el"));
					const auto Bone = [&](const TCHAR* Part) { return Model->Bone(*FString::Printf(TEXT("%s %s"), Side, Part)); };
					Limb.Upper = Bone(Limb.bHand ? TEXT("UpperArm") : TEXT("Thigh"));
					Limb.Lower = Bone(Limb.bHand ? TEXT("Forearm") : TEXT("Calf"));
					Limb.End = Bone(Limb.bHand ? TEXT("Hand") : TEXT("Foot"));
					if (Limb.Upper == INDEX_NONE || Limb.Lower == INDEX_NONE || Limb.End == INDEX_NONE) return Loader.Problem(FString::Printf(TEXT("'%s' kemikleri yok"), *Which));
					Limb.Fingers = SimJson::Vector(Reach, TEXT("fingers"));
					Limb.Palm = SimJson::Vector(Reach, TEXT("palm"));
					if (Limb.bHand)
					{
						// Elin kendi eksenleri: parmakların yönü ve avucun baktığı yön.
						FSimHumanPose Rest(*Model);
						const auto At = [&](const TCHAR* Part) { return Rest.InModel(Bone(Part)).GetTranslation(); };
						const FTransform Hand = Rest.InModel(Limb.End);
						const FVector Along = (At(TEXT("Finger2")) - Hand.GetTranslation()).GetSafeNormal();
						const FVector Across = At(TEXT("Finger1")) - At(TEXT("Finger4"));  // serçeden işarete
						const FVector Down = (Limb.bLeft ? Across ^ Along : Along ^ Across).GetSafeNormal();
						Limb.HandAxes = Hand.GetRotation().Inverse() * FRotationMatrix::MakeFromXZ(Along, Down).ToQuat();
					}
					// Tutulan yer kendi parçasının ucundadır; direksiyon dönünce el de döner.
					SimJson::Each(Reach, TEXT("moves"), [&](const FJsonObject& Move)
					{
						FMove& M = Limb.Moves.AddDefaulted_GetRef();
						M.Signal = Loader.Signal(Move);
						M.bRotate = Move.HasField(TEXT("rotate"));
						M.Axis = SimJson::Vector(Move, M.bRotate ? TEXT("rotate") : TEXT("move")).GetSafeNormal();
						M.Scale = SimJson::Number(Move, TEXT("scale"), 1) * (M.bRotate ? 1 : 100);
						M.Limit = SimJson::Number(Move, TEXT("limit"), 1e9) * (M.bRotate ? 1 : 100);
						M.bShare = Move.HasField(TEXT("from"));
					});
					Limb.Pivot = SimJson::Vector(Reach, TEXT("pivot_m")) * 100;
					Limb.Grip = SimJson::Vector(Reach, TEXT("at_m")) * 100;
					Limb.Pole = SimJson::Vector(Reach, TEXT("pole"), Limb.bHand ? FVector(-0.4, Limb.bLeft ? -0.8 : 0.8, -1) : FVector(0.5, 0, 1));
					S->Limbs.Add(MoveTemp(Limb));
				});
				Sitters.Add(MoveTemp(S));
			});
		}
		bool IsEmpty() const { return Sitters.IsEmpty(); }

		virtual void Update(const FSimVisualContext& Context) override
		{
			const APlayerController* Player = Context.Owner.GetWorld()->GetFirstPlayerController();
			const FVector Camera = Player && Player->PlayerCameraManager ? Player->PlayerCameraManager->GetCameraLocation() : FVector(1e9);
			for (const TUniquePtr<FSitter>& Each : Sitters)
			{
				FSitter& S = *Each;
				const simcore::SeatInfo* Seat = Context.State.Entity().FindSeat(S.Seat);
				const bool bSeated = Seat && Seat->occupied;
				if (S.Mesh->IsVisible() != bSeated) S.Mesh->SetVisibility(bSeated);
				// Uzaktaki kişinin yalnızca ilk duruşu çizilir.
				if (!bSeated || (S.bPosed && FVector::DistSquared(Camera, S.Mesh->GetComponentLocation()) > FMath::Square(6000.0))) continue;
				S.bPosed = true;
				S.Clock += Context.Dt;

				const FSimHumanModel& Model = *S.Model;
				S.Out.Set(*S.Clip, S.Clock / S.Clip->Seconds);
				if (S.Grip)
				{
					S.Hold.Set(*S.Grip, 0);
					S.Out.Blend(S.Hold, 1, &S.Fingers);
				}
				if (S.Recline != 0) S.Out.Turn(Model.Bone(TEXT("Pelvis")), FQuat(FVector::XAxisVector, FMath::DegreesToRadians(S.Recline)));
				const double Look = S.Look.IsSet() ? S.Look.Raw(Context.State) * S.LookScale : 0;
				S.Looking += (FMath::Clamp(Look, -1.2, 1.2) - S.Looking) * (1 - FMath::Exp(-Context.Dt / 0.25));
				S.Out.Turn(Model.Bone(TEXT("Neck")), FQuat(FVector::ZAxisVector, S.Looking * 0.4) * FQuat(FVector::XAxisVector, FMath::DegreesToRadians(-S.Recline * 0.5)));
				S.Out.Turn(Model.Bone(TEXT("Head")), FQuat(FVector::ZAxisVector, S.Looking * 0.6) * FQuat(FVector::XAxisVector, FMath::DegreesToRadians(-S.Recline * 0.5)));

				const FTransform ToPerson = S.Mesh->GetRelativeTransform().Inverse();  // araç modelinin ekseninden kişininkine
				for (const FLimb& Limb : S.Limbs)
				{
					FQuat Turn = FQuat::Identity;
					FVector Shift = FVector::ZeroVector;
					for (const FMove& M : Limb.Moves)
					{
						const double Value = FMath::Clamp((M.bShare ? M.Signal.Share(Context.State) : M.Signal.Raw(Context.State)) * M.Scale, -M.Limit, M.Limit);
						if (M.bRotate) Turn = FQuat(M.Axis, Value) * Turn;
						else Shift += M.Axis * Value;
					}
					const FVector Reached = Limb.Pivot + Turn.RotateVector(Limb.Grip - Limb.Pivot) + Shift;
					const FVector Goal = ToPerson.TransformPosition(Reached);
					if (Limb.bHand)
					{
						// Kol yetmiyorsa omuz da hedefe doğru uzanır.
						const int32 Clavicle = Model.Parents[Limb.Upper];
						const FVector Root = S.Out.InModel(Clavicle).GetTranslation(), Shoulder = S.Out.InModel(Limb.Upper).GetTranslation(), Elbow = S.Out.InModel(Limb.Lower).GetTranslation();
						const double Missing = FVector::Dist(Shoulder, Goal) - FVector::Dist(Shoulder, Elbow) - FVector::Dist(Elbow, S.Out.InModel(Limb.End).GetTranslation());
						if (Missing > 0)
						{
							FVector Axis;
							float Angle = 0;
							FQuat::FindBetweenVectors(Shoulder - Root, Goal - Root).ToAxisAndAngle(Axis, Angle);
							S.Out.Turn(Clavicle, FQuat(Axis, FMath::Min(static_cast<double>(Angle), FMath::Min(0.5, Missing / 14))));
						}
					}
					S.Out.Reach(Limb.Upper, Limb.Lower, Limb.End, Goal, ToPerson.TransformVectorNoScale(Limb.Pole));
					if (Limb.bHand && !Limb.Fingers.IsZero())
					{
						const FQuat Wanted = FRotationMatrix::MakeFromXZ(ToPerson.TransformVectorNoScale(Turn.RotateVector(Limb.Fingers)), ToPerson.TransformVectorNoScale(Turn.RotateVector(Limb.Palm))).ToQuat();
						S.Out.SetRotationInModel(Limb.End, Wanted * Limb.HandAxes.Inverse());
					}
				}
				// Göz kişinin kendi başındayken baş çizilmez, yoksa kask kamerayı kapatır.
				const int32 Head = Model.Bone(TEXT("Head"));
				const bool bInside = FVector::DistSquared(Camera, S.Mesh->GetComponentTransform().TransformPosition(S.Out.InModel(Head).GetTranslation())) < FMath::Square(32.0);
				if (Head != INDEX_NONE) S.Out.Bones[Head].SetScale3D(bInside ? FVector(UE_KINDA_SMALL_NUMBER) : FVector::OneVector);
				if (bInside != S.bInside)
				{
					S.bInside = bInside;
					for (const int32 Slot : S.HeadGear) S.Mesh->ShowMaterialSection(Slot, INDEX_NONE, !bInside, 0);
				}
				S.Mesh->BoneSpaceTransforms = S.Out.Bones;
				S.Mesh->MarkRefreshTransformDirty();
				S.Mesh->RefreshBoneTransforms();
			}
		}

	private:
		struct FMove
		{
			FSimSignal Signal;
			FVector Axis = FVector::ZAxisVector;
			double Scale = 1, Limit = 1e9;
			bool bRotate = true, bShare = false;
		};
		struct FLimb
		{
			bool bLeft = false, bHand = true;
			int32 Upper = INDEX_NONE, Lower = INDEX_NONE, End = INDEX_NONE;
			FVector Grip = FVector::ZeroVector, Pivot = FVector::ZeroVector, Pole = FVector::ZeroVector;  // araç modelinin ekseninde
			FVector Fingers = FVector::ZeroVector, Palm = FVector::ZeroVector;
			FQuat HandAxes = FQuat::Identity;
			TArray<FMove> Moves;
		};
		struct FSitter
		{
			explicit FSitter(const TSharedPtr<FSimHumanModel>& InModel) : Model(InModel), Out(*InModel), Hold(*InModel) {}
			TSharedPtr<FSimHumanModel> Model;
			FSimHumanPose Out, Hold;
			const FSimHumanClip *Clip = nullptr, *Grip = nullptr;
			TArray<bool> Fingers;
			std::string Seat;
			UPoseableMeshComponent* Mesh = nullptr;
			TArray<FLimb> Limbs;
			FSimSignal Look;
			double LookScale = 1, Looking = 0, Recline = 0, Clock = 0;
			TArray<int32> HeadGear;  // başla birlikte gizlenen malzemeler
			bool bPosed = false, bInside = false;
		};
		TArray<TUniquePtr<FSitter>> Sitters;
	};
}

TUniquePtr<FSimVisualPart> MakeSimCrew(const FSimVisualLoader& Loader)
{
	auto Crew = MakeUnique<FSimCrew>(Loader);
	if (Crew->IsEmpty()) return nullptr;
	return Crew;
}

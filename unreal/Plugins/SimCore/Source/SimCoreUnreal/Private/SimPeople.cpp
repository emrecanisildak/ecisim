// Kişilerin canlandırılması (Design.md 13.9 ve 14.6). Yalnızca durum paketi okunur: adım evresi gidilen yoldan,
// duruş geçişi posture_progress'ten, işaret kendi saatinden gelir; ayak bu yüzden yerde kaymaz.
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
	/** Değeri hedefe verilen sürede yumuşakça götürür. */
	void Ease(double& Value, double Target, double Dt, double Seconds) { Value += (Target - Value) * (1 - FMath::Exp(-Dt / Seconds)); }

	class FSimPerson final : public FSimVisualPart
	{
	public:
		explicit FSimPerson(const FSimVisualLoader& Loader)
			: Model(FSimHumanModel::Get(*CastChecked<USkeletalMesh>(Loader.Mesh.GetSkinnedAsset()))), Base(*Model), Move(*Model), Other(*Model), Out(*Model)
		{
			// Türün yazdığı duruş, iskelettekinin yerine geçer (tüfek taşıyan asker).
			for (const FJsonObject* From : {&Loader.Rig, &Loader.Visual})
			{
				const TSharedPtr<FJsonObject>*Person = nullptr, *List = nullptr;
				if (!From->TryGetObjectField(TEXT("person"), Person)) continue;
				if ((*Person)->TryGetObjectField(TEXT("postures"), List))
					for (const auto& Pair : (*List)->Values) Postures.Add(FString(Pair.Key), ReadPosture(Loader, *Pair.Value->AsObject()));
				if ((*Person)->TryGetObjectField(TEXT("gestures"), List))
					for (const auto& Pair : (*List)->Values) Gestures.Add(FString(Pair.Key), Clip(Loader, Pair.Value->AsString()));
				const auto Still = [&](const TCHAR* Name, FStill& Into)
				{
					const TSharedPtr<FJsonObject>* Item = nullptr;
					if (!(*Person)->TryGetObjectField(Name, Item)) return;
					Into = {Clip(Loader, SimJson::Text(**Item, TEXT("clip"))), SimJson::Number(**Item, TEXT("at")), SimJson::Number(**Item, TEXT("rise_m"), 0.6)};
				};
				Still(TEXT("seated"), Seated);
				Still(TEXT("ladder"), Ladder);
				Still(TEXT("airborne"), Airborne);
				Still(TEXT("vault"), Vault);
				LeanPerKg = SimJson::Number(**Person, TEXT("lean_deg_per_kg"), LeanPerKg);
			}
			Pelvis = Model->Bone(TEXT("Pelvis"));
			Spine = Model->Bone(TEXT("Spine"));
			Chest = Model->Bone(TEXT("Spine2"));
			Neck = Model->Bone(TEXT("Neck"));
			Head = Model->Bone(TEXT("Head"));
			if (Pelvis == INDEX_NONE || Spine == INDEX_NONE || Chest == INDEX_NONE || Neck == INDEX_NONE || Head == INDEX_NONE)
			{
				Loader.Problem(TEXT("kişi iskeleti beklenen kemikleri taşımıyor"));
				Postures.Reset();
				return;
			}
			for (int32 I = 0; I < Model->Parents.Num(); ++I) Upper.Add(I == Spine || (Model->Parents[I] != INDEX_NONE && Upper[Model->Parents[I]]));
			// Kişiler aynı anda nefes almasın.
			Clock = FMath::FRandRange(0.0, 20.0);
		}
		bool IsEmpty() const { return Postures.IsEmpty(); }

		virtual void Pose(const FSimVisualContext& Context, TArray<FTransform>& Bones) override
		{
			const simcore::StatePacket &A = Context.State.Previous, &B = Context.State.Current;
			const auto Value = [&](const char* Name, double Default = 0)
			{
				const simcore::Readout *New = B.Find(Name), *Old = A.Find(Name);
				if (!New) return Default;
				return Old ? FMath::Lerp(Old->value, New->value, Context.Alpha) : New->value;
			};
			const auto Text = [&](const char* Name) { const simcore::Readout* Found = B.Find(Name); return Found ? SimBridge::ToUnreal(Found->text) : FString(); };
			Clock += Context.Dt;

			// Gövdeye göre hız: geri giderken adımlar ters döner, yana giderken kalça yöne çevrilir.
			const FVector Velocity = Context.Owner.GetActorRotation().UnrotateVector(SimBridge::ToUnreal(B.state.velocity)) / 100;
			const double Speed = Velocity.Size2D(), Turn = Value("turn_rate"), Distance = Value("distance");
			double Way = Speed > 0.15 ? FMath::Atan2(Velocity.Y, Velocity.X) : 0, Sign = 1;
			if (FMath::Abs(Way) > FMath::DegreesToRadians(100.0)) { Way -= FMath::Sign(Way) * UE_PI; Sign = -1; }
			Ease(Heading, FMath::Clamp(Way, -1.05, 1.05), Context.Dt, 0.12);
			double Gone = Distance - LastDistance;
			if (Gone < 0 || Gone > 2) Gone = 0;
			LastDistance = Distance;
			// Yerinde dönerken ayaklar küçük bir çember üzerinde adımlar.
			const double Pivot = FMath::Abs(FMath::DegreesToRadians(Turn)) * 0.22;
			const double Pace = FMath::Max(Speed, Pivot);
			Ease(Shown, Pace, Context.Dt, 0.08);
			Gone = FMath::Max(Gone, Pivot * Context.Dt);

			const double Progress = Value("posture_progress", 1);
			const FPosture *From = Postures.Find(Text("posture_from")), *To = Postures.Find(Text("posture_to"));
			if (!From) From = To;
			if (!From) return;
			double Stride = Step(*From, Out);
			if (To && To != From && Progress > 0)
			{
				const double Smooth = FMath::SmoothStep(0.0, 1.0, Progress);
				const double Next = Step(*To, Base);
				Out.Blend(Base, Smooth);
				Stride = FMath::Lerp(Stride, Next, Smooth);
			}
			Phase = FMath::Frac(Phase + Sign * Gone / FMath::Max(Stride, 0.2) + 1);

			if (FMath::Abs(Heading) > 0.01)
			{
				Out.Turn(Pelvis, FQuat(FVector::ZAxisVector, Heading));
				Out.Turn(Spine, FQuat(FVector::ZAxisVector, -Heading));
			}
			// Yük gövdeyi öne eğer; koşarken dönüşte içe yatılır.
			const double Upright = Progress >= 1 && From->bUpright ? 1 : 0;
			Ease(Lean, Upright * FMath::Min(Value("load_kg") * LeanPerKg, 14.0), Context.Dt, 0.3);
			Ease(Bank, Upright * FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan(Speed * FMath::DegreesToRadians(Turn) / 9.81)), -18.0, 18.0), Context.Dt, 0.15);
			Out.Turn(Spine, Forward(Lean));
			Out.Turn(Neck, Forward(-0.7 * Lean));

			Overlay(Vault, Value("vault"), FMath::Sin(UE_PI * FMath::Clamp(Value("vault"), 0.0, 1.0)), Vaulting, Context.Dt);
			Overlay(Airborne, Airborne.At, Value("airborne") > 0.5 ? 0.75 : 0, Flying, Context.Dt);
			const double Along = Value("ladder", -1);
			Overlay(Ladder, Along / FMath::Max(Ladder.Rise, 0.1), Along >= 0 ? 1 : 0, Climbing, Context.Dt);
			Overlay(Seated, Seated.Clip ? Clock / Seated.Clip->Seconds : 0, Value("seated") > 0.5 ? 1 : 0, Sitting, Context.Dt);

			// İşaret kollarda ve gövdede görünür, bacaklar yürümeyi sürdürür.
			const FString Name = Text("gesture");
			const double Done = Value("gesture");
			if (const FSimHumanClip* const* Found = Name.IsEmpty() ? nullptr : Gestures.Find(Name)) Gesture = *Found;
			if (!Name.IsEmpty()) GestureAt = Done;
			Ease(Gesturing, !Name.IsEmpty() && Done > 0 && Done < 0.9 ? 1 : 0, Context.Dt, 0.12);
			if (Gesture && Gesturing > 0.01)
			{
				Other.Set(*Gesture, FMath::Clamp(GestureAt, 0.0, 0.999));
				Out.Blend(Other, Gesturing, &Upper);
			}

			// Bakış göğüs, boyun ve başa paylaştırılır. Sağa bakış artıdır.
			const double Yaw = FMath::DegreesToRadians(Value("look_yaw")), Pitch = Value("look_pitch");
			const TPair<int32, double> Shares[] = {{Chest, 0.15}, {Neck, 0.35}, {Head, 0.5}};
			for (const auto& [Bone, Share] : Shares) Out.Turn(Bone, FQuat(FVector::ZAxisVector, Yaw * Share) * Forward(-Pitch * Share));

			if (FMath::Abs(Bank) > 0.05) Out.Bones[0] = Out.Bones[0] * FTransform(FQuat(FVector::YAxisVector, FMath::DegreesToRadians(-Bank)));
			// Göz kişinin kendi başındayken baş çizilmez.
			const APlayerController* Player = Context.Owner.GetWorld()->GetFirstPlayerController();
			const bool bInside = Player && Player->PlayerCameraManager && FVector::DistSquared(Player->PlayerCameraManager->GetCameraLocation(), Context.Mesh.GetComponentTransform().TransformPosition(Out.InModel(Head).GetTranslation())) < FMath::Square(32.0);
			for (int32 I = 0; I < Bones.Num(); ++I) Bones[I] = FTransform(Out.Bones[I].GetRotation(), Out.Bones[I].GetTranslation(), I == Head && bInside ? FVector(UE_KINDA_SMALL_NUMBER) : Context.State.RestPose[I].GetScale3D());
		}

	private:
		struct FGait { const FSimHumanClip* Clip = nullptr; double Speed = 1, Stride = 1; };
		struct FPosture { const FSimHumanClip* Idle = nullptr; double IdleAt = -1; bool bUpright = false; TArray<FGait> Gaits; };
		struct FStill { const FSimHumanClip* Clip = nullptr; double At = 0, Rise = 0.6; };

		static FQuat Forward(double Degrees) { return FQuat(FVector::XAxisVector, FMath::DegreesToRadians(-Degrees)); }

		const FSimHumanClip* Clip(const FSimVisualLoader& Loader, const FString& Name)
		{
			const FSimHumanClip* Found = Model->Clip(Name);
			if (!Found) Loader.Problem(FString::Printf(TEXT("'%s' klibi yok"), *Name));
			return Found;
		}

		FPosture ReadPosture(const FSimVisualLoader& Loader, const FJsonObject& Item)
		{
			FPosture Posture;
			Posture.Idle = Clip(Loader, SimJson::Text(Item, TEXT("idle")));
			Posture.IdleAt = SimJson::Number(Item, TEXT("idle_at"), -1);  // yazılmışsa klibin o anında durulur
			Posture.bUpright = SimJson::Flag(Item, TEXT("upright"));
			SimJson::Each(Item, TEXT("gaits"), [&](const FJsonObject& Gait)
			{
				if (const FSimHumanClip* Found = Clip(Loader, SimJson::Text(Gait, TEXT("clip"))))
					Posture.Gaits.Add({Found, SimJson::Number(Gait, TEXT("speed_mps"), 1), SimJson::Number(Gait, TEXT("stride_m"), 1)});
			});
			return Posture;
		}

		/** Durma ile yürüyüşleri o anki hıza göre karıştırır; bir turda gidilen yolu (m) döndürür. */
		double Step(const FPosture& Posture, FSimHumanPose& Into)
		{
			if (Posture.Idle) Into.Set(*Posture.Idle, Posture.IdleAt >= 0 ? Posture.IdleAt : Clock / Posture.Idle->Seconds);
			if (Posture.Gaits.IsEmpty() || Shown < 0.02) return 1;
			int32 First = 0;
			while (First + 1 < Posture.Gaits.Num() && Shown > Posture.Gaits[First + 1].Speed) ++First;
			const FGait& Slow = Posture.Gaits[First];
			Move.Set(*Slow.Clip, Phase + Slow.Clip->LeftForward);
			double Stride = Slow.Stride;
			if (First + 1 < Posture.Gaits.Num() && Shown > Slow.Speed)
			{
				const FGait& Fast = Posture.Gaits[First + 1];
				const double Share = (Shown - Slow.Speed) / (Fast.Speed - Slow.Speed);
				Other.Set(*Fast.Clip, Phase + Fast.Clip->LeftForward);
				Move.Blend(Other, Share);
				Stride = FMath::Lerp(Stride, Fast.Stride, Share);
			}
			// Yavaşta adım küçülür: duruşla karıştırmak ayağın açıklığını aynı oranda azaltır.
			const double Size = FMath::Clamp(Shown / Slow.Speed, 0.0, 1.0), Weight = First > 0 ? 1 : FMath::Sqrt(Size);
			Into.Blend(Move, Weight);
			return Stride * FMath::Max(Weight, 0.25);
		}

		void Overlay(const FStill& Still, double At, double Target, double& Weight, double Dt)
		{
			Ease(Weight, Still.Clip ? Target : 0, Dt, 0.12);
			if (Weight < 0.01 || !Still.Clip) return;
			Other.Set(*Still.Clip, At);
			Out.Blend(Other, Weight);
		}

		TSharedPtr<FSimHumanModel> Model;
		FSimHumanPose Base, Move, Other, Out;
		TMap<FString, FPosture> Postures;
		TMap<FString, const FSimHumanClip*> Gestures;
		FStill Seated, Ladder, Airborne, Vault;
		TArray<bool> Upper;  // gövdeden yukarısı
		const FSimHumanClip* Gesture = nullptr;
		int32 Pelvis = INDEX_NONE, Spine = INDEX_NONE, Chest = INDEX_NONE, Neck = INDEX_NONE, Head = INDEX_NONE;
		double LeanPerKg = 0.2, Clock = 0, Phase = 0, LastDistance = 0, Shown = 0, Heading = 0, Lean = 0, Bank = 0;
		double Vaulting = 0, Flying = 0, Climbing = 0, Sitting = 0, Gesturing = 0, GestureAt = 0;
	};
}

TUniquePtr<FSimVisualPart> MakeSimPerson(const FSimVisualLoader& Loader)
{
	if (!Loader.Rig.HasField(TEXT("person"))) return nullptr;
	auto Person = MakeUnique<FSimPerson>(Loader);
	if (Person->IsEmpty()) return nullptr;
	return Person;
}

// Hızlı dönen pervane ve rotor: bir karede süpürülen açı büyüyünce pallerin yerini bulanık bir disk alır.
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "SimVisual.h"

namespace
{
	class FSimBlurs final : public FSimVisualPart
	{
	public:
		explicit FSimBlurs(const FSimVisualLoader& Loader)
		{
			Loader.Each(TEXT("blurs"), [&](const FJsonObject& Item)
			{
				UMaterialInterface* Look = Loader.Material(TEXT("/Game/AssetStore/Ana/M_Pervane"));
				if (!Look) return;
				FBlur B;
				B.Bone = *SimJson::Text(Item, TEXT("bone"));
				if (Loader.Mesh.GetBoneIndex(B.Bone) == INDEX_NONE) return Loader.Problem(FString::Printf(TEXT("modelde '%s' kemiği yok"), *B.Bone.ToString()));
				B.Speed = Loader.Signal(Item);
				B.ToTurns = SimJson::Number(Item, TEXT("scale"), 1) / UE_TWO_PI;
				B.Blades = SimJson::Number(Item, TEXT("blades"), 2);
				B.Exposure = SimJson::Number(Item, TEXT("exposure_s"), 1 / 60.0);
				const double Radius = SimJson::Number(Item, TEXT("radius_m"), 1);
				for (const FString& Slot : SimJson::Names(Item, TEXT("hide"))) B.Hidden.Add(Loader.MaterialSlot(Slot));
				B.Hidden.Remove(INDEX_NONE);

				B.Glass = UMaterialInstanceDynamic::Create(Look, &Loader.Owner);
				B.Glass->SetScalarParameterValue(TEXT("Pal"), B.Blades);
				B.Glass->SetScalarParameterValue(TEXT("Veter"), SimJson::Number(Item, TEXT("chord_m"), Radius * 0.1) / Radius);
				B.Glass->SetScalarParameterValue(TEXT("Gobek"), SimJson::Number(Item, TEXT("hub_m")) / Radius);
				B.Glass->SetScalarParameterValue(TEXT("Uc"), 1 - SimJson::Number(Item, TEXT("tip_m")) / Radius);
				B.Glass->SetScalarParameterValue(TEXT("Koyuluk"), SimJson::Number(Item, TEXT("density"), 1));
				B.Glass->SetVectorParameterValue(TEXT("Renk"), SimJson::Color(Item, TEXT("color"), FLinearColor(0.02f, 0.02f, 0.02f)));
				B.Glass->SetVectorParameterValue(TEXT("UcRengi"), SimJson::Color(Item, TEXT("tip_color"), FLinearColor(0.02f, 0.02f, 0.02f)));
				Loader.Keep(B.Glass);

				B.Disc = NewObject<UStaticMeshComponent>(&Loader.Owner);
				B.Disc->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
				B.Disc->SetMaterial(0, B.Glass);
				B.Disc->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				B.Disc->SetCastShadow(false);
				B.Disc->SetVisibility(false);
				const FVector Axis = SimJson::Vector(Item, TEXT("axis"), FVector::ZAxisVector);
				// Kemiğin çizildiği duruşta diskin yeri; sonra kemikle birlikte eğilir ve döner.
				const FReferenceSkeleton& Skeleton = Loader.Mesh.GetSkinnedAsset()->GetRefSkeleton();
				FTransform Rest = FTransform::Identity;
				for (int32 I = Loader.Mesh.GetBoneIndex(B.Bone); I != INDEX_NONE; I = Skeleton.GetParentIndex(I)) Rest = Rest * Skeleton.GetRefBonePose()[I];
				const FTransform InModel(FQuat::FindBetweenVectors(FVector::ZAxisVector, Axis), Rest.GetTranslation() + Axis * SimJson::Number(Item, TEXT("offset_m")) * 100, FVector(Radius * 2, Radius * 2, 1));
				// Pal kemiğiyle birlikte gizlenecekse disk üst kemiğe bağlanır ve dönmez: böyle bir pervanenin izi zaten tam dairedir.
				B.bHideBone = SimJson::Flag(Item, TEXT("hide_bone"));
				Loader.Place(*B.Disc, (B.bHideBone ? Loader.Mesh.GetParentBone(B.Bone) : B.Bone).ToString(), InModel);
				Blurs.Add(MoveTemp(B));
			});
		}
		bool IsEmpty() const { return Blurs.IsEmpty(); }

		virtual void Pose(const FSimVisualContext& Context, TArray<FTransform>& Bones) override
		{
			for (const FBlur& B : Blurs)
				if (B.bHideBone) Bones[Context.Mesh.GetBoneIndex(B.Bone)].SetScale3D(FVector(B.bBlurred ? UE_KINDA_SMALL_NUMBER : 1));
		}

		virtual void Update(const FSimVisualContext& Context) override
		{
			for (FBlur& B : Blurs)
			{
				// Bir karede süpürülen açının iki palin arasına oranı.
				const double Smear = FMath::Abs(B.Speed.Raw(Context.State)) * B.ToTurns * B.Exposure * B.Blades;
				const bool bBlurred = Smear > (B.bBlurred ? 0.10 : 0.12);
				if (bBlurred != B.bBlurred)
				{
					B.bBlurred = bBlurred;
					B.Disc->SetVisibility(bBlurred);
					for (const int32 Slot : B.Hidden) Context.Mesh.ShowMaterialSection(Slot, INDEX_NONE, !bBlurred, 0);
				}
				if (bBlurred) B.Glass->SetScalarParameterValue(TEXT("Yay"), Smear);
			}
		}

	private:
		struct FBlur
		{
			FName Bone;
			FSimSignal Speed;
			double ToTurns = 1, Blades = 2;  // okunan değer -> devir/s
			double Exposure = 0;             // s, gözün bir görüntüde topladığı süre; görsel tahmin
			bool bBlurred = false, bHideBone = false;
			TArray<int32> Hidden;
			UStaticMeshComponent* Disc = nullptr;
			UMaterialInstanceDynamic* Glass = nullptr;
		};
		TArray<FBlur> Blurs;
	};
}

TUniquePtr<FSimVisualPart> MakeSimBlurs(const FSimVisualLoader& Loader)
{
	auto Blurs = MakeUnique<FSimBlurs>(Loader);
	if (Blurs->IsEmpty()) return nullptr;
	return Blurs;
}

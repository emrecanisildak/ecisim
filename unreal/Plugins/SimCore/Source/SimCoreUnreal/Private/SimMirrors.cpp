// Aynalar: modelde düz duran cam, sürücünün gözüne geriyi gösterecek biçimde çevrilmiş gibi yansıtır.
// Yansımayı ışın izleme bulur; burada malzemeye aynanın, gözün ve gövdenin yeri verilir.
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "SimVisual.h"

namespace
{
	class FSimMirrors final : public FSimVisualPart
	{
	public:
		explicit FSimMirrors(const FSimVisualLoader& Loader)
		{
			Loader.Each(TEXT("mirrors"), [&](const FJsonObject& Item)
			{
				const FVector Eye = SimJson::Vector(Item, TEXT("eye_m")) * 100;
				if (Item.HasField(TEXT("material")))
				{
					const int32 Slot = Loader.MaterialSlot(SimJson::Text(Item, TEXT("material")));
					if (Slot == INDEX_NONE) return;
					UMaterialInstanceDynamic* Glass = Loader.DynamicMaterial(Slot);
					const auto At = [&](const TCHAR* Field) { return FLinearColor(SimJson::Vector(Item, Field) * 100); };
					Glass->SetVectorParameterValue(TEXT("Sol"), At(TEXT("left_m")));
					Glass->SetVectorParameterValue(TEXT("Orta"), At(TEXT("center_m")));
					Glass->SetVectorParameterValue(TEXT("Sag"), At(TEXT("right_m")));
					Glass->SetVectorParameterValue(TEXT("Goz"), FLinearColor(Eye));
					Glasses.Add(Glass);
					return;
				}
				// Camı modelde olmayan ayna: gövdenin iki yanına yassı bir elips veya levha konur.
				const FVector At = SimJson::Vector(Item, TEXT("at_m")) * 100;
				const FVector Size(0.004, SimJson::Number(Item, TEXT("width_m"), 0.18), SimJson::Number(Item, TEXT("height_m"), 0.11));
				const FString Shape = SimJson::Text(Item, TEXT("shape"), TEXT("Sphere"));
				const double Yaw = SimJson::Number(Item, TEXT("yaw_deg"));  // sağdaki camın gövdeye göre açısı
				UMaterialInterface* Look = Loader.Material(TEXT("/Game/AssetStore/Ana/M_Ayna"));
				for (const double Side : {-1.0, 1.0})
				{
					const FVector Center(At.X, At.Y * Side, At.Z);
					auto* Part = NewObject<UStaticMeshComponent>(&Loader.Owner);
					Part->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), *Shape, *Shape)));
					UMaterialInstanceDynamic* Glass = UMaterialInstanceDynamic::Create(Look, &Loader.Owner);
					for (const TCHAR* Name : {TEXT("Sol"), TEXT("Orta"), TEXT("Sag")}) Glass->SetVectorParameterValue(Name, FLinearColor(Center));
					Glass->SetVectorParameterValue(TEXT("Goz"), FLinearColor(Eye));
					Glass->SetVectorParameterValue(TEXT("Olcek"), FLinearColor(Size));
					Part->SetMaterial(0, Glass);
					Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
					Part->SetCastShadow(false);
					Loader.Place(*Part, FString(), FTransform(FRotator(0, Yaw * Side, 0), Center, Size));
					Loader.Keep(Glass);
					Glasses.Add(Glass);
				}
			});
		}
		bool IsEmpty() const { return Glasses.IsEmpty(); }

		virtual void Update(const FSimVisualContext& Context) override
		{
			if (!Context.Owner.IsPlayerControlled()) return;
			const FQuat Turn = Context.Mesh.GetComponentQuat();
			for (UMaterialInstanceDynamic* Glass : Glasses)
			{
				Glass->SetVectorParameterValue(TEXT("Ileri"), FLinearColor(Turn.GetAxisX()));
				Glass->SetVectorParameterValue(TEXT("Yana"), FLinearColor(Turn.GetAxisY()));
				Glass->SetVectorParameterValue(TEXT("Yukari"), FLinearColor(Turn.GetAxisZ()));
			}
		}

	private:
		TArray<UMaterialInstanceDynamic*> Glasses;
	};
}

TUniquePtr<FSimVisualPart> MakeSimMirrors(const FSimVisualLoader& Loader)
{
	auto Mirrors = MakeUnique<FSimMirrors>(Loader);
	if (Mirrors->IsEmpty()) return nullptr;
	return Mirrors;
}

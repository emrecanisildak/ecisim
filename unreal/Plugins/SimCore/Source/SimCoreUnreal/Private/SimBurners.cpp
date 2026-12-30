// Jet motorunun arkası: art yakıcının alevi, çevreye verdiği ışık ve sıcak havanın dalgalanması.
// Alev bir kutunun içinde hacim olarak çizilir (malzemeler.py, flame); burada yalnızca o anki gücü ve boyu verilir.
#include "Components/PointLightComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "SimVisual.h"

namespace
{
	class FSimBurners final : public FSimVisualPart
	{
	public:
		explicit FSimBurners(const FSimVisualLoader& Loader)
		{
			Loader.Each(TEXT("burners"), [&](const FJsonObject& Item)
			{
				UMaterialInterface* Look = Loader.Material(TEXT("/Game/AssetStore/Ana/M_ArtYakici"));
				if (!Look) return;
				FBurner B;
				if (Item.HasField(TEXT("readout"))) B.Flame = Loader.Signal(Item);  // yoksa alev çıkmaz, yalnızca arkasındaki hava dalgalanır
				SimJson::Each(Item, TEXT("heat"), [&](const FJsonObject& Heat) { B.Heat = Loader.Signal(Heat); });
				const FVector Exit = SimJson::Vector(Item, TEXT("at_m")) * 100;  // lülenin çıkış ağzının ortası
				const double Inside = SimJson::Number(Item, TEXT("inside_m")) * 100;
				B.Radius = SimJson::Number(Item, TEXT("radius_m"), 0.4) * 100;
				B.RadiusDry = SimJson::Number(Item, TEXT("radius_dry_m"), B.Radius / 100) * 100;
				B.Length = SimJson::Number(Item, TEXT("length_m"), 6) * 100;
				B.Candela = SimJson::Number(Item, TEXT("candela"));

				// Kutu alevin en uzun hâlini ve arkasındaki sıcak havayı içine alır.
				const FVector Size(Inside + B.Length * 1.7, B.Radius * 5, B.Radius * 5);
				B.Glass = UMaterialInstanceDynamic::Create(Look, &Loader.Owner);
				B.Glass->SetVectorParameterValue(TEXT("Olcek"), FLinearColor(Size / 100));
				B.Glass->SetScalarParameterValue(TEXT("Icerisi"), Inside);
				B.Glass->SetScalarParameterValue(TEXT("Aralik"), SimJson::Number(Item, TEXT("cell_m"), B.Radius * 0.026) * 100);
				B.Volume = NewObject<UStaticMeshComponent>(&Loader.Owner);
				B.Volume->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
				B.Volume->SetMaterial(0, B.Glass);
				B.Volume->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				B.Volume->SetCastShadow(false);
				B.Volume->SetVisibility(false);
				Loader.Place(*B.Volume, FString(), FTransform(FQuat::Identity, Exit + FVector(Inside - Size.X / 2, 0, 0), Size / 100));
				Loader.Keep(B.Glass);

				// Biri lülenin arkasını ve kuyruğu, öbürü yanma odasının içini aydınlatır.
				for (const double Behind : {B.Radius * 3, -Inside * 0.55})
				{
					if (!B.Flame.IsSet()) break;
					auto* Light = NewObject<UPointLightComponent>(&Loader.Owner);
					Light->SetIntensityUnits(ELightUnits::Candelas);
					Light->SetIntensity(0);
					Light->SetLightColor(FLinearColor(1, 0.45f, 0.16f));
					Light->SetAttenuationRadius(Behind > 0 ? SimJson::Number(Item, TEXT("range_m"), 40) * 100 : Inside);
					Light->SetSourceRadius(B.Radius * 0.6);
					Light->SetSpecularScale(0.3f);
					Light->SetCastShadows(false);
					Light->SetVisibility(false);
					Loader.Place(*Light, FString(), FTransform(Exit - FVector(Behind, 0, 0)));
					B.Lights.Add(Light);
				}
				Burners.Add(MoveTemp(B));
			});
		}
		bool IsEmpty() const { return Burners.IsEmpty(); }

		virtual void Update(const FSimVisualContext& Context) override
		{
			const double Time = Context.Owner.GetWorld()->GetTimeSeconds();
			for (FBurner& B : Burners)
			{
				const double Wanted = B.Flame.IsSet() ? B.Flame.Share(Context.State) : 0, Heat = B.Heat.IsSet() ? B.Heat.Share(Context.State) : Wanted;
				// Yakıt tutuşurken alev kısa süre parlar ve uzar.
				const bool bLit = Wanted > (B.bLit ? 0.01 : 0.02);  // güç sınıra yalnızca yaklaşır, tam inmez
				if (bLit && !B.bLit) B.Flash = 1;
				B.bLit = bLit;
				B.Flash *= FMath::Exp(-Context.Dt / 0.18);
				B.Shown = FMath::Lerp(B.Shown, B.bLit ? 0.3 + 0.7 * Wanted : 0.0, 1 - FMath::Exp(-Context.Dt / 0.07));
				const bool bFlame = B.Shown > 0.01, bVisible = bFlame || Heat > 0.02;
				if (B.Volume->IsVisible() != bVisible) B.Volume->SetVisibility(bVisible);
				if (bVisible)
				{
					B.Glass->SetScalarParameterValue(TEXT("Ac"), bFlame ? FMath::Min(B.Shown + 0.35 * B.Flash, 1.3) : 0);
					B.Glass->SetScalarParameterValue(TEXT("Boy"), B.Length * (0.3 + 0.7 * B.Shown + 0.25 * B.Flash));
					B.Glass->SetScalarParameterValue(TEXT("Yari"), FMath::Lerp(B.RadiusDry, B.Radius, Wanted));
					B.Glass->SetScalarParameterValue(TEXT("Sicaklik"), (B.Flame.IsSet() ? 0.35 : 0.8) * Heat + 0.65 * FMath::Min(B.Shown, 1.0));
				}
				// Çalkantı ışığı titretir: birbirine tam bölünmeyen üç frekans.
				const double Flicker = 1 + 0.07 * FMath::Sin(Time * 71) + 0.06 * FMath::Sin(Time * 113.7) + 0.05 * FMath::Sin(Time * 191.3);
				for (int32 I = 0; I < B.Lights.Num(); ++I)
				{
					UPointLightComponent& Light = *B.Lights[I];
					if (Light.IsVisible() != bFlame) Light.SetVisibility(bFlame);
					// Gece göz karanlığa alışkındır: aynı ışık kuyruğu bembeyaz yapmasın diye kısılır.
					if (bFlame) Light.SetIntensity(B.Candela * FMath::Pow(0.02, Context.Dark) * (I ? 0.12 : 1) * (B.Shown + 0.6 * B.Flash) * Flicker);
				}
			}
		}

	private:
		struct FBurner
		{
			FSimSignal Flame, Heat;
			double Radius = 0, RadiusDry = 0, Length = 0, Candela = 0;  // cm, cd
			double Shown = 0, Flash = 0;
			bool bLit = false;
			UStaticMeshComponent* Volume = nullptr;
			UMaterialInstanceDynamic* Glass = nullptr;
			TArray<UPointLightComponent*> Lights;
		};
		TArray<FBurner> Burners;
	};
}

TUniquePtr<FSimVisualPart> MakeSimBurners(const FSimVisualLoader& Loader)
{
	auto Burners = MakeUnique<FSimBurners>(Loader);
	if (Burners->IsEmpty()) return nullptr;
	return Burners;
}

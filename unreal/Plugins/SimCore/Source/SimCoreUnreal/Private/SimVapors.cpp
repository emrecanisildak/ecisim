// Yük altında kanadın ve kök uzantısının üstünde yoğuşan su buharı.
// Buhar bir kutunun içinde hacim olarak çizilir (malzemeler.py, vapor); burada yalnızca o anki yoğunluğu, akışı ve eğimi verilir.
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "SimVisual.h"

namespace
{
	class FSimVapors final : public FSimVisualPart
	{
	public:
		explicit FSimVapors(const FSimVisualLoader& Loader)
		{
			Loader.Each(TEXT("vapors"), [&](const FJsonObject& Item)
			{
				UMaterialInterface* Look = Loader.Material(TEXT("/Game/AssetStore/Ana/M_Buhar"));
				if (!Look) return;
				// Hücum kenarının sağ yandaki iki ucu; sol yan aynasıdır.
				const FVector Root = SimJson::Vector(Item, TEXT("root_m")) * 100, Tip = SimJson::Vector(Item, TEXT("tip_m")) * 100;
				const double Long = SimJson::Number(Item, TEXT("length_m"), 6) * 100, Short = SimJson::Number(Item, TEXT("tip_length_m"), 2) * 100;
				const double Thick = SimJson::Number(Item, TEXT("thick_m"), 0.35) * 100, Core = SimJson::Number(Item, TEXT("core_m"), 0.2) * 100;
				FBox Box(EForceInit::ForceInit);
				const double Wide = Tip.Y - Root.Y;
				Box += FVector(Root.X + 40, Root.Y - Wide * 0.5, FMath::Min(Root.Z, Tip.Z) - 40);
				Box += FVector(FMath::Min(Root.X - Long * 1.4, Tip.X - Short), Tip.Y + Wide * 0.12, FMath::Max(Root.Z, Tip.Z) + Thick * 4 + Core * 4);
				for (const double Side : {-1.0, 1.0})
				{
					const auto Mirrored = [Side](const FVector& P) { return FVector(P.X, P.Y * Side, P.Z); };
					const FVector Center = Mirrored(Box.GetCenter()), Size = Box.GetSize();
					FCloud& C = Clouds.AddDefaulted_GetRef();
					SimJson::Each(Item, TEXT("when"), [&](const FJsonObject& When) { C.When.Add(Loader.Signal(When)); });
					C.Spread = SimJson::Number(Item, TEXT("spread"), 0.1);
					C.Core = Core;
					C.Strength = SimJson::Number(Item, TEXT("strength"), 1);
					C.Slip = Side > 0 ? 0 : 3700;  // iki yanın lifleri aynı olmasın
					C.Glass = UMaterialInstanceDynamic::Create(Look, &Loader.Owner);
					C.Glass->SetVectorParameterValue(TEXT("Olcek"), FLinearColor(Size / 100));
					C.Glass->SetVectorParameterValue(TEXT("Kok"), FLinearColor(Mirrored(Root) - Center));
					C.Glass->SetVectorParameterValue(TEXT("Uc"), FLinearColor(Mirrored(Tip) - Center));
					C.Glass->SetVectorParameterValue(TEXT("Bicim"), FLinearColor(FVector(Long, Short, Thick)));
					C.Volume = NewObject<UStaticMeshComponent>(&Loader.Owner);
					C.Volume->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
					C.Volume->SetMaterial(0, C.Glass);
					C.Volume->SetCollisionEnabled(ECollisionEnabled::NoCollision);
					C.Volume->SetCastShadow(false);
					C.Volume->SetVisibility(false);
					Loader.Place(*C.Volume, FString(), FTransform(FQuat::Identity, Center, Size / 100));
					Loader.Keep(C.Glass);
				}
			});
		}
		bool IsEmpty() const { return Clouds.IsEmpty(); }

		virtual void Update(const FSimVisualContext& Context) override
		{
			const simcore::Vec3 V = Context.State.Current.state.velocity;
			const double Speed = FMath::Sqrt(V.x * V.x + V.y * V.y + V.z * V.z) * 100;
			const simcore::Readout* Alpha = Context.State.Current.Find("alpha");
			const double Lift = FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(Alpha ? Alpha->value : 0.0, -10.0, 40.0)));
			for (FCloud& C : Clouds)
			{
				double Wanted = C.Strength * (0.75 + 0.6 * Context.Damp);  // kuru havada seyrek, nemlide yoğun
				for (const FSimSignal& When : C.When) Wanted *= When.Share(Context.State);
				C.Shown = FMath::Lerp(C.Shown, Wanted, 1 - FMath::Exp(-Context.Dt / 0.12));  // yoğuşma bir anda olmaz
				const bool bVisible = C.Shown > 0.02;
				if (C.Volume->IsVisible() != bVisible) C.Volume->SetVisibility(bVisible);
				if (!bVisible) continue;
				C.Slip = FMath::Fmod(C.Slip + Speed * 0.6 * Context.Dt, 620.0 * 250);  // iki gürültünün ortak boyunda başa sarar
				C.Glass->SetScalarParameterValue(TEXT("Yogunluk"), C.Shown);
				C.Glass->SetScalarParameterValue(TEXT("Kayma"), C.Slip);
				// Kanattan ayrılan hava, burun yukarıdayken gövdeye göre yükselir.
				C.Glass->SetVectorParameterValue(TEXT("Iz"), FLinearColor(FVector(C.Core, C.Spread, -0.3 * Lift)));
			}
		}

	private:
		struct FCloud
		{
			TArray<FSimSignal> When;  // hepsinin payı çarpılır
			double Spread = 0, Core = 0, Strength = 1, Shown = 0, Slip = 0;
			UStaticMeshComponent* Volume = nullptr;
			UMaterialInstanceDynamic* Glass = nullptr;
		};
		TArray<FCloud> Clouds;
	};
}

TUniquePtr<FSimVisualPart> MakeSimVapors(const FSimVisualLoader& Loader)
{
	auto Vapors = MakeUnique<FSimVapors>(Loader);
	if (Vapors->IsEmpty()) return nullptr;
	return Vapors;
}

// Lambalar: modelin ışıyan parçalarını ve çevreyi aydınlatan ışık demetlerini çekirdeğin light.* değerlerine bağlar.
#include "Components/PointLightComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Engine/TextureLightProfile.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "SimVisual.h"

namespace
{
	class FSimLamps final : public FSimVisualPart
	{
	public:
		explicit FSimLamps(const FSimVisualLoader& Loader)
		{
			Loader.Each(TEXT("lamps"), [&](const FJsonObject& Item)
			{
				FLamp Lamp;
				Lamp.Signal = Loader.Signal(Item);
				Lamp.Level = SimJson::Number(Item, TEXT("level"), 1);
				Lamp.Fade = SimJson::Number(Item, TEXT("fade_s"), 0.03);
				Lamp.bColor = Item.HasField(TEXT("color"));
				Lamp.Color = SimJson::Color(Item, TEXT("color"));
				const FString Side = SimJson::Text(Item, TEXT("side"));
				Lamp.Side = Side == TEXT("sol") ? FVector::XAxisVector : Side == TEXT("orta") ? FVector::YAxisVector : Side == TEXT("sag") ? FVector::ZAxisVector : FVector::OneVector;
				for (const FString& Name : SimJson::Names(Item, TEXT("materials")))
				{
					const int32 Slot = Loader.MaterialSlot(Name);
					if (Slot == INDEX_NONE) continue;
					int32 Index = Glasses.IndexOfByPredicate([&](const FGlass& G) { return G.Slot == Slot; });
					if (Index == INDEX_NONE) Index = Glasses.Add({Slot, Loader.DynamicMaterial(Slot)});
					Lamp.Glasses.Add(Index);
				}
				Lamps.Add(MoveTemp(Lamp));
			});
			Loader.Each(TEXT("beams"), [&](const FJsonObject& Item)
			{
				const FVector At = SimJson::Vector(Item, TEXT("at_m")) * 100;
				for (const double Side : {1.0, -1.0})
				{
					if (Side < 0 && !SimJson::Flag(Item, TEXT("mirror"))) break;
					FBeam Beam;
					Beam.Signal = Loader.Signal(Item);
					Beam.Fade = SimJson::Number(Item, TEXT("fade_s"), 0.05);
					Beam.Candela = SimJson::Number(Item, TEXT("candela"), 1000);
					Beam.bShadow = SimJson::Flag(Item, TEXT("shadow"));
					const bool bSpot = Item.HasField(TEXT("outer_deg"));
					UPointLightComponent* Light = bSpot ? NewObject<USpotLightComponent>(&Loader.Owner) : NewObject<UPointLightComponent>(&Loader.Owner);
					if (auto* Spot = Cast<USpotLightComponent>(Light))
					{
						Spot->SetOuterConeAngle(SimJson::Number(Item, TEXT("outer_deg")));
						Spot->SetInnerConeAngle(SimJson::Number(Item, TEXT("inner_deg")));
					}
					Light->SetIntensityUnits(ELightUnits::Candelas);
					Light->SetIntensity(0);
					Light->SetLightColor(SimJson::Color(Item, TEXT("color")));
					Light->SetAttenuationRadius(SimJson::Number(Item, TEXT("range_m"), 20) * 100);
					Light->SetSourceRadius(SimJson::Number(Item, TEXT("radius_m"), 0.03) * 100);
					Light->SetCastShadows(false);
					Light->SetVisibility(false);
					Light->SetSpecularScale(SimJson::Number(Item, TEXT("specular"), 1));
					if (const FString Profile = SimJson::Text(Item, TEXT("profile")); !Profile.IsEmpty())
					{
						auto* Shape = LoadObject<UTextureLightProfile>(nullptr, *Profile);
						if (Shape) Light->SetIESTexture(Shape);
						else Loader.Problem(FString::Printf(TEXT("'%s' ışık profili yok"), *Profile));
					}
					const FRotator Aim(SimJson::Number(Item, TEXT("pitch_deg")), SimJson::Number(Item, TEXT("yaw_deg")) * Side, 0);
					Loader.Place(*Light, SimJson::Text(Item, TEXT("bone")), FTransform(Aim, FVector(At.X, At.Y * Side, At.Z)));
					Beam.Light = Light;
					Beams.Add(Beam);
				}
			});
		}
		bool IsEmpty() const { return Lamps.IsEmpty() && Beams.IsEmpty(); }

		virtual void Update(const FSimVisualContext& Context) override
		{
			// Aynı camın arkasındaki lambalardan (park ve fren) en parlağı görünür.
			for (FGlass& Glass : Glasses) Glass.Wanted = FVector::ZeroVector;
			for (FLamp& Lamp : Lamps)
			{
				Lamp.Lit = Fade(Lamp.Lit, Lamp.Signal.Share(Context.State), Lamp.Fade, Context.Dt);
				for (const int32 I : Lamp.Glasses)
				{
					FGlass& Glass = Glasses[I];
					Glass.Wanted = Glass.Wanted.ComponentMax(Lamp.Side * (Lamp.Lit * Lamp.Level));
					if (Lamp.bColor && Lamp.Lit > 0.5) Glass.Material->SetVectorParameterValue(TEXT("IsikRengi"), Lamp.Color);  // renk değiştiren durum ışığı
				}
			}
			for (FGlass& Glass : Glasses)
			{
				if (Glass.Shown.Equals(Glass.Wanted, 0.001)) continue;
				Glass.Shown = Glass.Wanted;
				Glass.Material->SetVectorParameterValue(TEXT("Yanma"), FLinearColor(Glass.Shown));
			}
			for (FBeam& Beam : Beams)
			{
				Beam.Lit = Fade(Beam.Lit, Beam.Signal.Share(Context.State), Beam.Fade, Context.Dt);
				const bool bOn = Beam.Lit > 0.001;
				if (Beam.Light->IsVisible() != bOn) Beam.Light->SetVisibility(bOn);
				if (!bOn) continue;
				Beam.Light->SetIntensity(Beam.Candela * Beam.Lit);
				// Gölge pahalıdır; yalnızca kullanıcının aracı gölge düşürür.
				const bool bShadow = Beam.bShadow && Context.Owner.IsPlayerControlled();
				if (Beam.Light->CastShadows != bShadow) Beam.Light->SetCastShadows(bShadow);
			}
		}

	private:
		struct FGlass
		{
			int32 Slot;
			UMaterialInstanceDynamic* Material;
			FVector Wanted = FVector::ZeroVector, Shown = FVector(-1);  // x sol, y orta, z sağ
		};
		struct FLamp
		{
			FSimSignal Signal;
			FVector Side = FVector::OneVector;
			double Level = 1, Fade = 0, Lit = 0;
			bool bColor = false;
			FLinearColor Color;
			TArray<int32> Glasses;
		};
		struct FBeam
		{
			FSimSignal Signal;
			double Candela = 0, Fade = 0, Lit = 0;
			bool bShadow = false;
			UPointLightComponent* Light = nullptr;
		};
		static double Fade(double Now, double Wanted, double Seconds, double Dt)
		{
			return Seconds <= 0 ? Wanted : FMath::Lerp(Now, Wanted, 1 - FMath::Exp(-Dt / Seconds));
		}

		TArray<FGlass> Glasses;
		TArray<FLamp> Lamps;
		TArray<FBeam> Beams;
	};
}

TUniquePtr<FSimVisualPart> MakeSimLamps(const FSimVisualLoader& Loader)
{
	auto Lamps = MakeUnique<FSimLamps>(Loader);
	if (Lamps->IsEmpty()) return nullptr;
	return Lamps;
}

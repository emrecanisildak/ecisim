// Lambalar: modelin ışıyan parçalarını ve çevreyi aydınlatan ışık demetlerini çekirdeğin light.* değerlerine bağlar.
// Lambaya bakan göz ayrıca parıltı görür: gücü uzaklığın karesiyle azalan, ekranda birkaç pikselden küçülmeyen bir nokta.
// Gece kilometrelerce uzaktaki uçağın çakar ışığı da, karşıdan gelen aracın farı da böyle görünür.
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureLightProfile.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "SimVisual.h"

namespace
{
	constexpr double GlowRange = 3000000;  // cm; daha uzaktaki lamba görünmez
	constexpr double GlowAngle = 0.0011;   // rad; noktanın gözdeki yayılması, 75 derecelik görüşte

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
				for (const FString& Name : SimJson::Names(Item, TEXT("part_materials")))  // modele takılan parçaların (kokpit donanımı) yazıları
					for (UMaterialInstanceDynamic* Material : Loader.PartMaterials(Name)) Lamp.Glasses.Add(Glasses.Add({INDEX_NONE, Material}));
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
					Beam.Night = SimJson::Number(Item, TEXT("night"), 1);
					Beam.Glow = SimJson::Flag(Item, TEXT("inside")) ? 0 : SimJson::Number(Item, TEXT("glow_cd"), Beam.Candela);
					Beam.Cone = SimJson::Number(Item, TEXT("outer_deg"));
					Beam.Arc = SimJson::Number(Item, TEXT("arc_deg"), 180);
					Beam.Color = SimJson::Color(Item, TEXT("color"));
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
			if (!Beams.ContainsByPredicate([](const FBeam& B) { return B.Glow > 0; })) return;
			UMaterialInterface* Look = Loader.Material(TEXT("/Game/AssetStore/Ana/M_Hale"));
			if (!Look) return;
			Halos = NewObject<UInstancedStaticMeshComponent>(&Loader.Owner);
			Halos->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
			Halos->SetMaterial(0, Look);
			Halos->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Halos->SetCastShadow(false);
			Halos->SetNumCustomDataFloats(5);
			Halos->SetVisibility(false);
			Halos->SetupAttachment(&Loader.Mesh);
			Halos->SetUsingAbsoluteLocation(true);
			Halos->SetUsingAbsoluteRotation(true);
			Halos->SetUsingAbsoluteScale(true);
			Halos->RegisterComponent();
			Loader.Keep(Halos);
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
				// Seyir ve çakar lambaları gölge düşürmez, ışıkları gövdeden geçer: kokpitten bakarken içeriyi boyamasınlar.
				const bool bThrough = Context.Owner.IsEyeView() && Beam.Cone <= 0 && Beam.Glow > 0;
				Beam.Light->SetIntensity(Beam.Candela * FMath::Pow(Beam.Night, Context.Dark) * Beam.Lit * (bThrough ? 0.03 : 1));
				// Gölge pahalıdır; yalnızca kullanıcının aracı gölge düşürür.
				const bool bShadow = Beam.bShadow && Context.Owner.IsPlayerControlled();
				if (Beam.Light->CastShadows != bShadow) Beam.Light->SetCastShadows(bShadow);
			}
			if (Halos) DrawHalos(Context);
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
			double Night = 1;                     // gece gücün çarpanı
			double Glow = 0, Cone = 0, Arc = 180;  // cd; demetin yarı açısı (0: demet değil); demet değilse aydınlattığı kesimin yarısı, derece
			FLinearColor Color;
			bool bShadow = false;
			UPointLightComponent* Light = nullptr;
		};
		static double Fade(double Now, double Wanted, double Seconds, double Dt)
		{
			return Seconds <= 0 ? Wanted : FMath::Lerp(Now, Wanted, 1 - FMath::Exp(-Dt / Seconds));
		}

		void DrawHalos(const FSimVisualContext& Context)
		{
			const APlayerController* Player = Context.Owner.GetWorld()->GetFirstPlayerController();
			if (!Player || !Player->PlayerCameraManager) return;
			const FVector Eye = Player->PlayerCameraManager->GetCameraLocation();
			TArray<FTransform, TInlineAllocator<24>> Places;
			TArray<FLinearColor, TInlineAllocator<24>> Colors;
			TArray<float, TInlineAllocator<24>> Cores;
			if (FVector::DistSquared(Eye, Context.Mesh.GetComponentLocation()) < FMath::Square(GlowRange))
			{
				const double Angle = GlowAngle * FMath::Tan(FMath::DegreesToRadians(Player->PlayerCameraManager->GetFOVAngle() / 2)) / 0.767;
				const double White = 4000 * FMath::Pow(0.0005, Context.Dark);  // cd/m²; o anki pozlamada beyaz, yaklaşık
				for (const FBeam& Beam : Beams)
				{
					if (Beam.Glow <= 0 || Beam.Lit < 0.02) continue;
					const FVector At = Beam.Light->GetComponentLocation(), ToEye = Eye - At;
					const double Distance = ToEye.Size();
					if (Distance < 50) continue;
					const double Off = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Beam.Light->GetForwardVector() | (ToEye / Distance), -1.0, 1.0)));
					// Demetin dışına mercekten yalnızca biraz ışık sızar.
					const double Seen = Beam.Cone > 0 ? FMath::Exp(-FMath::Square(Off / (0.22 * Beam.Cone))) + (Off < 95 ? 0.002 : 0) : 1 - FMath::SmoothStep(Beam.Arc - 4, Beam.Arc + 4, Off);
					const double Lux = Beam.Glow * Beam.Lit * Seen / FMath::Square(Distance / 100);
					const double Core = Lux / (UE_TWO_PI * Angle * Angle), Excess = Core / White;
					if (Excess < 0.02) continue;
					// Güçlü ışık gözde daha geniş yayılır.
					const double Wide = 3 + 4.5 * FMath::LogX(10.0, 1 + Excess);
					const FVector Toward = ToEye / Distance;
					Places.Emplace(FRotationMatrix::MakeFromZ(Toward).ToQuat(), At + Toward * FMath::Min(12.0, Distance * 0.2), FVector(2 * Wide * Angle * Distance / 100));
					Colors.Add(FLinearColor(Beam.Color.R, Beam.Color.G, Beam.Color.B, Core));
					Cores.Add(1 / Wide);
				}
			}
			const bool bAny = !Places.IsEmpty();
			if (Halos->IsVisible() != bAny) Halos->SetVisibility(bAny);
			if (!bAny) return;
			while (Places.Num() < Halos->GetInstanceCount()) Places.Emplace(FQuat::Identity, Places[0].GetTranslation(), FVector::ZeroVector);
			while (Halos->GetInstanceCount() < Places.Num()) Halos->AddInstance(FTransform(Places[0].GetTranslation()), true);
			for (int32 I = 0; I < Colors.Num(); ++I)
			{
				const float Data[] = {Colors[I].R, Colors[I].G, Colors[I].B, Colors[I].A, Cores[I]};
				Halos->SetCustomData(I, MakeArrayView(Data), false);
			}
			Halos->BatchUpdateInstancesTransforms(0, TArray<FTransform>(Places), true, true, true);
			Halos->UpdateBounds();
		}

		UInstancedStaticMeshComponent* Halos = nullptr;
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

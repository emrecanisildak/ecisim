// Göstergeler: sayfaları bir dokuya çizip modelin ekran malzemesine veya kendi panosuna koyar.
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GenerateMips.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "RHIStaticStates.h"
#include "RenderGraphUtils.h"
#include "SimInk.h"
#include "SimPages.h"
#include "SimVisual.h"
#include "SimWorldSubsystem.h"
#include "TextureResource.h"

namespace
{
	constexpr const TCHAR* ScreenMaterial = TEXT("/Game/AssetStore/Ana/M_Ekran");

	class FSimDisplays final : public FSimVisualPart
	{
	public:
		explicit FSimDisplays(const FSimVisualLoader& Loader)
		{
			Loader.Each(TEXT("displays"), [&](const FJsonObject& Item)
			{
				FScreen Screen;
				const FVector2D Size(SimJson::Number(Item, TEXT("width_px"), 512), SimJson::Number(Item, TEXT("height_px"), 512));
				MaxRpm = SimJson::Number(Item, TEXT("max_rpm"), MaxRpm);
				RedRpm = SimJson::Number(Item, TEXT("red_rpm"), RedRpm);
				MaxSpeed = SimJson::Number(Item, TEXT("max_kmh"), MaxSpeed);
				if (Item.HasField(TEXT("readout")) || Item.HasField(TEXT("light"))) Screen.Power = Loader.Signal(Item);
				// Bir malzeme birkaç ekranı kaplayabilir; sayfalar dokuda soldan sağa eşit paylara çizilir. Boş ad o payı boş bırakır.
				for (const FString& Name : SimJson::Names(Item, TEXT("pages")))
				{
					const FSimPage* Page = FSimPage::Find(Name);
					if (!Page && !Name.IsEmpty()) Loader.Problem(FString::Printf(TEXT("'%s' adlı gösterge sayfası yok"), *Name));
					Screen.Pages.Add(Page);
				}
				Screen.Target = NewObject<UTextureRenderTarget2D>(&Loader.Owner);
				Screen.Target->RenderTargetFormat = RTF_RGBA8_SRGB;
				Screen.Target->ClearColor = FLinearColor::Black;
				// Ön camın ve kaskın göstergesi hep tam boyda görünür: küçük kopyası tutulmaz.
				Screen.bFast = Item.HasField(TEXT("visor")) || SimJson::Text(Item, TEXT("look")).EndsWith(TEXT("M_Hud"));
				Screen.Target->bAutoGenerateMips = !Screen.bFast;
				Screen.Target->InitAutoFormat(Size.X, Size.Y);
				Loader.Keep(Screen.Target);

				const FString Look = SimJson::Text(Item, TEXT("look"), ScreenMaterial), Slot = SimJson::Text(Item, TEXT("material"));
				UMaterialInterface* Base = Loader.Material(Look);
				if (!Base) return;
				if (!Slot.IsEmpty())
				{
					const int32 Index = Loader.MaterialSlot(Slot);
					if (Index == INDEX_NONE) return;
					Screen.Glass = UMaterialInstanceDynamic::Create(Base, &Loader.Owner);
					Loader.Mesh.SetMaterial(Index, Screen.Glass);
				}
				else if (const TSharedPtr<FJsonObject>* Visor = nullptr; Item.TryGetObjectField(TEXT("visor"), Visor)) AddVisor(Loader, **Visor, Base, Screen);
				else Screen.Glass = AddPanel(Loader, Item, Base);
				Loader.Keep(Screen.Glass);
				if (Item.HasField(TEXT("roughness"))) Screen.Glass->SetScalarParameterValue(TEXT("Puruz"), SimJson::Number(Item, TEXT("roughness")));
				Screen.Glass->SetTextureParameterValue(TEXT("Resim"), Screen.Target);
				Screens.Add(MoveTemp(Screen));
			});
		}
		bool IsEmpty() const { return Screens.IsEmpty(); }

		virtual void Update(const FSimVisualContext& Context) override
		{
			const simcore::Vec3 P = Context.State.Current.state.position;
			const FVector2D Here(P.x, -P.y);
			const double Gap = Trail.IsEmpty() ? 1e9 : FVector2D::Distance(Trail.Last(), Here);
			if (Gap > 5000) Trail.Reset();  // yeniden başlatıldı
			if (Gap > FMath::Max(4.0, 0.5 * Context.Owner.GetVelocity().Size2D() / 100))
			{
				Trail.Add(Here);
				if (Trail.Num() > 400) Trail.RemoveAt(0, 100);
			}

			// Kaskın camı yalnızca kamera pilotun gözündeyken vardır.
			for (FScreen& Screen : Screens)
				if (Screen.Visor && Screen.Visor->IsVisible() != Context.Owner.IsEyeView()) Screen.Visor->SetVisibility(Context.Owner.IsEyeView());

			// Yalnızca kullanıcının aracında yenilenir; öbürleri ilk hâlinde kalır. Tuval pahalıdır: karede tek ekran çizilir.
			// Kabindeyken ön camın göstergesi saniyede 30, büyük ekranlar 15, küçük göstergeler 4-10 kez; dışarıdan bakarken bütün ekranlar birkaç saniyede bir tur döner.
			if (!FApp::CanEverRender() || (bDrawn && !Context.Owner.IsPlayerControlled())) return;
			const bool bEye = Context.Owner.IsEyeView();
			FScreen* Next = nullptr;
			double Worst = 1;
			for (FScreen& Screen : Screens)
			{
				Screen.Age += Context.Dt;
				if (Screen.Visor && !Screen.Visor->IsVisible()) continue;
				if (const double Due = Screen.Age * (!bEye ? 0.5 : Screen.bFast ? 30 : Screen.Target->SizeX >= 1200 ? 15 : Screen.Target->SizeX >= 800 ? 10 : 4); Due > Worst) Worst = Due, Next = &Screen;
			}
			if (bDrawn && !Next) return;
			const USimWorldSubsystem* World = Context.Owner.GetWorld()->GetSubsystem<USimWorldSubsystem>();
			const FSimPageData Data{Context.Owner, Context.State, Trail, MaxRpm, RedRpm, MaxSpeed, Context.Owner.GetWorld()->GetTimeSeconds(), World && (World->GetMap().Image || World->GetMap().Roads) ? &World->GetMap() : nullptr};
			for (FScreen& Screen : Screens)
			{
				if ((bDrawn && &Screen != Next) || (Screen.Visor && !Screen.Visor->IsVisible())) continue;
				Screen.Age = 0;
				Screen.Glass->SetScalarParameterValue(TEXT("Yanma"), !Screen.Power.IsSet() || Screen.Power.Share(Context.State) > 0.5 ? 1 : 0);
				UCanvas* Canvas = nullptr;
				FVector2D Size;
				FDrawToRenderTargetContext Drawing;
				UKismetRenderingLibrary::ClearRenderTarget2D(&Context.Owner, Screen.Target, FLinearColor(0, 0, 0, 0));
				UKismetRenderingLibrary::BeginDrawCanvasToRenderTarget(&Context.Owner, Screen.Target, Canvas, Size, Drawing);
				if (Canvas)
					for (int32 I = 0; I < Screen.Pages.Num(); ++I)
						if (const FSimPage* Page = Screen.Pages[I])
						{
							const double Width = Size.X / Screen.Pages.Num();
							FSimInk Ink(*Canvas, Page->Size, FVector2D(Width * I, 0), FVector2D(Width * (I + 1), Size.Y));
							Ink.TextScale = Page->TextScale;
							Page->Draw(Ink, Data);
						}
				UKismetRenderingLibrary::EndDrawCanvasToRenderTarget(&Context.Owner, Drawing);
				if (!Screen.bFast) ShrinkCopies(*Screen.Target);
			}
			bDrawn = true;
		}

	private:
		/** Tuval yalnızca dokunun tam boyunu çizer; uzaktan bakınca okunan küçük kopyaları burada yenilenir. */
		static void ShrinkCopies(UTextureRenderTarget2D& Target)
		{
			FTextureRenderTargetResource* Resource = Target.GameThread_GetRenderTargetResource();
			ENQUEUE_RENDER_COMMAND(SimDisplayMips)([Resource](FRHICommandListImmediate& Commands)
			{
				FRDGBuilder Graph(Commands);
				FGenerateMips::ExecuteRaster(Graph, GMaxRHIFeatureLevel, RegisterExternalTexture(Graph, Resource->GetRenderTargetTexture(), TEXT("SimDisplay")), TStaticSamplerState<SF_Bilinear>::GetRHI());
				Graph.Execute();
			});
		}

		struct FScreen
		{
			TArray<const FSimPage*> Pages;
			FSimSignal Power;
			UTextureRenderTarget2D* Target = nullptr;
			UMaterialInstanceDynamic* Glass = nullptr;
			bool bFast = false;  // ön cam ve kask göstergesi dışarıyla birlikte kayar
			double Age = 0;      // s; son çizimden bu yana
			UStaticMeshComponent* Visor = nullptr;  // yalnızca kaska yansıyan göstergede
		};

		/** Kaska yansıyan gösterge: gözün önünde, verilen açıları kaplayan düzlem. Gövdeye bağlıdır; bu yüzden dışarıyla üst üste gelir. */
		static void AddVisor(const FSimVisualLoader& Loader, const FJsonObject& Item, UMaterialInterface* Base, FScreen& Screen)
		{
			constexpr double Away = 60;  // cm
			const auto Span = [&](const TCHAR* Name) { return 2 * Away * FMath::Tan(FMath::DegreesToRadians(SimJson::Number(Item, Name, 40) / 2)) / 100; };
			const FVector Eye = SimJson::Vector(Item, TEXT("eye_m")) * 100;
			Screen.Glass = UMaterialInstanceDynamic::Create(Base, &Loader.Owner);
			Screen.Visor = NewObject<UStaticMeshComponent>(&Loader.Owner);
			Screen.Visor->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
			Screen.Visor->SetMaterial(0, Screen.Glass);
			Screen.Visor->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Screen.Visor->SetCastShadow(false);
			Screen.Visor->SetVisibility(false);
			const FQuat Face = FRotationMatrix::MakeFromZX(-FVector::XAxisVector, -FVector::ZAxisVector).ToQuat() * FQuat(FVector::ZAxisVector, -UE_HALF_PI);
			Loader.Place(*Screen.Visor, FString(), FTransform(Face, Eye + FVector(Away, 0, 0), FVector(Span(TEXT("wide_deg")), Span(TEXT("high_deg")), 1)));
		}

		/** Modelde yeri olmayan ekran: ince bir pano ve önünde çizilen yüz. */
		static UMaterialInstanceDynamic* AddPanel(const FSimVisualLoader& Loader, const FJsonObject& Item, UMaterialInterface* Base)
		{
			const FVector At = SimJson::Vector(Item, TEXT("at_m")) * 100;
			const double Width = SimJson::Number(Item, TEXT("width_m"), 0.2), Height = SimJson::Number(Item, TEXT("height_m"), 0.1);
			const FRotator Aim(SimJson::Number(Item, TEXT("pitch_deg")), 180 + SimJson::Number(Item, TEXT("yaw_deg")), 0);  // yüzü geriye, sürücüye bakar
			const auto Add = [&](const TCHAR* Shape, const FTransform& Place, UMaterialInterface* Look)
			{
				auto* Part = NewObject<UStaticMeshComponent>(&Loader.Owner);
				Part->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Shape));
				Part->SetMaterial(0, Look);
				Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Part->SetCastShadow(false);
				Loader.Place(*Part, SimJson::Text(Item, TEXT("bone")), Place);
				return Part;
			};
			const FQuat Turn = Aim.Quaternion();
			if (!SimJson::Text(Item, TEXT("look")).EndsWith(TEXT("M_Hud")))  // ön camın arkası açıktır
				Add(TEXT("/Engine/BasicShapes/Cube.Cube"), FTransform(Turn, At - Turn.GetAxisX() * 0.9, FVector(0.016, Width + 0.012, Height + 0.012)), Loader.Material(SimJson::Text(Item, TEXT("frame"), TEXT("/Game/AssetStore/Ana/MI_Pano"))));
			UMaterialInstanceDynamic* Glass = UMaterialInstanceDynamic::Create(Base, &Loader.Owner);
			// Düzlemin üstü (+z) panonun yüzüne, dokunun yukarısı yukarıya gelir.
			const FQuat Face = FRotationMatrix::MakeFromZX(Turn.GetAxisX(), -Turn.GetAxisZ()).ToQuat() * FQuat(FVector::ZAxisVector, -UE_HALF_PI);
			Add(TEXT("/Engine/BasicShapes/Plane.Plane"), FTransform(Face, At, FVector(Width, Height, 1)), Glass);
			// Ön camın göstergesi yönünü gövdeden bulur: eğik camın eksenleri malzemeye yazılır (ölçek, yerel eksene çevirmeyi geri alır).
			Glass->SetVectorParameterValue(TEXT("Ileri"), FLinearColor(Face.GetAxisX() * Width));
			Glass->SetVectorParameterValue(TEXT("Yana"), FLinearColor(Face.GetAxisY() * Height));
			Glass->SetVectorParameterValue(TEXT("Yukari"), FLinearColor(Face.GetAxisZ()));
			return Glass;
		}

		TArray<FScreen> Screens;
		TArray<FVector2D> Trail;
		double MaxRpm = 8000, RedRpm = 6500, MaxSpeed = 240;
		bool bDrawn = false;
	};
}

TUniquePtr<FSimVisualPart> MakeSimDisplays(const FSimVisualLoader& Loader)
{
	auto Displays = MakeUnique<FSimDisplays>(Loader);
	if (Displays->IsEmpty()) return nullptr;
	return Displays;
}

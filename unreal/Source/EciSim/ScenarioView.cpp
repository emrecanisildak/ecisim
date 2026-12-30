#include "ScenarioView.h"

#include "CanvasItem.h"
#include "Components/PoseableMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "ImageUtils.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "SimEntity.h"
#include "SimSensorFeed.h"
#include "SimWorldSubsystem.h"
#include "TRFlyPawn.h"
#include "TRStreamingSubsystem.h"
#include "UObject/StrongObjectPtr.h"
#include "UnrealClient.h"

namespace
{
	FLinearColor SideColor(const ASimEntity& Entity)
	{
		const FString Side = Entity.GetSide();
		return Side == TEXT("mavi") ? FLinearColor(0.5f, 0.88f, 1) : Side == TEXT("kirmizi") ? FLinearColor(1, 0.5f, 0.5f) : FLinearColor(0.67f, 1, 0.67f);  // APP-6
	}

	/** APP-6 simgeleri; sayfayı studio/simge_sayfasi.py üretir. */
	class FSymbolSheet
	{
	public:
		static const FSymbolSheet& Get()
		{
			static const FSymbolSheet Sheet;
			return Sheet;
		}

		void Draw(UCanvas& Canvas, const ASimEntity& Entity, const FVector2D& Center, double Size) const
		{
			if (!Texture.IsValid() || !Types) return;
			const TSharedPtr<FJsonObject>* Sides = nullptr;
			for (const FString& Type : Entity.GetTypeChain())
				if (Types->TryGetObjectField(Type, Sides)) break;
			double Place = 0;
			if (!Sides || !(*Sides)->TryGetNumberField(Entity.GetSide().IsEmpty() ? TEXT("tarafsiz") : *Entity.GetSide(), Place)) return;
			const int32 Index = static_cast<int32>(Place);
			const FVector2D Sheet(Texture->GetSizeX(), Texture->GetSizeY()), From = FVector2D(Index % Columns, Index / Columns) * Cell;
			FCanvasTileItem Item(Center - FVector2D(Size / 2), Texture->GetResource(), FVector2D(Size), From / Sheet, (From + FVector2D(Cell)) / Sheet, FLinearColor::White);
			Item.BlendMode = SE_BLEND_Translucent;
			Canvas.DrawItem(Item);
		}

	private:
		FSymbolSheet()
		{
			const FString Path = FPaths::ProjectDir() / TEXT("Data/app6");
			FString Text;
			TSharedPtr<FJsonObject> Root;
			const TSharedPtr<FJsonObject>* Listed = nullptr;
			Texture.Reset(FImageUtils::ImportFileAsTexture2D(Path + TEXT(".png")));
			if (!Texture.IsValid() || !FFileHelper::LoadFileToString(Text, *(Path + TEXT(".json"))) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root->TryGetObjectField(TEXT("types"), Listed))
			{
				UE_LOG(LogTemp, Error, TEXT("APP-6 simgeleri okunamadı: %s"), *Path);
				return;
			}
			Types = *Listed;
			Cell = Root->GetNumberField(TEXT("cell"));
			Columns = static_cast<int32>(Root->GetNumberField(TEXT("columns")));
		}

		TStrongObjectPtr<UTexture2D> Texture;
		TSharedPtr<FJsonObject> Types;
		double Cell = 1;
		int32 Columns = 1;
	};
}

// --- Oyun ---

AScenarioMode::AScenarioMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = ATRFlyPawn::StaticClass();
	PlayerControllerClass = AScenarioPlayer::StaticClass();
	HUDClass = AScenarioHud::StaticClass();
}

void AScenarioMode::StartPlay()
{
	FString File;
	GAreScreenMessagesEnabled = false;  // motorun uyarıları görüntünün üstüne yazılmasın; günlükte dururlar
	const bool bEarth = Earth.Find(*GetWorld());
	if (FParse::Value(FCommandLine::Get(), TEXT("SimSenaryo="), File))
	{
		const auto* Sim = GetWorld()->GetSubsystem<USimWorldSubsystem>();
		Problem = bEarth ? Earth.Load(File) : TEXT("bu haritada yerküre yok");
		if (Problem.IsEmpty())
		{
			for (ASimEntity* Entity : Sim->GetEntities()) FSimEarth::Adopt(*Entity);
			UE_LOG(LogTemp, Display, TEXT("senaryo: %s, %d varlık"), *Sim->GetScenarioName(), Sim->GetEntities().Num());
		}
		else UE_LOG(LogTemp, Error, TEXT("senaryo kurulamadı: %s"), *Problem);
	}
	Super::StartPlay();
}

void AScenarioMode::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	Earth.Tick();
}

// --- İzleyen ---

AScenarioPlayer::AScenarioPlayer()
{
	PlayerCameraManagerClass = AScenarioCamera::StaticClass();
}

void AScenarioPlayer::BeginPlay()
{
	Super::BeginPlay();
	SetInputMode(FInputModeGameOnly());
	Watch(0);
	if (!Watched.IsValid()) View = EView::Free;

	FString File, Text;
	if (!FParse::Value(FCommandLine::Get(), TEXT("SimSenaryoCekim="), File)) return;
	TArray<TSharedPtr<FJsonValue>> Items;
	if (!FFileHelper::LoadFileToString(Text, *File) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Items))
	{
		UE_LOG(LogTemp, Error, TEXT("çekim listesi okunamadı: %s"), *File);
		return FPlatformMisc::RequestExitWithStatus(false, 1);
	}
	for (const TSharedPtr<FJsonValue>& Value : Items)
	{
		const FJsonObject& Item = *Value->AsObject();
		FScenarioShot& Shot = Shots.AddDefaulted_GetRef();
		Shot.File = Item.GetStringField(TEXT("dosya"));
		Shot.Entity = Item.GetStringField(TEXT("varlik"));
		Item.TryGetNumberField(TEXT("an"), Shot.Time);
		Item.TryGetNumberField(TEXT("yon"), Shot.Around);
		Item.TryGetNumberField(TEXT("yukari"), Shot.Above);
		Item.TryGetNumberField(TEXT("uzaklik"), Shot.Distance);
		Item.TryGetNumberField(TEXT("aci"), Shot.Fov);
		Item.TryGetNumberField(TEXT("olc"), Shot.Measure);
		Item.TryGetNumberField(TEXT("hizla"), Shot.Rate);
		Item.TryGetStringField(TEXT("komut"), Shot.Commands);
		Item.TryGetBoolField(TEXT("goz"), Shot.bEye);
		Item.TryGetBoolField(TEXT("hedefleme"), Shot.bPod);
		Item.TryGetStringField(TEXT("hedef"), Shot.Target);
		Item.TryGetNumberField(TEXT("algilayici"), Shot.Sensor);
		if (const TArray<TSharedPtr<FJsonValue>>* Aim = nullptr; Item.TryGetArrayField(TEXT("nokta"), Aim) && Aim->Num() == 3) Shot.Aim = FVector((*Aim)[0]->AsNumber(), (*Aim)[1]->AsNumber(), (*Aim)[2]->AsNumber());
		Item.TryGetBoolField(TEXT("yazi"), Shot.bHud);
	}
	Shots.StableSort([](const FScenarioShot& A, const FScenarioShot& B) { return A.Time < B.Time; });
	ShotIndex = 0;
	bHelp = false;
}

void AScenarioPlayer::Watch(int32 Step)
{
	const TArray<ASimEntity*> All = GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetEntities();
	if (All.IsEmpty()) return;
	const int32 Now = FMath::Max(0, All.IndexOfByKey(Watched.Get()));
	Watched = All[(Now + Step + All.Num()) % All.Num()];
	Distance = 0;
}

void AScenarioPlayer::Attach()
{
	const FVector Eye = PlayerCameraManager->GetCameraLocation(), Look = PlayerCameraManager->GetCameraRotation().Vector();
	double Best = FMath::Cos(FMath::DegreesToRadians(10.0));
	for (ASimEntity* Entity : GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetEntities())
		if (const double Near = (Entity->GetActorLocation() - Eye).GetSafeNormal() | Look; Near > Best) Best = Near, Watched = Entity, Distance = 0, View = EView::Orbit;
}

void AScenarioPlayer::PlayerTick(float DeltaTime)
{
	Super::PlayerTick(DeltaTime);
	auto* Sim = GetWorld()->GetSubsystem<USimWorldSubsystem>();
	if (ShotIndex >= 0) return StepShots();

	if (WasInputKeyJustPressed(EKeys::Tab))
	{
		Watch(IsInputKeyDown(EKeys::LeftShift) ? -1 : 1);
		if (View == EView::Free) View = EView::Orbit;  // serbestken de bağlanır
	}
	if (WasInputKeyJustPressed(EKeys::F)) View = View == EView::Free ? EView::Orbit : EView::Free;
	else if (View == EView::Free && WasInputKeyJustPressed(EKeys::LeftMouseButton)) Attach();
	if (WasInputKeyJustPressed(EKeys::C)) View = static_cast<EView>((static_cast<int32>(View) + 1) % 4);
	if (View == EView::Pod && (!Watched.IsValid() || !FSimPod::Has(*Watched))) View = EView::Free;
	FSimPod::SwitchView(View == EView::Pod);
	if (WasInputKeyJustPressed(EKeys::Y)) USimSensorFeed::NextMode(IsInputKeyDown(EKeys::LeftShift) ? -1 : 1);
	if (WasInputKeyJustPressed(EKeys::L)) bLabels = !bLabels;
	if (WasInputKeyJustPressed(EKeys::H)) bHelp = !bHelp;
	if (WasInputKeyJustPressed(EKeys::SpaceBar)) Sim->SetRate(Sim->GetRate() > 0 ? 0 : WantedRate);
	const int32 Faster = (WasInputKeyJustPressed(EKeys::X) ? 1 : 0) - (WasInputKeyJustPressed(EKeys::Z) ? 1 : 0);
	if (Faster != 0) Sim->SetRate(WantedRate = FMath::Clamp(Faster > 0 ? WantedRate * 2 : WantedRate / 2, 0.25, 32.0));

	if (View == EView::Free || !Watched.IsValid()) return;
	float X = 0, Y = 0;
	GetInputMouseDelta(X, Y);
	if (View == EView::Pod)
	{
		Pod.Slew(X, Y);
		Pod.Zoom((WasInputKeyJustPressed(EKeys::MouseScrollUp) ? 1 : 0) - (WasInputKeyJustPressed(EKeys::MouseScrollDown) ? 1 : 0));
		if (WasInputKeyJustPressed(EKeys::LeftMouseButton)) Pod.ToggleLock();
		if (APawn* Body = GetPawn()) Body->SetActorLocation(PlayerCameraManager->GetCameraLocation());
		return;
	}
	Around = FMath::UnwindDegrees(Around + X * 2);
	Above = FMath::Clamp(Above - Y * 2, -20.0, 88.0);
	if (WasInputKeyJustPressed(EKeys::MouseScrollUp)) Distance /= 1.2;
	if (WasInputKeyJustPressed(EKeys::MouseScrollDown)) Distance *= 1.2;
	// Döşemeler ve yerküre kökü oyuncunun gövdesini izler.
	if (APawn* Body = GetPawn())
	{
		Body->SetActorLocation(PlayerCameraManager->GetCameraLocation());
		SetControlRotation(PlayerCameraManager->GetCameraRotation());
	}
}

void AScenarioPlayer::StepShots()
{
	auto* Sim = GetWorld()->GetSubsystem<USimWorldSubsystem>();
	const FScenarioShot* Shot = GetShot();
	if (!Shot)
	{
		if (++FramesAfter > 10) FPlatformMisc::RequestExit(false);  // son dosyanın yazılması beklenir
		return;
	}
	const TArray<ASimEntity*> All = Sim->GetEntities();
	ASimEntity* const* const Match = All.FindByPredicate([&](const ASimEntity* E) { return E->GetScenarioId() == Shot->Entity; });
	if (!Match)
	{
		UE_LOG(LogTemp, Error, TEXT("çekim %s: '%s' adlı varlık yok"), *Shot->File, *Shot->Entity);
		return FPlatformMisc::RequestExitWithStatus(false, 1);
	}
	ASimEntity* const Entity = *Match;
	if (Watched != Entity || (FramesAfter < 0 && Settled == 0))
	{
		Watched = Entity;
		View = Shot->bPod ? EView::Pod : Shot->bEye ? EView::Eye : EView::Orbit;
		SimSensor::SetMode(static_cast<ESimSensor>(FMath::Clamp(Shot->Sensor, 0, static_cast<int32>(ESimSensor::Num) - 1)));
		if (Shot->bPod)
		{
			ASimEntity* const* const Sought = Shot->Target.IsEmpty() ? nullptr : All.FindByPredicate([&](const ASimEntity* E) { return E->GetScenarioId() == Shot->Target; });
			if (Sought) Pod.Follow(*Sought, Shot->Fov);
			else Pod.Aim(Shot->Aim, Shot->Fov);
		}
		Around = Shot->Around, Above = Shot->Above, Distance = Shot->Distance, Fov = Shot->Fov;
		if (Ordered != ShotIndex)
		{
			Ordered = ShotIndex;
			TArray<FString> Lines;
			Shot->Commands.ParseIntoArray(Lines, TEXT("|"));
			for (const FString& Line : Lines) GEngine->Exec(GetWorld(), *Line);
		}
	}
	if (APawn* Body = GetPawn()) Body->SetActorLocation(PlayerCameraManager->GetCameraLocation());

	const double Real = FPlatformTime::Seconds();
	const double Left = Shot->Time - Sim->GetSimTime();
	Sim->SetRate(Left <= 0 ? 0 : Left > 4 ? 32 : 1);  // son saniyeler gerçek hızda: efektler ve pozlama oturur
	if (Left > 0) return void(Waiting = Settled = Real);

	if (FramesAfter >= 0)
	{
		if (++FramesAfter <= 2) return;
		if (Shot->Measure > 0) Sim->SetRate(Shot->Rate);
		if (!Meter.Step(*GetWorld(), Shot->Measure, FPaths::GetBaseFilename(Shot->File))) return;
		++ShotIndex;
		FramesAfter = -1;
		Settled = 0;
		return;
	}
	if (Waiting == 0) Waiting = Real;
	const auto* Tiles = GetWorld()->GetSubsystem<UTRStreamingSubsystem>();
	if (Tiles->GetMinLoadProgress() < 99.9 || Settled == 0) Settled = Real;
	const bool bLate = Real - Waiting > 120;
	// Aynı varlığın sonraki karesinde dünya zaten yüklüdür.
	const double Least = Shots.IsValidIndex(ShotIndex - 1) && Shots[ShotIndex - 1].Entity == Shot->Entity ? 3 : 8;
	if (Real - Waiting < Least || (Real - Settled < FMath::Min(Least, 3.0) && !bLate)) return;
	UE_LOG(LogTemp, Display, TEXT("çekim %s: %.0f s, %s, döşemeler %.0f s sonra%s"), *FPaths::GetBaseFilename(Shot->File), Sim->GetSimTime(), *Entity->GetTask(), Real - Waiting, bLate ? TEXT(" EKSİK") : TEXT(""));
	FScreenshotRequest::RequestScreenshot(Shot->File, Shot->bHud, false);
	FramesAfter = 0;
	Waiting = 0;
}

void AScenarioCamera::UpdateViewTarget(FTViewTarget& OutVT, float DeltaTime)
{
	auto* Player = Cast<AScenarioPlayer>(PCOwner);
	ASimEntity* Entity = Player ? Player->GetWatched() : nullptr;
	const bool bEye = Entity && Player->View == AScenarioPlayer::EView::Eye && !Entity->GetCamera().Eye.IsZero();
	if (Before.IsValid() && Before != Entity) Before->SetEyeView(false);
	if (Entity) Entity->SetEyeView(bEye);
	if (!Entity || Player->View == AScenarioPlayer::EView::Free)
	{
		if (Player) FSimPod::Stop(*Player);
		Before = nullptr;
		return Super::UpdateViewTarget(OutVT, DeltaTime);
	}

	const FSimCamera& Shape = Entity->GetCamera();
	OutVT.POV.PostProcessSettings = FPostProcessSettings();
	OutVT.POV.PostProcessBlendWeight = 1;
	FSimEarth::Light(OutVT.POV.PostProcessSettings, bEye, OutVT.POV.Rotation.Pitch);
	if (Before != Entity) SetGameCameraCutThisFrame();
	const FTransform Drawn = Entity->GetDrawnBody();
	if (Player->View == AScenarioPlayer::EView::Pod) Player->Pod.See(*Player, *Entity, OutVT.POV, DeltaTime);
	else FSimPod::Stop(*Player);
	if (Player->View == AScenarioPlayer::EView::Pod) {}
	else if (bEye)
	{
		OutVT.POV.FOV = Shape.EyeFov;
		OutVT.POV.Location = Drawn.TransformPosition(Shape.Eye);
		OutVT.POV.Rotation = (Drawn.GetRotation() * FRotator(Shape.EyePitch, 0, 0).Quaternion()).Rotator();
	}
	else
	{
		// Yön yataydır: araç yatarken ufuk düz kalır.
		const double Nose = Drawn.GetRotation().Rotator().Yaw;
		Heading = Before == Entity ? Heading + FMath::FindDeltaAngleDegrees(Heading, Nose) * (1 - FMath::Exp(-4.0 * DeltaTime)) : Nose;
		if (Player->Distance <= 0) Player->Distance = FMath::Max(Shape.Distance, 300.0) / 100;
		const FVector Focus = Drawn.TransformPosition(Shape.Focus);
		const FVector Out = FRotator(Player->Above, Heading + 180 + Player->Around, 0).Vector();
		FVector Eye = Focus + Out * Player->Distance * 100;
		FSimEarth::KeepClear(*Entity, Focus, Eye);
		OutVT.POV.FOV = Player->Fov;
		OutVT.POV.Location = Eye;
		OutVT.POV.Rotation = (Focus - Eye).Rotation();
	}
	Before = Entity;
}

// --- Yazılar ---

void AScenarioHud::Write(const FString& Text, double X, double Y, int32 Size, const FLinearColor& Color)
{
	static const TStrongObjectPtr<UFont> Font(LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto")));
	FCanvasTextItem Item(FVector2D(X, Y), FText::FromString(Text), FSlateFontInfo(Font.Get(), Size), Color);
	Item.EnableShadow(FLinearColor(0, 0, 0, 0.7f));
	Canvas->DrawItem(Item);
}

void AScenarioHud::DrawHUD()
{
	Super::DrawHUD();
	const auto* Player = Cast<AScenarioPlayer>(PlayerOwner);
	const auto* Mode = GetWorld()->GetAuthGameMode<AScenarioMode>();
	const auto* Sim = GetWorld()->GetSubsystem<USimWorldSubsystem>();
	if (!Player || !Canvas || !Mode || !Sim || (Player->GetShot() && !Player->GetShot()->bHud)) return;
	const double U = Canvas->SizeY / 900.0;
	const auto Size = [U](double Points) { return FMath::Max(8, FMath::RoundToInt32(Points * U)); };
	if (!Mode->GetProblem().IsEmpty()) return Write(TEXT("Senaryo kurulamadı: ") + Mode->GetProblem(), 24 * U, 24 * U, Size(14), FLinearColor(1, 0.35f, 0.25f));

	if (Player->View == AScenarioPlayer::EView::Pod && Player->GetWatched()) return Player->Pod.Draw(*Canvas, *Player->GetWatched());

	const FVector Eye = Player->PlayerCameraManager->GetCameraLocation(), Look = Player->PlayerCameraManager->GetCameraRotation().Vector();
	const ASimEntity* Inside = Player->View == AScenarioPlayer::EView::Eye ? Player->GetWatched() : nullptr;
	if (Player->bLabels)
		for (const ASimEntity* Entity : Sim->GetEntities())
		{
			const FVector At = Entity->GetActorLocation();
			const double Far = FVector::Dist(At, Eye) / 100;
			if (((At - Eye) | Look) <= 0 || Far > 60000 || (Entity == Player->GetWatched() && Player->View != AScenarioPlayer::EView::Free)) continue;
			if (Inside)
			{
				// Gösterge panelinin arkasında kalan varlığın simgesi panelin üstüne çizilmez.
				const FRotator Way = Inside->GetDrawnBody().InverseTransformVectorNoScale(At - Eye).Rotation();
				if (Way.Pitch < -4 && FMath::Abs(Way.Yaw) < 40) continue;
			}
			const FVector P = Project(At);
			const FLinearColor Color = SideColor(*Entity);
			// Simge varlığı örtmesin diye üstünde durur, ince bir çizgi yerini gösterir.
			const double Side = (Far < 8000 ? 58 : 44) * U, Stem = 16 * U, Middle = P.Y - Stem - Side * 0.36;
			DrawLine(P.X, P.Y, P.X, P.Y - Stem, Color, 1.5f * U);
			FSymbolSheet::Get().Draw(*Canvas, *Entity, FVector2D(P.X, Middle), Side);
			Write(Entity->GetCallSign(), P.X + Side * 0.42, Middle - 11 * U, Size(9), Color);
			Write(Far < 1000 ? FString::Printf(TEXT("%.0f m"), Far) : FString::Printf(TEXT("%.1f km"), Far / 1000), P.X + Side * 0.42, Middle + 2 * U, Size(7), Color);
		}

	FDateTime Clock;
	if (Sim->GetClock(Clock))
	{
		const FString Rate = Sim->GetRate() == 0 ? TEXT("durdu") : FString::Printf(TEXT("x%g"), Sim->GetRate());
		Write(Sim->GetScenarioName(), 24 * U, 18 * U, Size(14));
		Write(Clock.ToString(TEXT("%d.%m.%Y  %H:%M:%S   ")) + (Player->GetShot() ? FString() : Rate), 24 * U, 42 * U, Size(10), FLinearColor(0.75f, 0.8f, 0.88f));
	}
	if (const ASimEntity* Entity = Player->GetWatched(); Entity && Player->View != AScenarioPlayer::EView::Free)
	{
		const double Y = Canvas->SizeY - 92 * U, Speed = Entity->GetVelocity().Size() / 100;
		const bool bAir = Entity->HasReadout(TEXT("radar_altitude"));
		const double X = 104 * U;
		FSymbolSheet::Get().Draw(*Canvas, *Entity, FVector2D(58 * U, Y + 31 * U), 92 * U);
		Write(Entity->GetCallSign(), X, Y - 3 * U, Size(17));
		Write(Entity->GetDisplayName() + (Entity->GetTask().IsEmpty() ? FString() : TEXT("   görev: ") + Entity->GetTask()), X, Y + 24 * U, Size(10), FLinearColor(0.75f, 0.8f, 0.88f));
		FString Line = FString::Printf(TEXT("%.0f km/sa"), Speed * 3.6);
		if (bAir) Line += FString::Printf(TEXT("   yerden %.0f m"), FMath::Max(0.0, Entity->GetReadout(TEXT("radar_altitude"))));
		if (Entity->HasReadout(TEXT("load_factor"))) Line += FString::Printf(TEXT("   %.1f g"), Entity->GetReadout(TEXT("load_factor")));
		Write(Line, X, Y + 44 * U, Size(11));
	}
	const bool bFree = Player->View == AScenarioPlayer::EView::Free;
	if (Player->bHelp) Write(FString(bFree ? TEXT("W A S D: gez   E / Q: yüksel / alçal   fare: bak   Shift: hızlı   tekerlek: gezme hızı   sol tık: ortadaki varlığa bağlan   F: son varlığa dön   ") : TEXT("F: serbest gez   C: kamera   fare: çevresinde dön   tekerlek: uzaklık   Boşluk: durdur   ")) +
		TEXT("Tab: sonraki varlık   Y: gece görüş, ısı   Z / X: yavaş / hızlı   L: etiketler   H: bu yazı"), 24 * U, Canvas->SizeY - 22 * U, Size(8), FLinearColor(0.7f, 0.74f, 0.8f));
}

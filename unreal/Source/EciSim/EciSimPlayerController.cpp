#include "EciSimPlayerController.h"

#include "Async/Async.h"
#include "EciSimGameMode.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "ImageUtils.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RHI.h"
#include "SimEarth.h"
#include "SimEntity.h"
#include "SimSensorFeed.h"
#include "SimWorldSubsystem.h"
#include "UnrealClient.h"

namespace
{
	constexpr double DemoWarmUp = 5;  // s; dokular, ışık ve pozlama oturur
	std::atomic<int32> FramesInHand{0};
}

AEciSimPlayerController::AEciSimPlayerController()
{
	PlayerCameraManagerClass = ASimCameraManager::StaticClass();
}

ASimEntity* AEciSimPlayerController::GetVehicle() const
{
	return Cast<ASimEntity>(GetPawn());
}

bool AEciSimPlayerController::IsAircraft(const ASimEntity& Vehicle)
{
	return Vehicle.HasControl(TEXT("pitch"));
}

bool AEciSimPlayerController::IsPerson(const ASimEntity& Vehicle)
{
	return Vehicle.HasControl(TEXT("move_forward"));
}

bool AEciSimPlayerController::IsDrone(const ASimEntity& Vehicle)
{
	return Vehicle.HasControl(TEXT("stick_throttle"));
}

void AEciSimPlayerController::Park(ASimEntity& Vehicle)
{
	// Havadaki helikopter olduğu yerde askıda bekler, yerdekinin kolektifi iner.
	if (Vehicle.IsHelicopter()) return Vehicle.Guide(0, 0, 0, 0);
	for (const TCHAR* Control : {TEXT("move_forward"), TEXT("move_right"), TEXT("turn"), TEXT("stick_forward"), TEXT("stick_right"), TEXT("stick_yaw"), TEXT("stick_throttle")})
		if (Vehicle.HasControl(Control)) Vehicle.Send(Control, 0);
	Vehicle.SendEngines(TEXT("throttle"), 0);
	for (const TCHAR* Brake : {TEXT("brake"), TEXT("brake_left"), TEXT("brake_right")})
		if (Vehicle.HasControl(Brake)) Vehicle.Send(Brake, 1);
}

void AEciSimPlayerController::BeginPlay()
{
	Super::BeginPlay();
	const TCHAR* Args = FCommandLine::Get();
	bDemo = FParse::Param(Args, TEXT("SimDeneme"));
	FParse::Value(Args, TEXT("SimKamera="), CameraMode);
	Shots = FSimShot::FromCommandLine(Args);
	bAirStart = FParse::Param(Args, TEXT("SimHava"));
	SetInputMode(FInputModeGameOnly());

	Groups = {{TEXT("Uçak")}, {TEXT("Helikopter")}, {TEXT("Kara aracı")}, {TEXT("İnsansız hava aracı")}, {TEXT("Kişi")}};
	for (const FSimTypeInfo& Info : GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetCatalogue())
	{
		const int32 Group = Info.bUnmanned || Info.Motion == TEXT("multirotor") ? 3 : Info.Motion == TEXT("fixed_wing") ? 0 : Info.Motion == TEXT("helicopter") ? 1 : Info.Motion == TEXT("ground") ? 2 : 4;
		Groups[Group].Types.Add(Info);
	}
	Groups.RemoveAll([](const FGroup& G) { return G.Types.IsEmpty(); });
	for (FGroup& Group : Groups) Group.Types.Sort([](const FSimTypeInfo& A, const FSimTypeInfo& B) { return A.Name < B.Name; });

	if (FString File; FParse::Value(Args, TEXT("SimDemo="), File))
	{
		Demo = FSimDemo::Load(File);
		FParse::Value(Args, TEXT("SimKayit="), Reel);
		FParse::Value(Args, TEXT("SimKayitAdim="), ReelStep);
		FParse::Value(Args, TEXT("SimKayitBas="), ReelFrom);
		FParse::Value(Args, TEXT("SimKayitSon="), ReelTo);
		if (Demo) StartDemo();
		if (Demo) return;
	}
	FString Type;
	if (FParse::Value(Args, TEXT("SimArac="), Type)) Choose(Type);
	if (!GetVehicle() && Shots.IsEmpty() && !Groups.IsEmpty()) Take(Groups[0].Types[0]);
	FString Fit;
	if (FParse::Value(Args, TEXT("SimDonanim="), Fit) && GetVehicle()) Message = GetVehicle()->AttachFit(Fit);
	if (bAirStart && GetVehicle() && (IsAircraft(*GetVehicle()) || GetVehicle()->IsHelicopter())) StartInAir(*GetVehicle());
}

void AEciSimPlayerController::Choose(const FString& Type)
{
	for (const FGroup& Group : Groups)
		if (const FSimTypeInfo* Found = Group.Types.FindByPredicate([&](const FSimTypeInfo& T) { return T.Id == Type; })) return Take(*Found);
	UE_LOG(LogTemp, Warning, TEXT("'%s' adında tür yok"), *Type);
}

void AEciSimPlayerController::SetSun(double HeightDeg)
{
	GetWorld()->GetAuthGameMode<AEciSimGameMode>()->SetSun(HeightDeg);
}

const FSimEarth* AEciSimPlayerController::GetEarth() const
{
	const auto* Mode = GetWorld()->GetAuthGameMode<AEciSimGameMode>();
	return Mode ? Mode->GetEarth() : nullptr;
}

void AEciSimPlayerController::AwaitWorld()
{
	const ASimEntity* Vehicle = GetVehicle();
	if (!GetEarth() || !Vehicle || FVector::Dist(Vehicle->GetActorLocation(), WaitedAt) < 150000) return;
	WaitedAt = Vehicle->GetActorLocation();
	bWaiting = true;
	WaitingSince = LoadedSince = FPlatformTime::Seconds();
	GetWorld()->GetSubsystem<USimWorldSubsystem>()->SetRate(0);
}

void AEciSimPlayerController::StepWaiting()
{
	if (!bWaiting) return;
	const double Now = FPlatformTime::Seconds();
	if (!GetEarth()->IsLoaded()) LoadedSince = Now;
	// Döşemeler kamera yerine varınca istenir: ilk saniyelerde "hepsi yüklü" görünebilir.
	if ((Now - WaitingSince < 5 || Now - LoadedSince < 1.5) && Now - WaitingSince < 90) return;
	bWaiting = false;
	GetWorld()->GetSubsystem<USimWorldSubsystem>()->SetRate(1);
	UE_LOG(LogTemp, Display, TEXT("dünya %.0f s'de yüklendi%s"), Now - WaitingSince, GetEarth()->IsLoaded() ? TEXT("") : TEXT(" (EKSİK)"));
}

void AEciSimPlayerController::StepLook(float DeltaTime)
{
	float X = 0, Y = 0;
	GetInputMouseDelta(X, Y);
	if (WasInputKeyJustPressed(EKeys::Y)) USimSensorFeed::NextMode(IsInputKeyDown(EKeys::LeftShift) ? -1 : 1);
	if (CameraMode == 3)
	{
		Pod.Slew(X, Y);
		Pod.Zoom((WasInputKeyJustPressed(EKeys::MouseScrollUp) ? 1 : 0) - (WasInputKeyJustPressed(EKeys::MouseScrollDown) ? 1 : 0));
		if (WasInputKeyJustPressed(EKeys::LeftMouseButton)) Pod.ToggleLock();
		return;
	}
	const double Now = GetWorld()->GetRealTimeSeconds();
	if (X != 0 || Y != 0) LookedAt = Now;
	const bool bEye = CameraMode == 1;
	Look.X = bEye ? FMath::Clamp(Look.X + X * 1.6, -140.0, 140.0) : FMath::UnwindDegrees(Look.X + X * 2);
	Look.Y = FMath::Clamp(Look.Y + Y * 1.6, bEye ? -60.0 : -70.0, bEye ? 70.0 : 30.0);
	// Fare bırakılınca bakış öne döner; duran aracın çevresinde kalır.
	const ASimEntity* Vehicle = GetVehicle();
	if (Now - LookedAt > 2.5 && Vehicle && (bEye || Vehicle->GetVelocity().Size() > 200)) Look *= FMath::Exp(-2.5 * DeltaTime);
	if (WasInputKeyJustPressed(EKeys::MouseScrollUp)) Zoom = FMath::Max(0.4, Zoom / 1.15);
	if (WasInputKeyJustPressed(EKeys::MouseScrollDown)) Zoom = FMath::Min(6.0, Zoom * 1.15);
}

void AEciSimPlayerController::Turn(ASimEntity& Vehicle, const TCHAR* Switch)
{
	if (!Vehicle.Send(Switch, Vehicle.GetReadout(Switch) + 1).IsEmpty()) Message = Vehicle.Send(Switch, 0);
}

void AEciSimPlayerController::SwitchLights(ASimEntity& Vehicle)
{
	const auto Toggle = [&](const FKey& Key, const TCHAR* Position)
	{
		if (WasInputKeyJustPressed(Key)) Message = Vehicle.Send(TEXT("indicator"), 0, Vehicle.GetReadoutText(TEXT("indicator")) == Position ? TEXT("kapali") : Position);
	};
	if (Vehicle.HasControl(TEXT("headlights")))
	{
		if (WasInputKeyJustPressed(EKeys::L)) Turn(Vehicle, TEXT("headlights"));
		if (WasInputKeyJustPressed(EKeys::K)) Turn(Vehicle, TEXT("cabin_light"));
		Toggle(EKeys::Z, TEXT("sol"));
		Toggle(EKeys::X, TEXT("sag"));
		Toggle(EKeys::V, TEXT("dortlu"));
		return;
	}
	const TPair<FKey, const TCHAR*> Switches[] = {{EKeys::One, TEXT("landing_light")}, {EKeys::Two, TEXT("nav_lights")}, {EKeys::Three, TEXT("strobe")}, {EKeys::Four, TEXT("cockpit_light")}};
	for (const auto& [Key, Name] : Switches)
		if (WasInputKeyJustPressed(Key) && Vehicle.HasControl(Name)) Turn(Vehicle, Name);
}

void AEciSimPlayerController::Dispense(ASimEntity& Vehicle)
{
	for (const auto& [Key, Name] : {TPair<FKey, const TCHAR*>(EKeys::X, TEXT("flare")), TPair<FKey, const TCHAR*>(EKeys::Z, TEXT("chaff"))})
		if (WasInputKeyJustPressed(Key)) Message = Vehicle.HasControl(Name) ? Vehicle.Send(Name, 1) : FString(TEXT("bu araçta aldatıcı yok"));
}

void AEciSimPlayerController::StartShot()
{
	const FSimShot& Shot = Shots[ShotIndex];
	ShotStart = GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetSimTime();
	FramesAfterShot = -1;
	FlushPressedKeys();
	bChoosing = false;
	if (!Shot.Type.IsEmpty()) Choose(Shot.Type);
	ASimEntity* Vehicle = GetVehicle();
	if (!Vehicle) return;
	CameraMode = Shot.Camera;
	SimSensor::SetMode(static_cast<ESimSensor>(FMath::Clamp(Shot.Sensor, 0, static_cast<int32>(ESimSensor::Num) - 1)));
	Pod.Reset();
	if (CameraMode == 3) Pod.Aim(Shot.Aim, Shot.Fov);
	TArray<FString> Lines;
	Shot.Console.ParseIntoArray(Lines, TEXT("|"));
	for (const FString& Line : Lines) ConsoleCommand(Line);
	SetSun(Shot.Sun);
	Look = FVector2D::ZeroVector;
	Vehicle->ResetToStart();
	ResetInput();
	if (!Shot.Fit.IsEmpty()) Message = Vehicle->AttachFit(Shot.Fit);
	bDemo = Shot.Keys.IsEmpty();
	bAirStart = Shot.bAir;
	if (Shot.bAir) StartInAir(*Vehicle);
	else if (Shot.Speed >= 0)
	{
		Vehicle->LaunchFromStart(Shot.Height, Shot.Speed);
		ResetInput();
		Throttle = Vehicle->GetReadout(TEXT("trim_throttle"));
	}
	AwaitWorld();
	for (const auto& [Name, Value] : Shot.Commands)
	{
		const FString Reason = Value.IsNumeric() ? Vehicle->Send(Name, FCString::Atod(*Value)) : Vehicle->Send(Name, 0, Value);
		if (!Reason.IsEmpty()) UE_LOG(LogTemp, Warning, TEXT("çekim %s: %s: %s"), *Shot.File, *Name, *Reason);
	}
}

void AEciSimPlayerController::StepShots()
{
	if (Shots.IsEmpty()) return;
	if (ShotIndex < 0)
	{
		ShotIndex = 0;
		StartShot();
	}
	const FSimShot* Shot = GetShot();
	if (Shot)
	{
		for (const FKey& Key : Shot->Keys) Hold(Key, true);
		if (GetEarth()) return StepWorldShot(*Shot);
		// Beklenen süre çizilmez; ışığın ve pozlamanın oturması için son saniye yeter.
		const double Left = Shot->Time - (GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetSimTime() - ShotStart);
		if (GetWorld()->GetGameViewport()) GetWorld()->GetGameViewport()->bDisableWorldRendering = Left > 1;
		if (Left > 0.5) ShotClock = FPlatformTime::Seconds();
		if (FramesAfterShot < 0 && Left <= 0)
		{
			const double Real = FPlatformTime::Seconds() - ShotClock;
			UE_LOG(LogTemp, Display, TEXT("çekim %s: kare %.1f ms, ekran kartı %.1f ms"), *FPaths::GetBaseFilename(Shot->File), 1000 * Real / FMath::Max(1.0, FMath::Min(Shot->Time, 0.5) * 60), FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
			FScreenshotRequest::RequestScreenshot(Shot->File, Shot->bHud, false);
			FramesAfterShot = 0;
		}
		else if (FramesAfterShot >= 0 && ++FramesAfterShot > 2)
		{
			if (Shots.IsValidIndex(++ShotIndex)) StartShot();
			else FramesAfterShot = 0;
		}
	}
	else if (++FramesAfterShot > 10) FPlatformMisc::RequestExit(false);  // son dosyanın yazılması beklenir
}

void AEciSimPlayerController::StepWorldShot(const FSimShot& Shot)
{
	auto* Sim = GetWorld()->GetSubsystem<USimWorldSubsystem>();
	const double Now = FPlatformTime::Seconds();
	if (bWaiting) return;
	if (FramesAfterShot < 0)
	{
		if (Shot.Time - (Sim->GetSimTime() - ShotStart) > 0) return void(ShotClock = LoadedSince = Now);
		// An gelince zaman durur; araç yer değiştirdiyse çevresi yüklenir, ışık ve pozlama oturur.
		Sim->SetRate(0);
		if (!GetEarth()->IsLoaded()) LoadedSince = Now;
		if ((Now - ShotClock < 4 || Now - LoadedSince < 2) && Now - ShotClock < 90) return;
		UE_LOG(LogTemp, Display, TEXT("çekim %s: %.0f s sonra%s"), *FPaths::GetBaseFilename(Shot.File), Now - ShotClock, GetEarth()->IsLoaded() ? TEXT("") : TEXT(" (EKSİK)"));
		FScreenshotRequest::RequestScreenshot(Shot.File, Shot.bHud, false);
		FramesAfterShot = 0;
		return;
	}
	if (++FramesAfterShot <= 2) return;
	Sim->SetRate(1);
	if (!Meter.Step(*GetWorld(), Shot.Measure, FPaths::GetBaseFilename(Shot.File))) return;
	if (Shots.IsValidIndex(++ShotIndex)) StartShot();
	else FramesAfterShot = 0;
}

double AEciSimPlayerController::GetDemoTime() const
{
	return GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetSimTime() - DemoStart;
}

void AEciSimPlayerController::StartDemo()
{
	Choose(Demo->Type);
	ASimEntity* Vehicle = GetVehicle();
	if (!Vehicle || Vehicle->GetTypeId() != Demo->Type || !IsAircraft(*Vehicle))
	{
		UE_LOG(LogTemp, Error, TEXT("demo: '%s' lövyeli bir uçak değil"), *Demo->Type);
		Demo.Reset();
		return;
	}
	if (!Demo->Fit.IsEmpty()) Message = Vehicle->AttachFit(Demo->Fit);
	for (const auto& [Name, Value] : Demo->Commands)
	{
		const FString Reason = Value.IsNumeric() ? Vehicle->Send(Name, FCString::Atod(*Value)) : Vehicle->Send(Name, 0, Value);
		if (!Reason.IsEmpty()) UE_LOG(LogTemp, Warning, TEXT("demo: %s: %s"), *Name, *Reason);
	}
	SetSun(Demo->Sun);
	AwaitWorld();
	DemoStart = GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetSimTime() + DemoWarmUp;
	if (Reel.IsEmpty()) return;
	UGameViewportClient::OnScreenshotCaptured().AddWeakLambda(this, [this](int32 Width, int32 Height, const TArray<FColor>& Pixels)
	{
		// Sıkıştırma arka planda; kareler birikip belleği doldurmasın diye sırada en çok 12 tane tutulur.
		while (FramesInHand > 12) FPlatformProcess::Sleep(0.002f);
		++FramesInHand;
		const FString File = Reel / FString::Printf(TEXT("%05d.jpg"), Reeled++);
		AsyncTask(ENamedThreads::AnyBackgroundThreadNormalTask, [File, Width, Height, Picture = TArray64<FColor>(Pixels)]
		{
			TArray64<uint8> Packed;
			const FImageView Image(Picture.GetData(), Width, Height);
			if (!FImageUtils::CompressImage(Packed, TEXT("jpg"), Image, 94) || !FFileHelper::SaveArrayToFile(Packed, *File)) UE_LOG(LogTemp, Error, TEXT("demo karesi yazılamadı: %s"), *File);
			--FramesInHand;
		});
	});
}

void AEciSimPlayerController::StepDemo(float DeltaTime)
{
	ASimEntity& Vehicle = *GetVehicle();
	StepWaiting();
	const double Now = GetDemoTime();
	if (const FSimEarth* Earth = GetEarth())
	{
		// Senaryo deneme sahasının pistinden kalkar; aynı uçuş Konya pistinin başına ve yönüne taşınır.
		FSimEarth::FPlace Place;
		if (Earth->GetStart(TEXT("fixed_wing"), Place)) Demo->Course = FTransform(FVector(14000, -40000, 0)) * Earth->Place(Place);
		Demo->Floor = [Earth](const FVector& At) { return Earth->GroundUnder(At).Get(-1e9); };
	}
	Demo->Fly(Vehicle, Now, DeltaTime);
	PlayerCameraManager->SetManualCameraFade(Demo->Shade(Now), FLinearColor::Black, false);
	if (const int32 Second = FMath::FloorToInt32(Now); Second != DemoSecond)
	{
		DemoSecond = Second;
		const FVector At = Vehicle.GetActorLocation() / 100;
		UE_LOG(LogTemp, Display, TEXT("demo %3.0f s: konum %.0f %.0f, yerden %.0f m, %.0f m/s, burun %.0f, yatış %.0f, %.1f g, hücum %.0f, gaz %.2f"), Now, At.X, At.Y, Vehicle.GetReadout(TEXT("radar_altitude")),
			Vehicle.GetReadout(TEXT("airspeed")), Vehicle.GetReadout(TEXT("pitch")), Vehicle.GetReadout(TEXT("roll")), Vehicle.GetReadout(TEXT("load_factor")), Vehicle.GetReadout(TEXT("alpha")), Vehicle.GetEngines(TEXT("throttle_position")));
	}
	const bool bOver = Now >= FMath::Min(Demo->Length, ReelTo) || WasInputKeyJustPressed(EKeys::Escape);
	if (!Reel.IsEmpty() && !bOver)
	{
		// Yazılmayacak kareler çizilmez; önizlemede son on, aralık başında son iki saniye ışığın oturması için çizilir.
		const bool bWrite = Now >= ReelFrom;
		const int32 Left = bWrite ? ReelStep - 1 - ReelFrame++ % ReelStep : 0;
		if (UGameViewportClient* Viewport = GetWorld()->GetGameViewport()) Viewport->bDisableWorldRendering = Left > 10 || (ReelFrom > 0 && Now > -DemoWarmUp + 1 && Now < ReelFrom - 2);
		if (bWrite && Left == 0) FScreenshotRequest::RequestScreenshot(FString(), true, false);
	}
	if (!bOver) return;
	if (!Reel.IsEmpty() || FApp::IsBenchmarking())
	{
		if (FramesInHand == 0 && ++FramesAfterShot > 10) FPlatformMisc::RequestExit(false);
		return;
	}
	// Canlı izlemede demo bitince uçak izleyene kalır.
	Demo.Reset();
	PlayerCameraManager->StopCameraFade();
	CameraMode = 0;
	ResetInput();
}

void AEciSimPlayerController::Take(const FSimTypeInfo& Type)
{
	ASimEntity* Old = GetVehicle();
	if (Old && Old->GetTypeId() == Type.Id) return;
	if (Old && (!IsAircraft(*Old) || Old->GetReadout(TEXT("gear_down")) != 0)) Park(*Old);
	ASimEntity* New = GetWorld()->GetAuthGameMode<AEciSimGameMode>()->Bring(Type, Old);
	if (!New) return;
	Possess(New);
	ResetInput();
	Look = FVector2D::ZeroVector;
	FitIndex = 0;
	if (HelpUntil < 1e9) HelpUntil = GetWorld()->GetRealTimeSeconds() + 20;
	AwaitWorld();
}

void AEciSimPlayerController::NextVehicle(int32 Step)
{
	TArray<const FSimTypeInfo*> All;
	int32 Now = 0;
	for (const FGroup& Group : Groups)
		for (const FSimTypeInfo& Type : Group.Types)
		{
			if (GetVehicle() && Type.Id == GetVehicle()->GetTypeId()) Now = All.Num();
			All.Add(&Type);
		}
	if (!All.IsEmpty()) Take(*All[(Now + Step + All.Num()) % All.Num()]);
}

void AEciSimPlayerController::StepList()
{
	if (!bChoosing)
	{
		if (!WasInputKeyJustPressed(EKeys::Enter)) return;
		bChoosing = true;
		if (ASimEntity* Vehicle = GetVehicle())
		{
			// Liste açıkken tuşlar araca gitmez: kumandalar ortalanır.
			for (const TCHAR* Control : {TEXT("pitch"), TEXT("roll"), TEXT("yaw"), TEXT("steer"), TEXT("move_forward"), TEXT("move_right"), TEXT("turn"), TEXT("stick_forward"), TEXT("stick_right"), TEXT("stick_yaw"), TEXT("stick_throttle")})
				if (Vehicle->HasControl(Control)) Vehicle->Send(Control, 0);
			if (Vehicle->HasControl(TEXT("steer"))) Vehicle->SendEngines(TEXT("throttle"), 0);
			for (int32 I = 0; I < Groups.Num(); ++I)
				if (const int32 Row = Groups[I].Types.IndexOfByPredicate([&](const FSimTypeInfo& T) { return T.Id == Vehicle->GetTypeId(); }); Row != INDEX_NONE) Mark = {I, Row};
		}
		return;
	}
	if (WasInputKeyJustPressed(EKeys::Escape)) bChoosing = false;
	const auto Pressed = [this](const FKey& A, const FKey& B) { return WasInputKeyJustPressed(A) || WasInputKeyJustPressed(B) ? 1 : 0; };
	Mark.X = (Mark.X + Pressed(EKeys::Right, EKeys::D) - Pressed(EKeys::Left, EKeys::A) + Groups.Num()) % Groups.Num();
	const int32 Rows = Groups[Mark.X].Types.Num();
	Mark.Y = (FMath::Min(Mark.Y, Rows - 1) + Pressed(EKeys::Down, EKeys::S) - Pressed(EKeys::Up, EKeys::W) + Rows) % Rows;
	if (Pressed(EKeys::Enter, EKeys::SpaceBar))
	{
		bChoosing = false;
		Take(Groups[Mark.X].Types[Mark.Y]);
	}
}

void AEciSimPlayerController::ResetInput()
{
	const ASimEntity& Vehicle = *GetVehicle();
	Steer = 0;
	Stick = FVector::ZeroVector;
	Gaze = FVector2D::ZeroVector;
	Throttle = Vehicle.IsHelicopter() ? Vehicle.GetReadout(TEXT("collective_position")) : Vehicle.GetEngines(TEXT("throttle_position"));
	GuideSpeed = Vehicle.GetReadout(TEXT("indicated_airspeed"));
	if (GuideSpeed < 5) GuideSpeed = 0;
	Message.Empty();
}

void AEciSimPlayerController::StartInAir(ASimEntity& Aircraft)
{
	const bool bHelicopter = Aircraft.IsHelicopter();
	const auto [Place, Heading, Spacing] = GetWorld()->GetAuthGameMode<AEciSimGameMode>()->GetAirStart(bHelicopter);
	if (bHelicopter) Aircraft.PlaceAt(Place, Heading, 45);
	else if (Aircraft.HasReadout(TEXT("target_airspeed"))) Aircraft.PlaceAt(Place, Heading, 1.3 * Aircraft.GetReadout(TEXT("target_airspeed")));  // insansız uçak seyir hızının biraz üstünde
	else
	{
		// Uçağı küçük bir hücum açısıyla taşıyan ilk hız: Cessna'da 50, savaş uçağında 180 m/s dolayı.
		for (double Speed = 45; Speed < 200; Speed *= 1.1)
		{
			Aircraft.PlaceAt(Place, Heading, Speed);
			if (Aircraft.GetReadout(TEXT("trimmed")) != 0 && Aircraft.GetReadout(TEXT("alpha")) < 3) break;
		}
	}
	ResetInput();
	if (!bHelicopter) Throttle = Aircraft.GetReadout(TEXT("trim_throttle"));
	Aircraft.ApplyVisual(1);
	AwaitWorld();
}

void AEciSimPlayerController::NextFit(ASimEntity& Vehicle)
{
	// Sıra: boş, varsayılan donanım, sonra türe uyan paketler. Aynı sonucu veren adım atlanır.
	const TArray<FString> Fits = Vehicle.GetFits();
	const auto Names = [&Vehicle]
	{
		FString Text;
		for (const FSimEquipment& Item : Vehicle.GetEquipment()) Text += Item.Mount + Item.Equipment;
		return Text;
	};
	const FString Before = Names();
	for (int32 I = 0; I <= Fits.Num(); ++I)
	{
		FitIndex = (FitIndex + 1) % (Fits.Num() + 1);
		if (FitIndex == Fits.Num())
		{
			for (const FSimEquipment& Item : Vehicle.GetEquipment()) Message = Vehicle.Detach(Item.Mount);
		}
		else Message = Vehicle.AttachFit(Fits[FitIndex]);
		if (!Message.IsEmpty() || Names() != Before) return;
	}
}

void AEciSimPlayerController::PlayerTick(float DeltaTime)
{
	Super::PlayerTick(DeltaTime);
	if (Demo && GetVehicle()) return StepDemo(DeltaTime);
	StepWaiting();
	StepList();
	if (WasInputKeyJustPressed(EKeys::Tab)) NextVehicle(IsInputKeyDown(EKeys::LeftShift) ? -1 : 1);
	StepShots();
	ASimEntity* Vehicle = GetVehicle();
	if (!Vehicle || bChoosing) return;
	StepLook(DeltaTime);

	if (WasInputKeyJustPressed(EKeys::C)) CameraMode = (CameraMode + 1) % (FSimPod::Has(*Vehicle) ? 4 : 3);
	if (CameraMode == 3 && !FSimPod::Has(*Vehicle)) CameraMode = 0;
	if (!GetShot()) FSimPod::SwitchView(CameraMode == 3);
	if (WasInputKeyJustPressed(EKeys::BackSpace))
	{
		Vehicle->ResetToStart();
		ResetInput();
		if (!Vehicle->IsHelicopter()) Throttle = 0;
	}
	if (WasInputKeyJustPressed(EKeys::T)) NextFit(*Vehicle);
	if (WasInputKeyJustPressed(EKeys::U))
	{
		constexpr double Heights[] = {48, 6, -12};  // öğle, akşamüstü, gece
		SunStep = (SunStep + 1) % 3;
		SetSun(Heights[SunStep]);
	}
	if (WasInputKeyJustPressed(EKeys::F1)) HelpUntil = IsHelpShown() ? 0 : 1e12;
	SwitchLights(*Vehicle);

	if (bDemo) PressDemoKeys(*Vehicle);
	if (IsAircraft(*Vehicle)) Fly(*Vehicle, DeltaTime);
	else if (Vehicle->IsHelicopter()) FlyHelicopter(*Vehicle, DeltaTime);
	else if (IsPerson(*Vehicle)) Walk(*Vehicle, DeltaTime);
	else if (IsDrone(*Vehicle)) FlyDrone(*Vehicle);
	else Drive(*Vehicle, DeltaTime);
}

void AEciSimPlayerController::Drive(ASimEntity& Vehicle, float DeltaTime)
{
	const auto Held = [this](const FKey& A, const FKey& B) { return IsInputKeyDown(A) || IsInputKeyDown(B) ? 1.0 : 0.0; };
	const double Speed = FMath::Max(FMath::Abs(Vehicle.GetReadout(TEXT("speed"))), 1.0);

	// Tuş açık-kapalıdır: tam basış yaklaşık 0,8 g'lik kırışa denk gelir, yoksa ön tekerlekler hızda kayar.
	double Wanted = Held(EKeys::Right, EKeys::D) - Held(EKeys::Left, EKeys::A);
	const double Wheel = GetInputAnalogKeyState(EKeys::Gamepad_LeftX);
	if (FMath::Abs(Wheel) > 0.1) Wanted = Wheel * FMath::Abs(Wheel);
	Wanted *= FMath::Min(1.0, 35 / (Speed * Speed) + 0.03);
	Steer += FMath::Clamp(Wanted - Steer, -2.5 * DeltaTime, 2.5 * DeltaTime);

	Vehicle.Send(TEXT("steer"), Steer);
	Vehicle.Send(TEXT("throttle"), FMath::Max(Held(EKeys::Up, EKeys::W), static_cast<double>(GetInputAnalogKeyState(EKeys::Gamepad_RightTriggerAxis))));
	Vehicle.Send(TEXT("brake"), FMath::Max(Held(EKeys::Down, EKeys::S), static_cast<double>(GetInputAnalogKeyState(EKeys::Gamepad_LeftTriggerAxis))));

	if (WasInputKeyJustPressed(EKeys::J) && Vehicle.HasControl(TEXT("smoke"))) Message = Vehicle.Send(TEXT("smoke"), 1);
	const TPair<FKey, const TCHAR*> Gears[] = {{EKeys::One, TEXT("P")}, {EKeys::Two, TEXT("R")}, {EKeys::Three, TEXT("N")}, {EKeys::Four, TEXT("D")}};
	for (const auto& [Key, Gear] : Gears)
		if (WasInputKeyJustPressed(Key)) Message = Vehicle.Send(TEXT("gear"), 0, Gear);
	if (WasInputKeyJustPressed(EKeys::E)) Message = Vehicle.Send(TEXT("engine"), Vehicle.GetReadout(TEXT("engine_running")) != 0 ? 0 : 1);
	if (WasInputKeyJustPressed(EKeys::SpaceBar)) Message = Vehicle.Send(TEXT("parking_brake"), 1);
	if (WasInputKeyJustReleased(EKeys::SpaceBar)) Message = Vehicle.Send(TEXT("parking_brake"), 0);
	if (WasInputKeyJustPressed(EKeys::O))
	{
		const double Open = Vehicle.GetReadout(TEXT("door_open")) > 0 ? 0 : 1;
		for (const TCHAR* Door : {TEXT("door_on"), TEXT("door_orta"), TEXT("door_arka")})
			if (Vehicle.HasControl(Door)) Message = Vehicle.Send(Door, Open);
	}
}

void AEciSimPlayerController::Fly(ASimEntity& Aircraft, float DeltaTime)
{
	const auto Held = [this](const FKey& A, const FKey& B) { return IsInputKeyDown(A) || IsInputKeyDown(B) ? 1.0 : 0.0; };
	const auto Analog = [this](const FKey& Key) { const double V = GetInputAnalogKeyState(Key); return FMath::Abs(V) > 0.1 ? V * FMath::Abs(V) : 0.0; };
	const bool bGround = Aircraft.GetReadout(TEXT("radar_altitude")) < 0.3;

	// Lövye: aşağı ok çeker. Tuş açık-kapalı olduğu için komut yavaş artar; havada tam basış lövyenin %60'ıdır,
	// Shift tam lövye verir. Yerde burnu kaldırmak tam çekiş ister.
	const double Reach = bGround || IsInputKeyDown(EKeys::LeftShift) ? 1.0 : 0.6;
	const FVector Wanted(
		FMath::Clamp((Held(EKeys::Down, EKeys::S) - Held(EKeys::Up, EKeys::W)) * Reach - Analog(EKeys::Gamepad_LeftY), -1.0, 1.0),
		FMath::Clamp((Held(EKeys::Right, EKeys::D) - Held(EKeys::Left, EKeys::A)) * Reach + Analog(EKeys::Gamepad_LeftX), -1.0, 1.0),
		FMath::Clamp(Held(EKeys::E, EKeys::Gamepad_RightShoulder) - Held(EKeys::Q, EKeys::Gamepad_LeftShoulder), -1.0, 1.0));
	for (int32 I = 0; I < 3; ++I)
	{
		const double Rate = (FMath::Abs(Wanted[I]) < FMath::Abs(Stick[I]) ? 5.0 : 1.6) * DeltaTime;  // bırakınca çabuk ortalanır
		Stick[I] += FMath::Clamp(Wanted[I] - Stick[I], -Rate, Rate);
	}
	// İnsansız uçak uçuş bilgisayarıyla uçar; lövyeye dokunulunca kumanda kullanıcıya geçer, M geri verir.
	if (Aircraft.HasControl(TEXT("flight_mode")))
	{
		const bool bManual = Aircraft.GetReadoutText(TEXT("flight_mode")) == TEXT("el");
		if (WasInputKeyJustPressed(EKeys::M)) Message = Aircraft.Send(TEXT("flight_mode"), 0, bManual ? TEXT("tutma") : TEXT("el"));
		else if (!bManual && !Wanted.IsZero()) Message = Aircraft.Send(TEXT("flight_mode"), 0, TEXT("el"));
	}
	Aircraft.Send(TEXT("pitch"), Stick.X);
	Aircraft.Send(TEXT("roll"), Stick.Y);
	Aircraft.Send(TEXT("yaw"), Stick.Z);

	const double Lever = Held(EKeys::PageUp, EKeys::R) - Held(EKeys::PageDown, EKeys::F) + Analog(EKeys::Gamepad_RightTriggerAxis) - Analog(EKeys::Gamepad_LeftTriggerAxis);
	Throttle = FMath::Clamp(Throttle + 0.5 * Lever * DeltaTime, 0.0, 1.0);
	Aircraft.SendEngines(TEXT("throttle"), Throttle);
	const double Brake = Held(EKeys::SpaceBar, EKeys::Gamepad_FaceButton_Bottom);
	Aircraft.Send(TEXT("brake_left"), Brake);
	Aircraft.Send(TEXT("brake_right"), Brake);

	const auto Toggle = [&](const FKey& Key, const TCHAR* Control, const TCHAR* Readout)
	{
		if (WasInputKeyJustPressed(Key)) Message = Aircraft.Send(Control, Aircraft.GetReadout(Readout) != 0 ? 0 : 1);
	};
	Toggle(EKeys::G, TEXT("gear"), TEXT("gear_down"));
	Toggle(EKeys::B, TEXT("speedbrake"), TEXT("speedbrake"));
	Toggle(EKeys::P, TEXT("parking_brake"), TEXT("parking_brake"));
	Toggle(EKeys::N, TEXT("nose_wheel_steering"), TEXT("nose_wheel_steering"));
	if (WasInputKeyJustPressed(EKeys::V) && Aircraft.HasControl(TEXT("flaps")))
	{
		// Flap kolu üçte birlik basamaklarla iner, sonra toplanır.
		const double Flaps = Aircraft.GetReadout(TEXT("flaps"));
		Message = Aircraft.Send(TEXT("flaps"), Flaps > 0.99 ? 0 : FMath::Min(1.0, Flaps + 1.0 / 3));
	}
	if (WasInputKeyJustPressed(EKeys::I)) Message = Aircraft.SendEngines(TEXT("engine"), Aircraft.GetEngines(TEXT("engine_running")) != 0 ? 0 : 1);
	if (WasInputKeyJustPressed(EKeys::J)) Message = FString::Printf(TEXT("%d yük bırakıldı"), Aircraft.Jettison());
	Dispense(Aircraft);
	if (WasInputKeyJustPressed(EKeys::H)) StartInAir(Aircraft);
}

void AEciSimPlayerController::FlyHelicopter(ASimEntity& Helicopter, float DeltaTime)
{
	const auto Held = [this](const FKey& A, const FKey& B) { return IsInputKeyDown(A) || IsInputKeyDown(B) ? 1.0 : 0.0; };
	const auto Analog = [this](const FKey& Key) { const double V = GetInputAnalogKeyState(Key); return FMath::Abs(V) > 0.1 ? V * FMath::Abs(V) : 0.0; };
	const double Forward = FMath::Clamp(Held(EKeys::Up, EKeys::W) - Held(EKeys::Down, EKeys::S) + Analog(EKeys::Gamepad_LeftY), -1.0, 1.0);
	const double Right = FMath::Clamp(Held(EKeys::Right, EKeys::D) - Held(EKeys::Left, EKeys::A) + Analog(EKeys::Gamepad_LeftX), -1.0, 1.0);
	const double Turn = Held(EKeys::E, EKeys::Gamepad_RightShoulder) - Held(EKeys::Q, EKeys::Gamepad_LeftShoulder);
	const double Up = FMath::Clamp(Held(EKeys::PageUp, EKeys::R) - Held(EKeys::PageDown, EKeys::F) + Analog(EKeys::Gamepad_RightTriggerAxis) - Analog(EKeys::Gamepad_LeftTriggerAxis), -1.0, 1.0);
	const bool bShift = IsInputKeyDown(EKeys::LeftShift);

	if (WasInputKeyJustPressed(EKeys::M))
	{
		bAssist = !bAssist;
		Helicopter.ReleasePilot();
		Helicopter.HoldTrim();
		ResetInput();
	}
	if (bAssist)
	{
		const FString Manoeuvre = Helicopter.GetManoeuvre();
		const bool bLanding = Manoeuvre == TEXT("iniş") || Manoeuvre == TEXT("motorsuz iniş");
		const bool bStop = WasInputKeyJustPressed(EKeys::SpaceBar);
		// İniş, herhangi bir yön tuşuna basılana kadar pilottadır.
		if (!bLanding || bStop || Forward != 0 || Right != 0 || Turn != 0 || Up != 0)
		{
			if (bLanding) ResetInput();
			GuideSpeed = bStop ? 0 : FMath::Clamp(GuideSpeed + 8 * Forward * DeltaTime, -8.0, 70.0);
			if (Forward == 0 && FMath::Abs(GuideSpeed) < 1.5) GuideSpeed = 0;
			Helicopter.Guide(GuideSpeed, Right, Up * (bShift ? 8 : 4), Turn);
		}
		if (WasInputKeyJustPressed(EKeys::L)) Helicopter.Land();
		if (WasInputKeyJustPressed(EKeys::O)) Helicopter.Autorotate();
	}
	else
	{
		// Çubuk trim konumundan oynatılır; Boşluk kuvvet trimidir: çubuğun yeri yeni sıfır olur.
		const double Reach = bShift ? 0.6 : 0.25;
		const FVector Wanted(-Forward * Reach, Right * Reach, Turn * Reach);
		for (int32 I = 0; I < 3; ++I) Stick[I] += FMath::Clamp(Wanted[I] - Stick[I], -1.5 * DeltaTime, 1.5 * DeltaTime);
		if (WasInputKeyJustPressed(EKeys::SpaceBar))
		{
			Helicopter.HoldTrim();
			Stick = FVector::ZeroVector;
		}
		Throttle = FMath::Clamp(Throttle + 0.2 * Up * DeltaTime, 0.0, 1.0);
		Helicopter.Send(TEXT("cyclic_pitch"), Stick.X);
		Helicopter.Send(TEXT("cyclic_roll"), Stick.Y);
		Helicopter.Send(TEXT("pedal"), Stick.Z);
		Helicopter.Send(TEXT("collective"), Throttle);
	}

	if (WasInputKeyJustPressed(EKeys::K)) Message = Helicopter.Send(TEXT("sas"), Helicopter.GetReadout(TEXT("sas")) != 0 ? 0 : 1);
	if (WasInputKeyJustPressed(EKeys::I))
	{
		// Çok motorluda birinci motor: tek motor arızası böyle denenir.
		const FString Lever = Helicopter.HasControl(TEXT("engine_lever")) ? TEXT("engine_lever") : TEXT("engine_lever_1");
		Message = Helicopter.Send(Lever, Helicopter.GetReadout(Lever) != 0 ? 0 : 2);
	}
	if (WasInputKeyJustPressed(EKeys::J)) Message = FString::Printf(TEXT("%d yük bırakıldı"), Helicopter.Jettison());
	Dispense(Helicopter);
	if (WasInputKeyJustPressed(EKeys::H)) StartInAir(Helicopter);
}

void AEciSimPlayerController::FlyDrone(ASimEntity& Drone)
{
	const auto Held = [this](const FKey& A, const FKey& B) { return IsInputKeyDown(A) || IsInputKeyDown(B) ? 1.0 : 0.0; };
	const auto Analog = [this](const FKey& Key) { const double V = GetInputAnalogKeyState(Key); return FMath::Abs(V) > 0.1 ? V : 0.0; };
	const auto Send = [&](const TCHAR* Control, double Value) { Drone.Send(Control, FMath::Clamp(Value, -1.0, 1.0)); };
	const double Up = Held(EKeys::PageUp, EKeys::R) - Held(EKeys::PageDown, EKeys::F) + Analog(EKeys::Gamepad_LeftY);
	Send(TEXT("stick_forward"), Held(EKeys::Up, EKeys::W) - Held(EKeys::Down, EKeys::S) + Analog(EKeys::Gamepad_RightY));
	Send(TEXT("stick_right"), Held(EKeys::Right, EKeys::D) - Held(EKeys::Left, EKeys::A) + Analog(EKeys::Gamepad_RightX));
	Send(TEXT("stick_yaw"), 0.6 * (Held(EKeys::E, EKeys::Gamepad_RightShoulder) - Held(EKeys::Q, EKeys::Gamepad_LeftShoulder)) + Analog(EKeys::Gamepad_LeftX));
	Send(TEXT("stick_throttle"), Up);
	if (WasInputKeyJustPressed(EKeys::I)) Message = Drone.Send(TEXT("motors"), Drone.GetReadoutText(TEXT("flight_phase")) == TEXT("kapali") ? 1 : 0);
	if (WasInputKeyJustPressed(EKeys::G)) Message = Drone.Send(Drone.GetReadout(TEXT("height")) > 0.3 ? TEXT("auto_land") : TEXT("auto_takeoff"), 1);
	if (WasInputKeyJustPressed(EKeys::H)) Message = Drone.Send(TEXT("return_home"), 1);
	// Kamera 1-3: ufka, 45° aşağı, tam aşağı.
	const TPair<FKey, double> Angles[] = {{EKeys::One, 0}, {EKeys::Two, -45}, {EKeys::Three, -90}};
	for (const auto& [Key, Angle] : Angles)
		if (WasInputKeyJustPressed(Key)) Message = Drone.Send(TEXT("karin.pitch"), Angle);
}

void AEciSimPlayerController::Walk(ASimEntity& Person, float DeltaTime)
{
	const auto Held = [this](const FKey& A, const FKey& B) { return IsInputKeyDown(A) || IsInputKeyDown(B) ? 1.0 : 0.0; };
	const auto Analog = [this](const FKey& Key) { const double V = GetInputAnalogKeyState(Key); return FMath::Abs(V) > 0.1 ? V : 0.0; };
	const auto Send = [&](const TCHAR* Control, double Value) { Person.Send(Control, FMath::Clamp(Value, -1.0, 1.0)); };
	Send(TEXT("move_forward"), Held(EKeys::Up, EKeys::W) - Held(EKeys::Down, EKeys::S) + Analog(EKeys::Gamepad_LeftY));
	Send(TEXT("move_right"), Held(EKeys::E, EKeys::E) - Held(EKeys::Q, EKeys::Q) + Analog(EKeys::Gamepad_LeftX));
	Send(TEXT("turn"), 0.5 * (Held(EKeys::Right, EKeys::D) - Held(EKeys::Left, EKeys::A)) + Analog(EKeys::Gamepad_RightX));

	// Shift koşar, Ctrl ile birlikte sürat koşusu. Reddedilen tempo (yorgun, eğik) sessizce geçilir.
	const TCHAR* Gait = !IsInputKeyDown(EKeys::LeftShift) ? TEXT("yuruyus") : IsInputKeyDown(EKeys::LeftControl) ? TEXT("surat") : TEXT("kosu");
	if (Person.GetReadoutText(TEXT("gait")) != Gait) Person.Send(TEXT("gait"), 0, Gait);

	const TPair<FKey, const TCHAR*> Postures[] = {{EKeys::One, TEXT("ayakta")}, {EKeys::Two, TEXT("egik")}, {EKeys::Three, TEXT("comelme")}, {EKeys::Four, TEXT("dort_ayak")}, {EKeys::Five, TEXT("yuzustu")}};
	for (const auto& [Key, Name] : Postures)
		if (WasInputKeyJustPressed(Key)) Message = Person.Send(TEXT("posture"), 0, Name);
	if (WasInputKeyJustPressed(EKeys::SpaceBar)) Message = Person.Send(TEXT("jump"), 1);
	if (WasInputKeyJustPressed(EKeys::V)) Message = Person.Send(TEXT("vault"), 1);
	if (WasInputKeyJustPressed(EKeys::L)) Message = Person.Send(TEXT("ladder"), Person.GetReadout(TEXT("ladder"), -1) >= 0 ? 0 : 1);
	if (WasInputKeyJustPressed(EKeys::G))
	{
		constexpr const TCHAR* Gestures[] = {TEXT("selam"), TEXT("dur"), TEXT("gec"), TEXT("yaklas")};
		Message = Person.Send(TEXT("gesture"), 0, Gestures[GestureIndex++ % 4]);
	}
	// Baş: tuş bırakılınca öne döner.
	const FVector2D Wanted(Held(EKeys::X, EKeys::X) - Held(EKeys::Z, EKeys::Z), Held(EKeys::R, EKeys::PageUp) - Held(EKeys::F, EKeys::PageDown));
	Gaze += (Wanted - Gaze) * (1 - FMath::Exp(-6.0 * DeltaTime));
	Send(TEXT("look_yaw"), Gaze.X);
	Send(TEXT("look_pitch"), Gaze.Y);
}

void AEciSimPlayerController::Hold(const FKey& Key, bool bDown)
{
	if (IsInputKeyDown(Key) != bDown) InputKey(FInputKeyEventArgs::CreateSimulated(Key, bDown ? IE_Pressed : IE_Released, bDown ? 1.0f : 0.0f));
}

void AEciSimPlayerController::PressDemoKeys(const ASimEntity& Vehicle)
{
	const double Now = GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetSimTime() - ShotStart;
	if (Vehicle.IsHelicopter())
	{
		// Kalkar, ileri hızlanır, sağa döner.
		const bool bUp = Vehicle.GetReadout(TEXT("radar_altitude")) < 8;
		Hold(EKeys::R, !bAirStart && bUp && Now < 15);
		Hold(EKeys::W, !bAirStart && !bUp && GuideSpeed < 30);
		Hold(EKeys::D, bAirStart ? Now > 1 : Now > 22);
		return;
	}
	if (IsDrone(Vehicle))
	{
		// Kalkar, sonra ileri gider ve döner.
		if (Now < 0.1 && Vehicle.GetReadout(TEXT("height")) < 0.3) Hold(EKeys::G, true);
		else Hold(EKeys::G, false);
		Hold(EKeys::W, Now > 5);
		Hold(EKeys::E, Now > 7);
		return;
	}
	if (!IsAircraft(Vehicle))
	{
		// Deneme sahasında döner; şehirde yoldan çıkmadan 50 km/sa ile gider.
		Hold(EKeys::W, !GetEarth() || IsPerson(Vehicle) || Vehicle.GetReadout(TEXT("speed")) < 14);
		Hold(EKeys::D, !GetEarth() && Now >= 3);
		return;
	}
	Hold(EKeys::R, Now < 2.5);
	if (bAirStart)
	{
		// 60° yatış, sonra çekiş.
		Hold(EKeys::D, Vehicle.GetReadout(TEXT("roll")) < 45 && Now < 4);
		Hold(EKeys::S, Now > 1.2);
		return;
	}
	const double Pitch = Vehicle.GetReadout(TEXT("pitch"));
	const double Height = Vehicle.GetReadout(TEXT("radar_altitude"));
	Hold(EKeys::S, Vehicle.GetReadout(TEXT("airspeed")) > 75 && Pitch < (Height < 1 ? 8 : 12));
	Hold(EKeys::G, Height > 15 && Vehicle.GetReadout(TEXT("gear_down")) != 0);
}

void ASimCameraManager::UpdateViewTarget(FTViewTarget& OutVT, float DeltaTime)
{
	auto* Player = Cast<AEciSimPlayerController>(PCOwner);
	ASimEntity* Vehicle = Player ? Player->GetVehicle() : nullptr;
	if (!Vehicle) return Super::UpdateViewTarget(OutVT, DeltaTime);

	if (FSimDemo* Demo = Player->GetDemo())
	{
		bool bCut = false, bEye = false;
		Demo->See(*Vehicle, Player->GetDemoTime(), DeltaTime, OutVT.POV, bCut, bEye);
		Vehicle->SetEyeView(bEye);
		if (bCut) SetGameCameraCutThisFrame();
		Followed = Vehicle;
		FollowedMode = -1;
		return;
	}

	const FTransform Body = Vehicle->GetActorTransform();
	const FSimCamera& Shape = Vehicle->GetCamera();
	const FVector Focus = Body.TransformPosition(Shape.Focus);

	OutVT.POV.FOV = 75;
	OutVT.POV.PostProcessSettings = FPostProcessSettings();
	OutVT.POV.PostProcessBlendWeight = Player->CameraMode == 1 ? 1 : 0;
	// Işın izlemeli dolaylı ışık kabinin iç kaplaması yerine hemen arkasındaki dış boyayı görür, içeriyi onun rengine boyar.
	static IConsoleVariable* Traced = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Lumen.HardwareRayTracing"));
	static const int32 Usual = Traced ? Traced->GetInt() : 0;
	if (const int32 Wanted = Player->CameraMode == 1 ? 0 : Usual; Traced && Traced->GetInt() != Wanted) Traced->Set(Wanted, ECVF_SetByConsole);
	const FSimShot* Shot = Player->GetShot();
	if (Player->CameraMode == 3) Player->Pod.See(*Player, *Vehicle, OutVT.POV, DeltaTime);
	else FSimPod::Stop(*Player);
	if (Player->CameraMode == 3) {}
	else if (Shot && Shot->HasView())
	{
		const FTransform Drawn = Vehicle->GetDrawnBody();
		const FVector Eye = Drawn.TransformPosition(Shot->Eye * 100);
		OutVT.POV.FOV = Shot->Fov;
		OutVT.POV.Location = Eye;
		OutVT.POV.Rotation = FRotationMatrix::MakeFromXZ(Drawn.TransformPosition(Shot->Target * 100) - Eye, Drawn.GetUnitAxis(EAxis::Z)).Rotator();
	}
	else if (Player->CameraMode == 1)
	{
		const FTransform Drawn = Vehicle->GetDrawnBody();
		OutVT.POV.FOV = Shape.EyeFov;
		OutVT.POV.Location = Drawn.TransformPosition(Shape.Eye);
		OutVT.POV.Rotation = (Drawn.GetRotation() * FRotator(Shape.EyePitch + Player->GetLook().Y, Player->GetLook().X, 0).Quaternion()).Rotator();
		// Camın içeriyi yansıtması dışarıdan bakarken iyi durur; içeriden pilotun kendi kaskı görüşün ortasına düşer.
		OutVT.POV.PostProcessSettings.bOverride_LumenFrontLayerTranslucencyReflections = true;
		OutVT.POV.PostProcessSettings.LumenFrontLayerTranslucencyReflections = false;
	}
	else
	{
		// Kamera aracın değil bakış yönünün gerisinde kalır: araçla birlikte taşınır, dönüşü yumuşak izler.
		// Uçak takla atarken yatay yön tersine sıçrar; bu yüzden uçakta burnun üç boyutlu yönü izlenir.
		FVector Forward = Body.GetUnitAxis(EAxis::X);
		if (!AEciSimPlayerController::IsAircraft(*Vehicle)) Forward = Forward.GetSafeNormal2D();
		const bool bJump = Followed != Vehicle || FollowedMode != Player->CameraMode || FVector::Dist(LastFocus, Focus) > 5000;
		View = bJump ? Forward : FMath::Lerp(View, Forward, 1 - FMath::Exp(-5.0 * DeltaTime)).GetSafeNormal(UE_SMALL_NUMBER, Forward);
		const FVector Level = View.GetSafeNormal2D(UE_SMALL_NUMBER, FVector::XAxisVector);
		FVector Eye = Player->CameraMode == 2 ? FVector(Level.Y, -Level.X, 0) * Shape.Side + FVector(0, 0, Shape.Height * 0.25) : FVector(0, 0, Shape.Height) - View * Shape.Distance;
		if (const FVector2D Look = Player->GetLook(); !Look.IsNearlyZero(0.05))
		{
			FRotator Around = Eye.Rotation();
			Around.Yaw += Look.X;
			Around.Pitch = FMath::Clamp(Around.Pitch - Look.Y, -30.0, 85.0);
			Eye = Around.Vector() * Eye.Size();
		}
		Eye = Focus + Eye * Player->GetZoom();
		if (Player->GetEarth()) FSimEarth::KeepClear(*Vehicle, Focus, Eye);
		else Eye.Z = FMath::Max(Eye.Z, 60.0);
		OutVT.POV.Location = Eye;
		OutVT.POV.Rotation = (Focus - Eye).Rotation();
	}
	if (Player->GetEarth())
	{
		OutVT.POV.PostProcessBlendWeight = 1;
		FSimEarth::Light(OutVT.POV.PostProcessSettings, Player->CameraMode == 1, OutVT.POV.Rotation.Pitch);
	}
	LastFocus = Focus;
	if (ASimEntity* Before = Cast<ASimEntity>(Followed.Get()); Before && Before != Vehicle) Before->SetEyeView(false);
	Vehicle->SetEyeView(Player->CameraMode == 1 && !(Shot && Shot->HasView()));
	Followed = Vehicle;
	FollowedMode = Player->CameraMode;
}

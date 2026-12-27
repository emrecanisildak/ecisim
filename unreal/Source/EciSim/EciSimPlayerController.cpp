#include "EciSimPlayerController.h"

#include "Engine/World.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "SimEntity.h"
#include "SimWorldSubsystem.h"
#include "TestCourse.h"
#include "UnrealClient.h"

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

void AEciSimPlayerController::Park(ASimEntity& Vehicle)
{
	// Havadaki helikopter olduğu yerde askıda bekler, yerdekinin kolektifi iner.
	if (Vehicle.IsHelicopter()) return Vehicle.Guide(0, 0, 0, 0);
	Vehicle.Send(TEXT("throttle"), 0);
	for (const TCHAR* Brake : {TEXT("brake"), TEXT("brake_left"), TEXT("brake_right")})
		if (Vehicle.HasControl(Brake)) Vehicle.Send(Brake, 1);
}

void AEciSimPlayerController::BeginPlay()
{
	Super::BeginPlay();
	const TCHAR* Args = FCommandLine::Get();
	bDemo = FParse::Param(Args, TEXT("SimDeneme"));
	FParse::Value(Args, TEXT("SimResim="), ShotPath);
	FParse::Value(Args, TEXT("SimResimAn="), ShotTime);
	FParse::Value(Args, TEXT("SimKamera="), CameraMode);
	bAirStart = FParse::Param(Args, TEXT("SimHava"));
	SetInputMode(FInputModeGameOnly());
	NextVehicle();

	FString Type;
	if (FParse::Value(Args, TEXT("SimArac="), Type))
		for (int32 I = 0; I < 100 && GetVehicle() && GetVehicle()->GetTypeId() != Type; ++I) NextVehicle();
	FString Fit;
	if (FParse::Value(Args, TEXT("SimDonanim="), Fit) && GetVehicle()) Message = GetVehicle()->AttachFit(Fit);
	if (bAirStart && GetVehicle() && (IsAircraft(*GetVehicle()) || GetVehicle()->IsHelicopter())) StartInAir(*GetVehicle());
}

void AEciSimPlayerController::NextVehicle()
{
	const TArray<ASimEntity*> All = GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetEntities();
	if (All.IsEmpty()) return;
	ASimEntity* Old = GetVehicle();
	if (Old && (!IsAircraft(*Old) || Old->GetReadout(TEXT("gear_down")) != 0)) Park(*Old);
	Possess(All[(All.IndexOfByKey(Old) + 1) % All.Num()]);
	ResetInput();
	FitIndex = 0;
}

void AEciSimPlayerController::ResetInput()
{
	const ASimEntity& Vehicle = *GetVehicle();
	Steer = 0;
	Stick = FVector::ZeroVector;
	Throttle = Vehicle.GetReadout(Vehicle.IsHelicopter() ? TEXT("collective_position") : TEXT("throttle_position"));
	GuideSpeed = Vehicle.GetReadout(TEXT("indicated_airspeed"));
	if (GuideSpeed < 5) GuideSpeed = 0;
	Message.Empty();
}

void AEciSimPlayerController::StartInAir(ASimEntity& Aircraft)
{
	const bool bHelicopter = Aircraft.IsHelicopter();
	Aircraft.PlaceAt(FVector(ATestCourse::RunwayX, ATestCourse::RunwayY, bHelicopter ? 30000 : 150000), 0, bHelicopter ? 45 : 180);
	ResetInput();
	if (!bHelicopter) Throttle = Aircraft.GetReadout(TEXT("trim_throttle"));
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
	if (WasInputKeyJustPressed(EKeys::Tab)) NextVehicle();
	ASimEntity* Vehicle = GetVehicle();
	if (!Vehicle) return;

	if (WasInputKeyJustPressed(EKeys::C)) CameraMode = (CameraMode + 1) % 3;
	if (WasInputKeyJustPressed(EKeys::BackSpace))
	{
		Vehicle->ResetToStart();
		ResetInput();
		if (!Vehicle->IsHelicopter()) Throttle = 0;
	}
	if (WasInputKeyJustPressed(EKeys::T)) NextFit(*Vehicle);

	if (bDemo) PressDemoKeys(*Vehicle);
	if (IsAircraft(*Vehicle)) Fly(*Vehicle, DeltaTime);
	else if (Vehicle->IsHelicopter()) FlyHelicopter(*Vehicle, DeltaTime);
	else Drive(*Vehicle, DeltaTime);

	if (ShotPath.IsEmpty()) return;
	const double Now = GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetSimTime();
	if (FramesAfterShot < 0 && Now >= ShotTime)
	{
		FScreenshotRequest::RequestScreenshot(ShotPath, true, false);
		FramesAfterShot = 0;
	}
	else if (FramesAfterShot >= 0 && ++FramesAfterShot > 10)
	{
		FPlatformMisc::RequestExit(false);
	}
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

	const TPair<FKey, const TCHAR*> Gears[] = {{EKeys::One, TEXT("P")}, {EKeys::Two, TEXT("R")}, {EKeys::Three, TEXT("N")}, {EKeys::Four, TEXT("D")}};
	for (const auto& [Key, Gear] : Gears)
		if (WasInputKeyJustPressed(Key)) Message = Vehicle.Send(TEXT("gear"), 0, Gear);
	if (WasInputKeyJustPressed(EKeys::E)) Message = Vehicle.Send(TEXT("engine"), Vehicle.GetReadout(TEXT("engine_running")) != 0 ? 0 : 1);
	if (WasInputKeyJustPressed(EKeys::SpaceBar)) Message = Vehicle.Send(TEXT("parking_brake"), 1);
	if (WasInputKeyJustReleased(EKeys::SpaceBar)) Message = Vehicle.Send(TEXT("parking_brake"), 0);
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
	Aircraft.Send(TEXT("pitch"), Stick.X);
	Aircraft.Send(TEXT("roll"), Stick.Y);
	Aircraft.Send(TEXT("yaw"), Stick.Z);

	const double Lever = Held(EKeys::PageUp, EKeys::R) - Held(EKeys::PageDown, EKeys::F) + Analog(EKeys::Gamepad_RightTriggerAxis) - Analog(EKeys::Gamepad_LeftTriggerAxis);
	Throttle = FMath::Clamp(Throttle + 0.5 * Lever * DeltaTime, 0.0, 1.0);
	Aircraft.Send(TEXT("throttle"), Throttle);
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
	Toggle(EKeys::I, TEXT("engine"), TEXT("engine_running"));
	if (WasInputKeyJustPressed(EKeys::J)) Message = FString::Printf(TEXT("%d yük bırakıldı"), Aircraft.Jettison());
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
	if (WasInputKeyJustPressed(EKeys::H)) StartInAir(Helicopter);
}

void AEciSimPlayerController::Hold(const FKey& Key, bool bDown)
{
	if (IsInputKeyDown(Key) != bDown) InputKey(FInputKeyEventArgs::CreateSimulated(Key, bDown ? IE_Pressed : IE_Released, bDown ? 1.0f : 0.0f));
}

void AEciSimPlayerController::PressDemoKeys(const ASimEntity& Vehicle)
{
	const double Now = GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetSimTime();
	if (Vehicle.IsHelicopter())
	{
		// Kalkar, ileri hızlanır, sağa döner.
		const bool bUp = Vehicle.GetReadout(TEXT("radar_altitude")) < 8;
		Hold(EKeys::R, !bAirStart && bUp && Now < 15);
		Hold(EKeys::W, !bAirStart && !bUp && GuideSpeed < 30);
		Hold(EKeys::D, bAirStart ? Now > 1 : Now > 22);
		return;
	}
	if (!IsAircraft(Vehicle))
	{
		Hold(EKeys::W, true);
		Hold(EKeys::D, Now >= 3);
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
	const auto* Player = Cast<AEciSimPlayerController>(PCOwner);
	ASimEntity* Vehicle = Player ? Player->GetVehicle() : nullptr;
	if (!Vehicle) return Super::UpdateViewTarget(OutVT, DeltaTime);

	const FTransform Body = Vehicle->GetActorTransform();
	const FSimCamera& Shape = Vehicle->GetCamera();
	const FVector Focus = Body.TransformPosition(Shape.Focus);

	OutVT.POV.FOV = 75;
	if (Player->CameraMode == 1)
	{
		const FTransform Drawn = Vehicle->GetDrawnBody();
		OutVT.POV.Location = Drawn.TransformPosition(Shape.Eye);
		OutVT.POV.Rotation = (Drawn.GetRotation() * FRotator(Shape.EyePitch, 0, 0).Quaternion()).Rotator();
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
		FVector Eye = Player->CameraMode == 2 ? Focus + FVector(Level.Y, -Level.X, 0) * Shape.Side + FVector(0, 0, Shape.Height * 0.25)
											  : Focus - View * Shape.Distance + FVector(0, 0, Shape.Height);
		Eye.Z = FMath::Max(Eye.Z, 60.0);
		OutVT.POV.Location = Eye;
		OutVT.POV.Rotation = (Focus - Eye).Rotation();
	}
	LastFocus = Focus;
	Followed = Vehicle;
	FollowedMode = Player->CameraMode;
}

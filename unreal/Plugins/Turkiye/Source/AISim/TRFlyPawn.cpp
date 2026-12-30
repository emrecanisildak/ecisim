#include "TRFlyPawn.h"

#include "TRRenderSettings.h"
#include "TRStreamingSubsystem.h"

#include "Components/InputComponent.h"
#include "Engine/World.h"
#include "GameFramework/FloatingPawnMovement.h"
#include "InputCoreTypes.h"

ATRFlyPawn::ATRFlyPawn(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
	PrimaryActorTick.bCanEverTick = true;
	bAddDefaultMovementBindings = true;
}

void ATRFlyPawn::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	PlayerInputComponent->BindKey(EKeys::MouseScrollUp, IE_Pressed, this, &ATRFlyPawn::SpeedUp);
	PlayerInputComponent->BindKey(EKeys::MouseScrollDown, IE_Pressed, this, &ATRFlyPawn::SpeedDown);
	PlayerInputComponent->BindKey(EKeys::LeftShift, IE_Pressed, this, &ATRFlyPawn::BoostOn);
	PlayerInputComponent->BindKey(EKeys::LeftShift, IE_Released, this, &ATRFlyPawn::BoostOff);
}

void ATRFlyPawn::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UFloatingPawnMovement* Move = Cast<UFloatingPawnMovement>(GetMovementComponent());
	const UTRStreamingSubsystem* Sub = GetWorld() ? GetWorld()->GetSubsystem<UTRStreamingSubsystem>() : nullptr;
	if (!Move) return;
	const UTRRenderSettings* S = GetDefault<UTRRenderSettings>();
	const float Agl = Sub ? Sub->GetCameraAglM() : -1.f;
	float Mps = Agl > 0.f ? Agl * S->SpeedPerAglMeter : 200.f;
	Mps = FMath::Clamp(Mps, S->MinSpeedMps, S->MaxSpeedMps) * SpeedMultiplier * (bBoost ? 4.f : 1.f);
	Move->MaxSpeed = Mps * 100.f;
	Move->Acceleration = Move->MaxSpeed * 4.f;
	Move->Deceleration = Move->MaxSpeed * 8.f;
}

#include "TestCourse.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"

ATestCourse::ATestCourse()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	auto* Sun = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Sun"));
	Sun->SetupAttachment(RootComponent);
	Sun->SetRelativeRotation(FRotator(-48, 35, 0));
	Sun->SetIntensity(6);
	Sun->DynamicShadowDistanceMovableLight = 12000;
	Sun->bAtmosphereSunLight = true;

	auto* Atmosphere = CreateDefaultSubobject<USkyAtmosphereComponent>(TEXT("Atmosphere"));
	Atmosphere->SetupAttachment(RootComponent);

	auto* Sky = CreateDefaultSubobject<USkyLightComponent>(TEXT("Sky"));
	Sky->SetupAttachment(RootComponent);
	Sky->SetMobility(EComponentMobility::Movable);
	Sky->bRealTimeCapture = true;
}

void ATestCourse::AddShape(const TCHAR* Shape, const FVector& Center, const FVector& Size, const FLinearColor& Color, double Yaw, bool bShadow)
{
	auto* Part = NewObject<UStaticMeshComponent>(this);
	Part->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), Shape, Shape)));
	Part->SetupAttachment(RootComponent);
	Part->SetRelativeTransform(FTransform(FRotator(0, Yaw, 0), Center * 100, Size));  // temel şekiller 1 m
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->SetCastShadow(bShadow);
	TObjectPtr<UMaterialInstanceDynamic>& Material = Materials.FindOrAdd(Color);
	if (!Material)
	{
		Material = UMaterialInstanceDynamic::Create(LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")), this);
		Material->SetVectorParameterValue(TEXT("Color"), Color);
	}
	Part->SetMaterial(0, Material);
	Part->RegisterComponent();
	Shapes.Add(Part);
}

void ATestCourse::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	if (!Shapes.IsEmpty()) return;

	// Ölçüler metre; Unreal ekseninde x kuzey, y doğu. Işığı kapatan üst üste yüzeyler birkaç cm aralıklıdır.
	const FLinearColor Grass(0.045f, 0.07f, 0.025f), Asphalt(0.055f, 0.057f, 0.062f), White(0.75f, 0.75f, 0.72f), Orange(0.85f, 0.18f, 0.03f);
	// Düzlem kullanılır: kilometrelerce uzun, santimetre kalın kutunun yüzey yönü bozulur ve ışık almaz.
	const auto Strip = [&](double X, double Y, double Length, double Width, const FLinearColor& Color, double Top, double Yaw = 0)
	{ AddShape(TEXT("Plane"), {X, Y, Top}, {Length, Width, 1}, Color, Yaw); };

	Strip(0, 0, 60000, 60000, Grass, -0.10);
	// Tarlalar yalnızca yukarıdan bakınca hızın ve yönün seçilmesi içindir.
	for (int32 I = 0; I < 14; ++I)
		for (int32 J = 0; J < 14; ++J)
		{
			const int32 Pick = (I * 7 + J * 11 + I * J) % 5;
			if (Pick == 0) continue;
			const FLinearColor Field = Pick < 3 ? FLinearColor(0.065f, 0.08f, 0.028f) : Pick == 3 ? FLinearColor(0.11f, 0.09f, 0.045f) : FLinearColor(0.03f, 0.055f, 0.02f);
			Strip(-11000 + 1800 * I, -11500 + 1800 * J, 1500 - 90 * Pick, 1100 + 120 * Pick, Field, -0.06);
		}

	const double South = RunwayX / 100, Runway = RunwayY / 100;
	Strip(South + 1500, Runway, 3000, 45, Asphalt, -0.02);
	for (int32 I = 0; I < 49; ++I) Strip(South + 75 + 60 * I, Runway, 36, 0.9, White, 0);
	for (const double Side : {-21.5, 21.5}) Strip(South + 1500, Runway + Side, 3000, 0.9, White, 0);
	for (const double End : {20.0, 2980.0})
		for (int32 I = 0; I < 8; ++I) Strip(South + End, Runway - 17.5 + 5 * I, 30, 1.8, White, 0);
	for (int32 I = 1; I < 10; ++I)  // 300 metrede bir levha
		AddShape(TEXT("Cube"), {South + 300 * I, Runway + 32, 0.8}, {0.3, 2.4, 1.6}, Orange, 0, true);

	const FVector2D Pad(PadX / 100, PadY / 100);
	AddShape(TEXT("Cylinder"), {Pad.X, Pad.Y, -0.07}, {30, 30, 0.1}, White);
	AddShape(TEXT("Cylinder"), {Pad.X, Pad.Y, -0.065}, {28.5, 28.5, 0.1}, Asphalt);
	for (const double Side : {-3.0, 3.0}) Strip(Pad.X, Pad.Y + Side, 10, 1.2, White, 0);
	Strip(Pad.X, Pad.Y, 1.2, 6, White, 0);

	Strip(450, 0, 1100, 11, Asphalt, -0.02);
	for (int32 I = 0; I < 90; ++I) Strip(-90 + 12 * I, 0, 4, 0.15, White, 0);
	for (const double X : {0.0, 100.0, 200.0, 300.0, 402.336}) Strip(X, 0, 0.4, 11, White, -0.005);  // 402,3 m = çeyrek mil

	const FVector2D Center(40, 60);
	AddShape(TEXT("Cylinder"), {Center.X, Center.Y, -0.075}, {84, 84, 0.1}, Asphalt);
	for (int32 I = 0; I < 72; ++I)
	{
		const double A = UE_TWO_PI * I / 72;
		Strip(Center.X + 30.48 * FMath::Cos(A), Center.Y + 30.48 * FMath::Sin(A), 0.15, 1.6, White, 0, FMath::RadiansToDegrees(A));
	}
	for (int32 I = 0; I < 10; ++I) AddShape(TEXT("Cone"), {60.0 + 18 * I, -9, 0.3}, {0.36, 0.36, 0.6}, Orange, 0, true);
	for (int32 I = 0; I < 14; ++I)
	{
		const double Height = 7 + (I * 37 % 5) * 4.5;
		const float Tone = 0.32f + 0.02f * (I * 23 % 9);
		AddShape(TEXT("Cube"), {-40.0 + 45 * I, -34.0 - I * 13 % 9, Height / 2}, {18, 14, Height}, {Tone, Tone * 0.95f, Tone * 0.86f}, 0, true);
	}
}

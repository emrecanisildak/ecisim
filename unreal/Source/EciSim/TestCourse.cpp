#include "TestCourse.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "SimWorldSubsystem.h"
#include "TimerManager.h"

ATestCourse::ATestCourse()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	// Işık birimleri gerçektir (lüks, kandela, nit): far, gösterge ve güneş birbirine göre doğru parlaklıkta kalır.
	Sun = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Sun"));
	Sun->SetupAttachment(RootComponent);
	Sun->DynamicShadowDistanceMovableLight = 12000;
	Sun->bAtmosphereSunLight = true;
	Sun->bCastCloudShadows = true;
	Sun->CloudShadowStrength = 0.75f;
	Sun->CloudShadowExtent = 40;

	Moon = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Moon"));
	Moon->SetupAttachment(RootComponent);
	Moon->SetRelativeRotation(FRotator(-40, -60, 0));
	Moon->SetLightColor(FLinearColor(0.7f, 0.8f, 1));
	Moon->SetForwardShadingPriority(-1);
	Moon->bAtmosphereSunLight = true;  // gece göğü ay ışığıyla lacivert kalır
	Moon->AtmosphereSunLightIndex = 1;

	// Göz uyumu: gündüz dışarısı ile kokpit içi birlikte seçilsin, gece karanlık kalsın.
	Lens = CreateDefaultSubobject<UPostProcessComponent>(TEXT("Lens"));
	Lens->SetupAttachment(RootComponent);
	Lens->bUnbound = true;
	FPostProcessSettings& Look = Lens->Settings;
	Look.bOverride_AutoExposureMethod = Look.bOverride_AutoExposureMinBrightness = Look.bOverride_AutoExposureMaxBrightness = true;
	Look.bOverride_AutoExposureSpeedUp = Look.bOverride_AutoExposureSpeedDown = Look.bOverride_AutoExposureBias = true;
	Look.AutoExposureMethod = AEM_Histogram;
	Look.AutoExposureMinBrightness = 1;   // EV100
	Look.AutoExposureMaxBrightness = 15.5f;
	Look.AutoExposureSpeedUp = 5;
	Look.AutoExposureSpeedDown = 3;
	Look.bOverride_AutoExposureLowPercent = Look.bOverride_AutoExposureHighPercent = true;
	Look.bOverride_LocalExposureHighlightContrastScale = Look.bOverride_LocalExposureShadowContrastScale = true;
	Look.LocalExposureHighlightContrastScale = 0.75f;
	Look.LocalExposureShadowContrastScale = 0.8f;
	// Camların ve aynaların yansıması ışın izlemeyle, çarpılan yüzeyin kendi malzemesi hesaplanarak bulunur.
	Look.bOverride_LumenFrontLayerTranslucencyReflections = Look.bOverride_LumenRayLightingMode = true;
	Look.LumenFrontLayerTranslucencyReflections = true;
	Look.LumenRayLightingMode = ELumenRayLightingModeOverride::HitLightingForReflections;
	Look.bOverride_BloomIntensity = true;
	Look.BloomIntensity = 0.5f;
	SetSun(48);

	auto* Atmosphere = CreateDefaultSubobject<USkyAtmosphereComponent>(TEXT("Atmosphere"));
	Atmosphere->SetupAttachment(RootComponent);
	Atmosphere->MieScatteringScale = 0.009f;  // denizin üstünde puslu ufuk

	auto* Sky = CreateDefaultSubobject<USkyLightComponent>(TEXT("Sky"));
	Sky->SetupAttachment(RootComponent);
	Sky->SetMobility(EComponentMobility::Movable);
	Sky->bRealTimeCapture = true;

	Clouds = CreateDefaultSubobject<UVolumetricCloudComponent>(TEXT("Clouds"));
	Clouds->SetupAttachment(RootComponent);
	Clouds->LayerBottomAltitude = 1.6f;  // km
	Clouds->LayerHeight = 5;
	Clouds->ViewSampleCountScale = 1.5f;
	Clouds->ShadowViewSampleCountScale = 1;
	Clouds->SetMaterial(LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst")));
}

void ATestCourse::BeginPlay()
{
	Super::BeginPlay();
	// Kokpit haritasının arka resmi yeryüzüyle aynı hesaptan çizilir (Araclar/doku_uret.py, T_Harita).
	FSimMap Map;
	Map.Image = LoadObject<UTexture2D>(nullptr, TEXT("/Game/AssetStore/Ana/T_Harita"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	Map.Half = 25000;
	if (USimWorldSubsystem* Sim = GetWorld()->GetSubsystem<USimWorldSubsystem>()) Sim->SetMap(Map);
}

void ATestCourse::SetSun(double HeightDeg)
{
	// Güneş birden yer değiştirince Lumen'in sakladığı ışık uzakta saniyelerce eski saatte kalır; bir süre tümü yenilenir.
	if (UWorld* World = GetWorld(); World && World->IsGameWorld() && FMath::Abs(FRotator::NormalizeAxis(Sun->GetRelativeRotation().Pitch) + HeightDeg) > 2)
	{
		GEngine->Exec(World, TEXT("r.Lumen.RadianceCache.ForceFullUpdate 1"));
		World->GetTimerManager().SetTimer(Relight, [World] { GEngine->Exec(World, TEXT("r.Lumen.RadianceCache.ForceFullUpdate 0")); }, 4, false);
	}
	Sun->SetRelativeRotation(FRotator(-HeightDeg, 35, 0));
	// Atmosferin dışında, lüks; yerdeki değeri gökyüzü hesaplar. Alacakaranlık bitince söner, yoksa göz uyumu ufku parlatır.
	Sun->SetIntensity(120000 * FMath::SmoothStep(-11.0, -5.0, HeightDeg));
	Moon->SetIntensity(HeightDeg < -4 ? 0.4f : 0);
	// Gündüz kokpitin karanlık içi ortalamaya katılmaz: göz dışarıya uyar, gökyüzü ve yer yanmaz.
	// Gece tersine, birkaç parlak lamba gözü kısmasın diye karanlığın büyük bölümü de sayılır.
	const float Day = FMath::SmoothStep(-6.0, 4.0, HeightDeg);
	Lens->Settings.AutoExposureLowPercent = FMath::Lerp(10.f, 50.f, Day);
	Lens->Settings.AutoExposureHighPercent = FMath::Lerp(90.f, 95.f, Day);
	Lens->Settings.AutoExposureBias = FMath::Lerp(0.2f, 0.3f, Day);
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

	// Kıyı, deniz ve tarlalar tek malzemededir (Araclar/malzemeler.py, terrain); malzeme aktarılmadıysa düz çimen kalır.
	// Yüzey, meydandan dışa büyüyen karolardır: 200 km'lik tek düzlemde yakındaki noktanın konumu yeterince ince
	// çıkmaz, ışınlar yüzeyin altından başlar ve yer kararır. Renk dünya konumundan hesaplandığı için ek yeri görünmez.
	auto* Land = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/AssetStore/Ana/M_Zemin"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	const auto Tile = [&](double X, double Y, double Size)
	{
		Strip(X, Y, Size + 0.5, Size + 0.5, Grass, -0.10);
		if (Land) Shapes.Last()->SetMaterial(0, Land);
	};
	const FVector2D Field(1250, 230);
	Tile(Field.X, Field.Y, 4000);
	for (double Size = 4000; Size < 40000; Size *= 3)
		for (int32 I = 0; I < 9; ++I)
			if (I != 4) Tile(Field.X + (I / 3 - 1) * Size, Field.Y + (I % 3 - 1) * Size, Size);
	// Ufka kadar karolar daha fazla büyümez.
	for (int32 X = -4; X <= 4; ++X)
		for (int32 Y = -4; Y <= 4; ++Y)
			if (FMath::Max(FMath::Abs(X), FMath::Abs(Y)) > 1) Tile(Field.X + X * 36000.0, Field.Y + Y * 36000.0, 36000);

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
	Strip(20, 14, 60, 16, FLinearColor(0.16f, 0.155f, 0.145f), -0.01);  // kişilerin durduğu beton alan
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

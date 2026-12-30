#pragma once

#include "CoreMinimal.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "SimEarth.h"
#include "SimMeter.h"
#include "SimPod.h"
#include "ScenarioView.generated.h"

class ASimEntity;

/** Cesium dünyasında senaryo oynatır: -SimSenaryo=dosya.json. Senaryo verilmezse dünyada yalnızca gezilir. */
UCLASS()
class AScenarioMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AScenarioMode();
	virtual void StartPlay() override;
	virtual void Tick(float DeltaTime) override;

	const FString& GetProblem() const { return Problem; }  // senaryo kurulamadıysa nedeni

private:
	FSimEarth Earth;
	FString Problem;
};

/** Otomatik çekimin bir karesi: -SimSenaryoCekim=dosya.json. Kare çekilirken zaman durur, döşemelerin yüklenmesi beklenir. */
struct FScenarioShot
{
	FString File, Entity, Commands;                       // Commands: bu kareden başlayarak geçerli konsol komutları, | ile ayrılır
	double Time = 0;                                      // s
	double Around = 150, Above = 12, Distance = 0;        // derece, derece, m; 0: varlığın boyuna göre
	double Fov = 60;
	double Measure = 0;                                   // s; çekimden sonra senaryo bu kadar oynatılıp kare süresi ölçülür
	double Rate = 1;                                      // ölçerken oynatma hızı
	bool bEye = false, bHud = true;
	bool bPod = false;                                    // hedefleme kamerası; Target: kilitlendiği varlık, boşsa Aim (ileri, sağa, yerden yukarı, m)
	FString Target;
	FVector Aim = FVector(1500, 0, 0);
	int32 Sensor = 0;                                     // ESimSensor
};

UCLASS()
class AScenarioPlayer : public APlayerController
{
	GENERATED_BODY()

public:
	enum class EView : uint8 { Orbit, Eye, Pod, Free };

	AScenarioPlayer();
	virtual void BeginPlay() override;
	virtual void PlayerTick(float DeltaTime) override;

	ASimEntity* GetWatched() const { return Watched.Get(); }
	const FScenarioShot* GetShot() const { return Shots.IsValidIndex(ShotIndex) ? &Shots[ShotIndex] : nullptr; }

	EView View = EView::Orbit;
	double Around = 150, Above = 12, Distance = 0, Fov = 60;  // varlığın arkasından ölçülür; FScenarioShot ile aynı
	bool bLabels = true, bHelp = true;
	FSimPod Pod;

private:
	void Watch(int32 Step);
	void Attach();  // serbest gezerken görüntünün ortasına en yakın varlığa bağlanır
	void StepShots();

	TWeakObjectPtr<ASimEntity> Watched;
	double WantedRate = 1;
	TArray<FScenarioShot> Shots;
	int32 ShotIndex = -1, FramesAfter = -1, Ordered = -1;
	double Settled = 0, Waiting = 0;
	FSimMeter Meter;
};

UCLASS()
class AScenarioCamera : public APlayerCameraManager
{
	GENERATED_BODY()

protected:
	virtual void UpdateViewTarget(FTViewTarget& OutVT, float DeltaTime) override;

private:
	TWeakObjectPtr<ASimEntity> Before;
	double Heading = 0;  // derece; varlığın yönünü yumuşak izler
};

UCLASS()
class AScenarioHud : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;

private:
	void Write(const FString& Text, double X, double Y, int32 Size, const FLinearColor& Color = FLinearColor(0.92f, 0.95f, 1));
};

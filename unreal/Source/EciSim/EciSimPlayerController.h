#pragma once

#include "CoreMinimal.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "EciSimPlayerController.generated.h"

class ASimEntity;

/** Klavye ve oyun kolunu çekirdeğin komutlarına çevirir. Araca doğrudan dokunmaz. */
UCLASS()
class AEciSimPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	AEciSimPlayerController();
	virtual void BeginPlay() override;
	virtual void PlayerTick(float DeltaTime) override;

	ASimEntity* GetVehicle() const;
	/** Uçağın lövyesi vardır. */
	static bool IsAircraft(const ASimEntity& Vehicle);
	/** Gazı keser, frene basar. */
	static void Park(ASimEntity& Vehicle);
	/** Helikopterde yardımcı pilot açıkken tuşlar hız, yön ve tırmanma ister; kapalıyken kumandaları doğrudan oynatır. */
	bool IsAssisted() const { return bAssist; }
	double GetWantedSpeed() const { return GuideSpeed; }  // m/s
	int32 CameraMode = 0;  // 0 arkadan, 1 sürücü veya pilot gözü, 2 yandan
	FString Message;       // son reddedilen komutun nedeni

private:
	void NextVehicle();
	void StartInAir(ASimEntity& Aircraft);
	void Drive(ASimEntity& Vehicle, float DeltaTime);
	void Fly(ASimEntity& Aircraft, float DeltaTime);
	void FlyHelicopter(ASimEntity& Helicopter, float DeltaTime);
	void ResetInput();
	void PressDemoKeys(const ASimEntity& Vehicle);
	void Hold(const FKey& Key, bool bDown);
	void NextFit(ASimEntity& Vehicle);

	double Steer = 0;
	FVector Stick = FVector::ZeroVector;  // yunuslama, yatış, sapma
	double Throttle = 0;
	bool bAssist = true;
	double GuideSpeed = 0;
	int32 FitIndex = 0;
	bool bAirStart = false;    // -SimHava: hava aracı havada başlar
	bool bDemo = false;        // -SimDeneme: tuşlara kendisi basar; araç sağa döner, uçak ve helikopter kalkar
	FString ShotPath;          // -SimResim=dosya.png -SimResimAn=saniye: ekran görüntüsü alıp kapanır
	double ShotTime = 0;
	int32 FramesAfterShot = -1;
};

/** Simülasyon adımından sonra hesaplanır, böylece araç ile kamera arasında kare farkı olmaz. */
UCLASS()
class ASimCameraManager : public APlayerCameraManager
{
	GENERATED_BODY()

protected:
	virtual void UpdateViewTarget(FTViewTarget& OutVT, float DeltaTime) override;

private:
	FVector View = FVector::XAxisVector, LastFocus = FVector::ZeroVector;
	TWeakObjectPtr<ASimEntity> Followed;
	int32 FollowedMode = -1;
};

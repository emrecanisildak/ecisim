#pragma once

#include "CoreMinimal.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "SimDemo.h"
#include "SimMeter.h"
#include "SimPod.h"
#include "SimShots.h"
#include "SimWorldSubsystem.h"
#include "EciSimPlayerController.generated.h"

class ASimEntity;
class FSimEarth;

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
	static bool IsPerson(const ASimEntity& Vehicle);
	static bool IsDrone(const ASimEntity& Vehicle);
	/** Gazı keser, frene basar. */
	static void Park(ASimEntity& Vehicle);
	/** Helikopterde yardımcı pilot açıkken tuşlar hız, yön ve tırmanma ister; kapalıyken kumandaları doğrudan oynatır. */
	bool IsAssisted() const { return bAssist; }
	double GetWantedSpeed() const { return GuideSpeed; }  // m/s
	int32 CameraMode = 0;  // 0 arkadan, 1 sürücü veya pilot gözü, 2 yandan, 3 hedefleme kamerası (hava araçları)
	FSimPod Pod;
	FString Message;       // son reddedilen komutun nedeni
	/** Tür listesi: sınıflara ayrılmış, Enter ile açılır. */
	struct FGroup
	{
		FString Title;
		TArray<FSimTypeInfo> Types;
	};
	const TArray<FGroup>& GetGroups() const { return Groups; }
	bool IsChoosing() const { return bChoosing; }
	FIntPoint GetMark() const { return Mark; }  // listedeki imleç: sütun, satır
	/** Çekimdeki kare; oynanıyorsa nullptr. */
	const FSimShot* GetShot() const { return Shots.IsValidIndex(ShotIndex) ? &Shots[ShotIndex] : nullptr; }

	/** Oynayan gösteri uçuşu; yoksa nullptr. */
	FSimDemo* GetDemo() const { return Demo.Get(); }
	double GetDemoTime() const;  // s; eksi ısınmadır
	/** Konya; deneme sahasında nullptr. */
	const FSimEarth* GetEarth() const;
	/** Çevre yüklenene kadar simülasyon durur, ekran karanlıktır. */
	bool IsWaiting() const { return bWaiting; }
	/** Fareyle bakış: sağa ve yukarı, derece; aracı izleyen kamera bununla döner, pilot başını çevirir. */
	FVector2D GetLook() const { return Look; }
	/** Tuş listesi araç alınınca bir süre görünür, F1 açar ve kapatır. */
	bool IsHelpShown() const { return GetWorld()->GetRealTimeSeconds() < HelpUntil; }
	double GetZoom() const { return Zoom; }  // izleyen kameranın uzaklığının katı

private:
	void StartDemo();
	void StepDemo(float DeltaTime);
	void NextVehicle(int32 Step);
	void Take(const FSimTypeInfo& Type);
	void StepList();
	void StartInAir(ASimEntity& Aircraft);
	void Drive(ASimEntity& Vehicle, float DeltaTime);
	void Fly(ASimEntity& Aircraft, float DeltaTime);
	void FlyHelicopter(ASimEntity& Helicopter, float DeltaTime);
	void FlyDrone(ASimEntity& Drone);
	void Walk(ASimEntity& Person, float DeltaTime);
	void ResetInput();
	void PressDemoKeys(const ASimEntity& Vehicle);
	void Hold(const FKey& Key, bool bDown);
	void NextFit(ASimEntity& Vehicle);
	void Choose(const FString& Type);
	/** Anahtarı bir sonraki konumuna, sonuncudaysa ilkine alır. */
	void Turn(ASimEntity& Vehicle, const TCHAR* Switch);
	void SwitchLights(ASimEntity& Vehicle);
	void Dispense(ASimEntity& Vehicle);  // fişek ve folyo
	void SetSun(double HeightDeg);
	void StartShot();
	void StepShots();
	void StepWorldShot(const FSimShot& Shot);
	void StepLook(float DeltaTime);
	/** Araç yeni bir yere geçti: çevresi yüklenene kadar beklenir. */
	void AwaitWorld();
	void StepWaiting();

	TArray<FGroup> Groups;
	bool bChoosing = false;
	FIntPoint Mark = FIntPoint::ZeroValue;
	double Steer = 0;
	FVector Stick = FVector::ZeroVector;  // yunuslama, yatış, sapma
	double Throttle = 0;
	FVector2D Gaze = FVector2D::ZeroVector;  // kişinin başı: sağa, yukarı; -1…+1
	int32 GestureIndex = 0;
	bool bAssist = true;
	double GuideSpeed = 0;
	int32 FitIndex = 0;
	bool bAirStart = false;    // -SimHava: hava aracı havada başlar
	bool bDemo = false;        // -SimDeneme: tuşlara kendisi basar; araç sağa döner, uçak ve helikopter kalkar
	int32 SunStep = 0;
	TArray<FSimShot> Shots;    // sırayla çekilir, bitince kapanır
	int32 ShotIndex = -1;
	double ShotStart = 0;      // simülasyon saati, s
	double ShotClock = 0;      // kare süresini ölçmek için, s
	int32 FramesAfterShot = -1;
	bool bWaiting = false;
	double WaitingSince = 0, LoadedSince = 0;  // gerçek saat, s
	FVector WaitedAt = FVector(1e12);          // en son çevresi beklenen yer
	FSimMeter Meter;
	FVector2D Look = FVector2D::ZeroVector;
	double LookedAt = 0, Zoom = 1, HelpUntil = 0;
	TUniquePtr<FSimDemo> Demo;  // -SimDemo=dosya
	double DemoStart = 0;       // simülasyon saati, s
	FString Reel;               // -SimKayit=klasör: demonun kareleri buraya yazılır, bitince kapanır
	int32 Reeled = 0, ReelStep = 1, ReelFrame = 0;  // -SimKayitAdim: yalnızca her kaçıncı kare, önizleme için
	double ReelFrom = 0, ReelTo = 1e9;              // -SimKayitBas, -SimKayitSon: yalnızca bu saniyeler arası
	int32 DemoSecond = MIN_int32;  // günlüğe saniyede bir yazmak için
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

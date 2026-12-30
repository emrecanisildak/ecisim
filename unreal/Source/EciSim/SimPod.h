#pragma once

#include "CoreMinimal.h"

class ASimEntity;
class APlayerController;
class UCanvas;
struct FMinimalViewInfo;

/**
 * Hedefleme kamerası: gövdenin altındaki dengelenmiş taret. Araç dönse de baktığı yerde kalır; yere veya bir hedefe kilitlenir.
 * İki oyuncu denetleyicisi de aynı kamerayı kullanır.
 */
class FSimPod
{
public:
	/** Bu türde kamera var mı: uçak, helikopter ve insansızlar. */
	static bool Has(const ASimEntity& Entity);
	/** Kamera öne ve aşağı bakar, en geniş açıdadır. */
	void Reset() { bReady = false; }
	/** Fare: sağa ve yukarı; dar açıda daha ince döner. */
	void Slew(double Right, double Up);
	void Zoom(int32 Step) { Level = FMath::Clamp(Level + Step, 0, Levels - 1); }
	/** Artının altındaki hedefi, yoksa yerdeki noktayı tutar; kilitliyse bırakır. */
	void ToggleLock() { bWantLock = true; }
	/** Bakış değişti: kamera kendi görüntü kipine geçer, çıkınca dışarının kipi geri gelir. */
	static void SwitchView(bool bPod);
	/** Otomatik çekim: öndeki bu noktaya (m; ileri, sağa, yerden yukarı) ve bu açıyla. */
	void Aim(const FVector& Ahead, double Fov);
	/** Otomatik çekim: bu varlığa kilitlenir. */
	void Follow(ASimEntity* Entity, double Fov);

	void See(APlayerController& Player, ASimEntity& Entity, FMinimalViewInfo& Out, double DeltaTime);
	/** Bu kare hedefleme kamerasından bakılmıyor. */
	static void Stop(APlayerController& Player);
	static bool IsLooking();
	void Draw(UCanvas& Canvas, const ASimEntity& Entity) const;

private:
	static constexpr int32 Levels = 6;
	static constexpr double Fovs[Levels] = {24, 12, 6, 3, 1.5, 0.75};  // derece, yatay

	FVector EyeOf(const ASimEntity& Entity) const;
	bool Ground(UWorld& World, const FVector& Eye, const FVector& Way, FVector& Out) const;

	TWeakObjectPtr<ASimEntity> Owner, Target;
	FVector Way = FVector::XAxisVector, Point = FVector::ZeroVector, UpNow = FVector::ZAxisVector;
	FVector2D Turn = FVector2D::ZeroVector;
	FVector WantedAhead = FVector::ZeroVector;
	TWeakObjectPtr<ASimEntity> WantedTarget;
	int32 Level = 0;
	double Fov = 24, FixedFov = 0, Range = 0, Azimuth = 0, Elevation = 0, Shake = 0, SlewedAt = -10;
	double Latitude = 0, Longitude = 0, Altitude = 0;
	bool bReady = false, bLocked = false, bWantLock = false, bOnGround = false, bWantAim = false, bGeo = false;
};

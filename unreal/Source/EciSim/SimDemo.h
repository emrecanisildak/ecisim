#pragma once

#include "Camera/CameraTypes.h"
#include "CoreMinimal.h"

class ASimEntity;

/**
 * Senaryolu gösteri uçuşu (Data/demo_*.json): bir pilot kumandalara zaman çizelgesine göre basar, kamera çekimden çekime geçer.
 * Uçağı çekirdeğin fiziği uçurur; senaryo konum veya hız yazmaz.
 */
class FSimDemo
{
public:
	/** Okunamazsa nullptr; nedeni günlüğe yazılır. */
	static TUniquePtr<FSimDemo> Load(const FString& File);

	FString Type, Fit;
	double Sun = 30, Length = 60;                 // derece; s
	TArray<TPair<FString, FString>> Commands;     // başta gönderilen komutlar

	FTransform Course;                            // senaryonun ekseninden sahneye: x kalkış yönü, z yerden
	TFunction<double(const FVector&)> Floor = [](const FVector&) { return 0.0; };  // sahnedeki noktanın altındaki yer, cm

	/** Senaryonun T anındaki kumandalarını gönderir. Eksi T ısınmadır: uçak frende bekler. */
	void Fly(ASimEntity& Aircraft, double T, double Dt);
	/** Kamerayı kurar. Görüntü bir önceki kareden koptuysa bOutCut, pilotun gözündeyse bOutEye. */
	void See(const ASimEntity& Aircraft, double T, double Dt, FMinimalViewInfo& Out, bool& bOutCut, bool& bOutEye);
	/** Başta ve sonda karartma, 0-1. */
	double Shade(double T) const;

private:
	struct FStep
	{
		double At = 0;
		TMap<FString, double> Values;
	};
	struct FView
	{
		double At = 0;
		FString Kind;                              // yer, gecis, govde, takip, kokpit
		FVector Eye = FVector::ZeroVector, EyeEnd = FVector::ZeroVector, Target = FVector::ZeroVector, TargetEnd = FVector::ZeroVector;  // m
		double Fov = 50, FovEnd = 50;              // derece
		double Frame = 0;                          // m; yazılırsa kadraj uzaklık değişse de bu genişliği tutar
		double Ahead = 2;                          // gecis: kameranın uçağın kaç saniye önüne konacağı
		double Lag = 4;                            // takip: 1/s; küçüldükçe kamera geç döner
		bool bLevel = false;                       // takip: ufuk düz kalır, uçağın yatışı görünür
		TArray<FVector> Head;                      // kokpit: çekimin saniyesi, başın sağa ve yukarı dönüşü (derece)
	};

	TArray<FStep> Steps;
	TArray<FView> Views;
	double Pull = 0, Roll = 0, Throttle = 0;       // kumandaların şimdiki yeri
	int32 Seen = INDEX_NONE;                       // son karedeki çekim
	FVector Start = FVector::ZeroVector, Fixed = FVector::ZeroVector;
	FQuat Trailing = FQuat::Identity;
};

// Kızılötesi kamera ve gece görüş. Sahnenin renginden değil sıcaklığından görüntü üretir:
// yüzeylerin sıcaklığı SimSurfaceHeat'ten, araçların ısı kaynakları varlıklardan gelir; dalga boyu 3,7-4,8 mikrometredir.
#pragma once

#include "CoreMinimal.h"
#include "RHIResources.h"
#include "SimSurfaceHeat.h"

enum class ESimSensor : uint8
{
	Day,         // gündüz kamerası: görüntüye dokunulmaz
	WhiteHot,    // sıcak beyaz
	BlackHot,    // sıcak siyah
	NightGreen,  // ışık yükselteç, yeşil fosfor
	NightWhite,  // ışık yükselteç, beyaz fosfor
	Num
};

/** Bir gövdenin ısınan yeri: iki ucu gövdeye göre metre olan kapsül. */
struct FSimHeatSource
{
	FVector3f From = FVector3f::ZeroVector, To = FVector3f::ZeroVector;
	float Radius = 0.3f;  // m
	float Rise = 0;       // K, ortasında; kenara doğru söner
};

/** Egzozdan çıkan sıcak gaz. */
struct FSimHeatPlume
{
	FVector3f Exit = FVector3f::ZeroVector, Way = -FVector3f::XAxisVector;  // gövdeye göre; m, birim
	float Radius = 0.2f, Length = 5;                                         // m
	float Rise = 0;                                                          // K, çıkışta
	float Speed = 50;                                                        // m/s: çalkantının akışı
};

enum class ESimHeatSkin : uint8 { Panel, Armour, Person };

/** Kendi ısısı olan gövde: araç, uçak, kişi. */
struct FSimHeatBody
{
	FTransform World;                                // gövdeden sahneye; gövde metredir, ölçek 100'dür
	uint8 Stencil = 0;                               // bu gövdenin çizimdeki numarası
	ESimHeatSkin Skin = ESimHeatSkin::Panel;
	FVector3f Travel = FVector3f::ZeroVector;        // havaya göre hızı, gövde ekseninde, m/s
	FVector3f Half = FVector3f(1);                   // yarı ölçüleri, m; numarası paylaşılan gövdeler bununla ayrılır
	TArray<FSimHeatSource, TInlineAllocator<16>> Sources;
	TArray<FSimHeatPlume, TInlineAllocator<4>> Plumes;
};

/** Yanan parça ya da arkasındaki sıcak duman: iki ucu ayrı kalınlıkta ve sıcaklıkta şerit. Konumlar sahnenin ekseninde, cm. */
struct FSimHeatFire
{
	FVector From = FVector::ZeroVector, To = FVector::ZeroVector;
	float FromRadius = 0.3f, ToRadius = 0.3f;  // m
	float FromRise = 0, ToRise = 0;            // K, havaya göre
	float FromCover = 1, ToCover = 1;          // arkasını kapatma payı
	bool bGlare = false;                       // merceğe pus yayacak kadar sıcak
};

/** Patlamanın bulutu; biçimi görünen patlamayla aynıdır (SimBlast.ush). */
struct FSimHeatBlast
{
	FVector Middle = FVector::ZeroVector;  // saran kutunun ortası, cm
	FVector4f Half, Spot, Top, State, Low, Stem, Skirt, Throw;
	float Soot = 1, Dust = 1;              // isin ve tozun ışığı kesme gücü, 1/m
	float Fire = 0;                        // ateşin yayılması
	float SootRise = 0, DustRise = 0;      // K, havaya göre
};

/** Süren duman; biçimi görünen dumanla aynıdır (SimPlume.ush). */
struct FSimHeatPlumeCloud
{
	FVector Middle = FVector::ZeroVector;  // saran kutunun ortası, cm
	FVector4f Half, Spot, K0, K1, K2, K3;
	float Rise = 0;                        // kaynaktaki sıcaklık artışı, K
	float Veil = 1;                        // bu bantta ışığı kesme payı, görünen ışıktakine göre
};

/** Isınmış yer. */
struct FSimHeatScar
{
	FVector At = FVector::ZeroVector;  // cm
	float Radius = 1, Rise = 0, Seed = 0;  // m, K
};

/** Yanan tarla: alevin her noktaya vardığı anın haritası (SimField.cpp). Aynı anda biri çizilir. */
struct FSimHeatField
{
	FTextureReferenceRHIRef Map, Wide;     // boşsa yanan tarla yok
	FVector Middle = FVector::ZeroVector;  // cm
	float Half = 1, Age = 0, Burn = 6;     // m, s, s
	float Front = 0, Ground = 0, Cooling = 60;  // K, K, s
};

/** Bir karenin bütün girdisi. Konumlar sahnenin ekseninde, cm. */
struct FSimSensorFrame
{
	ESimSensor Mode = ESimSensor::Day;
	bool bGoggles = false;      // gece görüş gözlükle: yuvarlak görüş alanı
	bool bPod = false;          // hedefleme kamerası: görüntü algılayıcının kendi çözünürlüğünde
	FSimSurfaceTable Surfaces;
	FVector Ground = FVector::ZeroVector, North = FVector::XAxisVector, East = FVector::YAxisVector, Up = FVector::ZAxisVector;  // havanın sıcaklığının bilindiği yer ve yönler
	FVector ToSun = FVector::ZAxisVector;
	float SunLux = 0;           // güneşin sahnedeki şiddeti: gölge payı bundan bulunur
	float Fade = 0.08f;         // havanın bu bantta 1 km'de tuttuğu pay (üs)
	float Cloud = 0, Wet = 0, SnowCover = 0, Wind = 2;  // 0-1; m/s
	float NightGlow = 0.0006f;  // gece göğünün yakın kızılötesi aydınlatması, lüks karşılığı
	double Time = 0;            // s
	TArray<FSimHeatBody> Bodies;
	TArray<FSimHeatFire> Fires;
	TArray<FSimHeatBlast> Blasts;
	TArray<FSimHeatPlumeCloud> Smokes;
	TArray<FSimHeatScar> Scars;
	FSimHeatField Field;
	FTextureReferenceRHIRef Noise;  // patlamanın ve dumanın gürültü dokusu; yoksa bulut çizilmez
};

/** Ortak çizim numaraları (özel derinlik); tek tek gövdeler 1'den başlar. */
namespace SimStencil
{
	constexpr uint8 LastBody = 200, Traffic = 240, Person = 241;
}

namespace SimSensor
{
	/** Görüntü üreticiye sıradaki kareyi verir; oyun iş parçacığından her kare çağrılır. */
	SIMSENSOR_API void Submit(FSimSensorFrame&& Frame);
	/** sim.sensor: 0 gündüz, 1 beyaz sıcak, 2 siyah sıcak, 3 gece görüş yeşil, 4 gece görüş beyaz. */
	SIMSENSOR_API ESimSensor GetMode();
	SIMSENSOR_API void SetMode(ESimSensor Mode);
	inline bool IsThermal(ESimSensor Mode) { return Mode == ESimSensor::WhiteHot || Mode == ESimSensor::BlackHot; }
	inline bool IsNight(ESimSensor Mode) { return Mode == ESimSensor::NightGreen || Mode == ESimSensor::NightWhite; }
}

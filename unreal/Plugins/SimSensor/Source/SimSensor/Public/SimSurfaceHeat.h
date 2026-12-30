// Yüzeylerin sıcaklığı: her malzemenin son iki günlük güneş, hava ve gökyüzü alışverişi ısı iletimi denklemiyle çözülür.
// Sonuç güneşin doğrusal katkılarına ayrılır; gölgeleyici her noktanın yönüne ve gölgesine göre toplar.
#pragma once

#include "CoreMinimal.h"

enum class ESimSurface : uint8 { Soil, Plant, Asphalt, Concrete, Tile, Panel, Armour, Water, Snow, Glass, Num };

struct FSimSurfaceInput
{
	double Latitude = 38, Declination = 0;  // derece
	double SunHour = 12;                    // yerel güneş saati
	double AirMean = 285, AirSwing = 6;     // K; günün ortalaması ve yarı genliği
	double Cloud = 0, Wind = 2;             // 0-1, m/s
	double Wet = 0;                         // yüzeylerin ıslaklığı, 0-1
	double Snow = 0;                        // yerdeki kar, 0-1: açıkta kalan toprak ıslak ve soğuktur
	double Deep = 0;                        // K: bir metre derindeki toprağın günün ortalamasından farkı

	/** Havanın o saatteki sıcaklığı, K: en soğuk gün doğumunda, en sıcak öğleden üç saat sonradır. */
	SIMSENSOR_API double AirAt(double Hour) const;
	SIMSENSOR_API bool IsNear(const FSimSurfaceInput& Other) const;
};

struct FSimSurfaceTable
{
	struct FRow
	{
		float Shade = 285;       // K: gölgede, gökyüzünü görmeyen yüzey
		float Sky = 0;           // K: bütün gökyüzünü görünce eklenen (gece eksi)
		float Emit = 0.93f;
		float Bright = 0.2f;     // hesabın varsaydığı görünür yansıtma; koyu olan daha çok ısınır
		float Fresh[5] = {};     // K: son yarım saatin güneşi; yukarı, kuzey, doğu, güney, batı
		float Stored[5] = {};    // K: daha önceki güneşten kalan
	};
	FRow Rows[static_cast<int32>(ESimSurface::Num)];
	float Air = 285;             // K, yerden 2 m'de
	float SunBand = 0;           // güneşin 3,7-4,8 mikrometredeki aydınlatması, 300 K'lik kara cismin ışımasına göre
	float SkyDepth = 0.3f;       // göğün başucunda bu banttaki örtüsü (üs)
};

SIMSENSOR_API FSimSurfaceTable SolveSurfaceHeat(const FSimSurfaceInput& Input);

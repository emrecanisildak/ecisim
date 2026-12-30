#pragma once

#include "CoreMinimal.h"

// Arac plakasi il kodu: bulunulan yere en yakin il merkezi (cogunluk) + buyuk sehirlerden gelenler.
// Ornek ozel verisi 0 = il kodu (1..81) + renk/plaka tohumu (0..1); M_CivilVehicle ikisini ayirir (Tools/ue/setup_vehicles.py).
namespace TRPlates
{
	// il merkezleri, plaka sirasiyla (boylam, enlem)
	inline constexpr float Il[81][2] = {
		{35.32f, 37.00f}, {38.28f, 37.76f}, {30.54f, 38.76f}, {43.05f, 39.72f}, {35.83f, 40.65f}, {32.86f, 39.93f}, {30.71f, 36.89f},
		{41.82f, 41.18f}, {27.84f, 37.85f}, {27.89f, 39.65f}, {29.98f, 40.14f}, {40.50f, 38.88f}, {42.11f, 38.40f}, {31.61f, 40.73f},
		{30.29f, 37.72f}, {29.06f, 40.19f}, {26.41f, 40.15f}, {33.61f, 40.60f}, {34.95f, 40.55f}, {29.09f, 37.77f}, {40.23f, 37.91f},
		{26.56f, 41.68f}, {39.22f, 38.67f}, {39.49f, 39.75f}, {41.27f, 39.90f}, {30.52f, 39.78f}, {37.38f, 37.07f}, {38.39f, 40.91f},
		{39.48f, 40.46f}, {43.74f, 37.57f}, {36.16f, 36.20f}, {30.55f, 37.76f}, {34.63f, 36.80f}, {28.98f, 41.03f}, {27.14f, 38.42f},
		{43.10f, 40.60f}, {33.78f, 41.38f}, {35.49f, 38.72f}, {27.22f, 41.73f}, {34.16f, 39.15f}, {29.92f, 40.77f}, {32.48f, 37.87f},
		{29.98f, 39.42f}, {38.31f, 38.35f}, {27.43f, 38.61f}, {36.94f, 37.58f}, {40.74f, 37.31f}, {28.36f, 37.22f}, {41.49f, 38.73f},
		{34.71f, 38.62f}, {34.68f, 37.97f}, {37.88f, 40.98f}, {40.52f, 41.02f}, {30.40f, 40.77f}, {36.33f, 41.29f}, {41.94f, 37.93f},
		{35.15f, 42.03f}, {37.02f, 39.75f}, {27.51f, 40.98f}, {36.55f, 40.31f}, {39.72f, 41.00f}, {39.55f, 39.11f}, {38.79f, 37.16f},
		{29.41f, 38.67f}, {43.38f, 38.49f}, {34.81f, 39.82f}, {31.79f, 41.45f}, {34.03f, 38.37f}, {40.22f, 40.26f}, {33.22f, 37.18f},
		{33.51f, 39.85f}, {41.13f, 37.88f}, {42.46f, 37.52f}, {32.34f, 41.64f}, {42.70f, 41.11f}, {44.04f, 39.92f}, {29.27f, 40.65f},
		{32.62f, 41.20f}, {37.12f, 36.72f}, {36.25f, 37.07f}, {31.16f, 40.84f}};

	inline int32 Nearest(double Lon, double Lat)
	{
		const double K = FMath::Cos(FMath::DegreesToRadians(Lat));
		double Best = 1e9;
		int32 Out = 34;
		for (int32 i = 0; i < 81; ++i)
		{
			const double D = FMath::Square((Il[i][0] - Lon) * K) + FMath::Square(Il[i][1] - Lat);
			if (D < Best) { Best = D; Out = i + 1; }
		}
		return Out;
	}

	// Seed (0..1) -> il kodu + tohum. Pay: %76 yerel, %12 Istanbul, %5 Ankara, %7 diger
	inline float Encode(int32 Local, float Seed)
	{
		const float H = FMath::Frac(Seed * 613.f);
		int32 Code = Local;
		if (H > 0.95f) Code = 6;
		else if (H > 0.83f) Code = 34;
		else if (H > 0.76f) Code = 1 + FMath::Min(80, FMath::FloorToInt32(FMath::Frac(Seed * 3571.f) * 81.f));
		return Code + FMath::Clamp(Seed, 0.002f, 0.998f);
	}
}

#include "SimSurfaceHeat.h"

namespace
{
	constexpr double Step = 300, Day = 86400;  // s
	constexpr int32 Steps = 2 * 288, Fresh = 6;  // iki gün; son yarım saat
	constexpr double Sigma = 5.670e-8;

	struct FMatter
	{
		double Conduct, Store;  // W/mK, J/m3K
		double Thick;           // m; 0: yarı sonsuz
		double Absorb, Emit, Bright;
		double Vent;            // havayla alışverişin katı: ince yaprak düz duvardan çok alışverişte bulunur
		double Evaporate;       // güneşin buharlaşmaya giden payı
	};
	constexpr FMatter Materials[] = {
		{0.90, 1.6e6, 0, 0.74, 0.93, 0.20, 1.0, 0.12},      // toprak
		{0.40, 3.0e6, 0.0005, 0.50, 0.97, 0.08, 2.6, 0.50}, // bitki
		{1.20, 2.0e6, 0, 0.91, 0.95, 0.08, 1.0, 0},         // asfalt
		{1.30, 2.0e6, 0, 0.60, 0.93, 0.35, 1.0, 0},         // beton, sıva, taş
		{0.80, 1.6e6, 0.022, 0.70, 0.93, 0.22, 1.1, 0},     // kiremit
		{40.0, 3.6e6, 0.0015, 0.62, 0.88, 0.25, 1.0, 0},    // ince sac
		{40.0, 3.7e6, 0.040, 0.76, 0.91, 0.12, 1.0, 0},     // zırh
		{600., 4.2e6, 6.0, 0.93, 0.98, 0.03, 1.0, 0.45},    // su: karışan katman
		{0.25, 6.0e5, 0, 0.18, 0.98, 0.80, 1.0, 0},         // kar
		{0.90, 2.1e6, 0.006, 0.25, 0.86, 0.06, 1.0, 0},     // cam
	};
	static_assert(UE_ARRAY_COUNT(Materials) == static_cast<int32>(ESimSurface::Num));

	/** Yüzeye bir adım boyunca 1 W/m2 verilince yüzey sıcaklığının sonraki adımlardaki izi, K. */
	TArray<double> Response(const FMatter& M, double Loss)
	{
		constexpr int32 Nodes = 16;
		double Size[Nodes], T[Nodes] = {}, C[Nodes], D[Nodes];
		const double Total = M.Thick > 0 ? M.Thick : 0.9, Growth = M.Thick > 0 ? 1.0 : 1.38;
		double Sum = 0, One = 1;
		for (double& S : Size) Sum += One, S = One, One *= Growth;
		for (double& S : Size) S *= Total / Sum;

		TArray<double> Out;
		Out.SetNumUninitialized(Steps);
		for (int32 K = 0; K < Steps; ++K)
		{
			// Geri Euler: üç köşegenli dizge. Arka yüz yalıtılmıştır.
			for (int32 I = 0; I < Nodes; ++I)
			{
				const double Heat = M.Store * Size[I] / Step;
				const double Up = I > 0 ? 2 * M.Conduct / (Size[I - 1] + Size[I]) : 0, Down = I < Nodes - 1 ? 2 * M.Conduct / (Size[I] + Size[I + 1]) : 0;
				const double Center = Heat + Up + Down + (I == 0 ? Loss : 0);
				const double Right = Heat * T[I] + (I == 0 && K == 0 ? 1.0 : 0.0);
				const double Pivot = Center - (I > 0 ? Up * C[I - 1] : 0);
				C[I] = Down / Pivot;
				D[I] = (Right + (I > 0 ? Up * D[I - 1] : 0)) / Pivot;
			}
			T[Nodes - 1] = D[Nodes - 1];
			for (int32 I = Nodes - 2; I >= 0; --I) T[I] = D[I] + C[I] * T[I + 1];
			Out[K] = T[0];
		}
		return Out;
	}
}

double FSimSurfaceInput::AirAt(double Hour) const
{
	return AirMean + AirSwing * (FMath::Cos((Hour - 15) * UE_DOUBLE_PI / 12) + 0.15 * FMath::Cos((Hour - 14) * UE_DOUBLE_PI / 6));
}

bool FSimSurfaceInput::IsNear(const FSimSurfaceInput& O) const
{
	const double Hours = FMath::Abs(SunHour - O.SunHour);
	return FMath::Min(Hours, 24 - Hours) < 0.06 && FMath::Abs(Latitude - O.Latitude) < 0.5 && FMath::Abs(Declination - O.Declination) < 0.3 && FMath::Abs(AirMean - O.AirMean) < 0.2
		&& FMath::Abs(AirSwing - O.AirSwing) < 0.2 && FMath::Abs(Cloud - O.Cloud) < 0.04 && FMath::Abs(Wind - O.Wind) < 0.7 && FMath::Abs(Wet - O.Wet) < 0.05 && FMath::Abs(Snow - O.Snow) < 0.05;
}

FSimSurfaceTable SolveSurfaceHeat(const FSimSurfaceInput& In)
{
	const double Lat = FMath::DegreesToRadians(In.Latitude), Dec = FMath::DegreesToRadians(In.Declination);
	const double Clear = 1 - 0.96 * FMath::Pow(In.Cloud, 2.2);
	const double Vent = 5.5 + 3.8 * In.Wind;                          // W/m2K
	const double Glow = 4 * Sigma * FMath::Pow(In.AirMean, 3.0);      // W/m2K: ışımayla alışveriş
	const double Cold = 98 * (1 - 0.86 * In.Cloud);                   // W/m2: göğün havadan eksiği

	FSimSurfaceTable Out;
	Out.Air = In.AirAt(In.SunHour);
	double Sun[Steps][5], Soft[Steps], AirWas[Steps];  // K adım önce: beş yönün doğrudan güneşi, dağınık ışık, hava
	for (int32 K = 0; K < Steps; ++K)
	{
		const double Hour = In.SunHour - (K + 0.5) * Step / 3600, Angle = (Hour - 12) * UE_DOUBLE_PI / 12;
		const double Height = FMath::Sin(Lat) * FMath::Sin(Dec) + FMath::Cos(Lat) * FMath::Cos(Dec) * FMath::Cos(Angle);
		const double North = FMath::Cos(Lat) * FMath::Sin(Dec) - FMath::Sin(Lat) * FMath::Cos(Dec) * FMath::Cos(Angle), East = -FMath::Cos(Dec) * FMath::Sin(Angle);
		const double Mass = 1 / FMath::Max(Height + 0.05, 0.05), Open = Height > 0 ? 1361 * FMath::Pow(0.72, FMath::Pow(Mass, 0.678)) : 0;
		const double Direct = Open * Clear;
		const double Faces[] = {Height, North, East, -North, -East};
		for (int32 F = 0; F < 5; ++F) Sun[K][F] = Direct * FMath::Max(0.0, Faces[F]);
		Soft[K] = Height > 0 ? 0.11 * Open * FMath::Sqrt(Height) + 0.32 * Open * Height * (1 - Clear) : 0;
		AirWas[K] = In.AirAt(Hour);
	}

	for (int32 S = 0; S < static_cast<int32>(ESimSurface::Num); ++S)
	{
		const FMatter& M = Materials[S];
		const double Exchange = Vent * M.Vent, Loss = Exchange + M.Emit * Glow;
		const TArray<double> G = Response(M, Loss);
		// Karın içinde açık kalan toprak ve asfalt eriyen suyla ıslaktır: güneşin bir bölümü erimeye ve buharlaşmaya gider.
		const bool bOpen = S <= static_cast<int32>(ESimSurface::Asphalt);
		const double Taken = M.Absorb * (1 - M.Evaporate) * (1 - 0.45 * In.Wet) * (bOpen ? 1 - 0.45 * In.Snow : 1);
		double Shade = 0, Sky = 0, Weight = 0, New[5] = {}, Old[5] = {};
		for (int32 K = 0; K < Steps; ++K)
		{
			Shade += G[K] * Loss * AirWas[K];
			Weight += G[K] * Loss;
			Sky += G[K] * (Taken * Soft[K] - M.Emit * Cold);
			for (int32 F = 0; F < 5; ++F) (K < Fresh ? New : Old)[F] += G[K] * Taken * Sun[K][F];
		}
		FSimSurfaceTable::FRow& Row = Out.Rows[S];
		// İki günden eskisi ortalama havadır; ıslak yüzey buharlaşmayla biraz soğur.
		Row.Shade = Shade + (1 - Weight) * In.AirMean - 1.6 * In.Wet;
		// Bir metre derindeki toprak mevsimi geriden izler: kışın alttan ısıtır, yazın soğutur. Kar bu ısıyı tutar, asfalt geçirir.
		if (M.Thick <= 0) Row.Shade += M.Conduct * In.Deep / Loss;
		Row.Sky = Sky * (1 - 0.5 * In.Wet);
		Row.Emit = FMath::Lerp(M.Emit, 0.975, 0.7 * In.Wet);
		Row.Bright = M.Bright;
		for (int32 F = 0; F < 5; ++F) Row.Fresh[F] = New[F], Row.Stored[F] = Old[F];
	}
	const double Height = FMath::Sin(Lat) * FMath::Sin(Dec) + FMath::Cos(Lat) * FMath::Cos(Dec) * FMath::Cos((In.SunHour - 12) * UE_DOUBLE_PI / 12);
	Out.SunBand = Height > -0.01 ? 1.7 * FMath::Exp(-0.22 / FMath::Max(Height + 0.05, 0.05)) * Clear : 0;
	Out.SkyDepth = 0.26 + 0.012 * FMath::Max(0.0, Out.Air - 273.15) + 0.5 * In.Wet;
	return Out;
}

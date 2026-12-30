#include "SimPages.h"

#include "SimRoads.h"
#include "SimInk.h"
#include "SimWorldSubsystem.h"

namespace
{
	const FLinearColor Black(0.002f, 0.0025f, 0.003f), White(0.8f, 0.84f, 0.88f), Grey(0.28f, 0.31f, 0.35f), Dark(0.03f, 0.035f, 0.042f);
	const FLinearColor Green(0.05f, 0.85f, 0.2f), Amber(1, 0.42f, 0.03f), Red(0.95f, 0.04f, 0.02f), Blue(0.05f, 0.25f, 1), Cyan(0.05f, 0.7f, 0.85f), Magenta(0.8f, 0.08f, 0.7f);
	constexpr double Knots = 1.943844, Feet = 1 / 0.3048;

	FString Whole(double V, int32 Digits = 0)
	{
		const int32 N = FMath::RoundToInt32(V);
		return Digits ? FString::Printf(TEXT("%0*d"), Digits, N) : FString::FromInt(N);
	}
	FString Heading(double Degrees)
	{
		return Whole(FMath::Fmod(FMath::RoundToDouble(Degrees) + 720, 360), 3);
	}

	void Arrow(FSimInk& Ink, const FVector2D& At, double Size, double Side, const FLinearColor& Color)
	{
		const auto P = [&](double X, double Y) { return At + FVector2D(X * Side, Y) * Size; };
		Ink.Fill({P(1, 0), P(0.1, -0.8), P(0.1, 0.8)}, Color);
		Ink.Fill({P(0.1, -0.35), P(-0.8, -0.35), P(-0.8, 0.35), P(0.1, 0.35)}, Color);
	}

	void Headlamp(FSimInk& Ink, const FVector2D& At, double Size, bool bHigh, const FLinearColor& Color)
	{
		TArray<FVector2D> Glass;
		for (int32 I = 0; I <= 10; ++I) Glass.Add(FSimInk::Around(At, Size * 0.7, 18.0 * I));
		Ink.Fill(Glass, Color);
		for (int32 I = 0; I < 4; ++I)
		{
			const double Y = (-0.5 + 0.33 * I) * Size;
			Ink.Line(At + FVector2D(-0.2 * Size, Y), At + FVector2D(-1.1 * Size, Y + (bHigh ? 0 : 0.28 * Size)), Color, 3);
		}
	}

	// --- Kara araçları ---

	void DrawCluster(FSimInk& Ink, const FSimPageData& D)
	{
		const bool bHeavy = D.Has("air_pressure");
		const double Speed = FMath::Abs(D.Value("speed")) * 3.6;
		Ink.Box({0, 0}, {1000, 360}, Black);
		for (int32 I = 0; I < 6; ++I) Ink.Box({310.0, 20.0 + 53 * I}, {380, 53}, FLinearColor(0.004f, 0.006f, 0.010f) * (1 + 0.3f * I));
		Ink.Dial({180, 190}, 150, D.Value("engine_rpm"), D.MaxRpm, D.MaxRpm > 4000 ? 1000 : 500, D.MaxRpm > 4000 ? 1000 : 100, Cyan, D.RedRpm);
		Ink.Text({180, 262}, D.MaxRpm > 4000 ? TEXT("x1000 d/dk") : TEXT("x100 d/dk"), 11, Grey);
		Ink.Dial({820, 190}, 150, Speed, D.MaxSpeed, D.MaxSpeed > 160 ? 40 : 20, 1, Cyan);
		Ink.Text({820, 262}, TEXT("km/sa"), 11, Grey);

		Ink.Text({500, 128}, Whole(Speed), 62, White, 0.5, true);
		Ink.Text({500, 182}, TEXT("km/sa"), 13, Grey);
		const FString Gear = D.Text("gear");
		const TCHAR* Gears[] = {TEXT("P"), TEXT("R"), TEXT("N"), TEXT("D")};
		for (int32 I = 0; I < 4; ++I)
		{
			const bool bNow = Gear == Gears[I];
			const int32 Engaged = FMath::RoundToInt32(D.Value("engaged_gear"));
			Ink.Text({395.0 + 70 * I, 224}, bNow && I == 3 && Engaged > 0 ? FString::Printf(TEXT("D%d"), Engaged) : FString(Gears[I]), bNow ? 26 : 19, bNow ? Amber : Grey, 0.5, bNow);
		}
		if (bHeavy)
		{
			const double Bar = D.Value("air_pressure") / 100;
			Ink.Text({350, 270}, TEXT("HAVA"), 11, Grey, 0);
			Ink.Box({410, 262}, {180, 14}, Dark);
			Ink.Box({410, 262}, {180 * FMath::Clamp(Bar / 12, 0.0, 1.0), 14}, D.On("warning_air_pressure") ? Red : Green);
			Ink.Text({652, 270}, FString::Printf(TEXT("%.1f bar"), Bar), 12, White, 1);
			Ink.Text({350, 300}, TEXT("RETARDER"), 11, Grey, 0);
			for (int32 I = 0; I < 5; ++I) Ink.Box({450.0 + 30 * I, 293}, {24, 13}, D.Value("retarder") > I ? Amber : Dark);
		}
		else
		{
			const double Kw = D.Value("longitudinal_g");
			Ink.Text({500, 268}, Heading(D.Value("heading")) + TEXT("°"), 15, White);
			Ink.Box({400, 292}, {200, 7}, Dark);
			Ink.Box({Kw < 0 ? 500 + 100 * FMath::Max(Kw, -1.0) : 500.0, 292}, {100 * FMath::Min(FMath::Abs(Kw), 1.0), 7}, Kw < 0 ? Amber : Cyan);
		}

		const FLinearColor Off(0.014f, 0.016f, 0.02f);
		Arrow(Ink, {362, 46}, 22, -1, D.On("light.sinyal_sol") ? Green : Off);
		Arrow(Ink, {638, 46}, 22, 1, D.On("light.sinyal_sag") ? Green : Off);
		Headlamp(Ink, {445, 46}, 17, false, D.On("light.kisa_far") ? Green : Off);
		Headlamp(Ink, {515, 46}, 17, true, D.On("light.uzun_far") ? Blue : Off);
		Ink.Arc({572, 46}, 14, 0, 360, D.On("parking_brake") ? Red : Off, 4);
		Ink.Text({572, 46}, TEXT("P"), 13, D.On("parking_brake") ? Red : Off, 0.5, true);
		double X = 360;
		for (const TPair<const TCHAR*, const char*>& Lamp : {TPair<const TCHAR*, const char*>{TEXT("ABS"), "abs_active"}, {TEXT("ÇEKİŞ"), "traction_active"}, {TEXT("KAPI"), "door_open"}})
		{
			if (!D.Has(Lamp.Value)) continue;
			Ink.Text({X, 334}, Lamp.Key, 13, D.On(Lamp.Value) ? Amber : Off, 0, true);
			X += 90;
		}
		Ink.Text({650, 334}, TEXT("MOTOR"), 13, D.On("engine_running") ? Off : Amber, 1, true);
	}

	/** Üstten bakış: geçilen yol, 50 m'lik kareler, pusula; sağda ivme dairesi. */
	void DrawRoadMap(FSimInk& Ink, const FSimPageData& D)
	{
		Ink.Box({0, 0}, {1000, 580}, FLinearColor(0.006f, 0.008f, 0.011f));
		const FVector2D Me(330, 360);
		const simcore::Vec3 P = D.State.Current.state.position;
		const FVector2D Here(P.x, -P.y);
		const double A = FMath::DegreesToRadians(D.Value("heading")), C = FMath::Cos(A), S = FMath::Sin(A);
		const auto ToPage = [&](const FVector2D& W)
		{
			const FVector2D R = W - Here;  // kuzey, doğu
			return Me + FVector2D(-R.X * S + R.Y * C, -(R.X * C + R.Y * S)) * 2.4;
		};
		Ink.Clip({0, 0}, {690, 580});
		const FSimRoads* const Roads = D.Map ? D.Map->Roads.Get() : nullptr;
		if (Roads)
		{
			// Sınıfa göre genişlik (m) ve renk; önce koyu kenarlar, sonra yolların içi: kavşaklar birleşik görünür.
			constexpr double Wide[] = {17, 14, 12, 10, 8.5, 7, 6.5};
			const FLinearColor Main(0.36f, 0.27f, 0.1f), Street(0.16f, 0.18f, 0.21f), Edge(0.02f, 0.024f, 0.03f);
			const TArray<const FSimRoads::FPiece*> Near = Roads->Around(Here, 240);
			for (const bool bInside : {false, true})
				for (const FSimRoads::FPiece* Piece : Near)
				{
					const int32 Class = FMath::Min<int32>(Piece->Class, 6);
					Ink.Line(ToPage(FVector2D(Piece->A)), ToPage(FVector2D(Piece->B)), !bInside ? Edge : Class <= 2 ? Main : Street, Wide[Class] * 2.4 + (bInside ? 0 : 5));
				}
		}
		else
			for (int32 I = -6; I <= 6; ++I)
			{
				const double X = (FMath::RoundToDouble(Here.X / 50) + I) * 50, Y = (FMath::RoundToDouble(Here.Y / 50) + I) * 50;
				Ink.Line(ToPage({X, Here.Y - 320}), ToPage({X, Here.Y + 320}), Dark, 2);
				Ink.Line(ToPage({Here.X - 320, Y}), ToPage({Here.X + 320, Y}), Dark, 2);
			}
		for (int32 I = 1; I < D.Trail.Num(); ++I) Ink.Line(ToPage(D.Trail[I - 1]), ToPage(D.Trail[I]), FLinearColor(0.03f, 0.3f, 0.9f), 9);
		Ink.Fill({Me + FVector2D(0, -26), Me + FVector2D(17, 18), Me + FVector2D(0, 8)}, White);
		Ink.Fill({Me + FVector2D(0, -26), Me + FVector2D(0, 8), Me + FVector2D(-17, 18)}, White * 0.8f);
		Ink.Unclip();
		Ink.Box({690, 0}, {310, 580}, FLinearColor(0.014f, 0.017f, 0.022f));
		const FString Street = Roads ? Roads->NameAt(Here) : FString();
		if (!Roads || !Street.IsEmpty())
		{
			if (Roads) Ink.Box({0, 0}, {690, 72}, FLinearColor(0.006f, 0.008f, 0.011f, 0.85f));
			Ink.Text({40, Roads ? 38.0 : 44.0}, Roads ? Street : TEXT("GEÇİLEN YOL"), Roads ? 20 : 17, White, 0, true);
			if (!Roads) Ink.Text({40, 74}, TEXT("kareler 50 m"), 13, Grey, 0);
		}
		const FVector2D N(630, 122);
		Ink.Arc(N, 38, 0, 360, Grey, 2);
		Ink.Text(FSimInk::Around(N, 24, -D.Value("heading")), TEXT("K"), 15, Red, 0.5, true);

		const FVector2D G(845, 190);
		Ink.Text({845, 40}, TEXT("İVME"), 16, White, 0.5, true);
		for (const double R : {55.0, 110.0}) Ink.Arc(G, R, 0, 360, Grey, 2);
		Ink.Line(G - FVector2D(110, 0), G + FVector2D(110, 0), Dark, 2);
		Ink.Line(G - FVector2D(0, 110), G + FVector2D(0, 110), Dark, 2);
		Ink.Disc(G + FVector2D(FMath::Clamp(D.Value("lateral_g"), -1.0, 1.0), -FMath::Clamp(D.Value("longitudinal_g"), -1.0, 1.0)) * 110, 9, Amber);
		Ink.Text({845, 322}, FString::Printf(TEXT("%+.2f g   %+.2f g"), D.Value("longitudinal_g"), D.Value("lateral_g")), 16, White);
		Ink.Line({710, 360}, {980, 360}, Dark, 3);
		Ink.Text({710, 400}, TEXT("Hız"), 15, Grey, 0);
		Ink.Text({980, 400}, Whole(FMath::Abs(D.Value("speed")) * 3.6) + TEXT(" km/sa"), 20, White, 1);
		Ink.Text({710, 444}, TEXT("Motor"), 15, Grey, 0);
		Ink.Text({980, 444}, Whole(D.Value("engine_rpm")) + TEXT(" d/dk"), 20, White, 1);
		Ink.Text({710, 488}, TEXT("Yön"), 15, Grey, 0);
		Ink.Text({980, 488}, Heading(D.Value("heading")) + TEXT("°"), 20, White, 1);
	}

	// --- Hava araçları ---

	/** Yapay ufuk: Center çevresinde, derece başına PerDegree piksel. */
	void DrawHorizon(FSimInk& Ink, const FSimPageData& D, const FVector2D& Center, double PerDegree)
	{
		const double Pitch = D.Value("pitch"), Roll = FMath::DegreesToRadians(D.Value("roll"));
		const FVector2D Along(FMath::Cos(Roll), -FMath::Sin(Roll)), Up(-FMath::Sin(Roll), -FMath::Cos(Roll));
		const auto At = [&](double X, double Degrees) { return Center + Along * X + Up * ((Degrees - Pitch) * PerDegree); };
		const double Far = 2000;
		Ink.Fill({At(-Far, 0), At(Far, 0), At(Far, 0) + Up * Far, At(-Far, 0) + Up * Far}, FLinearColor(0.02f, 0.13f, 0.42f));
		Ink.Fill({At(-Far, 0), At(Far, 0), At(Far, 0) - Up * Far, At(-Far, 0) - Up * Far}, FLinearColor(0.13f, 0.062f, 0.018f));
		Ink.Line(At(-Far, 0), At(Far, 0), White, 4);
		for (int32 Step = -18; Step <= 18; ++Step)
		{
			const double Mark = Step * 5;
			if (Step == 0 || FMath::Abs(Mark - Pitch) > 24) continue;
			const double Half = Step % 2 ? 26 : 58;
			Ink.Line(At(-Half, Mark), At(Half, Mark), White, 2.5);
			if (Step % 2 == 0)
				for (const double Side : {-1.0, 1.0}) Ink.Text(At(Side * (Half + 26), Mark), Whole(FMath::Abs(Mark)), 14, White);
		}
	}

	void DrawAttitude(FSimInk& Ink, const FSimPageData& D)
	{
		const FVector2D Center(500, 470);
		Ink.Box({0, 0}, {1000, 1000}, Black);
		Ink.Clip({200, 170}, {800, 770});
		DrawHorizon(Ink, D, Center, 13);
		Ink.Unclip();
		// Yatış ölçeği ve uçak simgesi
		for (const double A : {-60.0, -45.0, -30.0, -20.0, -10.0, 0.0, 10.0, 20.0, 30.0, 45.0, 60.0})
			Ink.Line(FSimInk::Around(Center, 262, A), FSimInk::Around(Center, FMath::IsNearlyZero(FMath::Fmod(FMath::Abs(A), 30.0)) ? 288 : 276, A), White, 3);
		const double Roll = -D.Value("roll");
		Ink.Fill({FSimInk::Around(Center, 258, Roll), FSimInk::Around(Center, 232, Roll - 3.5), FSimInk::Around(Center, 232, Roll + 3.5)}, Amber);
		for (const double Side : {-1.0, 1.0})
			Ink.Path({Center + FVector2D(Side * 130, 0), Center + FVector2D(Side * 55, 0), Center + FVector2D(Side * 30, 22), Center}, Amber, 6);

		const double Speed = D.Value("indicated_airspeed", D.Value("speed")) * Knots, Altitude = D.Value("altitude") * Feet, Radar = D.Value("radar_altitude", -1) * Feet;
		Ink.Box({20, 170}, {165, 600}, Dark);
		Ink.Box({815, 170}, {165, 600}, Dark);
		Ink.Tape({20, 170}, {165, 600}, Speed, 3.4, 10, 50, White, true);
		Ink.Tape({815, 170}, {165, 600}, Altitude, 0.5, 100, 500, White, false);
		Ink.Layer();  // hız ve yükseklik kutuları şeritlerin sayılarını örter
		const auto Boxed = [&](const FVector2D& At, const FString& Words)
		{
			Ink.Box(At - FVector2D(80, 34), {160, 68}, Black);
			Ink.Frame(At - FVector2D(80, 34), {160, 68}, White, 3);
			Ink.Text(At, Words, 34, White, 0.5, true);
		};
		Boxed({102, 470}, Whole(Speed));
		Boxed({898, 470}, Whole(Altitude));
		Ink.Text({102, 140}, TEXT("KNOT"), 19, Cyan);
		Ink.Text({898, 140}, TEXT("FT"), 19, Cyan);
		if (D.Has("mach")) Ink.Text({102, 802}, FString::Printf(TEXT("M %.2f"), D.Value("mach")), 25, White);
		else if (D.Has("torque")) Ink.Text({102, 802}, FString::Printf(TEXT("TRK %%%.0f"), D.Value("torque")), 25, White);
		Ink.Text({102, 842}, FString::Printf(TEXT("%+.1f g"), D.Value("load_factor", 1)), 25, White);
		if (Radar >= 0 && Radar < 2500) Ink.Text({898, 802}, TEXT("RY ") + Whole(FMath::Max(Radar, 0.0)), 25, Radar < 200 ? Amber : Green);
		Ink.Text({898, 842}, FString::Printf(TEXT("%+.0f"), D.Value("vertical_speed") * Feet * 60), 25, White);

		// Yön şeridi
		const double H = D.Value("heading");
		Ink.Clip({200, 800}, {800, 900});
		Ink.Box({200, 800}, {600, 90}, Dark);
		for (int32 I = -8; I <= 8; ++I)
		{
			const double Mark = (FMath::RoundToDouble(H / 5) + I) * 5, X = 500 + (Mark - H) * 9;
			const bool bLabel = FMath::RoundToInt32(Mark) % 10 == 0;
			Ink.Line({X, 800}, {X, bLabel ? 822.0 : 812.0}, White, 3);
			if (bLabel) Ink.Text({X, 850}, Heading(Mark), 20, White);
		}
		Ink.Unclip();
		Ink.Fill({{500, 800}, {486, 776}, {514, 776}}, Amber);
		if (D.Has("flight_mode")) Ink.Text({500, 60}, D.Text("flight_mode") + TEXT(" / ") + D.Text("flight_phase"), 28, Green, 0.5, true);
		const char* Warnings[] = {"warning_alpha", "warning_gear", "warning_rotor_low", "warning_rotor_high", "warning_torque", "warning_speed"};
		const TCHAR* Names[] = {TEXT("BURUN AÇISI"), TEXT("İNİŞ TAKIMI"), TEXT("ROTOR DÜŞÜK"), TEXT("ROTOR YÜKSEK"), TEXT("TORK"), TEXT("HIZ")};
		double X = 500;
		for (int32 I = 0; I < 6; ++I)
			if (D.On(Warnings[I]) && FMath::Fmod(D.Time, 0.5) < 0.3) Ink.Text({X, 110}, Names[I], 30, Red, 0.5, true);
	}

	/** Yatay durum: dönen pusula gülü, geçilen yol, istenen yön. */
	void DrawCompass(FSimInk& Ink, const FSimPageData& D)
	{
		const FVector2D Center(500, 530);
		const double H = D.Value("heading"), Radius = 330;
		Ink.Box({0, 0}, {1000, 1000}, Black);
		const simcore::Vec3 P = D.State.Current.state.position;
		const FVector2D Here(P.x, -P.y);
		const double A = FMath::DegreesToRadians(H), C = FMath::Cos(A), S = FMath::Sin(A), PerMetre = Radius / 9260;  // yarıçap 5 deniz mili
		const auto ToPage = [&](const FVector2D& W) { const FVector2D R = W - Here; return Center + FVector2D(-R.X * S + R.Y * C, -(R.X * C + R.Y * S)) * PerMetre; };
		for (int32 I = 1; I < D.Trail.Num(); ++I) Ink.Line(ToPage(D.Trail[I - 1]), ToPage(D.Trail[I]), FLinearColor(0.02f, 0.35f, 0.5f), 4);
		Ink.Arc(Center, Radius, 0, 360, White, 3);
		Ink.Arc(Center, Radius / 2, 0, 360, Grey, 2);
		for (int32 I = 0; I < 72; ++I)
		{
			const double Mark = I * 5 - H;
			Ink.Line(FSimInk::Around(Center, Radius, Mark), FSimInk::Around(Center, Radius - (I % 2 ? 12 : 22), Mark), White, 2.5);
			if (I % 6) continue;
			static const TCHAR* Points[] = {TEXT("K"), TEXT("D"), TEXT("G"), TEXT("B")};
			Ink.Text(FSimInk::Around(Center, Radius - 50, Mark), I % 18 ? Whole(I / 2.0) : FString(Points[I / 18]), I % 18 ? 24 : 30, I % 18 ? White : Amber, 0.5, true);
		}
		if (D.Has("target_heading"))
		{
			const double Mark = D.Value("target_heading") - H;
			Ink.Line(FSimInk::Around(Center, Radius - 80, Mark), FSimInk::Around(Center, Radius + 26, Mark), Magenta, 6);
		}
		Ink.Fill({Center + FVector2D(0, -34), Center + FVector2D(24, 28), Center + FVector2D(-24, 28)}, Cyan);
		Ink.Fill({{500, 196}, {484, 168}, {516, 168}}, Amber);
		Ink.Box({420, 96}, {160, 62}, Dark);
		Ink.Frame({420, 96}, {160, 62}, White, 3);
		Ink.Text({500, 127}, Heading(H) + TEXT("°"), 36, White, 0.5, true);
		Ink.Text({40, 60}, TEXT("YER HIZI"), 20, Cyan, 0);
		const simcore::Vec3 V = D.State.Current.state.velocity;
		Ink.Text({40, 100}, Whole(FMath::Sqrt(V.x * V.x + V.y * V.y) * Knots) + TEXT(" kt"), 32, White, 0);
		Ink.Text({960, 60}, TEXT("KONUM"), 20, Cyan, 1);
		Ink.Text({960, 98}, FString::Printf(TEXT("K %+.1f"), P.x / 1000), 25, White, 1);
		Ink.Text({960, 134}, FString::Printf(TEXT("D %+.1f km"), -P.y / 1000), 25, White, 1);
		Ink.Text({960, 930}, TEXT("5 dm"), 22, Grey, 1);
		if (D.Has("waypoint_count")) Ink.Text({40, 930}, FString::Printf(TEXT("NOKTA %s/%s"), *Whole(D.Value("waypoint")), *Whole(D.Value("waypoint_count"))), 24, Magenta, 0);
	}

	void Bar(FSimInk& Ink, const FVector2D& At, const FString& Name, double Value, double Max, const FString& Shown, const FLinearColor& Color)
	{
		Ink.Text(At + FVector2D(0, -8), Name, 21, Cyan, 0);
		Ink.Box(At + FVector2D(0, 14), {400, 22}, Dark);
		Ink.Box(At + FVector2D(0, 14), {400 * FMath::Clamp(Value / Max, 0.0, 1.0), 22}, Color);
		Ink.Text(At + FVector2D(400, -8), Shown, 26, White, 1, true);
	}

	void DrawEngine(FSimInk& Ink, const FSimPageData& D)
	{
		Ink.Box({0, 0}, {1000, 1000}, Black);
		const bool bRotor = D.Has("rotor_speed");
		const TArray<double> Power = D.Engines("engine_power"), Running = D.Engines("engine_running"), Thrust = D.Engines("thrust"), Burner = D.Engines("afterburner");
		if (bRotor)
		{
			const bool bWarn = D.On("warning_rotor_low") || D.On("warning_rotor_high");
			Ink.Dial({250, 250}, 190, D.Value("rotor_speed"), 120, 20, 1, bWarn ? Red : Green, 110);
			Ink.Text({250, 330}, TEXT("ROTOR %"), 21, Cyan);
			Ink.Text({250, 400}, Whole(D.Value("rotor_speed")), 36, White, 0.5, true);
			Ink.Dial({750, 250}, 190, D.Value("torque"), 120, 20, 1, D.On("warning_torque") ? Red : Green, 100);
			Ink.Text({750, 330}, TEXT("TORK %"), 21, Cyan);
			Ink.Text({750, 400}, Whole(D.Value("torque")), 36, White, 0.5, true);
		}
		else
		{
			for (int32 I = 0; I < Power.Num(); ++I)
			{
				const FVector2D Center(Power.Num() == 1 ? 250 : 250 + 500 * I, 250);
				const bool bBurner = Burner.IsValidIndex(I) && Burner[I] > 0.5;
				Ink.Dial(Center, 190, Power[I], 100, 20, 1, bBurner ? Amber : Green, Burner.IsEmpty() ? -1 : 50);
				Ink.Text(Center + FVector2D(0, 80), Power.Num() == 1 ? FString(TEXT("GÜÇ %")) : FString::Printf(TEXT("MOTOR %d GÜÇ %%"), I + 1), 21, Cyan);
				Ink.Text(Center + FVector2D(0, 150), Whole(Power[I]), 36, White, 0.5, true);
				if (bBurner) Ink.Text(Center + FVector2D(0, 190), TEXT("ART YAKICI"), 21, Amber, 0.5, true);
				else if (Running.IsValidIndex(I) && Running[I] < 0.5) Ink.Text(Center + FVector2D(0, 190), TEXT("DURDU"), 21, Red, 0.5, true);
			}
		}
		const double Fuel = D.Value("fuel");
		double Sum = 0;
		for (const double T : Thrust) Sum += T;
		Bar(Ink, {50, 520}, TEXT("YAKIT"), Fuel, FMath::Max(Fuel, 3200.0), Whole(Fuel) + TEXT(" kg"), Fuel > 0 ? Green : Red);
		Bar(Ink, {50, 610}, TEXT("AKIŞ"), D.Value("fuel_flow") * 3600, 12000, Whole(D.Value("fuel_flow") * 3600) + TEXT(" kg/sa"), Green);
		if (!Thrust.IsEmpty()) Bar(Ink, {50, 700}, TEXT("İTKİ"), Sum, 130000.0 * Thrust.Num(), FString::Printf(TEXT("%.0f kN"), Sum / 1000), Green);
		else if (bRotor) Bar(Ink, {50, 700}, TEXT("ASKI GÜÇ PAYI"), D.Value("hover_power_margin"), 60, TEXT("%") + Whole(D.Value("hover_power_margin")), D.Value("hover_power_margin") < 5 ? Red : Green);

		// İniş takımı, hava freni, yükler
		if (D.Has("gear_position"))
		{
			const double Gear = D.Value("gear_position");
			const FLinearColor Lamp = Gear > 0.99 ? Green : Gear > 0.01 ? Red : Dark;
			Ink.Text({560, 512}, TEXT("TAKIM"), 21, Cyan, 0);
			for (const FVector2D& At : {FVector2D(640, 560), FVector2D(600, 612), FVector2D(680, 612)}) Ink.Disc(At, 15, Lamp);
			Ink.Text({780, 512}, TEXT("HAVA FRENİ"), 21, Cyan, 0);
			Ink.Text({780, 560}, D.Value("speedbrake") > 0.02 ? TEXT("AÇIK") : TEXT("KAPALI"), 25, D.Value("speedbrake") > 0.02 ? Amber : White, 0, true);
			Ink.Text({780, 612}, D.On("parking_brake") ? TEXT("PARK") : TEXT(""), 25, Red, 0, true);
		}
		Ink.Text({560, 680}, TEXT("YÜKLER"), 21, Cyan, 0);
		double Y = 716;
		for (const FSimEquipment& Item : D.Entity.GetEquipment())
		{
			Ink.Text({560, Y}, Item.Mount.Replace(TEXT("_"), TEXT(" ")), 17, Grey, 0);
			Ink.Text({965, Y}, Item.Equipment.Replace(TEXT("_"), TEXT(" ")).Left(22), 17, White, 1);
			if ((Y += 28) > 950) break;
		}
		Ink.Text({50, 830}, TEXT("KÜTLE"), 21, Cyan, 0);
		Ink.Text({450, 830}, Whole(D.Value("mass")) + TEXT(" kg"), 26, White, 1, true);
	}

	/** Yedek aletler: yuvarlak hız, durum ve yükseklik saatleri. */
	void DrawStandby(FSimInk& Ink, const FSimPageData& D)
	{
		const FLinearColor Face(0.004f, 0.0045f, 0.005f);
		Ink.Box({0, 0}, {1000, 340}, FLinearColor(0.02f, 0.021f, 0.023f));
		const FVector2D Speed(170, 170), Ball(500, 170), Height(830, 170);
		for (const FVector2D& At : {Speed, Height}) Ink.Disc(At, 150, Face);
		Ink.Dial(Speed, 135, D.Value("indicated_airspeed") * Knots, D.Has("rotor_speed") ? 200 : 800, D.Has("rotor_speed") ? 40 : 100, D.Has("rotor_speed") ? 1 : 100, Green);
		Ink.Text(Speed + FVector2D(0, 62), D.Has("rotor_speed") ? TEXT("KNOT") : TEXT("x100 KNOT"), 15, White);

		Ink.Clip(Ball - FVector2D(125, 125), Ball + FVector2D(125, 125));
		DrawHorizon(Ink, D, Ball, 5);
		Ink.Unclip();
		Ink.Layer();
		for (const double Side : {-1.0, 1.0}) Ink.Line(Ball + FVector2D(Side * 24, 0), Ball + FVector2D(Side * 70, 0), Amber, 6);
		Ink.Disc(Ball, 6, Amber);
		Ink.Frame(Ball - FVector2D(127, 127), {254, 254}, Grey, 5);

		// Uzun ibre yüzleri, kısa ibre binleri gösterir.
		const double Feet1 = FMath::Max(D.Value("altitude") * Feet, 0.0);
		Ink.Arc(Height, 135, 0, 360, Grey, 4);
		for (int32 I = 0; I < 50; ++I) Ink.Line(FSimInk::Around(Height, 132, I * 7.2), FSimInk::Around(Height, I % 5 ? 122 : 112, I * 7.2), White, I % 5 ? 2 : 4);
		for (int32 I = 0; I < 10; ++I) Ink.Text(FSimInk::Around(Height, 90, I * 36), Whole(I), 21, White, 0.5, true);
		Ink.Text(Height + FVector2D(0, 48), Whole(Feet1 / 10) + TEXT("0"), 19, Amber, 0.5, true);
		Ink.Layer();
		Ink.Line(Height, FSimInk::Around(Height, 62, Feet1 / 10000 * 360), White, 11);
		Ink.Line(Height, FSimInk::Around(Height, 112, FMath::Fmod(Feet1, 1000.0) / 1000 * 360), White, 5);
		Ink.Disc(Height, 10, Grey);
	}

	/** İkaz ışıkları panosu: yalnızca araçta karşılığı olan ışıklar bulunur. */
	void DrawWarnings(FSimInk& Ink, const FSimPageData& D)
	{
		struct FCaption { const TCHAR* Label; const char* Name; FLinearColor Color; bool bWhenOff = false; };
		static const FCaption Captions[] = {
			{TEXT("MOTOR DURDU"), "engine_running", Red, true}, {TEXT("BURUN AÇISI"), "warning_alpha", Red},     {TEXT("İNİŞ TAKIMI"), "warning_gear", Red},
			{TEXT("GÖVDE TEMASI"), "structure_contact", Red},   {TEXT("ROTOR DÜŞÜK"), "warning_rotor_low", Red}, {TEXT("ROTOR YÜKSEK"), "warning_rotor_high", Red},
			{TEXT("TORK"), "warning_torque", Red},              {TEXT("AŞIRI YÜK"), "warning_load", Amber},      {TEXT("MOTOR YOL"), "engine_starting", Amber},
			{TEXT("ART YAKICI"), "afterburner", Amber},         {TEXT("HAVA FRENİ"), "speedbrake", Amber},       {TEXT("PARK FRENİ"), "parking_brake", Amber},
			{TEXT("BURUN TEKERİ"), "nose_wheel_steering", Green}, {TEXT("SAS"), "sas", Green},                   {TEXT("SEYİR IŞIĞI"), "light.seyir", Green},
			{TEXT("ÇAKAR"), "strobe", Green},                   {TEXT("İNİŞ FARI"), "light.inis_fari", Green},   {TEXT("TAKSİ FARI"), "light.taksi_fari", Green}};
		Ink.Box({0, 0}, {1000, 540}, FLinearColor(0.012f, 0.0125f, 0.014f));
		int32 Slot = 0;
		for (const FCaption& C : Captions)
		{
			const TArray<double> Values = D.Engines(C.Name);
			if (Values.IsEmpty() || Slot >= 15) continue;
			const bool bOn = Values.ContainsByPredicate([&C](double V) { return (V > 0.02) != C.bWhenOff; });
			const FVector2D At(20 + 325 * (Slot % 3), 18 + 103 * (Slot / 3));
			Ink.Box(At, {310, 90}, bOn ? C.Color * 0.16f : FLinearColor(0.004f, 0.0045f, 0.005f));
			Ink.Frame(At, {310, 90}, FLinearColor(0.05f, 0.052f, 0.056f), 3);
			Ink.Text(At + FVector2D(155, 45), C.Label, 27, bOn ? C.Color : FLinearColor(0.055f, 0.058f, 0.064f), 0.5, true);
			++Slot;
		}
	}

	/** Baş üstü gösterge: 1000 birim 20 derecedir, ortası uçağın burnudur; dışarıdaki dünyayla üst üste gelir. */
	void DrawHud(FSimInk& Ink, const FSimPageData& D)
	{
		const FLinearColor Ink1(0.12f, 1, 0.3f);
		constexpr double PerDegree = 50;
		const FVector2D Center(500, 500);
		const double Pitch = D.Value("pitch"), Roll = FMath::DegreesToRadians(D.Value("roll")), Speed = D.Value("indicated_airspeed") * Knots;
		const FVector2D Along(FMath::Cos(Roll), -FMath::Sin(Roll)), Up(-FMath::Sin(Roll), -FMath::Cos(Roll));
		const auto At = [&](double X, double Degrees) { return Center + Along * X + Up * ((Degrees - Pitch) * PerDegree); };
		// Burun işareti
		Ink.Path({Center + FVector2D(-26, 0), Center + FVector2D(-10, 0), Center + FVector2D(-5, 12), Center, Center + FVector2D(5, 12), Center + FVector2D(10, 0), Center + FVector2D(26, 0)}, Ink1, 3);
		Ink.Clip({230, 290}, {770, 930});
		for (int32 Step = -18; Step <= 18; ++Step)
		{
			const double Mark = Step * 5;
			if (FMath::Abs(Mark - Pitch) > 12) continue;
			const double In = Step ? 45 : 60, Out = Step ? 120 : 260;
			for (const double Side : {-1.0, 1.0})
			{
				if (Mark < 0)
					for (int32 I = 0; I < 3; ++I) Ink.Line(At(Side * (In + (Out - In) * I / 3), Mark), At(Side * (In + (Out - In) * (I + 0.6) / 3), Mark), Ink1, 3);
				else Ink.Line(At(Side * In, Mark), At(Side * Out, Mark), Ink1, 3);
				if (!Step) continue;
				Ink.Line(At(Side * Out, Mark), At(Side * Out, Mark - (Mark > 0 ? 0.35 : -0.35)), Ink1, 3);
				Ink.Text(At(Side * (Out + 24), Mark), Whole(FMath::Abs(Mark)), 17, Ink1);
			}
		}
		Ink.Unclip();
		if (Speed > 40)
		{
			// Uçuş yolu işareti: uçağın gerçekten gittiği yer
			const FVector2D Path = Center + FVector2D(FMath::Clamp(D.Value("beta"), -4.0, 4.0), FMath::Clamp(D.Value("alpha"), -4.0, 9.0)) * PerDegree;
			Ink.Arc(Path, 12, 0, 360, Ink1, 3);
			Ink.Line(Path + FVector2D(-34, 0), Path + FVector2D(-12, 0), Ink1, 3);
			Ink.Line(Path + FVector2D(12, 0), Path + FVector2D(34, 0), Ink1, 3);
			Ink.Line(Path + FVector2D(0, -12), Path + FVector2D(0, -26), Ink1, 3);
		}
		const auto Boxed = [&](const FVector2D& P, const FString& Words)
		{
			Ink.Frame(P - FVector2D(48, 20), {96, 40}, Ink1, 3);
			Ink.Text(P, Words, 23, Ink1, 0.5, true);
		};
		Boxed({290, 560}, Whole(Speed));
		Boxed({712, 560}, Whole(D.Value("altitude") * Feet));
		Ink.Text({290, 612}, FString::Printf(TEXT("M %.2f"), D.Value("mach")), 18, Ink1);
		Ink.Text({290, 642}, FString::Printf(TEXT("%.1f G"), D.Value("load_factor")), 18, Ink1);
		Ink.Text({290, 672}, FString::Printf(TEXT("AÇI %.1f"), FMath::Clamp(D.Value("alpha"), -99.0, 99.0)), 18, Ink1);
		const double Radar = D.Value("radar_altitude") * Feet;
		if (Radar < 5000) Ink.Text({712, 612}, TEXT("R ") + Whole(FMath::Max(Radar, 0.0)), 18, Ink1);
		Ink.Text({712, 642}, FString::Printf(TEXT("%+.0f"), D.Value("vertical_speed") * Feet * 60), 18, Ink1);
		Boxed({500, 850}, Heading(D.Value("heading")));
		const double H = D.Value("heading");
		Ink.Clip({360, 790}, {640, 830});
		for (int32 I = -4; I <= 4; ++I)
		{
			const double Mark = (FMath::RoundToDouble(H / 5) + I) * 5, X = 500 + (Mark - H) * 12;
			Ink.Line({X, 828}, {X, FMath::RoundToInt32(Mark) % 10 ? 818.0 : 806.0}, Ink1, 3);
		}
		Ink.Unclip();
		if (D.On("gear_down")) Ink.Text({290, 712}, TEXT("TAKIM"), 18, Ink1);
		const TArray<double> Burner = D.Engines("afterburner");
		if (Burner.ContainsByPredicate([](double B) { return B > 0.5; })) Ink.Text({712, 712}, TEXT("AY"), 18, Ink1);
		if (D.On("warning_alpha") && FMath::Fmod(D.Time, 0.4) < 0.25) Ink.Text({500, 700}, TEXT("ÇEKMEYİ BIRAK"), 26, Ink1, 0.5, true);
	}

	// --- Geniş ekran ve kask ---

	const FLinearColor Night(0.0035f, 0.006f, 0.011f), Edge(0.03f, 0.055f, 0.08f), Sky(0.30f, 0.62f, 0.80f);

	/** Binlik ayracıyla: 3.350 */
	FString Grouped(double V)
	{
		const int32 N = FMath::RoundToInt32(V);
		return FMath::Abs(N) < 1000 ? FString::FromInt(N) : FString::Printf(TEXT("%s%d.%03d"), N < 0 ? TEXT("-") : TEXT(""), FMath::Abs(N) / 1000, FMath::Abs(N) % 1000);
	}

	void Title(FSimInk& Ink, double X, double Width, const TCHAR* Words)
	{
		Ink.Box({X, 84}, {Width, 46}, FLinearColor(0.008f, 0.014f, 0.022f));
		Ink.Box({X, 126}, {250, 5}, Cyan);
		Ink.Text({X + 125, 105}, Words, 23, White, 0.5, true);
	}

	/** Uçağın burnu yukarıda duran harita: arazi, geçilen yol, menzil halkaları. */
	void DrawMovingMap(FSimInk& Ink, const FSimPageData& D, const FVector2D& Min, const FVector2D& Size)
	{
		const FVector2D Me = Min + Size * FVector2D(0.5, 0.62);
		const simcore::Vec3 P = D.State.Current.state.position;
		const FVector2D Here(P.x, -P.y);
		const double H = D.Value("heading"), A = FMath::DegreesToRadians(H), C = FMath::Cos(A), S = FMath::Sin(A), Range = 10000, PerMetre = Size.Y * 0.52 / Range;
		const auto ToPage = [&](const FVector2D& W) { const FVector2D R = W - Here; return Me + FVector2D(-R.X * S + R.Y * C, -(R.X * C + R.Y * S)) * PerMetre; };
		if (D.Map && D.Map->Image)
			Ink.Picture(*D.Map->Image, Min, Size, [&](const FVector2D& Q)
			{
				const FVector2D R((Q.X - Me.X) / PerMetre, -(Q.Y - Me.Y) / PerMetre);  // sağ, ileri
				const FVector2D W = Here + FVector2D(R.Y * C - R.X * S, R.Y * S + R.X * C) - D.Map->Center;
				return FVector2D(0.5 + W.Y / D.Map->Half / 2, 0.5 - W.X / D.Map->Half / 2);
			}, FLinearColor(0.9f, 0.95f, 1));
		Ink.Clip(Min, Min + Size);
		for (int32 I = -6; I <= 6; ++I)
		{
			const double X = (FMath::RoundToDouble(Here.X / 5000) + I) * 5000, Y = (FMath::RoundToDouble(Here.Y / 5000) + I) * 5000;
			Ink.Line(ToPage({X, Here.Y - 30000}), ToPage({X, Here.Y + 30000}), FLinearColor(0.10f, 0.15f, 0.18f), 2);
			Ink.Line(ToPage({Here.X - 30000, Y}), ToPage({Here.X + 30000, Y}), FLinearColor(0.10f, 0.15f, 0.18f), 2);
		}
		for (int32 I = 1; I < D.Trail.Num(); ++I) Ink.Line(ToPage(D.Trail[I - 1]), ToPage(D.Trail[I]), Magenta, 5);
		const double Full = Range * PerMetre * 0.9;
		Ink.Arc(Me, Full, 0, 360, Sky, 3);
		Ink.Arc(Me, Full / 2, 0, 360, Sky * 0.6f, 2.5);
		for (int32 I = 0; I < 36; ++I)
		{
			const double Mark = I * 10 - H;
			Ink.Line(FSimInk::Around(Me, Full, Mark), FSimInk::Around(Me, Full - (I % 3 ? 10 : 20), Mark), Sky, 3);
			if (I % 3) continue;
			static const TCHAR* Points[] = {TEXT("K"), TEXT("D"), TEXT("G"), TEXT("B")};
			Ink.Text(FSimInk::Around(Me, Full - 42, Mark), I % 9 ? Whole(I) : FString(Points[I / 9]), 22, I % 9 ? White : Amber, 0.5, true);
		}
		// Hızın gösterdiği yer: 60 saniye sonrası
		const simcore::Vec3 V = D.State.Current.state.velocity;
		if (V.x * V.x + V.y * V.y > 400) Ink.Line(Me, ToPage(Here + FVector2D(V.x, -V.y) * 60), Cyan, 4);
		Ink.Fill({Me + FVector2D(0, -30), Me + FVector2D(8, -4), Me + FVector2D(30, 12), Me + FVector2D(-30, 12), Me + FVector2D(-8, -4)}, Amber);
		Ink.Box(Me + FVector2D(-5, 0), {10, 28}, Amber);
		Ink.Box(Me + FVector2D(-15, 24), {30, 8}, Amber);
		Ink.Unclip();
		Ink.Layer();
		Ink.Box(Min + FVector2D(12, Size.Y - 92), {300, 80}, Night * 1.5f);
		Ink.Text(Min + FVector2D(26, Size.Y - 70), FString::Printf(TEXT("K %+.2f km"), P.x / 1000), 20, White, 0);
		Ink.Text(Min + FVector2D(26, Size.Y - 36), FString::Printf(TEXT("D %+.2f km"), -P.y / 1000), 20, White, 0);
		Ink.Box(Min + FVector2D(Size.X - 132, Size.Y - 52), {120, 40}, Night * 1.5f);
		Ink.Text(Min + FVector2D(Size.X - 72, Size.Y - 32), TEXT("9 km"), 20, Sky, 0.5, true);
	}

	/** Göğüs boyu tek ekran: üstte özet şeridi, solda harita, ortada durum ve yön, sağda motor ve sistemler. */
	void DrawPanorama(FSimInk& Ink, const FSimPageData& D)
	{
		Ink.Box({0, 0}, {2400, 1000}, Night);
		const TArray<double> Power = D.Engines("engine_power"), Running = D.Engines("engine_running"), Thrust = D.Engines("thrust"), Burner = D.Engines("afterburner");
		const double Speed = D.Value("indicated_airspeed", D.Value("speed")) * Knots, Altitude = D.Value("altitude") * Feet, H = D.Value("heading"), Fuel = D.Value("fuel");
		const bool bBurner = Burner.ContainsByPredicate([](double B) { return B > 0.5; });

		// Sol: harita
		Title(Ink, 10, 925, TEXT("HARİTA"));
		DrawMovingMap(Ink, D, {10, 134}, {925, 856});

		// Orta: yapay ufuk, altında pusula
		const FVector2D Ball(1200, 310);
		Ink.Clip({1010, 134}, {1390, 486});
		DrawHorizon(Ink, D, Ball, 11);
		Ink.Unclip();
		Ink.Layer();
		for (const double Side : {-1.0, 1.0}) Ink.Path({Ball + FVector2D(Side * 100, 0), Ball + FVector2D(Side * 42, 0), Ball + FVector2D(Side * 22, 16), Ball}, Amber, 6);
		for (const double A : {-60.0, -45.0, -30.0, -20.0, -10.0, 0.0, 10.0, 20.0, 30.0, 45.0, 60.0})
			Ink.Line(FSimInk::Around(Ball, 150, A), FSimInk::Around(Ball, FMath::IsNearlyZero(FMath::Fmod(FMath::Abs(A), 30.0)) ? 168 : 160, A), White, 3);
		const double Roll = -D.Value("roll");
		Ink.Fill({FSimInk::Around(Ball, 147, Roll), FSimInk::Around(Ball, 126, Roll - 4.5), FSimInk::Around(Ball, 126, Roll + 4.5)}, Amber);
		const auto Boxed = [&](const FVector2D& At, const FString& Words, double Width)
		{
			Ink.Box(At - FVector2D(Width / 2, 28), {Width, 56}, Black);
			Ink.Frame(At - FVector2D(Width / 2, 28), {Width, 56}, White, 3);
			Ink.Text(At, Words, 29, White, 0.5, true);
		};
		Boxed({1010, 310}, Whole(Speed), 118);
		Boxed({1392, 310}, Grouped(Altitude), 140);
		Ink.Text({1010, 262}, TEXT("KT"), 17, Cyan);
		Ink.Text({1392, 262}, TEXT("FT"), 17, Cyan);
		Ink.Text({965, 372}, FString::Printf(TEXT("M %.2f"), D.Value("mach")), 21, White, 0);
		Ink.Text({965, 404}, FString::Printf(TEXT("%.1f G"), D.Value("load_factor", 1)), 21, White, 0);
		Ink.Text({965, 436}, FString::Printf(TEXT("AÇI %.1f"), FMath::Clamp(D.Value("alpha"), -99.0, 99.0)), 21, White, 0);
		Ink.Text({1450, 372}, FString::Printf(TEXT("%+.0f"), D.Value("vertical_speed") * Feet * 60), 21, White, 1);
		const double Radar = D.Value("radar_altitude", -1) * Feet;
		if (Radar >= 0 && Radar < 5000) Ink.Text({1450, 404}, TEXT("RY ") + Whole(Radar), 21, Radar < 200 ? Amber : Green, 1);
		Ink.Box({950, 498}, {500, 492}, FLinearColor(0.004f, 0.007f, 0.012f));
		const FVector2D Rose(1200, 765);
		Boxed({1200, 530}, Heading(H) + TEXT("°"), 120);
		Ink.Fill({{1200, 578}, {1188, 560}, {1212, 560}}, Amber);
		Ink.Disc(Rose, 188, Black);
		Ink.Arc(Rose, 188, 0, 360, White, 3);
		for (int32 I = 0; I < 72; ++I)
		{
			const double Mark = I * 5 - H;
			Ink.Line(FSimInk::Around(Rose, 186, Mark), FSimInk::Around(Rose, I % 2 ? 176 : 168, Mark), White, 2.5);
			if (I % 6) continue;
			static const TCHAR* Points[] = {TEXT("K"), TEXT("D"), TEXT("G"), TEXT("B")};
			Ink.Text(FSimInk::Around(Rose, 142, Mark), I % 18 ? Whole(I / 2.0) : FString(Points[I / 18]), 23, I % 18 ? White : Amber, 0.5, true);
		}
		const simcore::Vec3 V = D.State.Current.state.velocity;
		if (V.x * V.x + V.y * V.y > 400)
		{
			const double Track = FMath::RadiansToDegrees(FMath::Atan2(-V.y, V.x)) - H;  // gerçekten gidilen yön
			Ink.Line(FSimInk::Around(Rose, 116, Track), FSimInk::Around(Rose, 40, Track), Magenta, 5);
			Ink.Fill({FSimInk::Around(Rose, 126, Track), FSimInk::Around(Rose, 104, Track - 6), FSimInk::Around(Rose, 104, Track + 6)}, Magenta);
		}
		Ink.Fill({Rose + FVector2D(0, -30), Rose + FVector2D(7, -4), Rose + FVector2D(26, 10), Rose + FVector2D(-26, 10), Rose + FVector2D(-7, -4)}, Amber);
		Ink.Box(Rose + FVector2D(-4, 0), {8, 26}, Amber);
		Ink.Text({965, 968}, TEXT("YH ") + Whole(FMath::Sqrt(V.x * V.x + V.y * V.y) * Knots), 21, Cyan, 0);

		// Sağ: motorlar ve sistemler
		Title(Ink, 1465, 925, TEXT("MOTOR / SİSTEM"));
		Ink.Box({1465, 134}, {925, 856}, FLinearColor(0.0025f, 0.006f, 0.008f));
		for (int32 I = 0; I < FMath::Min(Power.Num(), 2); ++I)
		{
			const FVector2D Center(Power.Num() == 1 ? 1925.0 : 1690.0 + 470 * I, 330);
			const bool bLit = Burner.IsValidIndex(I) && Burner[I] > 0.5, bStopped = Running.IsValidIndex(I) && Running[I] < 0.5;
			const FLinearColor Tone = bStopped ? Red : bLit ? Amber : Green;
			const double Share = FMath::Clamp(Power[I] / 100, 0.0, 1.0);
			Ink.Arc(Center, 150, -125, 125, Edge, 20);
			Ink.Arc(Center, 150, -125, -125 + 250 * Share, Tone, 20);
			for (int32 K = 0; K <= 10; ++K) Ink.Line(FSimInk::Around(Center, 132, -125 + 25 * K), FSimInk::Around(Center, 118, -125 + 25 * K), White, 3);
			if (!Burner.IsEmpty()) Ink.Line(FSimInk::Around(Center, 164, 0), FSimInk::Around(Center, 134, 0), Amber, 5);  // bundan sonrası art yakıcı
			Ink.Text(Center + FVector2D(0, -14), Whole(Power[I]), 50, White, 0.5, true);
			Ink.Text(Center + FVector2D(0, 34), TEXT("GÜÇ %"), 18, Cyan);
			Ink.Text(Center + FVector2D(0, 94), bStopped ? TEXT("DURDU") : bLit ? TEXT("ART YAKICI") : FString::Printf(TEXT("MOTOR %d"), I + 1), 22, bStopped || bLit ? Tone : White, 0.5, true);
			if (Thrust.IsValidIndex(I)) Ink.Text(Center + FVector2D(0, 132), FString::Printf(TEXT("%.0f kN"), Thrust[I] / 1000), 23, White);
		}
		const auto Gauge = [&](double Y, const TCHAR* Name, double Share, const FString& Shown, const FLinearColor& Color)
		{
			Ink.Text({1500, Y}, Name, 21, Cyan, 0);
			Ink.Text({1960, Y}, Shown, 24, White, 1, true);
			Ink.Box({1500, Y + 20}, {460, 16}, Edge);
			Ink.Box({1500, Y + 20}, {460 * FMath::Clamp(Share, 0.0, 1.0), 16}, Color);
		};
		Gauge(530, TEXT("YAKIT"), Fuel / FMath::Max(Fuel, 6000.0), Grouped(Fuel) + TEXT(" kg"), Fuel > 800 ? Green : Red);
		Gauge(610, TEXT("YAKIT AKIŞI"), D.Value("fuel_flow") * 3600 / 24000, Grouped(D.Value("fuel_flow") * 3600) + TEXT(" kg/sa"), bBurner ? Amber : Green);
		Gauge(690, TEXT("YÜK KATSAYISI"), D.Value("load_factor", 1) / 9, FString::Printf(TEXT("%.1f G"), D.Value("load_factor", 1)), D.On("warning_load") ? Red : Green);
		Gauge(770, TEXT("KÜTLE"), D.Value("mass") / 35000, Grouped(D.Value("mass")) + TEXT(" kg"), Cyan);
		// İniş takımı, flap, hava freni
		const double Gear = D.Value("gear_position");
		const FLinearColor Lamp = Gear > 0.99 ? Green : Gear > 0.01 ? Red : Edge;
		Ink.Text({2030, 530}, TEXT("İNİŞ TAKIMI"), 21, Cyan, 0);
		for (const FVector2D& At : {FVector2D(2110, 584), FVector2D(2064, 632), FVector2D(2156, 632)}) Ink.Disc(At, 17, Lamp);
		Ink.Text({2216, 610}, Gear > 0.99 ? TEXT("AÇIK") : Gear > 0.01 ? TEXT("HAREKETTE") : TEXT("KAPALI"), 21, White, 0);
		const auto State = [&](double Y, const TCHAR* Name, const FString& Shown, const FLinearColor& Color)
		{
			Ink.Text({2030, Y}, Name, 21, Cyan, 0);
			Ink.Text({2370, Y}, Shown, 22, Color, 1, true);
		};
		State(694, TEXT("HAVA FRENİ"), D.Value("speedbrake") > 0.02 ? TEXT("AÇIK") : TEXT("KAPALI"), D.Value("speedbrake") > 0.02 ? Amber : White);
		if (D.Has("flaps")) State(732, TEXT("FLAP"), TEXT("%") + Whole(D.Value("flaps") * 100), White);
		State(770, TEXT("PARK FRENİ"), D.On("parking_brake") ? TEXT("ÇEKİLİ") : TEXT("BOŞ"), D.On("parking_brake") ? Red : White);
		Ink.Line({1500, 826}, {2370, 826}, Edge, 3);
		Ink.Text({1500, 852}, TEXT("YÜKLER"), 21, Cyan, 0);
		int32 Row = 0;
		for (const FSimEquipment& Item : D.Entity.GetEquipment())
		{
			if (Row >= 8) break;
			const FVector2D At(1500 + 440 * (Row % 2), 886 + 28 * (Row / 2));
			Ink.Text(At, Item.Equipment.Replace(TEXT("_"), TEXT(" ")).Left(26), 17, White, 0);
			++Row;
		}
		if (!Row) Ink.Text({1500, 890}, TEXT("TAKILI YÜK YOK"), 19, Grey, 0);

		// Üst şerit
		Ink.Layer();
		Ink.Box({0, 0}, {2400, 74}, FLinearColor(0.006f, 0.010f, 0.016f));
		Ink.Box({0, 72}, {2400, 3}, Edge);
		double X = 24;
		for (int32 I = 0; I < Power.Num(); ++I, X += 190)
		{
			const bool bLit = Burner.IsValidIndex(I) && Burner[I] > 0.5;
			Ink.Text({X, 26}, FString::Printf(TEXT("M%d %%%.0f"), I + 1, Power[I]), 23, White, 0, true);
			Ink.Box({X, 50}, {160, 9}, Edge);
			Ink.Box({X, 50}, {160 * FMath::Clamp(Power[I] / 100, 0.0, 1.0), 9}, bLit ? Amber : Green);
		}
		if (bBurner) Ink.Text({X + 10, 36}, TEXT("ART YAKICI"), 24, Amber, 0, true);
		Ink.Text({X + 240, 36}, TEXT("YAKIT ") + Grouped(Fuel), 24, White, 0, true);
		if (D.On("warning_alpha") || D.On("warning_load") || D.On("warning_gear"))
		{
			const TCHAR* Words = D.On("warning_alpha") ? TEXT("BURUN AÇISI") : D.On("warning_load") ? TEXT("AŞIRI YÜK") : TEXT("İNİŞ TAKIMI");
			if (FMath::Fmod(D.Time, 0.5) < 0.3) Ink.Text({1200, 36}, Words, 28, Red, 0.5, true);
		}
		else Ink.Text({1200, 36}, D.Has("flight_phase") ? D.Text("flight_phase") : FString(TEXT("UÇUŞ")), 24, Green, 0.5, true);
		Ink.Text({1690, 36}, TEXT("TAKIM ") + FString(Gear > 0.99 ? TEXT("AÇIK") : Gear > 0.01 ? TEXT("...") : TEXT("KAPALI")), 22, Gear > 0.01 && Gear < 0.99 ? Amber : White, 0);
		Ink.Text({2000, 36}, TEXT("FREN ") + Whole(D.Value("speedbrake") * 100), 22, White, 0);
		const int32 Clock = FMath::FloorToInt32(D.Time);
		Ink.Text({2376, 36}, FString::Printf(TEXT("%02d:%02d"), Clock / 60, Clock % 60), 25, White, 1, true);
	}

	/** İniş takımı ışıkları: yeşil kilitli, kırmızı hareket hâlinde. */
	void DrawGearLamps(FSimInk& Ink, const FSimPageData& D)
	{
		const double Gear = D.Value("gear_position");
		const FLinearColor Lamp = Gear > 0.99 ? Green : Gear > 0.01 ? Red : FLinearColor(0.012f, 0.03f, 0.014f);
		Ink.Box({0, 0}, {100, 90}, FLinearColor(0.004f, 0.0045f, 0.005f));
		for (const FVector2D& At : {FVector2D(50, 27), FVector2D(26, 63), FVector2D(74, 63)}) Ink.Disc(At, 14, Lamp);
	}

	/** Kaska yansıyan gösterge: 44° x 34°, 40 birim 1 derecedir, ortası uçağın burnudur; dışarıdaki dünyayla üst üste gelir. */
	void DrawVisor(FSimInk& Ink, const FSimPageData& D)
	{
		const FLinearColor Glow(0.22f, 1, 0.36f), Warm(1, 0.55f, 0.08f);
		const FVector2D Center(880, 680);
		// Düzlem gözden sabit uzaklıktadır: açı, tanjantıyla yere çevrilir.
		const double Wide = 880 / FMath::Tan(FMath::DegreesToRadians(22.0));
		const double Pitch = D.Value("pitch"), RollDeg = D.Value("roll"), Roll = FMath::DegreesToRadians(RollDeg), Speed = D.Value("indicated_airspeed") * Knots, H = D.Value("heading");
		const FVector2D Along(FMath::Cos(Roll), -FMath::Sin(Roll)), Up(-FMath::Sin(Roll), -FMath::Cos(Roll));
		const auto Place = [&](double Right, double Above) { return FVector2D(Wide * FMath::Tan(FMath::DegreesToRadians(Right)), Wide * FMath::Tan(FMath::DegreesToRadians(Above))); };
		const auto At = [&](double X, double Degrees) { return Center + Along * X + Up * Place(0, FMath::Clamp(Degrees - Pitch, -60.0, 60.0)).Y; };

		// Yunuslama merdiveni; ufuk çizgisinde yön işaretleri
		Ink.Clip({330, 250}, {1430, 1330});
		for (int32 Step = -18; Step <= 18; ++Step)
		{
			const double Mark = Step * 5;
			if (Step == 0 || FMath::Abs(Mark - Pitch) > 18) continue;
			for (const double Side : {-1.0, 1.0})
			{
				const double In = 92, Out = 232;
				if (Mark < 0)
					for (int32 I = 0; I < 4; ++I) Ink.Line(At(Side * (In + (Out - In) * I / 4), Mark), At(Side * (In + (Out - In) * (I + 0.6) / 4), Mark), Glow, 3.5);
				else Ink.Line(At(Side * In, Mark), At(Side * Out, Mark), Glow, 3.5);
				Ink.Line(At(Side * In, Mark), At(Side * In, Mark) - Up * (Mark > 0 ? 18 : -18), Glow, 3.5);
				Ink.Text(At(Side * (Out + 34), Mark), Whole(FMath::Abs(Mark)), 25, Glow);
			}
		}
		for (const double Side : {-1.0, 1.0}) Ink.Line(At(Side * 70, 0), At(Side * 620, 0), Glow, 3.5);
		for (int32 I = -3; I <= 3; ++I)
		{
			const double Mark = (FMath::RoundToDouble(H / 5) + I) * 5, X = Place(FRotator::NormalizeAxis(Mark - H), 0).X;
			if (FMath::Abs(X) < 74 || FMath::Abs(X) > 610) continue;
			const int32 Point = (FMath::RoundToInt32(Mark) % 360 + 360) % 360;
			Ink.Line(At(X, 0), At(X, 0) - Up * 16, Glow, 3.5);
			if (Point % 90 == 0) Ink.Text(At(X, 0) + Up * 28, FString(Point == 0 ? TEXT("K") : Point == 90 ? TEXT("D") : Point == 180 ? TEXT("G") : TEXT("B")), 26, Glow, 0.5, true);
			else if (Point % 10 == 0) Ink.Text(At(X, 0) + Up * 26, Whole(Point / 10, 2), 22, Glow);
		}
		Ink.Unclip();

		// Burnun gösterdiği yer
		Ink.Line(Center + FVector2D(-22, 0), Center + FVector2D(-6, 0), Glow, 3.5);
		Ink.Line(Center + FVector2D(6, 0), Center + FVector2D(22, 0), Glow, 3.5);
		Ink.Line(Center + FVector2D(0, -22), Center + FVector2D(0, -6), Glow, 3.5);
		Ink.Line(Center + FVector2D(0, 6), Center + FVector2D(0, 22), Glow, 3.5);
		FVector2D Path = Center + FVector2D(0, 260);
		if (Speed > 40)
		{
			// Uçuş yolu işareti: uçağın gerçekten gittiği yer
			const FVector2D Off = Place(FMath::Clamp(D.Value("beta"), -9.0, 9.0), FMath::Clamp(D.Value("alpha"), -10.0, 14.0));
			Path = Center + Off;
			Ink.Arc(Path, 17, 0, 360, Glow, 4);
			for (const double Side : {-1.0, 1.0}) Ink.Line(Path + FVector2D(Side * 17, 0), Path + FVector2D(Side * 48, 0), Glow, 4);
			Ink.Line(Path + FVector2D(0, -17), Path + FVector2D(0, -36), Glow, 4);
		}
		// Yatış ölçeği uçuş yolunun altındadır.
		for (const double A : {-60.0, -45.0, -30.0, -20.0, -10.0, 0.0, 10.0, 20.0, 30.0, 45.0, 60.0})
			Ink.Line(FSimInk::Around(Center + FVector2D(0, 150), 330, 180 - A), FSimInk::Around(Center + FVector2D(0, 150), FMath::IsNearlyZero(FMath::Fmod(FMath::Abs(A), 30.0)) ? 362 : 348, 180 - A), Glow, 3.5);
		const double Lean = 180 - FMath::Clamp(RollDeg, -65.0, 65.0);
		const FVector2D Hinge = Center + FVector2D(0, 150);
		Ink.Path({FSimInk::Around(Hinge, 326, Lean), FSimInk::Around(Hinge, 300, Lean - 2.6), FSimInk::Around(Hinge, 300, Lean + 2.6), FSimInk::Around(Hinge, 326, Lean)}, Glow, 4);

		// Yön şeridi
		Ink.Clip({640, 60}, {1120, 260});
		for (int32 I = -6; I <= 6; ++I)
		{
			const double Mark = (FMath::RoundToDouble(H / 5) + I) * 5, X = 880 + (Mark - H) * 13;
			const int32 Point = (FMath::RoundToInt32(Mark) % 360 + 360) % 360;
			Ink.Line({X, 214}, {X, Point % 10 ? 224.0 : 236.0}, Glow, 3.5);
			if (Point % 10 == 0 && FMath::Abs(X - 880) > 66)
				Ink.Text({X, 186}, Point % 90 ? Whole(Point / 10, 2) : FString(Point == 0 ? TEXT("K") : Point == 90 ? TEXT("D") : Point == 180 ? TEXT("G") : TEXT("B")), 27, Glow);
		}
		Ink.Unclip();
		Ink.Frame({826, 158}, {108, 52}, Glow, 3.5);
		Ink.Text({880, 184}, Heading(H), 32, Glow, 0.5, true);
		Ink.Path({{868, 262}, {880, 244}, {892, 262}}, Glow, 4);

		// Hız ve yükseklik; yanlarındaki çizgiler kısa sürede ne kadar değiştiğini sezdirir.
		const auto Boxed = [&](double X, double Width, const FString& Words)
		{
			Ink.Frame({X - Width / 2, 652}, {Width, 56}, Glow, 3.5);
			Ink.Text({X, 680}, Words, 33, Glow, 0.5, true);
		};
		const double Altitude = D.Value("altitude") * Feet;
		Boxed(232, 150, Whole(Speed));
		Boxed(1542, 176, Grouped(Altitude));
		Ink.Text({136, 680}, TEXT("KT"), 22, Glow);
		Ink.Text({1656, 680}, TEXT("FT"), 22, Glow);
		const auto Ticks = [&](double X, double Side, double Value, double Step, double PerUnit)
		{
			Ink.Clip({X - 30, 520}, {X + 30, 840});
			for (int32 I = -8; I <= 8; ++I)
			{
				const double Mark = (FMath::RoundToDouble(Value / Step) + I) * Step, Y = 680 - (Mark - Value) * PerUnit;
				if (FMath::Abs(Y - 680) > 36) Ink.Line({X, Y}, {X + Side * (FMath::RoundToInt32(Mark / Step) % 5 ? 10 : 20), Y}, Glow, 3);
			}
			Ink.Unclip();
		};
		Ticks(312, -1, Speed, 10, 2.4);
		Ticks(1450, 1, Altitude, 100, 0.24);

		const auto Row = [&](double X, double Y, const TCHAR* Name, const FString& Shown, const FLinearColor& Color)
		{
			Ink.Text({X, Y}, Name, 26, Color, 0, true);
			Ink.Text({X + 190, Y}, Shown, 26, Color, 1, true);
		};
		Row(150, 880, TEXT("M"), FString::Printf(TEXT("%.2f"), D.Value("mach")), Glow);
		Row(150, 924, TEXT("G"), FString::Printf(TEXT("%.1f"), D.Value("load_factor", 1)), D.On("warning_load") ? Warm : Glow);
		Row(150, 968, TEXT("AÇI"), FString::Printf(TEXT("%.1f"), FMath::Clamp(D.Value("alpha"), -99.0, 99.0)), D.On("warning_alpha") ? Warm : Glow);
		const TArray<double> Power = D.Engines("engine_power"), Burner = D.Engines("afterburner");
		double Mean = 0;
		for (const double P : Power) Mean += P / Power.Num();
		if (Burner.ContainsByPredicate([](double B) { return B > 0.5; })) Row(150, 1012, TEXT("ART"), Whole(FMath::Clamp((Mean - 50) / 10, 1.0, 5.0)), Warm);
		else Row(150, 1012, TEXT("GÜÇ"), Whole(Mean), Glow);
		const double Radar = D.Value("radar_altitude", -1) * Feet;
		Row(1450, 880, TEXT("RY"), Radar >= 0 && Radar < 5000 ? Grouped(Radar) : FString(TEXT("---")), Glow);
		Row(1450, 924, TEXT("DH"), Grouped(D.Value("vertical_speed") * Feet * 60), Glow);
		Row(1450, 968, TEXT("YKT"), Grouped(D.Value("fuel")), Glow);
		if (D.On("gear_down")) Ink.Text({150, 1080}, TEXT("TAKIM"), 30, Glow, 0, true);
		if (D.Value("speedbrake") > 0.02) Ink.Text({150, 1124}, TEXT("HAVA FRENİ"), 30, Glow, 0, true);
		if (D.On("warning_alpha") && FMath::Fmod(D.Time, 0.4) < 0.25) Ink.Text({880, 1010}, TEXT("ÇEKMEYİ BIRAK"), 40, Warm, 0.5, true);
	}
}

double FSimPageData::Value(const char* Name, double Default) const
{
	const simcore::Readout* Found = State.Current.Find(Name);
	return Found ? Found->value : Default;
}

FString FSimPageData::Text(const char* Name) const
{
	const simcore::Readout* Found = State.Current.Find(Name);
	return Found ? SimBridge::ToUnreal(Found->text) : FString();
}

TArray<double> FSimPageData::Engines(const char* Name) const
{
	TArray<double> Values;
	if (const simcore::Readout* One = State.Current.Find(Name)) return {One->value};
	for (int32 I = 1; I <= 8; ++I)
	{
		const simcore::Readout* Found = State.Current.Find(std::string(Name) + "_" + std::to_string(I));
		if (!Found) break;
		Values.Add(Found->value);
	}
	return Values;
}

const FSimPage* FSimPage::Find(const FString& Name)
{
	static const TMap<FString, FSimPage> Pages{
		{TEXT("arac_gosterge"), {{1000, 360}, DrawCluster, 1.25}}, {TEXT("arac_harita"), {{1000, 580}, DrawRoadMap, 1.3}},
		{TEXT("ucus"), {{1000, 1000}, DrawAttitude, 1.3}},         {TEXT("yon"), {{1000, 1000}, DrawCompass, 1.3}},
		{TEXT("motor"), {{1000, 1000}, DrawEngine, 1.3}},          {TEXT("bas_ustu"), {{1000, 1000}, DrawHud, 1.25}},
		{TEXT("yedek"), {{1000, 340}, DrawStandby}},               {TEXT("uyari"), {{1000, 540}, DrawWarnings}},
		{TEXT("panorama"), {{2400, 1000}, DrawPanorama, 1.2}},     {TEXT("kask"), {{1760, 1360}, DrawVisor}},
		{TEXT("takim"), {{100, 90}, DrawGearLamps}}};
	return Pages.Find(Name);
}

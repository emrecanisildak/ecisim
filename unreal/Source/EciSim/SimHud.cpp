#include "SimHud.h"

#include "CanvasItem.h"
#include "EciSimPlayerController.h"
#include "Engine/Canvas.h"
#include "Engine/Font.h"
#include "SimEntity.h"
#include "UObject/StrongObjectPtr.h"

void ASimHud::Write(const FString& Text, double X, double Y, int32 Size, const FLinearColor& Color)
{
	static const TStrongObjectPtr<UFont> Font(LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto")));
	FCanvasTextItem Item(FVector2D(X, Y) * U, FText::FromString(Text), FSlateFontInfo(Font.Get(), FMath::Max(6, FMath::RoundToInt32(Size * U))), Color);
	Item.EnableShadow(FLinearColor(0, 0, 0, 0.6f));
	Canvas->DrawItem(Item);
}

void ASimHud::Box(double Alpha, double X, double Y, double Width, double Height)
{
	DrawRect(FLinearColor(0.01f, 0.013f, 0.018f, Alpha), X * U, Y * U, Width * U, Height * U);
}

void ASimHud::Help(const AEciSimPlayerController& Player, const FString& First, const FString& Second)
{
	const double Bottom = Canvas->SizeY / U;
	if (!Player.IsHelpShown())
	{
		if (!Player.GetShot()) Write(TEXT("F1 tuşlar"), 24, Bottom - 30, 10, FLinearColor(0.7f, 0.74f, 0.8f, 0.6f));
		return;
	}
	Box(0.5, 0, Bottom - 58, Canvas->SizeX / U, 58);
	Write(First, 24, Bottom - 51, 11);
	Write(Second + (Player.CameraMode == 3 ? TEXT("    F1 gizle") : TEXT("    Fare bakış    Tekerlek uzaklık    F1 gizle")), 24, Bottom - 28, 11);
}

void ASimHud::DrawHUD()
{
	Super::DrawHUD();
	U = Canvas ? Canvas->SizeY / 1080.0 * 0.9 : 1;
	const auto* Player = Cast<AEciSimPlayerController>(PlayerOwner);
	const ASimEntity* Car = Player ? Player->GetVehicle() : nullptr;
	if (Canvas && Player && Player->IsWaiting() && !Player->GetShot())
	{
		DrawRect(FLinearColor::Black, 0, 0, Canvas->SizeX, Canvas->SizeY);
		return Write(TEXT("Konya yükleniyor…"), Canvas->SizeX * 0.5 / U - 90, Canvas->SizeY * 0.5 / U - 12, 16);
	}
	if (!Car || !Canvas || (Player->GetShot() && !Player->GetShot()->bHud)) return;
	if (Player->CameraMode == 3 && !Player->GetDemo())
	{
		Player->Pod.Draw(*Canvas, *Car);
		return Help(*Player, TEXT("Fare çevir    Tekerlek yaklaştır    Sol tuş hedefe veya yere kilitle    Y görüntü: gündüz, beyaz sıcak, siyah sıcak, gece görüş"), TEXT("C kamera    Uçuş tuşları aynı"));
	}
	if (Player->GetDemo())
	{
		// Kokpitte bilgiler zaten göstergededir; dışarıdan bakarken altta tek satır.
		const double T = Player->GetDemoTime();
		if (Car->IsEyeView() || T < 0) return;
		U = 1;
		const double Unit = Canvas->SizeY / 720.0;
		const FLinearColor Ink(0.92f, 0.95f, 1, 0.85f * (1 - Player->GetDemo()->Shade(T)));
		Write(Car->GetDisplayName(), 28 * Unit, Canvas->SizeY - 62 * Unit, FMath::RoundToInt32(17 * Unit), Ink);
		Write(FString::Printf(TEXT("%d knot     %d ft     %.1f g     Mach %.2f"), FMath::RoundToInt32(Car->GetReadout(TEXT("indicated_airspeed")) * 1.94384), FMath::RoundToInt32(Car->GetReadout(TEXT("radar_altitude")) * 3.28084), Car->GetReadout(TEXT("load_factor")), Car->GetReadout(TEXT("mach"))),
			28 * Unit, Canvas->SizeY - 36 * Unit, FMath::RoundToInt32(11 * Unit), Ink);
		return;
	}
	if (Player->IsChoosing()) return DrawList(*Player);
	// Kabinde bilgiler göstergelerdedir; yalnızca reddedilen komutun nedeni yazılır.
	if (Car->IsEyeView() && !AEciSimPlayerController::IsPerson(*Car)) return Write(Player->Message, 30, Canvas->SizeY / U - 60, 12, FLinearColor(1, 0.3f, 0.2f));
	if (AEciSimPlayerController::IsAircraft(*Car)) return DrawAircraft(*Car, *Player);
	if (Car->IsHelicopter()) return DrawHelicopter(*Car, *Player);
	if (AEciSimPlayerController::IsPerson(*Car)) return DrawPerson(*Car, *Player);
	if (AEciSimPlayerController::IsDrone(*Car)) return DrawDrone(*Car, *Player);

	const FLinearColor Dim(0.2f, 0.22f, 0.25f), Lit(1, 0.42f, 0.06f), Gold(1, 0.65f, 0.12f);
	Box(0.45, 16, 16, 420, 236);
	Write(Car->GetDisplayName(), 30, 24, 13);
	Write(FString::Printf(TEXT("%.0f"), FMath::Abs(Car->GetReadout(TEXT("speed"))) * 3.6), 30, 44, 38);
	Write(TEXT("km/sa"), 148, 80, 14);
	const int32 Gear = FMath::RoundToInt32(Car->GetReadout(TEXT("engaged_gear")));
	Write(Car->GetReadoutText(TEXT("gear")) + (Gear > 0 ? FString::FromInt(Gear) : FString()), 270, 44, 38, Gold);
	Write(FString::Printf(TEXT("%.0f d/dk"), Car->GetReadout(TEXT("engine_rpm"))), 30, 114, 15);
	Write(FString::Printf(TEXT("boyuna %+.2f g    yanal %+.2f g"), Car->GetReadout(TEXT("longitudinal_g")), Car->GetReadout(TEXT("lateral_g"))), 30, 142, 13);

	double X = 30;
	const TPair<const TCHAR*, const TCHAR*> Lamps[] = {{TEXT("MOTOR"), TEXT("engine_running")}, {TEXT("ABS"), TEXT("abs_active")}, {TEXT("ÇEKİŞ"), TEXT("traction_active")}, {TEXT("EL FRENİ"), TEXT("parking_brake")}};
	for (const auto& [Label, Name] : Lamps)
	{
		if (!Car->HasReadout(Name)) continue;
		Write(Label, X, 168, 12, Car->GetReadout(Name) != 0 ? Lit : Dim);
		X += 92;
	}
	FString Fitted;
	for (const FSimEquipment& Item : Car->GetEquipment()) Fitted += FString::Printf(TEXT("%s: %s, %s   "), *Item.Mount, *Item.Equipment, *Item.State);
	if (Car->HasReadout(TEXT("smoke_left"))) Fitted += FString::Printf(TEXT("sis bombası %.0f"), Car->GetReadout(TEXT("smoke_left")));
	Write(Fitted.IsEmpty() ? TEXT("Takılı ekipman yok") : Fitted, 30, 194, 11);
	Write(Player->Message, 30, 220, 11, FLinearColor(1, 0.3f, 0.2f));

	Help(*Player, FString(TEXT("Ok tuşları/WASD sür    Boşluk el freni    1-4 P R N D    E motor    L far    K iç lamba    Z/X sinyal    V dörtlü")) + (Car->HasReadout(TEXT("door_open")) ? TEXT("    O kapılar") : TEXT("")) + (Car->HasReadout(TEXT("smoke_left")) ? TEXT("    J sis perdesi") : TEXT("")), TEXT("T donanım değiştir    Tab sonraki    Enter liste    C kamera    Y gece görüş, ısı    U gündüz, akşam, gece    Backspace başa dön"));
}

void ASimHud::DrawList(const AEciSimPlayerController& Player)
{
	const auto& Groups = Player.GetGroups();
	const FIntPoint Mark = Player.GetMark();
	int32 Rows = 0, All = 0;
	for (const auto& Group : Groups) { Rows = FMath::Max(Rows, Group.Types.Num()); All += Group.Types.Num(); }
	const double Step = FMath::Min(22.0, (Canvas->SizeY / U - 150.0) / Rows), Width = (Canvas->SizeX / U - 60.0) / Groups.Num();
	Box(0.86, 16, 16, Canvas->SizeX / U - 32, 116 + Rows * Step);
	Write(FString::Printf(TEXT("Türler (%d)"), All), 30, 24, 16);
	for (int32 I = 0; I < Groups.Num(); ++I)
	{
		const double X = 30 + I * Width;
		Write(Groups[I].Title, X, 62, 13, FLinearColor(1, 0.65f, 0.12f));
		for (int32 J = 0; J < Groups[I].Types.Num(); ++J)
		{
			const bool bMarked = Mark == FIntPoint(I, J);
			if (bMarked) DrawRect(FLinearColor(1, 0.42f, 0.06f, 0.85f), (X - 6) * U, (87 + J * Step) * U, (Width - 8) * U, Step * U);
			Write(Groups[I].Types[J].Name, X, 88 + J * Step, 11, bMarked ? FLinearColor::Black : FLinearColor(0.9f, 0.92f, 0.95f));
		}
	}
	Write(TEXT("Oklar seç    Enter al    Esc kapat"), 30, 96 + Rows * Step, 12, FLinearColor(0.55f, 0.6f, 0.66f));
}

void ASimHud::DrawEquipment(const ASimEntity& Vehicle, double Y)
{
	const TArray<FSimEquipment> Fitted = Vehicle.GetEquipment();
	if (Fitted.IsEmpty()) Write(TEXT("Takılı ekipman yok"), 30, Y, 11);
	for (int32 I = 0; I < FMath::Min(Fitted.Num(), 3); ++I, Y += 18)
		Write(FString::Printf(TEXT("%s: %s, %s"), *Fitted[I].Mount, *Fitted[I].Equipment, *Fitted[I].State), 30, Y, 11);
	if (Fitted.Num() > 3) Write(FString::Printf(TEXT("ve %d ekipman daha"), Fitted.Num() - 3), 30, Y, 11);
}

FString ASimHud::Decoys(const ASimEntity& Vehicle)
{
	return Vehicle.HasReadout(TEXT("flare_left")) ? FString::Printf(TEXT("fişek %.0f   folyo %.0f"), Vehicle.GetReadout(TEXT("flare_left")), Vehicle.GetReadout(TEXT("chaff_left"))) : FString();
}

void ASimHud::DrawPerson(const ASimEntity& Person, const AEciSimPlayerController& Player)
{
	const FLinearColor Label(0.55f, 0.6f, 0.66f);
	Box(0.45, 16, 16, 420, 176);
	Write(Person.GetDisplayName(), 30, 24, 13);
	Write(FString::Printf(TEXT("%.1f"), Person.GetReadout(TEXT("speed"))), 30, 44, 34);
	Write(TEXT("m/s"), 110, 76, 12);
	Write(TEXT("Tempo / duruş"), 30, 106, 12, Label);
	Write(Person.GetReadoutText(TEXT("gait")) + TEXT("   ") + Person.GetReadoutText(TEXT("posture")), 150, 106, 12);
	Write(TEXT("Güç / yük"), 30, 128, 12, Label);
	Write(FString::Printf(TEXT("%%%.0f   %.0f kg"), 100 * Person.GetReadout(TEXT("energy")), Person.GetReadout(TEXT("load_kg"))), 150, 128, 12);
	Write(Player.Message, 30, 160, 11, FLinearColor(1, 0.3f, 0.2f));

	Help(Player, TEXT("W/S yürü    A/D dön    Q/E yana    Shift koş (Ctrl ile sürat)    1-5 ayakta, eğik, çömelme, emekleme, yüzüstü    Boşluk zıpla    V engel aş    L merdiven"), TEXT("G işaret    Z/X R/F bakış    T donanım değiştir    Tab sonraki    Enter liste    C kamera    Y gece görüş, ısı    U gündüz, akşam, gece    Backspace başa dön"));
}

void ASimHud::DrawDrone(const ASimEntity& Drone, const AEciSimPlayerController& Player)
{
	const FLinearColor Label(0.55f, 0.6f, 0.66f), Warn(1, 0.25f, 0.12f);
	const auto Value = [&Drone](const TCHAR* Name) { return Drone.GetReadout(Name); };
	Box(0.45, 16, 16, 420, 198);
	Write(Drone.GetDisplayName(), 30, 24, 13);
	Write(FString::Printf(TEXT("%.1f"), Value(TEXT("height"))), 30, 44, 34);
	Write(TEXT("m yükseklik"), 130, 76, 12);
	Write(TEXT("Hız / uzaklık"), 30, 106, 12, Label);
	Write(FString::Printf(TEXT("%.1f m/s   kalkıştan %.0f m"), Value(TEXT("speed")), Value(TEXT("home_distance"))), 150, 106, 12);
	Write(TEXT("Pil"), 30, 128, 12, Label);
	Write(FString::Printf(TEXT("%%%.0f   %.1f V"), Value(TEXT("battery")), Value(TEXT("battery_voltage"))), 150, 128, 12, Value(TEXT("warning_battery_low")) != 0 ? Warn : FLinearColor::White);
	Write(TEXT("Uçuş"), 30, 150, 12, Label);
	Write(Drone.GetReadoutText(TEXT("flight_mode")) + TEXT("   ") + Drone.GetReadoutText(TEXT("flight_phase")), 150, 150, 12);
	Write(Player.Message, 30, 182, 11, FLinearColor(1, 0.3f, 0.2f));

	Help(Player, TEXT("G kalk, in    W/S ileri, geri    A/D yana    Q/E dön    R/F yüksel, alçal    H eve dön    I motorlar    1-3 kamera ufka, 45°, aşağı"), TEXT("Tab sonraki    Enter liste    C kamera    Y gece görüş, ısı    U gündüz, akşam, gece    Backspace başa dön"));
}

void ASimHud::DrawHelicopter(const ASimEntity& Helicopter, const AEciSimPlayerController& Player)
{
	const FLinearColor Dim(0.2f, 0.22f, 0.25f), Lit(0.25f, 0.9f, 0.4f), Warn(1, 0.25f, 0.12f), Gold(1, 0.65f, 0.12f);
	const auto Value = [&Helicopter](const TCHAR* Name) { return Helicopter.GetReadout(Name); };
	const auto Whole = [&Helicopter](const TCHAR* Name) { return FMath::RoundToInt32(Helicopter.GetReadout(Name)); };
	const auto Row = [&](double Y, const TCHAR* Label, const FString& Text, const FLinearColor& Color = FLinearColor::White)
	{
		Write(Label, 30, Y, 12, FLinearColor(0.55f, 0.6f, 0.66f));
		Write(Text, 150, Y, 12, Color);
	};
	const bool bRotorWarning = Value(TEXT("warning_rotor_low")) != 0 || Value(TEXT("warning_rotor_high")) != 0;
	Box(0.45, 16, 16, 420, 372);
	Write(Helicopter.GetDisplayName(), 30, 24, 13);
	Write(FString::Printf(TEXT("%.0f"), Value(TEXT("indicated_airspeed")) * 1.943844), 30, 44, 34);
	Write(TEXT("knot"), 124, 76, 12);
	Write(FString::Printf(TEXT("%.0f"), FMath::Max(Value(TEXT("radar_altitude")), 0.0) / 0.3048), 210, 44, 34);
	Write(TEXT("ft yerden"), 330, 76, 12);
	Row(108, TEXT("Rotor devri"), FString::Printf(TEXT("%%%.0f"), Value(TEXT("rotor_speed"))), bRotorWarning ? Warn : FLinearColor::White);
	Row(130, TEXT("Tork"), FString::Printf(TEXT("%%%.0f   kolektif %%%.0f"), Value(TEXT("torque")), Value(TEXT("collective_position")) * 100), Value(TEXT("warning_torque")) != 0 ? Warn : FLinearColor::White);
	Row(152, TEXT("Dikey hız"), FString::Printf(TEXT("%+.1f m/s   irtifa %d m"), Value(TEXT("vertical_speed")), Whole(TEXT("altitude"))));
	Row(174, TEXT("Yön"), FString::Printf(TEXT("%03d°   burun %+d°   yatış %+d°"), Whole(TEXT("heading")) % 360, Whole(TEXT("pitch")), Whole(TEXT("roll"))));
	Row(196, TEXT("Yakıt"), FString::Printf(TEXT("%.0f kg   toplam %.0f kg"), Value(TEXT("fuel")), Value(TEXT("mass"))));
	Row(218, TEXT("Askı payı"), FString::Printf(TEXT("güç %%%.0f   saykılik %%%.0f"), Value(TEXT("hover_power_margin")), Value(TEXT("hover_cyclic_margin"))), Value(TEXT("warning_load")) != 0 ? Warn : FLinearColor::White);
	Row(240, TEXT("Pilot"), Player.IsAssisted() ? FString::Printf(TEXT("%s   istenen hız %.0f knot"), *Helicopter.GetManoeuvre(), Player.GetWantedSpeed() * 1.943844) : FString(TEXT("kumandalar sizde")), Player.IsAssisted() ? FLinearColor::White : Gold);

	double X = 30;
	const auto Lamp = [&](const TCHAR* Label, bool bOn, const FLinearColor& Color)
	{
		Write(Label, X, 266, 11, bOn ? Color : Dim);
		X += 14 + 8.6 * FCString::Strlen(Label);
	};
	const TCHAR* Engine = Helicopter.HasReadout(TEXT("engine_running")) ? TEXT("engine_running") : TEXT("engine_running_1");
	Lamp(TEXT("MOTOR"), Value(Engine) != 0, Lit);
	Lamp(TEXT("SAS"), Value(TEXT("sas")) != 0, Lit);
	Lamp(TEXT("ROTOR"), bRotorWarning, Warn);
	Lamp(TEXT("TORK"), Value(TEXT("warning_torque")) != 0, Warn);
	Lamp(TEXT("YÜK"), Value(TEXT("warning_load")) != 0, Warn);
	if (Value(TEXT("structure_contact")) != 0) Write(TEXT("GÖVDE YERE DEĞDİ"), 30, 286, 12, Warn);
	else if (Value(TEXT("mast_bumping")) != 0) Write(TEXT("ROTOR GÖBEĞİ DİREĞE VURUYOR"), 30, 286, 12, Warn);
	else if (Value(TEXT("vortex_ring")) > 0.3) Write(TEXT("Kendi aşağı akımına çöküyor: ileri hızlan"), 30, 286, 12, Gold);

	DrawEquipment(Helicopter, 306);
	Write(Decoys(Helicopter), 250, 366, 11);
	Write(Player.Message, 30, 366, 11, FLinearColor(1, 0.3f, 0.2f));

	const FString Throw = Decoys(Helicopter).IsEmpty() ? FString() : FString(TEXT("    X fişek    Z folyo"));
	Help(Player, Player.IsAssisted()
			? TEXT("W/S hız    A/D yana veya dönüş    Q/E burnu çevir    R/F tırman, alçal (Shift hızlı)    Boşluk dur    L in    O motorsuz in    M kumandaları al")
			: TEXT("Ok/WASD saykılik (aşağı = çek, Shift çok)    Q/E pedal    R/F kolektif    Boşluk trim    M yardımcı pilota ver"), TEXT("I motor kolu    K SAS    1-4 ışıklar    J yükleri bırak    T donanım değiştir    H havada başlat    Backspace alana dön    Tab sonraki    Enter liste    C kamera    Y gece görüş, ısı") + Throw);
}

void ASimHud::DrawAircraft(const ASimEntity& Aircraft, const AEciSimPlayerController& Player)
{
	const FLinearColor Dim(0.2f, 0.22f, 0.25f), Lit(0.25f, 0.9f, 0.4f), Warn(1, 0.25f, 0.12f), Gold(1, 0.65f, 0.12f);
	const auto Value = [&Aircraft](const TCHAR* Name) { return Aircraft.GetEngines(Name); };  // çok motorluda ortalama
	const auto Whole = [&Aircraft](const TCHAR* Name) { return FMath::RoundToInt32(Aircraft.GetReadout(Name)); };  // "-0" yazmaz
	const auto Row = [&](double Y, const TCHAR* Label, const FString& Text, const FLinearColor& Color = FLinearColor::White)
	{
		Write(Label, 30, Y, 12, FLinearColor(0.55f, 0.6f, 0.66f));
		Write(Text, 150, Y, 12, Color);
	};
	Box(0.45, 16, 16, 420, 372);
	Write(Aircraft.GetDisplayName(), 30, 24, 13);
	Write(FString::Printf(TEXT("%.0f"), Value(TEXT("indicated_airspeed")) * 1.943844), 30, 44, 34);
	Write(TEXT("knot"), 124, 76, 12);
	Write(FString::Printf(TEXT("%.0f"), Value(TEXT("altitude")) / 0.3048), 210, 44, 34);
	Write(TEXT("ft"), 352, 76, 12);
	Row(108, TEXT("Mach / hız"), FString::Printf(TEXT("%.2f   %.0f km/sa"), Value(TEXT("mach")), Value(TEXT("airspeed")) * 3.6));
	Row(130, TEXT("G / alfa"), FString::Printf(TEXT("%+.1f g   %.1f°"), Value(TEXT("load_factor")), Value(TEXT("alpha"))), Value(TEXT("warning_alpha")) != 0 ? Warn : FLinearColor::White);
	Row(152, TEXT("Yön"), FString::Printf(TEXT("%03d°   burun %+d°   yatış %+d°"), Whole(TEXT("heading")) % 360, Whole(TEXT("pitch")), Whole(TEXT("roll"))));
	Row(174, TEXT("Dikey hız"), FString::Printf(TEXT("%+.1f m/s   yerden %d m"), Value(TEXT("vertical_speed")), Whole(TEXT("radar_altitude"))));
	Row(196, TEXT("Gaz / güç"), FString::Printf(TEXT("%%%.0f   %%%.0f   %.0f kN"), Value(TEXT("throttle_position")) * 100, Value(TEXT("engine_power")), Value(TEXT("thrust")) / 1000), Value(TEXT("afterburner")) != 0 ? Gold : FLinearColor::White);
	Row(218, TEXT("Yakıt"), FString::Printf(TEXT("%.0f kg   toplam %.0f kg"), Value(TEXT("fuel")), Value(TEXT("mass"))) + (Aircraft.HasReadout(TEXT("flaps")) ? FString::Printf(TEXT("   flap %%%.0f"), 100 * Value(TEXT("flaps"))) : FString()));

	double X = 30;
	const bool bMoving = Value(TEXT("gear_position")) > 0 && Value(TEXT("gear_position")) < 1;
	const auto Lamp = [&](const TCHAR* Label, bool bOn, const FLinearColor& Color)
	{
		Write(Label, X, 246, 11, bOn ? Color : Dim);
		X += 14 + 8.6 * FCString::Strlen(Label);
	};
	Lamp(TEXT("MOTOR"), Value(TEXT("engine_running")) != 0, Lit);
	Lamp(TEXT("ART YAKICI"), Value(TEXT("afterburner")) != 0, Gold);
	Lamp(TEXT("TAKIM"), bMoving || Value(TEXT("gear_down")) != 0, bMoving || Value(TEXT("warning_gear")) != 0 ? Warn : Lit);
	Lamp(TEXT("HAVA FRENİ"), Value(TEXT("speedbrake")) != 0, Gold);
	Lamp(TEXT("PARK"), Value(TEXT("parking_brake")) != 0, Warn);
	if (Value(TEXT("structure_contact")) != 0) Write(TEXT("GÖVDE YERE DEĞDİ"), 30, 268, 12, Warn);
	else if (Value(TEXT("data_valid")) == 0) Write(TEXT("Mach 0,6 üstü veya veri dışı: değerler tahmin"), 30, 268, 11, Gold);

	DrawEquipment(Aircraft, 290);
	Write(Decoys(Aircraft), 250, 364, 11);
	Write(Player.Message, 30, 364, 11, FLinearColor(1, 0.3f, 0.2f));

	Help(Player, FString(TEXT("Ok/WASD lövye (aşağı = çek)    Shift tam lövye    Q/E pedal    R/F gaz    Boşluk fren    G takım    B hava freni    P park freni    N burun tekeri")) + FString(Aircraft.HasControl(TEXT("flaps")) ? TEXT("    V flap") : TEXT("")), FString(Aircraft.HasControl(TEXT("flight_mode")) ? TEXT("M otomatik pilot    ") : TEXT("")) + TEXT("I motor    1-4 ışıklar (iniş, seyir, çakar, kokpit)    J yükleri bırak") + (Decoys(Aircraft).IsEmpty() ? FString() : FString(TEXT("    X fişek    Z folyo"))) + TEXT("    T donanım değiştir    H havada başlat    Backspace piste dön    Tab sonraki    Enter liste    C kamera    Y gece görüş, ısı    U gün"));
}

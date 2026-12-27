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
	FCanvasTextItem Item(FVector2D(X, Y), FText::FromString(Text), FSlateFontInfo(Font.Get(), Size), Color);
	Canvas->DrawItem(Item);
}

void ASimHud::DrawHUD()
{
	Super::DrawHUD();
	const auto* Player = Cast<AEciSimPlayerController>(PlayerOwner);
	const ASimEntity* Car = Player ? Player->GetVehicle() : nullptr;
	if (!Car || !Canvas) return;
	if (AEciSimPlayerController::IsAircraft(*Car)) return DrawAircraft(*Car, *Player);
	if (Car->IsHelicopter()) return DrawHelicopter(*Car, *Player);

	const FLinearColor Panel(0.01f, 0.013f, 0.018f, 0.72f), Dim(0.2f, 0.22f, 0.25f), Lit(1, 0.42f, 0.06f), Gold(1, 0.65f, 0.12f);
	DrawRect(Panel, 16, 16, 420, 236);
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
	Write(Fitted.IsEmpty() ? TEXT("Takılı ekipman yok") : Fitted, 30, 194, 11);
	Write(Player->Message, 30, 220, 11, FLinearColor(1, 0.3f, 0.2f));

	DrawRect(Panel, 0, Canvas->SizeY - 38, Canvas->SizeX, 38);
	Write(TEXT("Ok tuşları/WASD sür    Boşluk el freni    1-4 P R N D    E motor    T donanım değiştir    Tab araç    C kamera    Backspace başa dön"), 16, Canvas->SizeY - 31, 12);
}

void ASimHud::DrawEquipment(const ASimEntity& Vehicle, double Y)
{
	const TArray<FSimEquipment> Fitted = Vehicle.GetEquipment();
	if (Fitted.IsEmpty()) Write(TEXT("Takılı ekipman yok"), 30, Y, 11);
	for (int32 I = 0; I < FMath::Min(Fitted.Num(), 3); ++I, Y += 18)
		Write(FString::Printf(TEXT("%s: %s, %s"), *Fitted[I].Mount, *Fitted[I].Equipment, *Fitted[I].State), 30, Y, 11);
	if (Fitted.Num() > 3) Write(FString::Printf(TEXT("ve %d ekipman daha"), Fitted.Num() - 3), 30, Y, 11);
}

void ASimHud::DrawHelicopter(const ASimEntity& Helicopter, const AEciSimPlayerController& Player)
{
	const FLinearColor Panel(0.01f, 0.013f, 0.018f, 0.72f), Dim(0.2f, 0.22f, 0.25f), Lit(0.25f, 0.9f, 0.4f), Warn(1, 0.25f, 0.12f), Gold(1, 0.65f, 0.12f);
	const auto Value = [&Helicopter](const TCHAR* Name) { return Helicopter.GetReadout(Name); };
	const auto Whole = [&Helicopter](const TCHAR* Name) { return FMath::RoundToInt32(Helicopter.GetReadout(Name)); };
	const auto Row = [&](double Y, const TCHAR* Label, const FString& Text, const FLinearColor& Color = FLinearColor::White)
	{
		Write(Label, 30, Y, 12, FLinearColor(0.55f, 0.6f, 0.66f));
		Write(Text, 150, Y, 12, Color);
	};
	const bool bRotorWarning = Value(TEXT("warning_rotor_low")) != 0 || Value(TEXT("warning_rotor_high")) != 0;
	DrawRect(Panel, 16, 16, 420, 372);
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
	Write(Player.Message, 30, 366, 11, FLinearColor(1, 0.3f, 0.2f));

	DrawRect(Panel, 0, Canvas->SizeY - 58, Canvas->SizeX, 58);
	Write(Player.IsAssisted()
			? TEXT("W/S hız    A/D yana veya dönüş    Q/E burnu çevir    R/F tırman, alçal (Shift hızlı)    Boşluk dur    L in    O motorsuz in    M kumandaları al")
			: TEXT("Ok/WASD saykılik (aşağı = çek, Shift çok)    Q/E pedal    R/F kolektif    Boşluk trim    M yardımcı pilota ver"), 16, Canvas->SizeY - 51, 12);
	Write(TEXT("I motor kolu    K SAS    J yükleri bırak    T donanım değiştir    H havada başlat    Backspace alana dön    Tab araç    C kamera"), 16, Canvas->SizeY - 28, 12);
}

void ASimHud::DrawAircraft(const ASimEntity& Aircraft, const AEciSimPlayerController& Player)
{
	const FLinearColor Panel(0.01f, 0.013f, 0.018f, 0.72f), Dim(0.2f, 0.22f, 0.25f), Lit(0.25f, 0.9f, 0.4f), Warn(1, 0.25f, 0.12f), Gold(1, 0.65f, 0.12f);
	const auto Value = [&Aircraft](const TCHAR* Name) { return Aircraft.GetReadout(Name); };
	const auto Whole = [&Aircraft](const TCHAR* Name) { return FMath::RoundToInt32(Aircraft.GetReadout(Name)); };  // "-0" yazmaz
	const auto Row = [&](double Y, const TCHAR* Label, const FString& Text, const FLinearColor& Color = FLinearColor::White)
	{
		Write(Label, 30, Y, 12, FLinearColor(0.55f, 0.6f, 0.66f));
		Write(Text, 150, Y, 12, Color);
	};
	DrawRect(Panel, 16, 16, 420, 372);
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
	Row(218, TEXT("Yakıt"), FString::Printf(TEXT("%.0f kg   toplam %.0f kg"), Value(TEXT("fuel")), Value(TEXT("mass"))));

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
	Write(Player.Message, 30, 364, 11, FLinearColor(1, 0.3f, 0.2f));

	DrawRect(Panel, 0, Canvas->SizeY - 58, Canvas->SizeX, 58);
	Write(TEXT("Ok/WASD lövye (aşağı = çek)    Shift tam lövye    Q/E pedal    R/F gaz    Boşluk fren    G takım    B hava freni    P park freni    N burun tekeri"), 16, Canvas->SizeY - 51, 12);
	Write(TEXT("I motor    J yükleri bırak    T donanım değiştir    H havada başlat    Backspace piste dön    Tab araç    C kamera"), 16, Canvas->SizeY - 28, 12);
}

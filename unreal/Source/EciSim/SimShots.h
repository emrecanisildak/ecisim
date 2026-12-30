#pragma once

#include "CoreMinimal.h"

/** Otomatik çekimin bir karesi. Liste -SimCekimler=dosya.json ile, tek kare -SimResim ve ekleriyle verilir (ecisim.ps1 resim). */
struct FSimShot
{
	FString File;                               // png
	FString Type, Fit;                          // boşsa eldeki araç ve donanımı
	int32 Camera = 0;                           // AEciSimPlayerController::CameraMode
	int32 Sensor = 0;                           // ESimSensor
	FVector Aim = FVector(1500, 0, 0);          // hedefleme kamerasının baktığı yer: ileri, sağa, yerden yukarı, m
	double Time = 3;                            // çekim başladıktan sonra, s
	double Sun = 48;                            // güneşin ufuktan yüksekliği, derece
	double Speed = -1, Height = 0;              // Speed eksi değilse araç bu hızla, yerden bu yükseklikte başlar; m/s, m
	double Measure = 0;                         // s; çekimden sonra bu kadar sürüp kare süresi ölçülür (yalnızca Konya'da)
	bool bAir = false, bHud = true;
	TArray<FKey> Keys;                          // basılı tutulan tuşlar; boşsa deneme sürüşü yapılır
	FString Console;                            // çekimden önce çalışan konsol komutları, | ile ayrılır
	TArray<TPair<FString, FString>> Commands;   // başta gönderilen komutlar: ad, değer veya metin
	FVector Eye = FVector::ZeroVector, Target = FVector::ZeroVector;  // gövdeye göre, m; ikisi farklıysa kamera burada durur
	double Fov = 75;

	bool HasView() const { return Eye != Target; }
	/** Komut satırındaki çekimler; yoksa boş. */
	static TArray<FSimShot> FromCommandLine(const TCHAR* Args);
};

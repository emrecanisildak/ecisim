// Gösterge sayfaları. Sayfa yalnızca okunan değerlere bakar; bir değeri olmayan araçta o bölüm çizilmez.
#pragma once

#include "SimCoreBridge.h"

class FSimInk;
struct FSimMap;

struct FSimPageData
{
	const ASimEntity& Entity;
	const FSimEntityState& State;
	const TArray<FVector2D>& Trail;  // geçilen yerler, m (kuzey, doğu)
	double MaxRpm = 8000, RedRpm = 6500, MaxSpeed = 240;  // göstergenin sonu; hız km/sa
	double Time = 0;                 // s
	const FSimMap* Map = nullptr;    // yoksa haritada yalnızca kareler çizilir

	double Value(const char* Name, double Default = 0) const;
	FString Text(const char* Name) const;
	bool Has(const char* Name) const { return State.Current.Find(Name) != nullptr; }
	bool On(const char* Name) const { return Value(Name) > 0.5; }
	/** Çok motorluda name_1, name_2...; tek motorluda name. */
	TArray<double> Engines(const char* Name) const;
};

struct FSimPage
{
	FVector2D Size;                                  // sanal ölçü
	void (*Draw)(FSimInk& Ink, const FSimPageData& Data);
	double TextScale = 1;                            // kabindeki göz uzaklığından okunması için
	static const FSimPage* Find(const FString& Name);  // yoksa nullptr
};

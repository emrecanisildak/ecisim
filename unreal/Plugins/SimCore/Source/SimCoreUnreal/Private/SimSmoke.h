// Bir yerde süren duman: yangın, işaret dumanı, sis perdesi, toz hortumu, anız yangını (SimField). Hepsi tek bir hacim malzemesiyle (M_Sutun) çizilir.
// Ne zaman, nerede ve ne kadar süreceğini çekirdek söyler; biçimler, renkler ve parlaklıklar görsel tahmindir. Aydınlatma fişeği SimPyro.cpp içindedir.
#pragma once

#include "SimField.h"

class UDecalComponent;
class UPointLightComponent;
class UStaticMeshComponent;

class FSimSmoke
{
public:
	/** Araçtan atılan sis bombaları: At aracın yerdeki yeri, Forward perdenin yönü. Wind cm/s. */
	void Screen(const FVector& At, const FVector& Forward, const FVector& Wind, int32 Count, double Delay);
	/** Flow: bu karede geçen simülasyon süresi, s; Dark: 0 gündüz, 1 gece. */
	void Update(UWorld& World, const FSimWorldState& State, double Alpha, double Flow, double Dark);
	void Clear();
	/** Isı kamerasına aynı dumanları verir. */
	void AddHeat(FSimSensorFrame& Frame) const;

	struct FCounts { int32 Sources = 0, Shown = 0, Lights = 0, Embers = 0, Fields = 0, Tongues = 0; double Burnt = 0; };
	FCounts Count() const;

private:
	enum class EKind : uint8 { Fire, Signal, Screen, Whirl };
	struct FSource
	{
		EKind Kind = EKind::Fire;
		uint32 Number = 0;  // çekirdekteki sırası; araçtan atılan perdede 0
		FVector At = FVector::ZeroVector;
		FVector2D Wind = FVector2D::ZeroVector, Way = FVector2D(1, 0);  // m/s; perdenin yönü
		FLinearColor Color = FLinearColor::White;
		double Start = 0, Duration = 60, Size = 3, Seed = 0.5, Count = 8;
		double Asked = -10;    // zeminin son sorulduğu an, s
		double Raise = 0;       // çizilen zemin çekirdektekinden bu kadar yüksek, m
		bool bGround = false;  // çizilen zemin bulundu
		UDecalComponent* Mark = nullptr;
	};
	struct FEmber { FVector At, Velocity; double Age, Life, Candela; };

	bool Prepare(UWorld& World);
	void Collect(const FSimWorldState& State, double Now);
	bool Describe(const FSource& Source, double Age, FSimHeatPlumeCloud& Out) const;
	void Light(int32& Lamps, const FVector& At, double Candela, double Reach, double Wide, double Dark);
	void Burn(const FSource& Source, double Age, double Flow, double Dark, const FSimGlare& Glare, TArray<FSimSprite>& Bright, int32& Lamps);

	TWeakObjectPtr<AActor> Holder;
	UMaterialInterface *Look = nullptr, *ScarLook = nullptr, *FieldLook = nullptr;
	TArray<UStaticMeshComponent*> Volumes;
	TArray<UPointLightComponent*> Lights;
	FSimSprites Halos, Flames;
	TArray<FSource> Sources;
	TArray<TUniquePtr<FSimField>> Fields;  // yanan tarla, yangın bitince de kara kalır
	uint32 HeatField = 0;                  // ısı kamerasına haritası verilen
	FVector Eye = FVector::ZeroVector;
	TArray<FSimHeatPlumeCloud> Shapes;  // bu karedekiler
	TArray<FEmber> Embers;
	double Clock = 0;
	int32 Warm = 0, Drawn = 0;
	bool bMissing = false;
	FRandomStream Random{9173};
};

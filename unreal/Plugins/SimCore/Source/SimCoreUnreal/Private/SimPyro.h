// Atılan fişek ve folyo, bırakılan yük, patlama. Hepsi dünyanındır: atan uçak uzaklaşsa da dumanı yerinde kalır.
// Ne zaman, nerede ve ne büyüklükte olduğunu çekirdek söyler; biçimler, parlaklıklar ve süreler görsel tahmindir.
#pragma once

#include "SimSensor.h"
#include "SimSprites.h"

class UDecalComponent;
class UInstancedStaticMeshComponent;
class UPointLightComponent;
class UStaticMeshComponent;

class FSimPyro
{
public:
	/** Atıldığı an; cm, cm/s, sahnenin ekseninde. */
	struct FLaunch
	{
		FVector At, Velocity, Wind;
		double Floor = -UE_BIG_NUMBER;  // altındaki zeminin yüksekliği, biliniyorsa
		uint32 Owner = 0;
	};
	void Flare(const FLaunch& From);
	void Chaff(const FLaunch& From);
	/** Havandan atılan sis bombası: Flight saniye sonra yere iner. Açtığı bulut SimSmoke.cpp içindedir. */
	void Canister(const FLaunch& From, double Flight);
	/** Uçağın arkasında dönen hava dumanı ve folyoyu kıvırır. Span: kanat açıklığı, cm; Power: dönen havanın gücü, cm²/s. */
	void Trace(uint32 Owner, const FVector& At, const FVector& Right, const FVector& Up, double Span, double Power);
	/** Alpha: çekirdeğin son iki adımı arasındaki yer; Flow: bu karede geçen simülasyon süresi, s; Dark: 0 gündüz, 1 gece. */
	void Update(UWorld& World, const FSimWorldState& State, double Alpha, double Flow, double Dark);
	/** State verilirse eski patlamalar yeniden başlamaz. */
	void Clear(const FSimWorldState* State);

	/** Isı kamerasına yanan parçaları, patlama bulutlarını ve ısınmış yerleri ekler. */
	void AddHeat(FSimSensorFrame& Frame) const;

	struct FCounts { int32 Flares = 0, Clouds = 0, Blasts = 0, Stores = 0, Scars = 0, Dusts = 0, Waves = 0, Sprites = 0; };
	FCounts Count() const;

private:
	struct FPoint
	{
		FVector At, Drift;
		double Age, Strength, Along;  // Along: iz boyunca yer, m
	};
	struct FBody  // yanan veya savrulan parça, arkasında dumanıyla
	{
		FVector At, Velocity, Wind, Drift = FVector::ZeroVector, Held = FVector::ZeroVector;  // Held: Lantern'in bu karedeki yeri
		double Floor = 0, Slow = 0;   // Slow: havanın yavaşlatması, 1/cm
		double Age = 0, Burn = 4;     // s
		double Candela = 0, Glow = 0;
		double Tone = 0.8, Width = 20, Grow = 70, Opacity = 0.9, Last = 14;  // dumanın aklığı, cm, cm/√s, koyuluk, süre
		double Along = 0, Seed = 0, Tidied = 0;
		uint32 Owner = 0;
		bool bFlare = true;
		uint32 Lantern = 0;  // paraşütlü aydınlatma fişeği: çekirdekteki sırası; yerini her karede çekirdek verir
		TArray<FPoint> Points;
	};
	struct FPuff
	{
		FVector At, Velocity, Wind;
		double Age, Life, From, To, Opacity, Tone, Glow, Seed;  // From, To: cm
		uint32 Owner = 0;
	};
	struct FCloud
	{
		FVector At, Velocity, Wind;
		double Age, Life, Seed;
		uint32 Owner;
		double Slow = 7, Scale = 1;  // havanın durdurması, 1/s; boyu
		FVector Along = FVector::ForwardVector;  // atıldığı andaki yönü: bulut bu yönde uzundur
	};
	struct FDust  // şok cephesinin yerden kaldırdığı toz; Age eksiyken cephe henüz varmamıştır
	{
		FVector At, Push, Wind;
		double Age, Life, From, To, Rise, Opacity, Seed;  // cm, cm/s
		bool bSpray;
	};
	struct FSpark { FVector At, Velocity; double Age, Life, Candela; };
	struct FSlice { FVector At, Right, Up; double Age; };
	struct FWake { double Span = 0, Power = 0; TArray<FSlice> Slices; };
	struct FBlast
	{
		FVector At, Wind;
		double Start = 0, Size = 1, Seed = 0, Dust = 1, Damp = 0;  // Damp: havanın nemi
		int32 Kind = 0;
		bool bGround = true, bWater = false;
	};
	struct FScar  // patlamanın yerde bıraktığı is; bir süre sıcak kalır
	{
		FVector At;
		double Start, Size, Seed;
		int32 Kind;
		UDecalComponent* Mark = nullptr;
		UInstancedStaticMeshComponent* Clods = nullptr;
	};
	struct FLit { FVector At; double Candela, Range; FLinearColor Color; bool bSky = false; };

	bool Prepare(UWorld& World);
	FVector Turn(uint32 Owner, const FVector& At) const;  // dönen havanın hızı, cm/s
	void Step(FBody& Body, double Flow, double EyeDistance);
	void Start(const FSimWorldState& State, double Now);
	void Hang(const FSimWorldState& State, double Now, double Alpha);  // aydınlatma fişekleri
	void Strike(const FBlast& Blast, const TFunction<double(double, double)>& Level);  // yere vuran cephe: toz, çukur, savrulan toprak
	void DrawDust(double Flow, const FVector& Eye, TArray<FSimSprite>& Out);
	void DrawWave(int32 Slot, const FBlast& Blast, double Age);
	void Reserve(int32 Slot);
	void WarmUp(const FTransform& Tiny, TArray<FSimSprite>& Trails, TArray<FSimSprite>& Flakes, TArray<FSimSprite>& Bright);
	UInstancedStaticMeshComponent* MakeClods();
	void DrawBlast(int32 Slot, const FBlast& Blast, double Age, double Dark);
	void DrawStores(const FSimWorldState& State, double Alpha);
	void DrawTrail(const FBody& Body, const FVector& Eye, double Pixel, TArray<FSimSprite>& Out) const;
	void Light(const FVector& Eye, double Dark);

	TWeakObjectPtr<AActor> Holder;
	FSimSprites Smoke, Halos, Foil;
	TArray<UStaticMeshComponent*> Volumes, Movers, Waves;
	TArray<UPointLightComponent*> Lights;
	UPointLightComponent* Sky = nullptr;  // en yakın aydınlatma fişeği: gölge düşürür
	TMap<uint32, TArray<UStaticMeshComponent*>> Stores;
	UMaterialInterface *BlastLook = nullptr, *MoverLook = nullptr, *ScarLook = nullptr, *WaveLook = nullptr, *ClodLook = nullptr;
	UStaticMesh* ClodShape = nullptr;
	UInstancedStaticMeshComponent* WarmClods = nullptr;
	UDecalComponent* WarmMark = nullptr;
	int32 Warm = 0;  // kalan ısınma karesi

	TArray<FBody> Bodies;
	TArray<FPuff> Puffs;
	TArray<FCloud> Clouds;
	TArray<FDust> Dusts;
	TArray<FSpark> Sparks;
	TArray<FBlast> Blasts;
	TArray<FSimHeatBlast> Shapes;  // bu karedeki biçimleri
	TArray<FScar> Scars;
	TArray<FLit> Lit;
	TMap<uint32, FWake> Wakes;
	uint32 LastBurst = 0;
	int32 Drawn = 0;
	double Clock = 0;    // s, çekirdeğin saati
	bool bHeat = false;  // ısı kamerası bakıyor: bulutu o çizer
	bool bDay = true;    // gündüz kamerası
	bool bMissing = false;
	FRandomStream Random{4711};
};

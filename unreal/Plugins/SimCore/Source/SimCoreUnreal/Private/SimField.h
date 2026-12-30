// Anız yangını: rüzgârla yürüyen alev hattı, arkasında kararan tarla ve duvar gibi yükselen duman.
// Alevin her noktaya varacağı an başta bir kez hesaplanır (FSimFieldMap). Yanık yer, alevler, duman, silinen bitki ve ısı görüntüsü
// aynı haritayı okur, bu yüzden birbirini tutar. Yangının yerini, boyunu ve süresini çekirdek söyler; ayarlar Data/aniz.json içindedir.
#pragma once

#include "SimSensor.h"
#include "SimSprites.h"
#include "UObject/StrongObjectPtr.h"

class UDecalComponent;
class UMaterialInstanceDynamic;
class UTexture2D;

/** Kare harita; kenarları sahnenin eksenlerine koşut. */
struct FSimFieldMap
{
	static constexpr int32 N = 128;
	enum : uint8 { Unknown, Burns, Never };

	FVector Middle = FVector::ZeroVector;  // cm; yükseklikler buna göredir
	double Half = 80;                      // m
	double Age = 0;                        // s
	TArray<float> Arrives, Rises;          // alevin vardığı an, s; yerin yüksekliği, m
	TArray<uint8> Kinds;

	double Cell() const { return 2 * Half / N; }
	FVector2D CenterOf(int32 I) const { return FVector2D((I % N + 0.5) * Cell() - Half, (I / N + 0.5) * Cell() - Half); }  // m
	/** Alev bu noktadan geçti mi? Sahnenin ekseninde, cm. */
	bool IsBurnt(const FVector& At) const;
};

struct FSimFieldLook;

class FSimField
{
public:
	struct FLamp { FVector At; double Candela; };

	/** Alev ve yer malzemeleri yoksa hiçbir şey çizmez. */
	FSimField(AActor& Holder, UMaterialInterface& Ground, const FSimWorldState& State, const simcore::Effect& Effect, double Seed);
	~FSimField();
	UE_NONCOPYABLE(FSimField)

	uint32 Number() const { return Id; }
	double Start() const { return Began; }
	const FVector& Middle() const { return Map->Middle; }
	/** Haritayı ilerletir, yanık yeri ve bitkiyi günceller. */
	void Update(const FSimWorldState& State, double Now);
	/** Alev dilleri, uzaktan görünen parıltıları, en yakın ışıklar ve kıvılcım çıkan bir yer. */
	void Flames(const FSimGlare& Glare, double Dark, TArray<FSimSprite>& Fire, TArray<FSimSprite>& Bright, TArray<FLamp>& Lamps, TArray<FVector>& Sparks) const;
	/** Dumanın biçimi (SimPlume.ush, tür 3); dağıldıysa false. */
	bool Describe(FSimHeatPlumeCloud& Out) const;
	FLinearColor SmokeColor() const;
	FVector2D SmokeWind() const { return Wind; }
	UTexture2D* Fine() const { return ArriveMap.Get(); }
	UTexture2D* Wide() const { return WideMap.Get(); }
	void AddHeat(FSimSensorFrame& Frame, const FVector& Eye) const;
	int32 Tongues() const { return Lit.Num(); }
	double BurntShare() const { return Order.IsEmpty() ? 0 : double(Next) / Order.Num(); }
	bool IsReady() const { return bReady; }

private:
	struct FTongue { FVector At; float Begins, Life, High, Wide, Seed, Rank; };
	struct FStep { float T; int32 Cell; bool operator<(const FStep& Other) const { return T < Other.T; } };

	bool Settle(const FSimWorldState& State);  // ateşin verildiği yer bulundu mu
	void Ask(const FSimWorldState& State, int32 Cell);
	void Spread(const FSimWorldState& State, double Seconds);
	void Finish();
	void Upload(bool bWide);
	double Fuel(const FIntPoint& Cover) const;
	double Arrival(const FVector2D& At) const;  // m, haritanın ortasına göre

	TUniquePtr<FSimFieldLook> Look;
	TSharedPtr<FSimFieldMap> Map = MakeShared<FSimFieldMap>();
	TArray<FVector2f> Slopes;
	TArray<float> Patch, Speeds, Shares;  // hattın girintisi; yerel hızı, m/s; yakıtın payı
	TArray<FStep> Open;
	TArray<int32> Order;                  // yanan yerler, sırasıyla
	int32 Next = 0;
	TArray<FTongue> Lit;
	FBox2D Burnt{EForceInit::ForceInit};  // m
	FBox Fresh{EForceInit::ForceInit};    // bitkisi henüz silinmemiş yer, cm

	uint32 Id = 0;
	double Began = 0, Duration = 600, Reach = 150, Line = 40, Head = 0.6, Back = 0.05, Seed = 0.5;
	double Asked = -10, Sent = -10, Swept = 0;
	simcore::Vec3 Core;                   // çekirdekteki yeri
	double Latitude = 0, Longitude = 0;
	FTransform Frame;                     // x kuzey, y doğu
	FVector At = FVector::ZeroVector;
	FVector2D Wind = FVector2D(1, 0), Way = FVector2D(1, 0);  // m/s; birim
	FIntPoint Own = FIntPoint(-1, -1);    // ateşin verildiği yerin örtüsü ve ekini
	int32 Month = 8;
	bool bPlaced = false, bReady = false, bGlobe = false;
	TStrongObjectPtr<UTexture2D> ArriveMap, WideMap;
	TWeakObjectPtr<UDecalComponent> Mark;
	UMaterialInstanceDynamic* Paint = nullptr;
	mutable FRandomStream Random;
};

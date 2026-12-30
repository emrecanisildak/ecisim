// Akan trafik: kamera cevresinde serit agi (MapServer/data/tr/traffic/13/<x>-<y>.bin, Tools/build_traffic.py) uzerinde
// IDM arac takibi + kavsak onceligi / isik fazi ile hareket eden gorsel araclar. Mesh basina tek ISM (Nanite), arac basina
// ozel veri: 0 renk tohumu, 1 isik (0 kapali, 1 acik, 2 fren). Fizik ve ag yok; TRSim varliklari ve yerdeki kamera engeldir.
// Konsol: tr.traffic <0..3> (yogunluk carpani), tr.traffic.dump. Komut satiri -TRTraffic=<carpan> (0 kapali).
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "TRTraffic.generated.h"

class UInstancedStaticMeshComponent;

UCLASS()
class AISIM_API UTRTrafficSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void Deinitialize() override;

	/** Farı yanan yakın araçlar: farın yeri ve baktığı yön (Unreal). */
	const TArray<FTransform>& Headlights() const { return Beams; }

	/** Isı kamerası için: çizilen araçların yeri (iki aksın ortası, x ileri), boyu, dingil açıklığı, yarı genişliği (m) ve hızı (m/s). */
	struct FHeatCar { FTransform Place; float Length = 4, Base = 2.6f, Half = 0.9f, Speed = 0; };
	const TArray<FHeatCar>& HeatCars() const { return Warm; }
	/** Araçlar özel derinliğe bu numarayla çizilir ve HeatCars dolar; 0 kapatır. */
	void MarkForSensor(uint8 Stencil);

	/** Senaryonun hizi: 0 durur, 2 iki kat. Trafik ayni saatle akmazsa kol, kendinden yavas kalan araclarin icinden gecer. */
	void SetRate(double InRate) { Rate = InRate; }

	/** Arac filosu (TRTrafficFleet.inl): sira = nokta dosyasi tur kodu. Park eden araclar (AISimGroundCover) da kullanir. */
	static TArray<FString> FleetNames();
	static FString FleetMeshPath(const FString& Name);
	static FString FleetGlassPath(const FString& Name);

private:
	struct FLane
	{
		uint64 Node = 0;
		uint8 Rank = 0, Flags = 0, Head = 0;
		float Speed = 10.f, Len = 0.f;
		TArray<FVector> P;                          // ECEF (m)
		TArray<float> S;
		TArray<TPair<uint64, uint8>> Succ;
		FIntPoint Tile;
	};
	/** Serit sonundan sonraki seridin basina kubik gecis egrisi. */
	struct FLink
	{
		FVector A, B, C, D;
		float Len = 0.f;
		float TurnDeg = 0.f;
		FVector At(float T) const;
	};
	struct FCar
	{
		uint64 Lane = 0, Next = 0;
		FLink Link;
		bool bActive = false, bOnLink = false;
		float S = 0.f, V = 0.f, A = 0.f, Factor = 1.f, Wait = 0.f, Seed = 0.f, Light = -1.f, Roll = 0.f;
		bool bHold = false;                           // kol kavsaktan geciyor: cizgide bekler
		float Merge = -1.f;                           // kol gecene kadar yolunun kac metre ilerisinde bekleyecek; -1: beklemez
		float Push = 0.f;                             // arkadan gelen kol aracinin hizi; 0: yok
		FVector Front, Rear, PrevFront, PrevRear;     // aks noktalari, ECEF
		FVector Shift = FVector::ZeroVector;          // seridinden ne kadar kenara cekildi (m)
	};
	struct FBody { TObjectPtr<UInstancedStaticMeshComponent> Comp, Glass; float Len, Base, Front, Wheel, Half = 0.95f; int32 First, Num; };   // Half: yarim genislik
	int32 PlateIl = 34;                          // bulunulan il (plaka kodu)

	bool Setup();
	void LoadTiles(const FVector& Ecef, double Lon, double Lat);
	void Parse(const FIntPoint& Tile, const TArray<uint8>& B);
	void Populate(const FVector& Cam, const FVector& View, float Dt);
	void Drive(float Dt);
	/** Kolun onundeki araclar yol acar (Push), kavsaklari kola acilir. */
	void MakeWay(float Dt);
	/** Kola degecek araci seridinden bos yana ceker, kol gecince geri getirir. true: donus yolunu kol kesiyor, cekildigi yerde bekler. */
	bool StepAside(int32 Idx, float Dt);
	/** Yoldaki araclar, gecen yayalar ve kamera; yeni konan aracin yerindeki trafigi kaldirir. */
	void FindObstacles(const FVector& Cam);
	/** Kolla ayni yone giden serite katilan arac: bir kol araciyla ayni anda ayni yerde olacaksa yolun kac metre ilerisinde durmali; -1: girebilir. S: seritteki yeri, gecis egrisinde eksi. */
	float MergeStop(int32 Idx, const FLane& L, float S) const;
	/** Aracin izleyecegi yolda, seridin basindan At metre ilerideki nokta. */
	bool PathAt(const FCar& C, const FLane& L, float At, FVector& Out) const;
	bool IsTaken(const FVector& Front, const FVector& Rear, const FVector& Up, int32 First, double Margin) const;
	void PickNext(FCar& C, const FLane& L);
	bool MakeLink(const FLane& L, uint64 NextId, FLink& Out) const;
	bool Blocked(int32 Idx, const FCar& C, const FLane& L, float ToEnd) const;
	bool RedLight(const FLane& L) const;
	FVector PointAt(const FLane& L, float S) const;
	FVector PathPoint(const FCar& C) const;
	int32 BodyOf(int32 Car) const { return CarBody[Car]; }
	void Draw(const FVector& Cam);
	void Clear();

	TMap<uint64, FLane> Lanes;
	TArray<uint64> LaneIds;
	TMap<FIntPoint, int32> Tiles;                    // 0 bekliyor, 1 yuklu, -1 yok
	TMap<uint64, TArray<int32>> OnLane;              // serit -> araclar (S artan; gecis egrisindekiler S < 0)
	TMap<uint64, TArray<int32>> AtNode;              // dugum -> yaklasan / gecen araclar
	TMap<FIntVector, float> Axis;                    // kavsak kumesi (150 m) -> ana yol ekseni (derece)
	TArray<FCar> Cars;
	TArray<int32> CarBody;
	TArray<FBody> Bodies;
	UPROPERTY() TObjectPtr<AActor> Holder;
	UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Comps;
	TWeakObjectPtr<AActor> Geo;
	FRandomStream Rng{20261222};
	double Clock = 0.0, NextPopulate = 0.0, Rate = 1.0;
	float Step = 0.f;                             // bu karede trafigin ilerleyecegi sure (s)
	int32 Active = 0, Target = 0;
	struct FKnown { FBox Box = FBox(ForceInit); FVector Last = FVector::ZeroVector, Vel = FVector::ZeroVector, Dir = FVector::ZeroVector; double Turn = 0.0; int32 Parts = 0; };
	TMap<TWeakObjectPtr<AActor>, FKnown> Known;
	TArray<FVector4> Obstacles;        // ECEF m; W: engelin yari genisligi + yandan gecis payi
	TArray<FVector> Speeds;            // engellerle ayni sirada: hizlari, ECEF m/s
	/** Yoldaki kol araci: trafik ona yol verir. */
	struct FMover
	{
		FVector At, Dir, Side;         // Side: donmekte oldugu yan
		float V, Half, Wide, Bend;     // Bend: yolunun egriligi, 1/m
		/** Noktanin aracin gidecegi yola gore yeri: yol boyunca ileri, yoldan yana (m). */
		FVector2D See(const FVector& P, const FVector& Up) const;
	};
	TArray<FMover> Movers;
	TArray<FMover> Halted;             // gelip durmus kol araclari: kenara cekilen arac onlarin icine geri kaymaz
	bool bTried = false, bFirstFill = true, bHidden = false;
	float Night = 0.f, DriveMs = 0.f;
	TArray<FTransform> Beams;
	TArray<FHeatCar> Warm;
	uint8 Marked = 0;
	FVector AnchorEcef = FVector::ZeroVector;
};

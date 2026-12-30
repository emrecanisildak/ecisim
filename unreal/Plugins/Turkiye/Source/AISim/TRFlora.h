// Kameranın çevresindeki otlar, çalılar, taşlar ve ekinler. Ne nereye konacağını Data/bitki.json söyler; tarlaların ekinini ve
// sıra yönünü tr/ekin karoları (sim-host/tools/ekin.py), bozkırın sıklığını aynı karonun alt yarısı verir.
// Yerleşim işçi parçacıklarında hesaplanır ve belirlidir: aynı yerde her zaman aynı bitki çıkar. Oyun parçacığı yalnızca
// hazır örnekleri havuz bileşenlerine ekler. Eski yakın örtü katmanları (AISimGroundCover: Cim, KuruOt, Cakil...) kapanır.
// Konsol: tr.flora 0|1, tr.flora.density <x>, tr.flora.radius <x>. Komut satırı: -TRFlora=0
#pragma once

#include "CoreMinimal.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Containers/Queue.h"
#include "Subsystems/WorldSubsystem.h"
#include "TRFlora.generated.h"

/** Bir bölgenin yerleşime giren rasterleri; işçi parçacıkları yalnızca okur. */
struct FTRFloraTile
{
	TArray<uint8> Cover, Mask, Crop, Road, Surface;  // 1024², 1024², 1024x2048, 4096² bit, 129² RGBA; olmayan boş kalır
	std::atomic<int32> Waiting{0};
};

/** Çarpışması olan kaya. Turn ve Scale modelin ekseninden x doğu, y güney, z yukarı eksenine; tabanı zemindedir. */
struct FTRSolid
{
	double Longitude = 0, Latitude = 0;
	FQuat Turn = FQuat::Identity;
	FVector Scale = FVector::OneVector;
	int32 Shape = 0;
};

/** Kaya modelinin üst yüzü, m: eşit aralıklı düğümlerde yükseklik; boş düğüm sonlu değildir (Data/kaya.json). */
struct FTRSolidShape
{
	FString Name;
	double X0 = 0, Y0 = 0, StepX = 0, StepY = 0;
	int32 Rows = 0, Columns = 0;
	TArray<float> Top;
	double Reach = 0, Height = 0;  // m; ortasından en uzak dolu düğüme, en yüksek nokta
};

struct FTRFloraLayer
{
	FString Name;
	TArray<TObjectPtr<UStaticMesh>> Meshes;
	double Density = 1;                    // m² başına
	double Inner = 0, Radius = 50, Cell = 16;  // m; Inner: bu uzaklıktan yakında çizilmez (uzak halka)
	double MinScale = 0.8, MaxScale = 1.2;
	double MaxSlope = 40, MinSlope = 0;    // derece
	TArray<int32> Classes;                 // WorldCover; boşsa hepsi
	TArray<int32> Crops;                   // ekin türleri; doluysa bitki yalnızca o tarlalarda, sıra yönünde ve ızgarada durur
	int32 FromMonth = 1, ToMonth = 12;
	double Grid = 0, GridAcross = 0;       // m; ekin yamasının sıra boyunca ve sıraya dik adımı
	double Lush = 0;                       // -1..1: sıklık rasterine bağlılık (1 sık yerde, -1 çıplak yerde)
	double Clump = 0, ClumpSize = 8;       // 0..1 öbeklenme, öbek boyu m
	double ClumpAt = 0.5;                  // öbek eşiği: büyüdükçe öbekler küçülür ve seyrelir
	double Skew = 1;                       // boy dağılımı: 1 düz, büyüdükçe çoğu küçük, azı büyük
	double Stray = 0;                      // tarla ızgarasında yerinden sapma, m
	double Hollow = 0, HollowDepth = 1;    // dere yatağı: çevresinden (m ötesinden) şu kadar alçak yer
	double Band = 0, BandShare = 1;        // kaya kuşağı: kotta kaç metrede bir, ne kadarı dolu; parça eş yükselti eğrisine yatar
	double Verge = 0;                      // > 0: yalnızca tarla sınırında ve yol kenarında, m
	double Tint = 0.1;                     // renk değişimi
	FLinearColor Color = FLinearColor::White;
	bool bSolid = false;                   // çarpışır; yola taşmaz
	bool bBurns = false;                   // kuru ot ve anız: üstünden geçen yangın siler
	TArray<int32> Shapes;                  // bSolid: model sırasıyla biçimi
	TArray<double> Reach;                  // bSolid: modelin yarıçapı, m
	bool bShadow = false;
	bool bSeason = false;                  // rengi ilkbaharda yeşile döner
	bool bAirfield = false;                // havaalanının biçilmiş otunda da çıkar
	double Wind = 45;                      // m; bu uzaklığa kadar sallanır
};

UCLASS()
class AISIM_API UTRFloraComponent : public UInstancedStaticMeshComponent
{
	GENERATED_BODY()
public:
	/** Sabit sınır: örnek eklendikçe bütün örneklerin sınırı yeniden hesaplanmasın; Nanite her örneği kendi kırpar. */
	virtual FBoxSphereBounds CalcBounds(const FTransform&) const override
	{
		return FBoxSphereBounds(FBox(FVector(-6.0e6, -6.0e6, -1.0e6), FVector(6.0e6, 6.0e6, 1.0e6)));
	}
};

UCLASS()
class AISIM_API UTRFloraSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickableWhenPaused() const override { return true; }

	/** true: yakın örtüyü bu sistem çiziyor; AISimGroundCover eski ot ve taş katmanlarını kurmaz. */
	static bool IsActive();

	/** Bölgenin ortası. Yerleşim buradan kurulur: kamera ve merkez kayması kayaların yerini değiştirmez. */
	void SetAnchor(double Longitude, double Latitude);
	/** Bu yerlerin (boylam, enlem) çevresindeki çarpışan kayaları arka planda hazırlar, kamerayla ilgisi yoktur.
	 *  Yeni biten her hücrenin kayaları bir kez verilir. Hepsinin Near metre çevresi verilmişse true döner. */
	bool CollectSolids(TConstArrayView<FVector2D> Places, double Near, double Radius, TArray<FTRSolid>& Out);
	const TArray<FTRSolidShape>& GetSolidShapes() const { return Shapes; }
	/** Bu çemberin içinde bitki durmaz (patlama yeri); kenarı düzensizdir. Radius (m) 0 ise bütün çemberler kalkar, bitkiler geri gelir. */
	void Bare(double Longitude, double Latitude, double Radius);
	/** Yanan yer: Gone'ın yandı dediği noktalardaki kuru bitkiler silinir, sonradan yerleşecekler de. Area: bu çağrıda taranacak yer, sahnenin ekseninde, cm. */
	void Burn(uint32 Fire, const FBox& Area, TFunction<bool(const FVector&)> Gone);
	/** WorldCover sınıfı ve ekin türü (0: tarla değil); karosu yüklü değilse -1. */
	FIntPoint CoverAt(double Longitude, double Latitude) const;

private:
	struct FBatch  // model başına örnekler ve üçer sayılık renk çarpanları
	{
		TArray<TArray<FTransform>> ByMesh;
		TArray<TArray<float>> Data;
	};
	using FTiles = TMap<FIntPoint, TSharedPtr<FTRFloraTile, ESPMode::ThreadSafe>>;
	struct FCell
	{
		TArray<TPair<int32, TArray<FPrimitiveInstanceId>>> Placed;  // havuz sırası, örnekler
		bool bReady = false;
		int32 Tier = 0;
	};
	struct FFrame  // bir hücre kümesinin yerel düzlemi; işçi parçacığı yerküreye dokunmaz
	{
		FVector Ecef, East, North, Up;
		FVector Origin, UeEast, UeNorth, UeUp;
	};

	bool LoadConfig();
	bool TilesFor(const FFrame& In, double Side, const FIntPoint& Cell, FTiles& From, FTiles& Out);  // false: karolar yolda
	bool LoadShapes();
	void MoveFrame(double Longitude, double Latitude);
	void Clear();
	int32 Request(int32 LayerIndex, const FVector2D& At, double Agl, int32 Room);
	void Place();
	struct FBare { FVector Ecef; double Radius; };
	bool IsBare(const FVector& At) const;  // sahnenin ekseninde, cm
	bool IsBurnt(const FVector& At) const;
	void Sweep(int32 Layer, const FBox2D& Area, TFunctionRef<bool(const FVector&)> Gone);  // Area: çerçevenin doğusu ve kuzeyi, m
	UTRFloraComponent* Pool(int32 LayerIndex, int32 MeshIndex);
	static void Scatter(const FTRFloraLayer& Layer, int32 LayerIndex, const FIntPoint& Cell, const FFrame& Frame, const FTiles& Tiles, double Density, int32 Month, FBatch& Out);

	TArray<FTRFloraLayer> Layers;
	TArray<TMap<FIntPoint, FCell>> Cells;  // katman başına
	TArray<FBare> Bares;
	TArray<TPair<uint32, TFunction<bool(const FVector&)>>> Burnt;  // yangının numarası
	FTiles Tiles;
	struct FDone { int32 Layer = 0, Version = 0; FIntPoint Cell; FBatch Batch; };
	TSharedPtr<TQueue<FDone, EQueueMode::Mpsc>, ESPMode::ThreadSafe> Done;
	TArray<FDone> Ready;
	FFrame Frame;
	TArray<double> Season;  // aya göre bozkırın yeşilliği, 0..1
	bool bFrame = false, bAnchor = false, bHome = false;
	FVector2D Anchor;             // boylam, enlem
	FFrame Home;                  // Anchor'daki çerçeve; sahne ekseni yerine doğu, güney, yukarı
	FTiles SolidTiles;
	TArray<FTRSolidShape> Shapes;
	TMap<FIntVector, bool> SolidCells;  // katman, hücre: istenenler; verilmişse true
	using FSolidQueue = TQueue<TPair<FIntVector, TArray<FTRSolid>>, EQueueMode::Mpsc>;
	TSharedPtr<FSolidQueue, ESPMode::ThreadSafe> SolidDone;
	int32 SolidRunning = 0;
	int32 Version = 0, Running = 0, Month = 6;
	double AppliedDensity = -1, AppliedRadius = -1, NextLog = 0;
	int32 Instances = 0;
	FString Root;  // .../tr/

	UPROPERTY() TObjectPtr<AActor> Holder;
	UPROPERTY() TObjectPtr<AActor> Georeference;
	UPROPERTY() TArray<TObjectPtr<UTRFloraComponent>> Pools;
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Meshes;
	TMap<uint64, int32> PoolIndex;
};

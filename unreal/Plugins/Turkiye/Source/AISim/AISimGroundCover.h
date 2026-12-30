// Kameranin cevresinde fotogercekci zemin ortusu ve bitki (Nanite/HISM): cim, cali, kaya, agac.
//
// Veri: tr/cover10/12/<x>-<y>.png (ESA WorldCover 10 m, 1024x1024), yedek tr/cover/12 (256x256).
// Yukseklik ve egim, Cesium arazisine (fizik mesh'i acik) asagi isin atarak
// bulunur; boylece ornekler gorunen yuzeye tam oturur. Yerlesim deterministiktir (hucre + katman + sira
// ozeti) -> ayni yerde her zaman ayni ot/tas.
//
// Hucreler (CellSizeM) capa ENU izgarasinda (AISimOcean ile ayni yontem); her hucre + mesh icin bir
// HISM bileseni. Kamera uzaklasinca hucre bilesenleri silinir. Katmanlar (CoverLayers) editorde ya da
// Tools/setup_ground_cover.py ile Fab/Megascans mesh'lerine baglanir.

#pragma once

#include "CoreMinimal.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "GameFramework/Actor.h"
#include "AISimGroundCover.generated.h"

class UHierarchicalInstancedStaticMeshComponent;
class UStaticMesh;
class USkeletalMesh;
class UTransformProviderData;
class UInstancedSkinnedMeshComponent;

USTRUCT(BlueprintType)
struct FAISimCoverLayer
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FString Name;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) TArray<TObjectPtr<UStaticMesh>> Meshes;
	/** Megaplant (UE 5.7+ PVE) agaclari iskeletli Nanite mesh'tir -> UInstancedSkinnedMeshComponent. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) TArray<TObjectPtr<USkeletalMesh>> SkinnedMeshes;
	/** Iskeletli ornekler icin ruzgar/animasyon saglayici (bos = dinlenme pozu). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) TObjectPtr<UTransformProviderData> TransformProvider;
	/** 100 m2 basina ornek (sinif agirligi 1 iken). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float Density = 20.f;
	/** WorldCover sinifina gore agirlik: X cim/bakimli, Y bozkir/tarla, Z toprak/ciplak, W agac ortusu. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FVector4 ClassWeights = FVector4(1, 1, 0.2, 0.3);
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float MinScale = 0.8f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float MaxScale = 1.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float RadiusM = 120.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bAlignToSlope = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float MaxSlopeDeg = 35.f;
	/** Egim bu dereceden buyukse yogunluk artar (kaya katmanlari icin). 0 = kapali. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float PreferSlopeAboveDeg = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bCastShadow = true;
	/** Bos degilse yalniz bu WorldCover siniflarinda ornek konur (orn. kent agaci yalniz 50). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) TArray<int32> OnlyClasses;
	/** Bolge kutulari (bati, guney, dogu, kuzey derece). Bos = her yer. bInvertBoxes: kutularin DISINDA. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) TArray<FVector4> LonLatBoxes;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bInvertBoxes = false;
	/** Kot araligi (m, elipsoit). X >= Y ise kapali. Orn. Karadeniz'de ladin/goknar 1100 m ustu. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FVector2D ElevRangeM = FVector2D(0, 0);
	/** Bitki izin maskesine (yol, gorunen sert zemin, bina tabani) uyma gucu: 1 = tam, 0 = yok say. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float MaskAvoid = 1.f;
	/** > 0: agaclar gercek kanopi yuksekligine (Meta/WRI CHMv2, build_canopy.py) gore konur: noktadaki yukseklik
	 *  bu degerin altindaysa ornek konmaz; sinif agirligi yok sayilir (OnlyClasses gecerli). 0 = kapali. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float CanopyMinM = 0.f;
	/** Kanopi ust siniri (m); ustunde ornek konmaz (orn. cali katmani 1-4 m). 0 = sinirsiz. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float CanopyMaxM = 0.f;
	/** Olcek = kanopi yuksekligi / CanopyRefM (MinScale..MaxScale'e kelepce). 0 = rastgele olcek. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float CanopyRefM = 0.f;
	/** ROADMAP M3b: isinsiz yerlesim. Yukseklik/egim taban z12 yuzey izgarasindan (SurfaceUrl, build_surface.py; taban
	 *  arazisinin ayni ucgenleri). Bina/yol atlama (SkipActorLabels) yapilmaz -> yalniz kirsal orman katmanlari icin.
	 *  Yuzey karosu yoksa isin yoluna duser. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bSurfacePlacement = false;
	/** GR12: bos degilse ornekler rastgele degil nokta dosyalarindan (build_street_trees.py, <PointsUrl><x>-<y>.bin, z13):
	 *  konum, zemin kotu, tur ve boy veriden. Sinif/maske/kanopi/egim/kot suzgecleri yok sayilir (kutular gecerli).
	 *  Olcek = agac boyu / mesh yuksekligi (MinScale..MaxScale'e kelepce). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FString PointsUrl;
	/** Nokta tur kodlari (build_street_trees.SPECIES_CODE: 0 cinar, 1 ihlamur, 2 akasya, 3 kavak, 4 karacam, 5 sedir,
	 *  6 sogut). Bos = hepsi. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) TArray<int32> PointSpecies;
	/** Nokta agaclarinda yatay olcek carpani (kavak gibi dar taclar icin < 1). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float PointWidthScale = 1.f;
	/** Noktalar yonlu nesne (park etmis arac, build_parked_cars.py): kayittaki 9. bayt yon (0..255 = 0..360, kuzeyden saat
	 *  yonu), "boy" alani int16 boyuna egim (0.01 derece). Olcek 1, mesh +X ileri, zemin kotu aynen; ornek ozel verisi 0 =
	 *  renk tohumu (0..1), materyal bununla boya secer. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bPointOriented = false;
};

/** Q1: statik ortu havuz bileseni (katman + mesh basina tek). Sabit genis sinir: ornek ekleme/silmede butun ornekler
 *  uzerinden sinir hesabi yok (iskeletli havuz M3c ile ayni); kirpma Nanite ile ornek basina GPU'da. Kok kaydirma
 *  dunya kokunu kameraya tasir -> sinir hep kamerayi icerir. */
UCLASS()
class AISIM_API UAISimCoverISM : public UInstancedStaticMeshComponent
{
	GENERATED_BODY()
public:
	virtual FBoxSphereBounds CalcBounds(const FTransform& LocalToWorld) const override
	{
		return FBoxSphereBounds(FBox(FVector(-6.0e6, -6.0e6, -1.0e6), FVector(6.0e6, 6.0e6, 1.0e6)));
	}
};

UCLASS()
class AISIM_API AAISimGroundCover : public AActor
{
	GENERATED_BODY()

public:
	AAISimGroundCover();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ground Cover") TArray<FAISimCoverLayer> CoverLayers;
	/** Butun katmanlarda ornek konmayan kutular (bati, guney, dogu, kuzey derece): ayri simge katmanlarin ustu.
	 *  Varsayilan: Pamukkale travertenleri (Tools/build_travertine.py maske siniri). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ground Cover")
	TArray<FVector4> ExcludeLonLatBoxes = {FVector4(29.1165, 37.9180, 29.1285, 37.9295)};

	UPROPERTY(EditAnywhere, Category = "Ground Cover") FString CoverUrl = TEXT("http://127.0.0.1:8080/tr/cover/12/");
	UPROPERTY(EditAnywhere, Category = "Ground Cover") float CellSizeM = 48.f;
	/** Bitki izin maskesi (build_veg_mask.py): z12 1024x1024 gri, 255 serbest. Karo yoksa izin 1. Bos = kapali. */
	UPROPERTY(EditAnywhere, Category = "Ground Cover") FString MaskUrl = TEXT("http://127.0.0.1:8080/tr/vegmask/12/");
	/** Kanopi yuksekligi (build_canopy.py): z12 1024x1024 gri, deger = metre. Karo yoksa 0 (agac yok). */
	UPROPERTY(EditAnywhere, Category = "Ground Cover") FString CanopyUrl = TEXT("http://127.0.0.1:8080/tr/canopy/12/");
	/** Taban z12 yuzey izgarasi (build_surface.py): 129x129 Terrarium RGB. bSurfacePlacement katmanlari icin. */
	UPROPERTY(EditAnywhere, Category = "Ground Cover") FString SurfaceUrl = TEXT("http://127.0.0.1:8080/tr/surface/12/");
	/** Isin bu aktorlerin (etiket iceren) yuzeylerine carparsa ornek konmaz (pist, bina, yol). */
	UPROPERTY(EditAnywhere, Category = "Ground Cover") TArray<FString> SkipActorLabels = {TEXT("Airports"), TEXT("Buildings"), TEXT("Roads"), TEXT("Streets"), TEXT("Prefabs"), TEXT("Landmarks"), TEXT("Water"), TEXT("Hero"), TEXT("Furniture")};
	/** Kare basina en fazla yeni hucre (takilma olmasin). */
	UPROPERTY(EditAnywhere, Category = "Ground Cover") int32 CellsPerFrame = 6;
	/** Kare basina hucre kurma suresi siniri (ms; en az bir hucre kurulur). c28: karolar hizli yuklenip hep "oturmus"
	 *  gorundugu icin ortu her karede 6 hucre kuruyordu (ucusta oyun is parcacigi ~14 ms + ~6 ms bilesen guncellemesi). */
	UPROPERTY(EditAnywhere, Category = "Ground Cover") float BuildBudgetMs = 2.5f;
	UPROPERTY(EditAnywhere, Category = "Ground Cover") bool bEnabled = true;
	/** Cesium karolari yuklenirken (LoadProgress < 99) en fazla bu kadar saniye bekle: kaba LOD yuzeyine
	 *  oturtulan ornekler ince LOD gelince havada/gomulu kalir. */
	UPROPERTY(EditAnywhere, Category = "Ground Cover") float MaxWaitForTilesSeconds = 6.f;
	/** > 0: kamera yerden bu yukseklikten (m) yuksekse hucre kurulmaz. 0 = max(2500, 2 x en buyuk yaricap). */
	UPROPERTY(EditAnywhere, Category = "Ground Cover") float MaxAglM = 0.f;
	/** GR12: bu tileset katmaninin (URL klasoru, orn. "streettrees") kit agaclari, nokta katmanlarinin kurulmus yaricapi
	 *  icinde gizlenir (ornek olcegi ~0): yakinda ayni agac iki kez cizilmez, uzakta kit agaci kalir. Bos = kapali. */
	UPROPERTY(EditAnywhere, Category = "Ground Cover") FString HideTilesetLayer;

	UFUNCTION(BlueprintCallable, Category = "Ground Cover") void ClearAll();
	/** tr.cover.radius/density/skinned/shadows degistiyse (kalite profili) hucreleri ve havuzu bosaltir. true: bosaltildi. */
	bool ApplyQualityChange();
	UFUNCTION(BlueprintCallable, Category = "Ground Cover") int32 GetInstanceCount() const { return InstanceCount; }

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual bool ShouldTickIfViewportsOnly() const override { return true; }

private:
	struct FCell
	{
		TArray<TObjectPtr<UPrimitiveComponent>> Components;
		/** Iskeletli ornekler havuz bilesenlerinde (SkinPool); hucre yalniz kimliklerini tutar. */
		struct FSkinned { TWeakObjectPtr<UInstancedSkinnedMeshComponent> Comp; TArray<FPrimitiveInstanceId> Ids; };
		TArray<FSkinned> Skinned;
		/** Q1: statik ornekler havuz bilesenlerinde (StaticPool, tr.cover.pool 1). */
		struct FStatic { TWeakObjectPtr<UInstancedStaticMeshComponent> Comp; TArray<FPrimitiveInstanceId> Ids; };
		TArray<FStatic> Statics;
		int32 Instances = 0;
		/** Karolar yuklenmeden (kaba LOD) kuruldu: yukleme bitince yeniden kurulur (havada/gomulu kalmasin). */
		bool bProvisional = false;
	};

	/** Data/cevre.json: sokak eşyasının yeni modelleri, yol levhaları ve havalimanı donanımı. */
	void AddScenery();
	AActor* FindGeoreference();
	FVector GeoCall(const TCHAR* Function, const FVector& In) const;
	bool CoverAt(double Lon, double Lat, uint8& OutClass);
	struct FRaster
	{
		TMap<FIntPoint, TArray<uint8>> Tiles;
		TSet<FIntPoint> Pending;
		TSet<FIntPoint> Missing;
	};
	FRaster* RasterFor(uint8 Kind);
	void RequestTile(int32 X, int32 Y, uint8 Kind = 0, bool bFallback = false);    // 0 sinif, 1 maske, 2 kanopi, 3 yuzey, 4 tarla yolu
	/** 1: tamam, 0: karo yolda, -1: karo yok. Yukseklik (m, elipsoit; taban ile ayni) ve egim (derece). */
	int32 SurfaceAt(double Lon, double Lat, double& OutH, double& OutSlopeDeg);
	double LastGroundM = 0.0;     // kamera altindaki yer kotu (yuzey izgarasi), yerden yukseklik esigi icin
	/** false: karo henuz gelmedi. Karo yoksa (404) OutValue = Default. Deger 0..255. */
	bool RasterAt(uint8 Kind, double Lon, double Lat, float Default, float& OutValue, float* Verge = nullptr);
	/** Bitki izni 0..1. GR13 kodlamasi (build_veg_mask.py): ham < 0.05 = tasit yolu (bOutRoad), digerleri ROAD_FLOOR'dan
	 *  geri olceklenir. Karo yoksa izin 1. */
	bool MaskAt(double Lon, double Lat, float& OutAllow, bool* bOutRoad = nullptr, float* Verge = nullptr);
	bool BuildCell(const FIntPoint& Cell);
	UHierarchicalInstancedStaticMeshComponent* MakeComponent(UStaticMesh* Mesh, const FAISimCoverLayer& Layer);
	void SetupStatic(UInstancedStaticMeshComponent* C, UStaticMesh* Mesh, const FAISimCoverLayer& Layer);
	UInstancedSkinnedMeshComponent* MakeSkinned(USkeletalMesh* Mesh, const FAISimCoverLayer& Layer);
	/** ROADMAP M3: (katman, mesh) basina tek kalici iskeletli bilesen. Hucre basina yeni bilesen sahne proxy'si
	 *  kurdugu icin (Nanite iskeletli AddPrimitive 5-10 ms) oyun is parcacigina 11-19 ms ekliyordu. */
	UInstancedSkinnedMeshComponent* PooledSkinned(int32 LayerIdx, int32 MeshIdx);
	/** Q1: hucre basina HISM (ortu ~500 bilesen, render is parcacigi ~1.2 ms) yerine (katman, mesh) basina tek bilesen. */
	UInstancedStaticMeshComponent* PooledStatic(int32 LayerIdx, int32 MeshIdx);
	TMap<uint64, TObjectPtr<UInstancedStaticMeshComponent>> StaticPool;
	void ReleaseCell(FCell& Cell);
	TMap<uint64, TObjectPtr<UInstancedSkinnedMeshComponent>> SkinPool;
	FVector4f AppliedQuality = FVector4f(-1.f, -1.f, -1.f, -1.f);   // (yaricap, yogunluk, iskeletli, golge) son kurulum
	float AppliedCellScale = 1.f;
	/** Calisma anindaki hucre boyu = CellSizeM x tr.cover.cellscale (ApplyQualityChange). */
	double CellM = 48.0;

	UPROPERTY(Transient) TObjectPtr<AActor> Georeference;
	FVector AnchorEcef = FVector::ZeroVector;
	FVector AnchorE = FVector::ZeroVector, AnchorN = FVector::ZeroVector;
	bool bHasAnchor = false;
	TMap<FIntPoint, FCell> Cells;
	TMap<FIntPoint, TArray<uint8>> Tiles;          // z12 karosu -> 1024 veya 256 kare sinif
	TSet<FIntPoint> Pending;
	TSet<FIntPoint> Missing;
	FRaster MaskR;                                 // z12 karosu -> 1024x1024 izin
	FRaster TrackR;                                // 4096x4096 bit, MSB once
	bool bVergeStrip = false;                       // son RasterAt(1): kaba maskede yol, ince maskede degil
	TSet<FIntPoint> RoadFine;                       // TrackR karosu roadmask'tan geldi (butun yollar, build_road_mask.py)
	FRaster CanopyR;
	FRaster SurfaceR;                              // z12 karosu -> 129x129 RGBA yukseklik (M3b)                               // z12 karosu -> 1024x1024 kanopi (m)
	int32 InstanceCount = 0;
	double LastBuildTime = 0.0;
	int32 LoggedCells = 0;
	TMap<FIntPoint, int32> Retries;
	/** Isin isabet aktoru -> atla mi (etiket ya da tileset Url klasoru SkipActorLabels'ta). Isabet basina FString yok. */
	TMap<TWeakObjectPtr<AActor>, bool> SkipCache;
	bool ShouldSkipActor(AActor* A);
	double LastTilesetScan = -100.0;
	TArray<TWeakObjectPtr<AActor>> Tilesets;
	bool TilesSettled();
	bool TilesSettledRaw();
	double SettledSince = -1.0;

	// GR12: nokta katmanlari (sokak agaclari)
	struct FPointTile
	{
		TArray<FVector2D> LonLat;
		TArray<float> Ground, Height;                   // m
		TArray<uint8> Species, Dir;
		TArray<FVector> Ecef;                           // h = 0: hucre kovasi
		TMap<FIntPoint, TArray<int32>> Buckets;         // hucre -> nokta (capa surumune gore)
		int32 BucketVersion = -1;
	};
	TMap<FString, FPointTile> PointTiles;               // dosya Url'si -> nokta karosu
	TSet<FString> PointPending, PointMissing;
	int32 AnchorVersion = 0;
	/** 1 hazir (Out dolu), 0 yolda, -1 karo yok. */
	int32 PointTileFor(const FString& Url, int32 X, int32 Y, FPointTile*& Out);
	/** Hucreyi kapsayan z13 karolari (en fazla 2x2). */
	void CellPointTiles(const FIntPoint& Cell, FIntPoint& Min, FIntPoint& Max) const;
	/** Hucredeki noktalardan ornek donusumleri (mesh sirasina gore). Donus: konan ornek sayisi. */
	int32 GatherPoints(const FIntPoint& Cell, int32 LayerIdx, int32 NumStatic, int32 NumMeshes, FVector& CellUp,
	                   TMap<int32, TArray<FTransform>>& ByMesh, TMap<int32, TArray<float>>& Seeds);
	TMap<const UObject*, float> MeshTopCm;               // mesh (katmanlarda tutulur) -> pivottan tepe yuksekligi (cm)
	float MeshTop(const UObject* Mesh);

	/** Kit agaci gizleme (HideTilesetLayer). Yakin bilesenin ornek konumlari onbellekte (GetInstanceTransform matristen
	 *  donusum cozer: ilk surumde 24 bin ornek/kare oyun is parcacigina ~2 ms ekliyordu). */
	void UpdateKitHide(const FVector& Cam, double RadiusM);
	struct FKitComp
	{
		TArray<FVector> Local;                          // ornek konumlari (bilesen uzayi)
		TMap<int32, FTransform> Hidden;                 // gizlenen ornek -> ozgun (yerel) donusum
	};
	TMap<TWeakObjectPtr<class UInstancedStaticMeshComponent>, FKitComp> KitHidden;
	TWeakObjectPtr<AActor> HideTileset;
	double LastHideScan = -100.0;
	int32 KitHiddenCount = 0;
};

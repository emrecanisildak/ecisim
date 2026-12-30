// Deniz yuzeyi: kameraya bagli, halkali (yakinda sik, uzakta seyrek) okyanus mesh'i ve Gerstner dalgalari.
//
// Neden bu yol: Cesium dunyasi egri ve buyuk; sabit bir su duzlemi birkac on km'de deniz seviyesinden
// sapar. Aktor her karede kameranin altindaki deniz seviyesi noktasina (elipsoit yuksekligi SeaLevel)
// yerel Dogu-Guney-Yukari ekseniyle yerlesir; mesh koseleri dunya egriligi kadar asagi bukulur.
// Dalgalar materyalde (M_Ocean, Single Layer Water) ayni parametrelerle hesaplanir; GetWaveHeightAt
// ayni Gerstner toplamini CPU'da verir -> gemi kaldirma kuvveti ve alcak ucus icin goruntuyle ayni deniz.
//
// Dalga alani dunyaya sabittir: aktor kamerayla kayarken materyale PhaseOffset (m) gecilir; aktor
// ic halka araligina kenetlenir (kose yuzmesi olmaz). Deniz durumu: WindSpeed (m/s) ve WindFromDeg
// -> Pierson-Moskowitz tepe dalga boyu ve belirgin dalga yuksekligi -> 8 bilesen.
// Kara (Cesium arazisi) deniz seviyesinin ustunde oldugu icin yuzeyi zaten orter.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "AISimOceanFFT.h"
#include "Tasks/Task.h"
#include "AISimOcean.generated.h"

class UProceduralMeshComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;

UCLASS()
class AISIM_API AAISimOcean : public AActor
{
	GENERATED_BODY()

public:
	AAISimOcean();

	UPROPERTY(VisibleAnywhere, Category = "Ocean") TObjectPtr<UProceduralMeshComponent> Mesh;
	UPROPERTY(EditAnywhere, Category = "Ocean") TObjectPtr<UMaterialInterface> OceanMaterial;
	UPROPERTY(EditAnywhere, Category = "Ocean") float SeaLevelMeters = 0.f;
	UPROPERTY(EditAnywhere, Category = "Ocean") float RadiusMeters = 40000.f;
	UPROPERTY(EditAnywhere, Category = "Ocean") float InnerSpacingMeters = 2.f;
	UPROPERTY(EditAnywhere, Category = "Ocean") int32 Segments = 384;
	/** Ucgen sirasini ters cevir (yuzey ustten gorunmuyorsa). */
	UPROPERTY(EditAnywhere, Category = "Ocean") bool bFlipWinding = false;
	/** Kamera deniz seviyesinden bu yuksekligin ustundeyse (m) ve 200 km icinde deniz yoksa gizlenebilir. */
	UPROPERTY(EditAnywhere, Category = "Ocean") float HideAboveMeters = 25000.f;

	/** Deniz durumu: Beaufort 0-8 (kesirli olabilir). bUseBeaufort ise WindSpeed bundan turetilir. Tek kontrol noktasi:
	 *  bu aktor (editor ozellikleri), konsol `tr.sea <beaufort> [ruzgarin geldigi yon derece]`, komut satiri -TRSea=. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sea State", meta = (ClampMin = "0", ClampMax = "8")) float Beaufort = 4.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sea State") bool bUseBeaufort = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sea State") float WindSpeed = 7.f;       // m/s (U10)
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sea State") float WindFromDeg = 200.f;   // ruzgarin geldigi yon
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sea State") float FetchKm = 300.f;       // acik deniz mesafesi
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sea State") float Choppiness = 1.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sea State") float SwellHeightM = 0.f;    // olu deniz Hs (m)
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sea State") float SwellLengthM = 180.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sea State") float SwellFromDeg = 250.f;
	/** FFT guncelleme sikligi (Hz). Goruntu kareleri arasinda doku sabit kalir (30 Hz gozle ayirt edilmiyor). */
	/** Sig suda (kiyi) dalga cukurunun inebilecegi en az sinir (m). D5'ten beri taban gercek batimetride: sinir = max(bu,
	 *  yerel derinligin %70'i); acik denizde cukurlar sinirlanmaz. */
	UPROPERTY(EditAnywhere, Category = "Sea State") float TroughFloorM = 1.25f;
	UPROPERTY(EditAnywhere, Category = "Sea State") float SimRateHz = 30.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sea State") float SignificantWaveHeightM = 0.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sea State") float PeakWavelengthM = 0.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sea State") float LastSimMs = 0.f;

	/** Beaufort -> U10 (m/s), sinif ortasi (WMO). */
	UFUNCTION(BlueprintPure, Category = "Ocean") static float BeaufortToWind(float B);
	UFUNCTION(BlueprintCallable, Category = "Ocean") void SetSeaState(float InBeaufort, float InWindFromDeg);
	/** true: deniz durumu hava durumunu izler (tr.sea auto); false: elle (tr.sea <b>, -TRSea=). */
	UFUNCTION(BlueprintCallable, Category = "Ocean") void SetFollowWeather(bool bFollow);
	/** c15 deniz rasteri: z10 RGBA karolar (R derinlik log, G kiyi mesafesi, B kiyi sinifi, A deniz). {x} {y} karo. */
	UPROPERTY(EditAnywhere, Category = "Sea Data") FString SeaTileUrl = TEXT("http://127.0.0.1:8080/tr/sea/10/{x}-{y}.png");
	UPROPERTY(EditAnywhere, Category = "Sea Data") int32 SeaZoom = 10;
	UPROPERTY(EditAnywhere, Category = "Sea Data") int32 SeaTileSize = 512;
	UPROPERTY(VisibleAnywhere, Category = "Sea Data") int32 SeaTilesLoaded = 0;

	/** Verilen Unreal konumunda dalga yuzeyinin deniz seviyesine gore yuksekligi (m). */
	UFUNCTION(BlueprintCallable, Category = "Ocean") float GetWaveHeightAt(const FVector& UnrealLocation) const;
	/** Verilen Unreal konumunda yerel yukari (Unreal yonu) ve su yuzeyi noktasi (Unreal). */
	UFUNCTION(BlueprintCallable, Category = "Ocean") FVector GetWaterSurfacePoint(const FVector& UnrealLocation) const;
	UFUNCTION(BlueprintCallable, Category = "Ocean") float GetOceanTime() const { return OceanTime; }

	// ---- C++ dalga sorgusu (fizik = goruntu: ayni FFT alani, son yuklenen kare) -----------------------------------
	/** Dunyadaki okyanus aktoru (yoksa nullptr). Ornek:
	 *    if (AAISimOcean* O = AAISimOcean::Get(GetWorld())) { float H = O->GetWaveHeightAt(Loc); } */
	static AAISimOcean* Get(const UWorld* World);
	/** Dalga yuksekligi (m), su yuzeyi noktasi ve yuzey normali (Unreal dunya). false: okyanus hazir degil. */
	bool QueryWave(const FVector& UnrealLocation, float& OutHeightM, FVector& OutSurfacePoint, FVector& OutNormal) const;
	/** Durgun deniz seviyesindeki nokta (dalgasiz; dunya egriligi dahil). */
	FVector GetCalmSurfacePoint(const FVector& UnrealLocation) const;
	/** Noktanin su yuzeyinin altindaki derinligi (m); > 0 su altinda. */
	float GetSubmergenceM(const FVector& UnrealLocation) const;

	// ---- gemi etkilesimi: dumen suyu / pruva / pervane kopugu / govde maskesi (materyal Ship0..3) ---------------
	/** Hava durumunu izle: TRWeather on ayari -> Beaufort (yavas gecis) ve ruzgar yonu. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sea State") bool bFollowWeather = true;
	/** Deniz durumunun hava degisimine uyum hizi (Beaufort / saniye). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sea State") float SeaResponseBps = 0.05f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sea State") float TargetBeaufort = 4.f;
	/** Kamera su altinda mi (su hatti gecisi icin derinlik m; > 0 su altinda). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Ocean") float CameraSubmergenceM = -100.f;

	virtual void Tick(float DeltaSeconds) override;
	virtual bool ShouldTickIfViewportsOnly() const override { return true; }

protected:
	virtual void BeginPlay() override;
	virtual void OnConstruction(const FTransform& Transform) override;

private:
	void BuildMesh();
	void Follow(const FVector& CameraLocation);
	void PushParameters();
	bool GetViewLocation(FVector& Out) const;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void BeginDestroy() override;
	FAISimSeaState MakeSeaState() const;
	void TickSim(float DeltaSeconds);
	void UpdateShips();
	void UpdateWeatherCoupling(float DeltaSeconds);
	void UpdateUnderwater(const FVector& Camera);
	UPROPERTY(Transient) TObjectPtr<class UPostProcessComponent> UnderwaterPP;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> UnderwaterMid;
	bool bSeaStateFromCmd = false;      // -TRSea= / tr.sea: hava durumu izlemesi kapanir
	double NextShipScan = 0.0;
	void UploadFrame();
	void EnsureTextures();
	TUniquePtr<FAISimOceanFFT> Sim;
	TUniquePtr<FAISimOceanFFT::FFrame> Front, Back;     // Front: son yuklenen (yukseklik sorgusu), Back: is parcaciginda
	UE::Tasks::FTask SimTask;
	bool bSimRunning = false;
	double LastSimStart = -1.0;
	float SimChoppiness = 1.f;
	UPROPERTY(Transient) TArray<TObjectPtr<class UTexture2D>> FftTexA;
	UPROPERTY(Transient) TArray<TObjectPtr<class UTexture2D>> FftTexB;

	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Material;
	UPROPERTY(Transient) TObjectPtr<class UTexture2D> SeaTex;
	void UpdateSeaData(double Lon, double Lat);
	void RequestSeaTile(int32 X, int32 Y, int32 SlotX, int32 SlotY, int32 Generation);
	void UploadSea();
	TArray<uint8> SeaPixels;                      // BGRA, (3*N)^2
	FIntPoint SeaCenter = FIntPoint(-1, -1);
	int32 SeaGeneration = 0;
	bool bSeaDirty = false;
	FVector2D AnchorLonLat = FVector2D::ZeroVector;
	FLinearColor SeaMap = FLinearColor(0, 0, 0, 0);
	float SeaRegion = 0.f;                        // 1 = Karadeniz (daha yesil/koyu)
	/** Cesium georeference aktoru (yansima ile cagrilir: CesiumRuntime modulune derleme bagimliligi yok,
	 *  kurulu Cesium eklentisi kaynaktan yeniden derlenmeye calisilmaz). */
	UPROPERTY(Transient) TObjectPtr<AActor> Georeference;
	FVector GeoCall(const TCHAR* Function, const FVector& In) const;
	FMatrix GeoEsu(const FVector& UnrealLocation) const;
	AActor* FindGeoreference() const;
	FVector AnchorEcef = FVector::ZeroVector;     // dalga alani capasi (m)
	FMatrix AnchorEnu = FMatrix::Identity;        // capa ENU -> ECEF (satirlar dogu/kuzey/yukari)
	bool bHasAnchor = false;
	FVector2D PhaseOffsetM = FVector2D::ZeroVector;
	float OceanTime = 0.f;
	bool bMeshBuilt = false;
};

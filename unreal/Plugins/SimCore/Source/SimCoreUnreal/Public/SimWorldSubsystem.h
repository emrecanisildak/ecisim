#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Templates/PimplPtr.h"
#include "SimWorldSubsystem.generated.h"

class ASimEntity;
class FSimPyro;
class FSimSmoke;
struct FSimSensorFrame;
class UTexture2D;
struct FSimWorldState;

SIMCOREUNREAL_API DECLARE_LOG_CATEGORY_EXTERN(LogSimCore, Log, All);

/** Bir varlığın başlangıcı. Konum ve yön Unreal ekseninde ve santimetredir. */
USTRUCT(BlueprintType)
struct FSimSpawn
{
	GENERATED_BODY()

	/** sim-core/data/entities içindeki dosya adı. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sim") FString Type;
	/** sim-core/data/fits içindeki dosya adı; boşsa türün varsayılan donanımı. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sim") FString Fit;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sim") FVector Location = FVector::ZeroVector;
	/** Derece. 0 = +X (kuzey), saat yönünde artar. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sim") double Heading = 0;
	/** m/s */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sim") double Speed = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sim") bool bEngineOn = false;
	/** Sabit tankların doluluğu, 0-1. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sim") double Fuel = 1;
};

/** Tür listesinin bir satırı. */
USTRUCT(BlueprintType)
struct FSimTypeInfo
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Sim") FString Id;
	UPROPERTY(BlueprintReadOnly, Category = "Sim") FString Name;
	/** Çekirdekteki hareket modeli: fixed_wing, helicopter, multirotor, ground, human. */
	UPROPERTY(BlueprintReadOnly, Category = "Sim") FString Motion;
	/** Kendi uçuş bilgisayarıyla uçar, içinde pilot yoktur. */
	UPROPERTY(BlueprintReadOnly, Category = "Sim") bool bUnmanned = false;
};

/** Çizilen zemin. */
struct FSimGround
{
	double Height = 0;                    // m
	FVector Normal = FVector::UpVector;  // sahnenin ekseninde
	bool bLoose = true;                   // toprak: araç ve rotor rüzgârı toz kaldırır; yol, pist ve tretuvar değildir
	bool bWater = false;
};

/** Sahne bir yerküre ise onunla bağ. Yerküreyi çizen uygulama verir; çekirdek ve bu eklenti Cesium'u bilmez. */
struct FSimGlobe
{
	/** Enlem, boylam, yükseklik (m) -> orada x kuzey, y doğu, z yukarı olan çerçeve. */
	TFunction<FTransform(double, double, double)> Frame;
	/** Aynı noktanın altında çizilen zemin; yüklenmediyse boş. */
	TFunction<TOptional<FSimGround>(double, double, double)> Surface;
	/** Enlem, boylam, yarıçap (m): patlama buradaki otu ve ekini siler. Yarıçap 0 ise silinenlerin hepsi geri gelir. İsteğe bağlı. */
	TFunction<void(double, double, double)> Bare;
	/** Enlem, boylam -> arazi örtüsü (WorldCover sınıfı) ve ekin türü (0: tarla değil); karosu yüklenmediyse -1. İsteğe bağlı. */
	TFunction<FIntPoint(double, double)> Cover;
	/** Yangının numarası, sahnenin ekseninde yanan yer (cm) ve yanıp yanmadığını söyleyen işlev: kuru ot ve anız silinir, sonradan yerleşenler de. İsteğe bağlı. */
	TFunction<void(uint32, const FBox&, TFunction<bool(const FVector&)>)> Strip;
};

/** Arazideki katı parçalar (kaya): kişiler ve kara araçları çarpar. Yerlerini dünyayı çizen uygulama verir, tabanları zemindedir. */
struct FSimSolids
{
	struct FShape  // üst yüz, m: eşit aralıklı düğümlerde yükseklik; boş düğüm sonlu değildir
	{
		double X0 = 0, Y0 = 0, StepX = 0, StepY = 0;
		int32 Rows = 0, Columns = 0;
		TArray<float> Top;
	};
	struct FItem
	{
		double Latitude = 0, Longitude = 0;
		FQuat Turn = FQuat::Identity;  // modelin ekseninden x doğu, y güney, z yukarı eksenine
		FVector Scale = FVector::OneVector;
		int32 Shape = 0;
	};
	TArray<FShape> Shapes;
	TArray<FItem> Items;
};

/** Bir noktadaki hava; görüntü üretici gökyüzünü buna göre kurar. */
struct FSimWeather
{
	double Cloud = 0, Rain = 0, Snow = 0, Visibility = 40000;  // 0-1; m
	bool bThunder = false;
	double SnowCover = 0;                  // yerdeki kar, 0-1
	FVector Wind = FVector::ZeroVector;    // havanın hızı, m/s; x kuzey, y doğu, z yukarı
	double Dust = 0;                       // havadaki toz, 0-1
	double CloudBase = 1500;               // m, yerden
	double Warmer = 0;                     // standart güne göre sıcaklık farkı, K
};

/** Havası çevresinden ayrı olan bölge, şu anki yerinde. Görüntü üretici onu uzaktan da çizer. */
struct FSimWeatherZone
{
	TArray<FVector2D> Border;  // enlem, boylam; dairede de köşelere bölünmüştür
	double Radius = 0;         // m; daireyse, değilse 0
	double Edge = 0, Top = 0;  // m; geçişin genişliği, deniz düzeyinden üst sınır
	double Ground = 0;         // m; ortasındaki zeminin yüksekliği
	FSimWeather Weather;
};

/**
 * Fizik motoru olarak sim-core'u çalıştırır: 120 Hz sabit adım, kare hızından bağımsız sonuç.
 * Görüntü son iki adım arasında ara değerle çizilir.
 */
/** Kokpitteki haritanın arka resmi: üstü kuzey, sağı doğu olan kare. */
USTRUCT()
struct FSimMap
{
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<UTexture2D> Image;
	FVector2D Center = FVector2D::ZeroVector;  // m; kuzey, doğu
	double Half = 0;                           // m; ortasından kenarına
	TSharedPtr<const struct FSimRoads> Roads;  // yoksa araç ekranında yalnızca geçilen yol görünür
};

UCLASS()
class SIMCOREUNREAL_API USimWorldSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	/** Hata olursa boş döner, nedeni LogSimCore'a yazılır. */
	UFUNCTION(BlueprintCallable, Category = "Sim") ASimEntity* SpawnEntity(const FSimSpawn& Spawn);
	UFUNCTION(BlueprintPure, Category = "Sim") TArray<ASimEntity*> GetEntities() const;
	/** Sahneye konabilen türler (şablonlar hariç), alfabetik. */
	UFUNCTION(BlueprintPure, Category = "Sim") TArray<FString> GetEntityTypes() const;
	/** Aynı türler, sahneye konmadan bilinen ad ve sınıflarıyla. */
	UFUNCTION(BlueprintPure, Category = "Sim") TArray<FSimTypeInfo> GetCatalogue() const;
	/** Simülasyon saati, saniye. */
	UFUNCTION(BlueprintPure, Category = "Sim") double GetSimTime() const;

	/** Senaryoyu kurar ve varlıklarını sahneye koyar; sahnede başka varlık olmamalıdır. Hata varsa nedeni, yoksa boş. */
	FString LoadScenario(const FString& File, const FSimGlobe& Globe);
	/** Verilenler öncekilere eklenir. Arka planda hazırlanır, bitince sonraki adımdan başlayarak geçerlidir. Yalnızca senaryo kuruluyken. */
	void AddSolids(FSimSolids&& Solids);
	bool AreSolidsReady() const;  // verilenlerin hepsi geçerli mi
	/** Tutulan simülasyon ilerlemez, hızı değişmez: çevresi hazır olmayan varlık beklenir. */
	void SetHeld(bool bInHeld) { bHeld = bInHeld; }
	FString GetScenarioName() const;
	/** Senaryonun yerel saati; senaryo yoksa false. */
	bool GetClock(FDateTime& Out) const;
	/** Güneşin yüksekliği, derece; senaryo yoksa öğle sayılır. */
	double GetSunHeight() const;
	/** Gökyüzü saatten bağımsız tutuluyorsa güneşin yüksekliği; mürettebat ışıkları buna göre yakar. */
	void HoldSun(double HeightDeg);
	FSimWeather GetWeather(double Latitude, double Longitude, double Height) const;
	FSimWeather GetGeneralWeather() const;  // bölgelerin dışındaki hava
	TArray<FSimWeatherZone> GetWeatherZones() const;
	/** Senaryo bölgesinin ortası: enlem, boylam. */
	FVector2D GetCenter() const;
	/** Bölgenin saat dilimi, sa. */
	double GetTimeZone() const;
	/** Enlem ve boylamın SpawnEntity eksenindeki yeri, zeminden Above metre yukarıda. Yalnızca senaryo kuruluyken. */
	FVector Locate(double Latitude, double Longitude, double Above) const;
	/** Aynı noktanın zeminden Above metre yukarısı. */
	FVector OnGround(const FVector& Location, double Above) const;
	/** SpawnEntity eksenindeki yerin sahnedeki duruşu. */
	FTransform Place(const FVector& Location, double Heading) const;
	/** Pist eşiği ("LTAN/01L") ve yönü; öyle bir pist yoksa false. */
	bool GetRunway(const FString& Name, FVector& OutLocation, double& OutHeading) const;
	/** Zaman hızı: 0 durur, 1 gerçek zaman. Bilgisayar yetişemezse ulaşabildiği kadar hızlanır. */
	void SetRate(double InRate) { Rate = FMath::Clamp(InRate, 0.0, 64.0); }
	double GetRate() const { return Rate; }

	/** Sahneyi kuran uygulama verir; göstergeler okur. */
	void SetMap(const FSimMap& InMap) { Map = InMap; }
	const FSimMap& GetMap() const { return Map; }
	FSimWorldState* GetState() const { return State.Get(); }
	/** Fişek, folyo, düşen yük ve patlamaların çizicisi. */
	/** Isı kamerası için: yanan fişekler, patlamalar ve ısınmış yerler. */
	void AddHeat(FSimSensorFrame& Frame) const;
	FSimPyro* GetPyro() const { return Pyro.Get(); }
	FSimSmoke* GetSmoke() const { return Smoke.Get(); }
	void Unregister(ASimEntity* Entity);

protected:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

private:
	TPimplPtr<FSimWorldState> State;
	TPimplPtr<FSimPyro> Pyro;
	TPimplPtr<FSimSmoke> Smoke;
	UPROPERTY(Transient) TArray<TObjectPtr<ASimEntity>> Entities;
	/** Kokpit ve araç haritası bölgenin klasöründen. */
	void LoadMap();
	FString RegionDir;
	UPROPERTY(Transient) FSimMap Map;
	double Pending = 0, Rate = 1;
	bool bHeld = false;
};

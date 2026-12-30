#pragma once

#include "CoreMinimal.h"
#include "SimFronts.h"

class ASimEntity;
struct FPostProcessSettings;
class USimWorldSubsystem;

/**
 * Cesium yerküresini çekirdeğe ve gökyüzüne bağlar. Senaryo izleme de elle kullanım da dünyayı bununla kurar.
 * Haritada yerküre yoksa (deneme sahası) boştur ve hiçbir şey yapmaz.
 */
class FSimEarth
{
public:
	/** Elle kullanımda bir aracın başlayacağı yer: çekirdeğin ekseninde, cm ve derece. */
	struct FPlace
	{
		FVector Location = FVector::ZeroVector;
		double Heading = 0, Spacing = 0;  // Spacing: arka arkaya duran araçların arası, cm
	};

	bool Find(UWorld& InWorld);
	bool IsFound() const { return Georeference.IsValid(); }
	/** Senaryoyu kurar, yerkürenin başlangıcını bölgenin ortasına alır. Hata varsa nedeni, yoksa boş. */
	FString Load(const FString& File);
	/** Araç zemine oturur; akan trafik onu engel sayar. */
	static void Adopt(ASimEntity& Entity);
	/** Gökyüzü ve güneş kameranın bulunduğu yerin havasını ve saatini izler. */
	void Tick();
	/** Güneşi ufuktan bu yüksekliğe getirir (öğleden sonra); senaryonun saati artık güneşi oynatmaz. */
	void HoldSun(double HeightDeg);

	/** Data/baslangic.json; Motion çekirdeğin hareket modelidir. */
	bool GetStart(const FString& Motion, FPlace& Out) const;
	bool GetAirStart(const FString& Motion, FPlace& Out) const;
	/** Sahnedeki noktanın altında çizilen zemin, cm; yüklenmediyse boş. */
	TOptional<double> GroundUnder(const FVector& At) const;
	/** Başlangıç yerinin sahnedeki duruşu: x yönünde, z yukarı. */
	FTransform Place(const FPlace& At) const;
	/** Kamera araya giren duvarın önüne, yerin üstüne çekilir. */
	static void KeepClear(const ASimEntity& Entity, const FVector& Focus, FVector& Eye);
	/** Bu dünyada bakışa göre ışık ayarı; bEye: kabinin içinden, Pitch: kameranın eğimi, derece. */
	static void Light(FPostProcessSettings& Out, bool bEye, double Pitch);
	/** Çevredeki döşemeler yüklendi. */
	bool IsLoaded() const;

private:
	TWeakObjectPtr<UWorld> World;
	TWeakObjectPtr<AActor> Georeference;
	FString Sky, NextSky;
	/** Kişilerin ve kara araçlarının çevresindeki kayaları çekirdeğe verir. */
	void FeedSolids();
	void AddSolids(class USimWorldSubsystem& Sim, const class UTRFloraSubsystem& Flora, const TArray<struct FTRSolid>& Found);
	double NextSolids = 0, HeldSince = -1, NoHoldUntil = 0;
	int32 SolidCount = 0;
	FSimFronts Fronts;
	double NextSkySince = 0, NextLook = 0, SunHour = -1, HeldHour = -1;
};

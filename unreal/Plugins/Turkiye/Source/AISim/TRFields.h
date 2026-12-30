// Zeminin tarla penceresi: kameranın çevresindeki 15 km'lik karede parsel türü, sıra yönü ve özgün uydu rengi. Zemin malzemesi
// (Araclar/zemin_malzemesi.py) parsel sınırlarını buradan keskin çizer, sürüm izini ve ekin sırasını parselin yönünde döşer.
// Pencere 16 x 16 parçadır ve sarmalıdır: kamera ilerledikçe yalnızca yeni giren parçalar işçi parçacığında hazırlanıp yüklenir.
// Renk aya göre burada kaydırılır (Data/bitki.json, "fields"), böylece uzaktaki tarla yakındaki ekinle aynı renkte olur.
// Konsol: tr.fields 0|1
#pragma once

#include "CoreMinimal.h"
#include "Containers/Queue.h"
#include "Subsystems/WorldSubsystem.h"
#include "TRFields.generated.h"

class UMaterialParameterCollection;
class UTexture2D;

UCLASS()
class AISIM_API UTRFieldsSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickableWhenPaused() const override { return true; }

private:
	enum { Blocks = 16, Side = 128, Size = Blocks * Side, Mips = 8 };  // Side = 1 << (Mips - 1)
	struct FTone { int32 Crop = 0, From = 1, To = 12; FVector3f Color = FVector3f::ZeroVector; float Amount = 0; };
	struct FBlock  // yüklenmeye hazır parça; renk bütün ara boylarıyla
	{
		FIntPoint Key;
		int32 Version = 0;
		TArray<FColor> Data;
		TArray<FColor> Color[Mips];
	};

	void Request(const FIntPoint& Middle);
	void Upload();
	void FitMap(double Lon, double Lat, double Height, const FIntPoint& Middle);
	void SetStrength(float Value);

	UPROPERTY() TObjectPtr<UTexture2D> DataTexture;
	UPROPERTY() TObjectPtr<UTexture2D> ColorTexture;
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> Collection;
	UPROPERTY() TObjectPtr<AActor> Georeference;
	TArray<FTone> Tones;
	TArray<float> Season;  // aya göre bozkırın yeşilliği, 0..1
	TArray<FIntPoint> Slots, Pending;  // Blocks²; yüklü ve yoldaki parçanın yeri
	TSharedPtr<TQueue<FBlock, EQueueMode::Mpsc>, ESPMode::ThreadSafe> Done;
	TArray<FIntPoint> Loading;  // okunan karolar
	TSharedPtr<TQueue<FIntPoint, EQueueMode::Mpsc>, ESPMode::ThreadSafe> Loaded;
	FString Root;
	FIntPoint Center = FIntPoint(MIN_int32);
	bool bFit = false;
	int32 Month = 0, Version = 0;
	float Strength = -1;
};

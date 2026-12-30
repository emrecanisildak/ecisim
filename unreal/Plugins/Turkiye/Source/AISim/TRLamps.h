// Sokak lambaları, apron projektörleri ve trafiğin farları: kameraya en yakın olanlara gerçek ışık konur; bina, araç, insan ve
// yol aynı ışığı alır. Uzaktakiler malzemelerin kendi ışımasıyla kalır (M_LampPool, M_Airport). Geçiş mesafesi MPC_AISimNight "LampNear" ile malzemelere yazılır.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "TRLamps.generated.h"

class UMaterialParameterCollection;
class USpotLightComponent;

UCLASS()
class AISIM_API UTRLampSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

private:
	/** lambalar.bin kaydı (sim-host/tools/lamba.py). Tone 0: sokak lambası, semtin rengi; 1 sıcak, 2 beyaz projektör. */
	struct FLamp { double Lon, Lat; float Ground, Height, Share, Tone; };
	struct FField { TArray<FLamp> Lamps; TMap<FIntPoint, FIntPoint> Cells; };      // göze göre sıralı lambalar; göz -> ilk, sayı
	struct FSlot { int32 Lamp = INDEX_NONE; FVector At = FVector::ZeroVector; float Power = -1.f; };

	void Load();
	void Choose(const FVector& Cam);
	bool Setup();
	USpotLightComponent* MakeLight(float Inner, float Outer);
	void Drive(const FVector& Cam);
	void Place(int32 Slot, int32 Lamp);
	void Dim();

	TSharedPtr<FField> Field;
	TArray<FSlot> Slots;
	UPROPERTY(Transient) TArray<TObjectPtr<USpotLightComponent>> Lights;
	UPROPERTY(Transient) TArray<TObjectPtr<USpotLightComponent>> Beams;      // farlar
	UPROPERTY(Transient) TObjectPtr<AActor> Holder;
	UPROPERTY(Transient) TObjectPtr<UMaterialParameterCollection> Collection;
	TWeakObjectPtr<AActor> Geo;
	bool bAsked = false;
	float Night = 0.f;
	float Reach = 0.f, Wanted = 0.f;      // gerçek ışığın bittiği uzaklık, cm
	double Next = 0.0;
};

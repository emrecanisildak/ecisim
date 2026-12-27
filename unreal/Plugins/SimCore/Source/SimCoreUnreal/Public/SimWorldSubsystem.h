#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Templates/PimplPtr.h"
#include "SimWorldSubsystem.generated.h"

class ASimEntity;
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

/**
 * Fizik motoru olarak sim-core'u çalıştırır: 120 Hz sabit adım, kare hızından bağımsız sonuç.
 * Görüntü son iki adım arasında ara değerle çizilir.
 */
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
	/** Simülasyon saati, saniye. */
	UFUNCTION(BlueprintPure, Category = "Sim") double GetSimTime() const;

	FSimWorldState* GetState() const { return State.Get(); }
	void Unregister(ASimEntity* Entity);

protected:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

private:
	TPimplPtr<FSimWorldState> State;
	UPROPERTY(Transient) TArray<TObjectPtr<ASimEntity>> Entities;
	double Pending = 0;
};

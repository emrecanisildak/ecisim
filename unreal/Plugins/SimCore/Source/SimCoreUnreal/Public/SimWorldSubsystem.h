#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Templates/PimplPtr.h"
#include "SimWorldSubsystem.generated.h"

class ASimEntity;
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

	/** Sahneyi kuran uygulama verir; göstergeler okur. */
	void SetMap(const FSimMap& InMap) { Map = InMap; }
	const FSimMap& GetMap() const { return Map; }
	FSimWorldState* GetState() const { return State.Get(); }
	void Unregister(ASimEntity* Entity);

protected:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

private:
	TPimplPtr<FSimWorldState> State;
	UPROPERTY(Transient) TArray<TObjectPtr<ASimEntity>> Entities;
	UPROPERTY(Transient) FSimMap Map;
	double Pending = 0;
};

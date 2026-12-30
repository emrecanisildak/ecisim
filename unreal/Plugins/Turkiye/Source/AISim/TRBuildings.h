// AssetStore binaları: bölgenin bütün konutları tek seferde yüklenir (dunya/tr/binalar/yerler.bin, sim-host/tools/bina_yerlestir.py).
// Model başına bir Nanite örnek bileşeni; ayrıntı ve eleme ekran kartında yapılır, kamerayla birlikte bir şey yüklenmez.
// Konsol: tr.buildings <0|1>.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "TRBuildings.generated.h"

class UInstancedStaticMeshComponent;

UCLASS()
class AISIM_API UTRBuildingsSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

private:
	struct FModel
	{
		FString Name;
		TArray<FTransform> Places;          // merkezdeki Doğu-Güney-Yukarı çerçevesinde, cm
		TArray<float> Seeds;
	};
	struct FCity
	{
		TArray<FModel> Models;
		FVector Center;                     // boylam, enlem, yükseklik
		int32 Num = 0;
	};
	static TSharedPtr<FCity> Parse(const TArray<uint8>& B);
	void AddModel(const FModel& M);

	enum class EState : uint8 { Idle, Loading, Building, Ready, None };
	EState State = EState::Idle;
	TSharedPtr<FCity> City;
	int32 Next = 0, Added = 0;
	double NextCheck = 0.0;
	FMatrix Frame = FMatrix::Identity;
	TWeakObjectPtr<AActor> Geo;
	UPROPERTY() TObjectPtr<AActor> Holder;
};

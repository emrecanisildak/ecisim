#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TestCourse.generated.h"

class UDirectionalLightComponent;
class UPostProcessComponent;
class UVolumetricCloudComponent;

/**
 * Sade deneme sahası: kıyı, deniz ve bulutlar, yol, 200 ft daire, koniler, pist, helikopter alanı, birkaç kutu bina ve ışık.
 * Yalnızca görüntüdür; zemini çekirdek düz kabul eder, koni ve binalara çarpılmaz.
 */
UCLASS()
class ATestCourse : public AActor
{
	GENERATED_BODY()

public:
	ATestCourse();

	/** Güneşin ufuktan yüksekliği, derece; eksiyse gecedir, ay ışığı kalır. */
	void SetSun(double HeightDeg);

	/** Pistin güney ucu, cm. Pist kuzeye uzanır: 3000 m x 45 m. */
	static constexpr double RunwayX = -20000, RunwayY = 40000;
	/** Helikopter alanı, cm. */
	static constexpr double PadX = -10000, PadY = 30000;

protected:
	virtual void BeginPlay() override;
	virtual void OnConstruction(const FTransform& Transform) override;

private:
	void AddShape(const TCHAR* Shape, const FVector& Center, const FVector& Size, const FLinearColor& Color, double Yaw = 0, bool bShadow = false);

	FTimerHandle Relight;
	UPROPERTY() TObjectPtr<UDirectionalLightComponent> Sun;
	UPROPERTY() TObjectPtr<UDirectionalLightComponent> Moon;
	UPROPERTY() TObjectPtr<UVolumetricCloudComponent> Clouds;
	UPROPERTY() TObjectPtr<UPostProcessComponent> Lens;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Shapes;
	UPROPERTY() TMap<FLinearColor, TObjectPtr<UMaterialInstanceDynamic>> Materials;
};

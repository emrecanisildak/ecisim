#pragma once

#include "CoreMinimal.h"

class USimWorldSubsystem;

/**
 * Havası çevresinden ayrı olan bölgeleri dışarıdan görünür kılar: ilerleyen toz duvarı, yağmur ve kar perdesi, sis örtüsü, fırtına bulutu.
 * Kamera bölgeye girdikçe görüntü yerini gökyüzünün kendi havasına bırakır (SimEarth).
 */
class FSimFronts
{
public:
	void Tick(UWorld& World, AActor& Georeference, const USimWorldSubsystem& Sim);

private:
	struct FFlash
	{
		double Next = 0, Start = -1;
		FVector Place = FVector::ZeroVector;  // m, bölgenin ortasına göre
	};
	class UStaticMeshComponent* Box(UWorld& World, int32 Index);
	TWeakObjectPtr<AActor> Holder;
	TArray<FFlash> Flashes;
};

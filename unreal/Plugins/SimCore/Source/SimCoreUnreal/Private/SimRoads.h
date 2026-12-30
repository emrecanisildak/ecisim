#pragma once

#include "CoreMinimal.h"

/** Bölgenin yolları (sim-host/regions/<bölge>/roads.json): araç ekranındaki harita bundan çizilir. Konumlar m; kuzey, doğu. */
struct FSimRoads
{
	struct FPiece
	{
		FVector2f A, B;
		uint8 Class = 0;           // 0 otoyol … 6 mahalle yolu
		int32 Name = INDEX_NONE;
	};
	TArray<FPiece> Pieces;
	TArray<FString> Names;
	TMap<FIntPoint, TArray<int32>> Cells;

	static constexpr double Cell = 250;  // m
	/** Radius içindeki parçalar; büyük yollar sonda, üstte kalsın diye. */
	TArray<const FPiece*> Around(const FVector2D& Here, double Radius) const;
	/** En yakın yolun adı; 25 m içinde adı olan yol yoksa boş. */
	FString NameAt(const FVector2D& Here) const;
};

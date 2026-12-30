// Raster karolari (deniz, zemin ortusu, bitki maskesi, kanopi) icin tek giris: file:/// (varsayilan, MapServer'siz)
// ya da http(s):// (legacy MapServer). Okuma VE PNG cozme is parcaciginda; sonuc oyun is parcaciginda teslim edilir
// (eskiden 1024x1024 maske PNG'leri oyun is parcaciginda cozuluyordu -> takilma).
#pragma once

#include "CoreMinimal.h"
#include "IImageWrapper.h"

struct AISIM_API FTRFetch
{
	/** bOk false: karo yok (404 / dosya yok) ya da cozulemedi. Raw: Format'ta, 8 bit. */
	using FDone = TFunction<void(bool bOk, int32 Width, int32 Height, TArray<uint8>&& Raw)>;
	static void GetPng(const FString& Url, ERGBFormat Format, FDone Done);

	/** Ham dosya (nokta dosyalari vb.): okuma is parcaciginda, teslim oyun is parcaciginda. bOk false: yok / okunamadi. */
	using FBytesDone = TFunction<void(bool bOk, TArray<uint8>&& Bytes)>;
	static void GetBytes(const FString& Url, FBytesDone Done);

	/** "file:///C:/a%20b/x.png" -> "C:/a b/x.png" */
	static FString FileUrlToPath(const FString& Url);
};

// Cesium'a YANSIMA ile erisen kucuk yardimcilar. Cesium ikili (binary) eklenti oldugu icin derleme bagimliligi yoktur:
// AISimEditor hedefi Cesium kapatilarak derlenir (Tools/ue/build.py), siniflar calisma zamaninda adlarindan bulunur.
// Birimler: lon/lat derece, yukseklik metre (elipsoit), Unreal cm.
#pragma once

#include "CoreMinimal.h"

class AActor;
class APlayerController;
class UCameraComponent;
class UWorld;

struct AISIM_API FTRGeo
{
	/** Sinif hiyerarsisinde adi ClassName olan ilk aktor. */
	static AActor* FindActorByClassName(UWorld* World, const TCHAR* ClassName);
	static AActor* FindGeoreference(UWorld* World) { return FindActorByClassName(World, TEXT("CesiumGeoreference")); }

	static bool IsTileset(const AActor* A);
	static void GetTilesets(UWorld* World, TArray<AActor*>& Out);
	/** Katman adi: tileset URL'sinin klasoru (".../tr/base/tileset.json" -> "base"). URL yoksa aktor adi (kucuk harf).
	 *  Paketlenmis oyunda aktor etiketi olmadigi icin katmanlar URL'den taninir. */
	static FString LayerOf(const AActor* Tileset);

	static FVector ToUnreal(AActor* Geo, double Lon, double Lat, double Alt);
	static FVector ToLonLatAlt(AActor* Geo, const FVector& Unreal);
	/** Konumdaki Dogu-Guney-Yukari cercevesinden Unreal'e donusum. */
	static FMatrix EsuToUnreal(AActor* Geo, const FVector& Unreal);
	static void SetOrigin(AActor* Geo, double Lon, double Lat, double Alt);

	static bool SetNumber(UObject* Obj, const TCHAR* Name, double Value);
	static double GetNumber(UObject* Obj, const TCHAR* Name, double Default = 0.0);
	static bool SetBool(UObject* Obj, const TCHAR* Name, bool Value);
	/** Nesne turunde UPROPERTY (orn. tileset "Material"); yoksa nullptr. */
	static UObject* GetObjectRef(UObject* Obj, const TCHAR* Name);
	static bool CallNoArgs(UObject* Obj, const TCHAR* Function);

	/** Kamerayi Cesium kamera yoneticisinin AdditionalCameras listesine ekler/cikarir (karolar o goruse gore de yuklenir).
	 *  DIKKAT (Cesium eklenti hatasi, 14 Ekim 2026): ParameterSource=CameraComponent olsa da Cesium3DTileset gorus
	 *  durumunu yapinin Location/Rotation alanlarindan kurar (bilesenden okudugunu kullanmaz) -> kamera hareket ediyorsa
	 *  bu fonksiyon her karede (bAdd=true) cagrilmali; yoksa kamera kayit aninin konumunda donar. */
	static bool SyncCesiumCamera(UWorld* World, UCameraComponent* Camera, const FVector2D& ViewportSize, bool bAdd);
	/** Çevrenin (trafik, yaya, ağaç, ekin) kurulduğu bakış. Dar açılı kamera uzağa bakarken baktığı yerin yakınındadır; yoksa oyuncunun gözü. */
	static void SetFocus(const FVector& Location, const FRotator& Rotation);
	static void ClearFocus();
	static bool HasFocus();
	static void GetView(const APlayerController& Player, FVector& Location, FRotator& Rotation);
	static FVector GetViewLocation(const APlayerController& Player);
	/** Cesium istek onbellegini (SQLite) bosalt: yerel MapServer icin gereksiz, tek is parcacikli oldugu icin darbogaz. */
	static bool ClearCesiumRequestCache();
};

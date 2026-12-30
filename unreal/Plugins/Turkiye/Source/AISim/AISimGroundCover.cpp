#include "AISimGroundCover.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/InstancedSkinnedMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "TRFetch.h"
#include "TRFlora.h"
#include "TRGeo.h"
#include "TRPlates.h"
#include "TRTraffic.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

#include <cmath>

namespace
{
// ROADMAP M3: iskeletli (Megaplant) agaclar ve ruzgar animasyonu oyun is parcacigi maliyeti icin A/B anahtarlari
TAutoConsoleVariable<int32> CVarCoverSkinned(TEXT("tr.cover.skinned"), 1,
	TEXT("1: katmanlarin iskeletli agac mesh'leri kullanilir. 0: yalniz statik (Nanite) mesh'ler. Yeni hucrelerde gecerli."));
TAutoConsoleVariable<int32> CVarCoverFixedBounds(TEXT("tr.cover.fixedbounds"), 1,
	TEXT("1: iskeletli havuz bilesenleri sabit genis sinir kullanir (ornek ekleme/silmede CalcBounds yok). Yeni havuzda gecerli."));
TAutoConsoleVariable<int32> CVarCoverShadowRigid(TEXT("tr.cover.shadowrigid"), 1,
	TEXT("1: zemin ortusu sanal golge onbellegini ruzgar (WPO/kemik) ile gecersiz kilmaz (Rigid). Yeni bilesenlerde gecerli."));
TAutoConsoleVariable<float> CVarCoverWpoDist(TEXT("tr.cover.wpodist"), 40.f,
	TEXT("Statik ortu (cim/cali/kaya) ruzgar WPO'su bu mesafeden (m, en az; katman yaricapinin %40'i) sonra kapanir. 0 = kapali."));
TAutoConsoleVariable<FString> CVarCoverHide(TEXT("tr.cover.hide"), TEXT(""),
	TEXT("Teshis: virgul ya da + ile katman adlari (or. KuruOt+Cim); yeni bilesenleri gorunmez yapar."));
bool IsHiddenLayer(const FString& Name)
{
	const FString H = CVarCoverHide.GetValueOnGameThread();
	if (H.IsEmpty()) return false;
	TArray<FString> Parts;
	const TCHAR* Delims[] = {TEXT(","), TEXT("+"), TEXT(";")};   // -ExecCmds virgulu boler: '+' ile de verilebilir
	H.ParseIntoArray(Parts, Delims, 3);
	return Parts.Contains(Name);
}
TAutoConsoleVariable<int32> CVarCoverWind(TEXT("tr.cover.wind"), 1,
	TEXT("1: iskeletli agaclarda ruzgar (TransformProvider). 0: dinlenme pozu. Yeni hucrelerde gecerli."));
// Kalite profilleri (TRStreamingSubsystem::SetQuality): degisince butun hucreler ve iskeletli havuz yeniden kurulur
TAutoConsoleVariable<float> CVarCoverRadius(TEXT("tr.cover.radius"), 1.f,
	TEXT("Zemin ortusu yaricap carpani (butun katmanlar; kalite 0: 0.5). Degisince ortu yeniden kurulur."));
TAutoConsoleVariable<float> CVarCoverDensity(TEXT("tr.cover.density"), 1.f,
	TEXT("Zemin ortusu yogunluk carpani (rastgele katmanlar; nokta katmanlari etkilenmez). Degisince ortu yeniden kurulur."));
TAutoConsoleVariable<int32> CVarCoverShadows(TEXT("tr.cover.shadows"), 1,
	TEXT("0: zemin ortusu golge dusurmez (katman bCastShadow'u ezer). Degisince ortu yeniden kurulur."));
float CoverRadiusScale() { return FMath::Clamp(CVarCoverRadius.GetValueOnGameThread(), 0.1f, 3.f); }
TAutoConsoleVariable<float> CVarCoverCellScale(TEXT("tr.cover.cellscale"), 1.f,
	TEXT("Q1: hucre boyu carpani (2 = 4 kat az HISM bileseni; render is parcacigi). Degisince ortu yeniden kurulur."));
TAutoConsoleVariable<int32> CVarCoverPool(TEXT("tr.cover.pool"), 0,
	TEXT("Q1: 1 statik ortu (katman, mesh) basina tek havuz bileseninde (render is parcacigi); 0 hucre basina HISM. Yeni hucrelerde."));
TAutoConsoleVariable<int32> CVarCoverOrientPool(TEXT("tr.cover.orientpool"), 1,
	TEXT("G4: yonlu nokta katmanlari (park eden arac, yol dili) 1 havuzda, 0 hucre basina bilesende. Yeni hucrelerde."));
TAutoConsoleVariable<int32> CVarCoverKitHide(TEXT("tr.cover.kithide"), 1,
	TEXT("GR12 A/B: 1: HideTilesetLayer kit agaclari nokta katmani yaricapinda gizlenir. 0: hepsi gorunur (cift agac)."));

constexpr double kA = 6378137.0;
constexpr double kF = 1.0 / 298.257223563;
constexpr double kE2 = kF * (2.0 - kF);
constexpr int32 kZoom = 12;
constexpr int32 kSurfaceG = 129;          // build_surface.py / build_national_base z12 izgarasi
constexpr int32 kPointZoom = 13;          // build_street_trees.py pts/13
constexpr int32 kPointRecord = 12;        // uint16 fx, uint16 fy, float32 zemin, uint8 tur, uint8 0, uint16 boy (cm)
constexpr float kRoadFloor = 0.06f;       // GR13: build_veg_mask.ROAD_FLOOR (yol disi en kucuk ham deger)

FVector LlhToEcef(double LonDeg, double LatDeg, double H)
{
	const double Lo = FMath::DegreesToRadians(LonDeg), La = FMath::DegreesToRadians(LatDeg);
	const double N = kA / FMath::Sqrt(1.0 - kE2 * FMath::Square(FMath::Sin(La)));
	return FVector((N + H) * FMath::Cos(La) * FMath::Cos(Lo), (N + H) * FMath::Cos(La) * FMath::Sin(Lo),
	               (N * (1.0 - kE2) + H) * FMath::Sin(La));
}

FVector EcefToLlh(const FVector& P)
{
	const double B = kA * (1.0 - kF);
	const double Ep2 = (kA * kA - B * B) / (B * B);
	const double Pr = FMath::Sqrt(P.X * P.X + P.Y * P.Y);
	const double Th = FMath::Atan2(P.Z * kA, Pr * B);
	const double Lon = FMath::Atan2(P.Y, P.X);
	const double Lat = FMath::Atan2(P.Z + Ep2 * B * FMath::Pow(FMath::Sin(Th), 3), Pr - kE2 * kA * FMath::Pow(FMath::Cos(Th), 3));
	const double N = kA / FMath::Sqrt(1.0 - kE2 * FMath::Square(FMath::Sin(Lat)));
	return FVector(FMath::RadiansToDegrees(Lon), FMath::RadiansToDegrees(Lat), Pr / FMath::Cos(Lat) - N);
}

// Deterministik [0,1) ozet
// Ornek rengi/plakasi: Hash01 birkac metre arayla ayni degeri tekrarlayabiliyor (park siralarinda 4-5 arac ayni renk).
double SeedHash(int64 A, int64 B)
{
	uint64 H = (uint64)A * 0x9E3779B97F4A7C15ull;
	for (const uint64 V : {(uint64)B, (uint64)0x5851F42Dull})
	{
		H = (H ^ V) + 0x9E3779B97F4A7C15ull;
		H = (H ^ (H >> 30)) * 0xBF58476D1CE4E5B9ull;
		H = (H ^ (H >> 27)) * 0x94D049BB133111EBull;
		H ^= H >> 31;
	}
	return (H >> 11) * (1.0 / 9007199254740992.0);
}

double Hash01(int64 A, int64 B, int64 C, int64 D)
{
	uint64 H = 1469598103934665603ull;
	for (int64 V : {A, B, C, D})
	{
		H ^= (uint64)V + 0x9E3779B97F4A7C15ull + (H << 6) + (H >> 2);
		H *= 1099511628211ull;
	}
	H ^= H >> 33;
	H *= 0xff51afd7ed558ccdull;
	H ^= H >> 33;
	return (H >> 11) * (1.0 / 9007199254740992.0);
}

// WorldCover sinifi -> (cim, bozkir/tarla, toprak/ciplak, agac)
FVector4 ClassMix(uint8 C)
{
	switch (C)
	{
	case 10: return FVector4(0.1, 0.3, 0.3, 1.0);    // agac ortusu
	case 20: return FVector4(0.0, 0.6, 0.5, 0.2);    // cali
	case 30: return FVector4(0.2, 1.0, 0.1, 0.0);    // cayir
	case 40: return FVector4(0.0, 0.7, 0.4, 0.0);    // tarla
	case 50: return FVector4(0.25, 0.15, 0.1, 0.05); // yapilasmis (bahce, bosluk)
	case 60: return FVector4(0.0, 0.15, 1.0, 0.0);   // ciplak
	case 90: case 95: return FVector4(0.8, 0.5, 0.0, 0.1);
	case 100: return FVector4(0.2, 0.6, 0.4, 0.0);
	default: return FVector4(0, 0, 0, 0);            // su, kar, veri yok
	}
}
}

AAISimGroundCover::AAISimGroundCover()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

AActor* AAISimGroundCover::FindGeoreference()
{
	if (Georeference) return Georeference;
	if (UWorld* World = GetWorld())
	{
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			for (UClass* C = It->GetClass(); C; C = C->GetSuperClass())
			{
				if (C->GetName() == TEXT("CesiumGeoreference"))
				{
					Georeference = *It;
					return Georeference;
				}
			}
		}
	}
	return nullptr;
}

FVector AAISimGroundCover::GeoCall(const TCHAR* Function, const FVector& In) const
{
	UFunction* F = Georeference ? Georeference->FindFunction(FName(Function)) : nullptr;
	if (!F) return FVector::ZeroVector;
	struct { FVector In; FVector Ret; } Parms{In, FVector::ZeroVector};
	Georeference->ProcessEvent(F, &Parms);
	return Parms.Ret;
}

AAISimGroundCover::FRaster* AAISimGroundCover::RasterFor(uint8 Kind)
{
	switch (Kind)
	{
	case 1: return &MaskR;
	case 2: return &CanopyR;
	case 3: return &SurfaceR;
	case 4: return &TrackR;
	default: return nullptr;
	}
}

void AAISimGroundCover::RequestTile(int32 X, int32 Y, uint8 Kind, bool bFallback)
{
	const FIntPoint Key(X, Y);
	FRaster* R = RasterFor(Kind);
	TSet<FIntPoint>& Pend = R ? R->Pending : Pending;
	if (Pend.Contains(Key)) return;
	if (R ? (R->Tiles.Contains(Key) || R->Missing.Contains(Key)) : (Tiles.Contains(Key) || Missing.Contains(Key))) return;
	Pend.Add(Key);
	FString Url = Kind == 1 ? MaskUrl : (Kind == 2 ? CanopyUrl : (Kind == 3 ? SurfaceUrl : CoverUrl));
	if (Kind == 4)
	{
		if (!MaskUrl.StartsWith(TEXT("file:")) || !MaskUrl.EndsWith(TEXT("/tr/vegmask/12/")))
		{
			TrackR.Pending.Remove(Key);
			TrackR.Missing.Add(Key);
			return;
		}
		Url = MaskUrl.Replace(TEXT("/tr/vegmask/12/"), TEXT("/tr/trackmask/12/"));
		// G9: butun yollarin ince ayak izi varsa o (build_road_mask.py; track'lar da icinde), yoksa yalniz track
		static const bool bRoadFine = !FParse::Param(FCommandLine::Get(), TEXT("TRNoRoadFine"));   // A/B
		const FString Fine = MaskUrl.Replace(TEXT("/tr/vegmask/12/"), TEXT("/tr/roadmask/12/"));
		FString Local = Fine;
		Local.RemoveFromStart(TEXT("file:///"));
		if (bRoadFine && FPaths::FileExists(FString::Printf(TEXT("%s%d-%d.png"), *Local, X, Y)))
		{
			Url = Fine;
			RoadFine.Add(Key);
		}
	}
	static const bool bUseFine = !FParse::Param(FCommandLine::Get(), TEXT("TRCover40"));
	const bool bFine = Kind == 0 && bUseFine && !bFallback && Url.StartsWith(TEXT("file:")) && Url.EndsWith(TEXT("/tr/cover/12/"));
	if (bFine) Url.ReplaceInline(TEXT("/tr/cover/12/"), TEXT("/tr/cover10/12/"));
	TWeakObjectPtr<AAISimGroundCover> Self(this);
	// file:/// ya da http; okuma + PNG cozme is parcaciginda (TRFetch)
	FTRFetch::GetPng(FString::Printf(TEXT("%s%d-%d.png"), *Url, X, Y), Kind == 3 ? ERGBFormat::RGBA : ERGBFormat::Gray,
		[Self, Key, Kind, bFine](bool bOk, int32 W, int32 H, TArray<uint8>&& Raw)
	{
		AAISimGroundCover* G = Self.Get();
		if (!G) return;
		FRaster* R = G->RasterFor(Kind);
		(R ? R->Pending : G->Pending).Remove(Key);
		const int32 Side = Kind == 3 ? kSurfaceG : ((R || bFine) ? 1024 : 256);
		const bool bShape = Kind == 4 ? (W == 512 && H == 4096) : (W == Side && H == Side);
		if (bOk && bShape && Raw.Num() == W * H * (Kind == 3 ? 4 : 1))
		{
			if (Kind == 4 && R->Tiles.Num() >= 12) R->Tiles.Empty();
			if (!R && G->Tiles.Num() >= 48) G->Tiles.Empty();
			if (bFine && G->Tiles.IsEmpty())
				UE_LOG(LogTemp, Log, TEXT("WorldCover 10m: %d-%d (%dx%d)"), Key.X, Key.Y, W, H);
			(R ? R->Tiles : G->Tiles).Add(Key, MoveTemp(Raw));
		}
		else if (bFine) G->RequestTile(Key.X, Key.Y, 0, true);
		else (R ? R->Missing : G->Missing).Add(Key);
	});
}

bool AAISimGroundCover::RasterAt(uint8 Kind, double Lon, double Lat, float Default, float& OutValue, float* Verge)
{
	OutValue = Default;
	bVergeStrip = false;
	if (Verge) *Verge = 0.f;
	FRaster& R = Kind == 1 ? MaskR : CanopyR;
	if ((Kind == 1 ? MaskUrl : CanopyUrl).IsEmpty()) return true;
	const double N = double(1 << kZoom);
	const double Fx = (Lon + 180.0) / 360.0 * N;
	const double Fy = (1.0 - FMath::Loge(FMath::Tan(FMath::DegreesToRadians(Lat)) + 1.0 / FMath::Cos(FMath::DegreesToRadians(Lat))) / PI) / 2.0 * N;
	const int32 X = (int32)Fx, Y = (int32)Fy;
	const FIntPoint Key(X, Y);
	const TArray<uint8>* T = R.Tiles.Find(Key);
	const bool bWaiting = !T && !R.Missing.Contains(Key);
	if (bWaiting)
	{
		if (R.Tiles.Num() > 192) R.Tiles.Empty();
		RequestTile(X, Y, Kind);
	}
	if (Kind == 1 && !TrackR.Missing.Contains(Key))
	{
		const TArray<uint8>* Track = TrackR.Tiles.Find(Key);
		if (!Track)
		{
			RequestTile(X, Y, 4);
			return false;
		}
		const int32 Tx = FMath::Clamp((int32)((Fx - X) * 4096.0), 0, 4095);
		const int32 Ty = FMath::Clamp((int32)((Fy - Y) * 4096.0), 0, 4095);
		if ((*Track)[Ty * 512 + (Tx >> 3)] & (0x80 >> (Tx & 7)))
		{
			OutValue = 0.f;
			return !bWaiting;
		}
	}
	if (!T) return !bWaiting;
	const int32 Px = FMath::Clamp((int32)((Fx - X) * 1024.0), 0, 1023);
	const int32 Py = FMath::Clamp((int32)((Fy - Y) * 1024.0), 0, 1023);
	OutValue = (float)(*T)[Py * 1024 + Px];
	const TArray<uint8>* RoadBits = Kind == 1 && Verge && RoadFine.Contains(Key) ? TrackR.Tiles.Find(Key) : nullptr;
	if (RoadBits)
	{
		// G9: kaba piksel (7.2 m) yola dokundugu icin 0 ama ince maske burada yol yok diyor -> yol kenari. Izin, yol olmayan
		// komsu piksellerden (sehirde sert zemin dusuk kalir). Yola uzaklik ince maskeden: 1.8 m'de 1, 3.6 m'de 0.5.
		if (OutValue < 0.05f * 255.f)
		{
			float Sum = 0.f;
			int32 Num = 0;
			for (int32 Dy = -1; Dy <= 1; ++Dy)
			{
				for (int32 Dx = -1; Dx <= 1; ++Dx)
				{
					const int32 Qx = Px + Dx, Qy = Py + Dy;
					if (Qx < 0 || Qy < 0 || Qx > 1023 || Qy > 1023) continue;
					const uint8 Q = (*T)[Qy * 1024 + Qx];
					if (Q >= 13) { Sum += Q; ++Num; }
				}
			}
			if (Num == 0) return true;
			OutValue = Sum / Num;
			bVergeStrip = true;
		}
		const int32 Bx0 = (int32)((Fx - X) * 4096.0), By0 = (int32)((Fy - Y) * 4096.0);
		auto Bit = [RoadBits](int32 Bx, int32 By)
		{
			return Bx >= 0 && By >= 0 && Bx < 4096 && By < 4096 && ((*RoadBits)[By * 512 + (Bx >> 3)] & (0x80 >> (Bx & 7))) != 0;
		};
		for (int32 D = 1; D <= 2 && *Verge <= 0.f; ++D)
		{
			if (Bit(Bx0 - D, By0) || Bit(Bx0 + D, By0) || Bit(Bx0, By0 - D) || Bit(Bx0, By0 + D)) *Verge = 1.5f - 0.5f * D;
		}
		return true;
	}
	// Only a zero texel marks a vehicle road. Keep the hard exclusion at
	// the candidate itself and taper gravel towards the outer verge.
	if (Verge && OutValue > 0.f)
	{
		const float U = (Fx - X) * 1024.0 - Px, V = (Fy - Y) * 1024.0 - Py;
		const int32 I = Py * 1024 + Px;
		if (Px > 0 && !(*T)[I - 1]) *Verge = 1.f - U;
		if (Px < 1023 && !(*T)[I + 1]) *Verge = FMath::Max(*Verge, U);
		if (Py > 0 && !(*T)[I - 1024]) *Verge = FMath::Max(*Verge, 1.f - V);
		if (Py < 1023 && !(*T)[I + 1024]) *Verge = FMath::Max(*Verge, V);
	}
	return true;
}

int32 AAISimGroundCover::SurfaceAt(double Lon, double Lat, double& OutH, double& OutSlopeDeg)
{
	if (SurfaceUrl.IsEmpty()) return -1;
	const double N = double(1 << kZoom);
	const double Fx = (Lon + 180.0) / 360.0 * N;
	const double Fy = (1.0 - FMath::Loge(FMath::Tan(FMath::DegreesToRadians(Lat)) + 1.0 / FMath::Cos(FMath::DegreesToRadians(Lat))) / PI) / 2.0 * N;
	const int32 X = (int32)Fx, Y = (int32)Fy;
	const FIntPoint Key(X, Y);
	if (SurfaceR.Missing.Contains(Key)) return -1;
	const TArray<uint8>* T = SurfaceR.Tiles.Find(Key);
	if (!T)
	{
		if (SurfaceR.Tiles.Num() > 256) SurfaceR.Tiles.Empty();   // ~66 KB/karo
		RequestTile(X, Y, 3);
		return 0;
	}
	// taban ucgenleri: (a,c,b) ve (b,c,d), kosegen b-c (build_forest.height_at ile ayni)
	const double Gx = (Fx - X) * (kSurfaceG - 1), Gy = (Fy - Y) * (kSurfaceG - 1);
	const int32 I = FMath::Clamp((int32)Gx, 0, kSurfaceG - 2), J = FMath::Clamp((int32)Gy, 0, kSurfaceG - 2);
	const double Sx = Gx - I, Ty = Gy - J;
	const uint8* D = T->GetData();
	auto Hgt = [D](int32 Row, int32 Col)
	{
		const uint8* P = D + (Row * kSurfaceG + Col) * 4;
		return P[0] * 256.0 + P[1] + P[2] / 256.0 - 32768.0;
	};
	const double Ha = Hgt(J, I), Hb = Hgt(J, I + 1), Hc = Hgt(J + 1, I), Hd = Hgt(J + 1, I + 1);
	const double Cell = 40075016.686 * FMath::Cos(FMath::DegreesToRadians(Lat)) / N / (kSurfaceG - 1);
	double Dx, Dy;
	if (Sx + Ty <= 1.0)
	{
		OutH = Ha + Sx * (Hb - Ha) + Ty * (Hc - Ha);
		Dx = (Hb - Ha) / Cell;
		Dy = (Hc - Ha) / Cell;
	}
	else
	{
		OutH = Hd + (1.0 - Sx) * (Hc - Hd) + (1.0 - Ty) * (Hb - Hd);
		Dx = (Hd - Hc) / Cell;
		Dy = (Hd - Hb) / Cell;
	}
	OutSlopeDeg = FMath::RadiansToDegrees(FMath::Atan(FMath::Sqrt(Dx * Dx + Dy * Dy)));
	return 1;
}

bool AAISimGroundCover::MaskAt(double Lon, double Lat, float& OutAllow, bool* bOutRoad, float* Verge)
{
	float V;
	const bool bOk = RasterAt(1, Lon, Lat, 255.f, V, Verge);
	const float Raw = V / 255.f;
	const bool bRoad = Raw < 0.05f;
	OutAllow = bRoad ? 0.f : FMath::Clamp((Raw - kRoadFloor) / (1.f - kRoadFloor), 0.f, 1.f);
	if (bOutRoad) *bOutRoad = bRoad;
	return bOk;
}

bool AAISimGroundCover::CoverAt(double Lon, double Lat, uint8& OutClass)
{
	const double N = double(1 << kZoom);
	const double Fx = (Lon + 180.0) / 360.0 * N;
	const double Fy = (1.0 - FMath::Loge(FMath::Tan(FMath::DegreesToRadians(Lat)) + 1.0 / FMath::Cos(FMath::DegreesToRadians(Lat))) / PI) / 2.0 * N;
	const int32 X = (int32)Fx, Y = (int32)Fy;
	const FIntPoint Key(X, Y);
	if (Missing.Contains(Key)) { OutClass = 0; return true; }
	const TArray<uint8>* T = Tiles.Find(Key);
	if (!T) { RequestTile(X, Y); return false; }
	const int32 Side = T->Num() == 1024 * 1024 ? 1024 : 256;
	const int32 Px = FMath::Clamp((int32)((Fx - X) * Side), 0, Side - 1);
	const int32 Py = FMath::Clamp((int32)((Fy - Y) * Side), 0, Side - 1);
	OutClass = (*T)[Py * Side + Px];
	return true;
}

UHierarchicalInstancedStaticMeshComponent* AAISimGroundCover::MakeComponent(UStaticMesh* Mesh, const FAISimCoverLayer& Layer)
{
	UHierarchicalInstancedStaticMeshComponent* C = NewObject<UHierarchicalInstancedStaticMeshComponent>(this);
	SetupStatic(C, Mesh, Layer);
	return C;
}

UInstancedStaticMeshComponent* AAISimGroundCover::PooledStatic(int32 LayerIdx, int32 MeshIdx)
{
	const uint64 Key = (uint64(uint32(LayerIdx)) << 32) | uint32(MeshIdx);
	if (TObjectPtr<UInstancedStaticMeshComponent>* Found = StaticPool.Find(Key))
	{
		if (IsValid(*Found)) return *Found;
	}
	const FAISimCoverLayer& Layer = CoverLayers[LayerIdx];
	UStaticMesh* Mesh = Layer.Meshes.IsValidIndex(MeshIdx) ? Layer.Meshes[MeshIdx].Get() : nullptr;
	if (!Mesh) return nullptr;
	UAISimCoverISM* C = NewObject<UAISimCoverISM>(this);
	SetupStatic(C, Mesh, Layer);
	StaticPool.Add(Key, C);
	return C;
}

void AAISimGroundCover::SetupStatic(UInstancedStaticMeshComponent* C, UStaticMesh* Mesh, const FAISimCoverLayer& Layer)
{
	// ormanda yer seviyesinde ShadowDepths 5.6 ms: ruzgarli yaprak her kare VSM sayfalarini gecersiz kiliyordu
	if (CVarCoverShadowRigid.GetValueOnGameThread() != 0) C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
	C->SetStaticMesh(Mesh);
	if (Layer.bPointOriented) C->SetNumCustomDataFloats(1);
	C->SetMobility(EComponentMobility::Movable);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(Layer.bCastShadow && CVarCoverShadows.GetValueOnGameThread() != 0);
	C->SetCullDistances(0, (int32)(Layer.RadiusM * CoverRadiusScale() * 100.f));
	if (IsHiddenLayer(Layer.Name)) C->SetVisibility(false);
	// ruzgar (WPO) yalniz yakinda: uzakta gorunmez ama hiz + golge maliyeti var (yer seviyesi orman)
	if (CVarCoverWpoDist.GetValueOnGameThread() > 0.f)
	{
		C->SetWorldPositionOffsetDisableDistance((int32)(FMath::Clamp(Layer.RadiusM * CoverRadiusScale() * 0.4f, CVarCoverWpoDist.GetValueOnGameThread(), 400.f) * 100.f));
	}
	C->SetupAttachment(RootComponent);
	C->RegisterComponent();
}

UInstancedSkinnedMeshComponent* AAISimGroundCover::MakeSkinned(USkeletalMesh* Mesh, const FAISimCoverLayer& Layer)
{
	UInstancedSkinnedMeshComponent* C = NewObject<UInstancedSkinnedMeshComponent>(this);
	// ormanda yer seviyesinde ShadowDepths 5.6 ms: ruzgarli yaprak her kare VSM sayfalarini gecersiz kiliyordu
	if (CVarCoverShadowRigid.GetValueOnGameThread() != 0) C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
	C->SetSkinnedAssetAndUpdate(Mesh);
	if (Layer.TransformProvider && CVarCoverWind.GetValueOnGameThread() != 0) C->SetTransformProvider(Layer.TransformProvider);
	C->SetMobility(EComponentMobility::Movable);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(Layer.bCastShadow && CVarCoverShadows.GetValueOnGameThread() != 0);
	C->SetCullDistances(0, (int32)(Layer.RadiusM * CoverRadiusScale() * 100.f));
	if (IsHiddenLayer(Layer.Name)) C->SetVisibility(false);
	C->SetupAttachment(RootComponent);
	C->RegisterComponent();
	return C;
}

UInstancedSkinnedMeshComponent* AAISimGroundCover::PooledSkinned(int32 LayerIdx, int32 MeshIdx)
{
	const uint64 Key = (uint64(uint32(LayerIdx)) << 32) | uint32(MeshIdx);
	if (TObjectPtr<UInstancedSkinnedMeshComponent>* Found = SkinPool.Find(Key))
	{
		if (IsValid(*Found)) return *Found;
	}
	const FAISimCoverLayer& Layer = CoverLayers[LayerIdx];
	USkeletalMesh* Mesh = Layer.SkinnedMeshes.IsValidIndex(MeshIdx) ? Layer.SkinnedMeshes[MeshIdx].Get() : nullptr;
	if (!Mesh) return nullptr;
	UInstancedSkinnedMeshComponent* C = MakeSkinned(Mesh, Layer);
	// M3c: her AddInstances/RemoveInstances butun orneklerin sinirini yeniden hesapliyordu (CalcBounds ~1-5 ms/kare,
	// Bolu/Karadeniz ilk dolus). Havuz bileseni kamera cevresindeki +-60 km'yi kapsayan sabit sinir kullanir; Nanite
	// ornek basina GPU'da kirpar. Kok kaydirma dunya kokunu kameraya tasir -> sinir hep kamerayi icerir.
	if (CVarCoverFixedBounds.GetValueOnGameThread() != 0)
	{
		C->SetPrimitiveBoundsOverride(FBox(FVector(-6.0e6, -6.0e6, -1.0e6), FVector(6.0e6, 6.0e6, 1.0e6)));
	}
	SkinPool.Add(Key, C);
	return C;
}

void AAISimGroundCover::ReleaseCell(FCell& Cell)
{
	for (UPrimitiveComponent* C : Cell.Components)
	{
		if (C) C->DestroyComponent();
	}
	for (FCell::FSkinned& S : Cell.Skinned)
	{
		if (UInstancedSkinnedMeshComponent* C = S.Comp.Get()) C->RemoveInstances(S.Ids);
	}
	for (FCell::FStatic& S : Cell.Statics)
	{
		if (UInstancedStaticMeshComponent* C = S.Comp.Get()) C->RemoveInstancesById(S.Ids, false);
	}
	Cell.Components.Reset();
	Cell.Skinned.Reset();
	Cell.Statics.Reset();
}

bool AAISimGroundCover::BuildCell(const FIntPoint& Cell)
{
	UWorld* World = GetWorld();
	if (!World) return false;
	const double S = CellM;
	const FVector Center = AnchorEcef + AnchorE * ((Cell.X + 0.5) * S) + AnchorN * ((Cell.Y + 0.5) * S);
	const FVector CLlh = EcefToLlh(Center);
	uint8 Probe;
	if (!CoverAt(CLlh.X, CLlh.Y, Probe)) return false;       // karo henuz gelmedi; sonra tekrar
	float ProbeAllow, ProbeCanopy;
	if (!MaskAt(CLlh.X, CLlh.Y, ProbeAllow)) return false;
	if (!RasterAt(2, CLlh.X, CLlh.Y, 0.f, ProbeCanopy)) return false;
	bool bAnySurface = false;
	for (const FAISimCoverLayer& Ly : CoverLayers) bAnySurface |= Ly.bSurfacePlacement;
	double ProbeH = 0.0, ProbeSlope = 0.0;
	if (bAnySurface && SurfaceAt(CLlh.X, CLlh.Y, ProbeH, ProbeSlope) == 0) return false;   // yuzey karosu yolda
	// GR12: nokta katmanlarinin karolari gelmeden hucre kurulmaz (sonra yeniden denenir)
	for (const FAISimCoverLayer& Ly : CoverLayers)
	{
		if (Ly.PointsUrl.IsEmpty()) continue;
		FIntPoint PMin, PMax;
		CellPointTiles(Cell, PMin, PMax);
		bool bWait = false;
		for (int32 X = PMin.X; X <= PMax.X; ++X)
		{
			for (int32 Y = PMin.Y; Y <= PMax.Y; ++Y)
			{
				FPointTile* T = nullptr;
				bWait |= PointTileFor(Ly.PointsUrl, X, Y, T) == 0;
			}
		}
		if (bWait) return false;
	}
	FVector CellUp = FVector::ZeroVector;                                                     // isinsiz yerlesim icin
	bool bRaycastUsed = false;
	FCell NewCell;
	int32 Attempts = 0, Misses = 0;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(AISimGroundCover), false);
	for (int32 L = 0; L < CoverLayers.Num(); ++L)
	{
		const FAISimCoverLayer& Layer = CoverLayers[L];
		const int32 NumStatic = Layer.Meshes.Num();
		const bool bSkinned = CVarCoverSkinned.GetValueOnGameThread() != 0 || NumStatic == 0;
		const int32 NumMeshes = NumStatic + (bSkinned ? Layer.SkinnedMeshes.Num() : 0);
		if (NumMeshes == 0) continue;
		// nokta katmani: rastgele aday yok, ornekler veriden
		const bool bPoints = !Layer.PointsUrl.IsEmpty();
		static const bool bDetail = !FParse::Param(FCommandLine::Get(), TEXT("TRNoVerge"));
		const bool bGravel = bDetail && Layer.Name == TEXT("Cakil");
		const bool bGrass = bDetail && (Layer.Name == TEXT("Cim") || Layer.Name == TEXT("KuruOt"));
		static const bool bPatches = !FParse::Param(FCommandLine::Get(), TEXT("TRNoPlantPatches"));
		const bool bUnderstory = bDetail && bPatches && Layer.Name == TEXT("OrmanAlti");
		const int32 Candidates = bPoints ? 0 : FMath::Max(1, (int32)(Layer.Density * CVarCoverDensity.GetValueOnGameThread() * S * S / 100.0));
		TMap<int32, TArray<FTransform>> ByMesh;
		TMap<int32, TArray<float>> Seeds;                    // yonlu noktalar: ornek ozel verisi (renk)
		int32 St[6] = {0, 0, 0, 0, 0, 0};
		FString LastHit;   // kapak yok, agirlik, isin yok, etiket, egim, konan
		if (bPoints) St[5] = GatherPoints(Cell, L, NumStatic, NumMeshes, CellUp, ByMesh, Seeds);
		for (int32 i = 0; i < Candidates; ++i)
		{
			double Ox = Hash01(Cell.X, Cell.Y, L, i * 3) * S;
			double Oy = Hash01(Cell.X, Cell.Y, L, i * 3 + 1) * S;
			// Four clustered samples per six candidates. Each sample still
			// passes the full road, cover, elevation and slope checks.
			const bool bCluster = (bGrass || bGravel || bUnderstory) && i % 6 < 4;
			if (bCluster)
			{
				const double Radius = (bGravel ? 0.65 : (bUnderstory ? 2.7 : 1.35)) * FMath::Sqrt(Ox / S);
				double Sn, Cs;
				FMath::SinCos(&Sn, &Cs, Oy * (2.0 * PI / S));
				Ox = FMath::Fmod(S * (1.0 + Hash01(Cell.X, Cell.Y, L, -1 - 2 * (i / 6))) + Cs * Radius, S);
				Oy = FMath::Fmod(S * (1.0 + Hash01(Cell.X, Cell.Y, L, -2 - 2 * (i / 6))) + Sn * Radius, S);
			}
			const FVector P = AnchorEcef + AnchorE * (Cell.X * S + Ox) + AnchorN * (Cell.Y * S + Oy);
			const FVector Llh = EcefToLlh(P);
			uint8 Cls;
			if (!CoverAt(Llh.X, Llh.Y, Cls)) { ++St[0]; continue; }
			const bool bCanopy = Layer.CanopyMinM > 0.f;
			float CanopyH = 0.f;
			if (bCanopy)
			{
				RasterAt(2, Llh.X, Llh.Y, 0.f, CanopyH);   // komsu karo yoksa 0 (agac yok)
				if (CanopyH < Layer.CanopyMinM || (Layer.CanopyMaxM > 0.f && CanopyH > Layer.CanopyMaxM)) { ++St[1]; continue; }
			}
			if (Layer.OnlyClasses.Num() > 0 && !Layer.OnlyClasses.Contains((int32)Cls)) { ++St[1]; continue; }
			{
				bool bEx = false;
				for (const FVector4& B : ExcludeLonLatBoxes)
				{
					if (Llh.X >= B.X && Llh.Y >= B.Y && Llh.X <= B.Z && Llh.Y <= B.W) { bEx = true; break; }
				}
				if (bEx) { ++St[1]; continue; }
			}
			if (Layer.LonLatBoxes.Num() > 0)
			{
				bool bIn = false;
				for (const FVector4& B : Layer.LonLatBoxes)
				{
					if (Llh.X >= B.X && Llh.Y >= B.Y && Llh.X <= B.Z && Llh.Y <= B.W) { bIn = true; break; }
				}
				if (bIn == Layer.bInvertBoxes) { ++St[1]; continue; }
			}
			const FVector4 Mix = ClassMix(Cls);
			double W = bCanopy ? 1.0 : FMath::Clamp(Mix.X * Layer.ClassWeights.X + Mix.Y * Layer.ClassWeights.Y +
			                        Mix.Z * Layer.ClassWeights.Z + Mix.W * Layer.ClassWeights.W, 0.0, 1.0);
			float Verge = 0.f;
			if (Layer.MaskAvoid > 0.f)
			{
				float Allow = 1.f;
				bool bRoad = false;
				if (!MaskAt(Llh.X, Llh.Y, Allow, &bRoad, (bGrass || bGravel) ? &Verge : nullptr)) continue;
				// GR13: tasit yolu MaskAvoid < 1 katmanlarda da yasak (KentAgaci 0.5: kanopi yolun ustunu de kapliyor, roads
				// fiziksiz -> isin yolu atlayamiyor, agac yol ortasindaydi). Kaldirim/sert zemin eskisi gibi yumusak.
				if (bRoad) { ++St[1]; continue; }
				// G9: orman yolunun acik kenari agac alti degil cayirdir (isik alir): ot agirligi cayir karisimindan
				if (bGrass && bVergeStrip && Cls == 10 && !bCanopy)
				{
					const FVector4 Meadow(0.8, 0.5, 0.1, 0.2);
					W = FMath::Clamp(Meadow.X * Layer.ClassWeights.X + Meadow.Y * Layer.ClassWeights.Y +
					                 Meadow.Z * Layer.ClassWeights.Z + Meadow.W * Layer.ClassWeights.W, 0.0, 1.0);
				}
				if (bGravel && W > 0.0 && Cls != 50) W = FMath::Lerp(W, 1.0, (double)Verge);
				if (bGrass) W *= 1.0 - 0.45 * Verge;
				W *= 1.0 - Layer.MaskAvoid * (1.0 - Allow);
			}
			if (Hash01(Cell.X, Cell.Y, L, i * 3 + 2) >= W) { ++St[1]; continue; }
			// Three siblings share a species and growth stage. Keep one mixed sample
			// and two independent plants per six. Never change measured canopy heights.
			const bool bFamily = bPatches && bCluster && (bGrass || bUnderstory) && i % 6 < 3 && !bCanopy;
			const int32 Variant = bFamily ? i - i % 6 : i;
			float Growth = (float)Hash01(Cell.X, Cell.Y, L, i * 5 + 4);
			if (bFamily)
				Growth = FMath::Lerp(Growth, (float)Hash01(Cell.X, Cell.Y, L, Variant * 5 + 4), 0.72f);
			if (bPatches && bGrass) Growth *= 1.f - 0.85f * Verge;
			const float PlantScale = FMath::Lerp(Layer.MinScale, Layer.MaxScale, Growth);
			const int32 PlantMesh = (int32)(Hash01(Cell.X, Cell.Y, L, Variant * 11 + 7) * NumMeshes) % NumMeshes;
			double SurfH = 0.0, SurfSlope = 0.0;
			const int32 Surf = Layer.bSurfacePlacement ? SurfaceAt(Llh.X, Llh.Y, SurfH, SurfSlope) : -1;
			if (Surf == 0) { ++St[0]; continue; }
			if (Surf > 0)
			{
				// M3b: isinsiz -- taban z12 yuzeyi (aday basina 1 Cesium cagrisi, isin yok)
				if (CellUp.IsZero())
				{
					const FVector A0 = GeoCall(TEXT("TransformLongitudeLatitudeHeightPositionToUnreal"), FVector(CLlh.X, CLlh.Y, 0.0));
					const FVector A1 = GeoCall(TEXT("TransformLongitudeLatitudeHeightPositionToUnreal"), FVector(CLlh.X, CLlh.Y, 1000.0));
					CellUp = (A1 - A0).GetSafeNormal();
				}
				if (Layer.ElevRangeM.X < Layer.ElevRangeM.Y)
				{
					const double Lo = Layer.ElevRangeM.X, Hi = Layer.ElevRangeM.Y;
					const double Pin = FMath::Clamp(FMath::Min((SurfH - Lo) / 300.0 + 0.5, (Hi - SurfH) / 300.0 + 0.5), 0.0, 1.0);
					if (Hash01(Cell.X, Cell.Y, L, i * 13 + 9) >= Pin) { ++St[1]; continue; }
				}
				if (SurfSlope > Layer.MaxSlopeDeg) { ++St[4]; continue; }
				if (Layer.PreferSlopeAboveDeg > 0 && SurfSlope < Layer.PreferSlopeAboveDeg &&
				    Hash01(Cell.X, Cell.Y, L, i * 7 + 5) > 0.25) continue;
				const FVector Pos = GeoCall(TEXT("TransformLongitudeLatitudeHeightPositionToUnreal"), FVector(Llh.X, Llh.Y, SurfH));
				const FQuat AlignS = FQuat::FindBetweenNormals(FVector::UpVector, CellUp);
				const FQuat YawS(FVector::UpVector, Hash01(Cell.X, Cell.Y, L, i * 5 + 3) * 2.0 * PI);
				float ScS = PlantScale;
				if (bCanopy && Layer.CanopyRefM > 0.f)
				{
					ScS = FMath::Clamp(CanopyH / Layer.CanopyRefM * (0.88f + 0.24f * (float)Hash01(Cell.X, Cell.Y, L, i * 5 + 4)),
					                   Layer.MinScale, Layer.MaxScale);
				}
				ByMesh.FindOrAdd(PlantMesh).Add(FTransform(AlignS * YawS, Pos - CellUp * 3.0, FVector(ScS)));
				++St[5];
				continue;
			}
			bRaycastUsed = true;
			const FVector Top = GeoCall(TEXT("TransformLongitudeLatitudeHeightPositionToUnreal"), FVector(Llh.X, Llh.Y, 5000.0));
			const FVector Bottom = GeoCall(TEXT("TransformLongitudeLatitudeHeightPositionToUnreal"), FVector(Llh.X, Llh.Y, -500.0));
			FHitResult Hit;
			// Nesne turu sorgusu: yalniz WorldStatic (Cesium karolari). Kanal sorgusu kamera pawn'ina da carpar ->
			// agaclar kamera yuksekliginde havada kaliyordu (Bursa, Konya).
			if (!World->LineTraceSingleByObjectType(Hit, Top, Bottom, FCollisionObjectQueryParams(ECC_WorldStatic), Q)) { ++St[2]; continue; }
			if (AActor* A = Hit.GetActor())
			{
				if (LoggedCells < 12) LastHit = A->GetActorNameOrLabel();
				if (ShouldSkipActor(A)) { ++St[3]; continue; }
			}
			if (Layer.ElevRangeM.X < Layer.ElevRangeM.Y)
			{
				const double Hm = GeoCall(TEXT("TransformUnrealPositionToLongitudeLatitudeHeight"), Hit.ImpactPoint).Z;
				// sinirda sert cizgi olmasin: +-150 m'lik gecis bandi
				const double Lo = Layer.ElevRangeM.X, Hi = Layer.ElevRangeM.Y;
				const double Pin = FMath::Clamp(FMath::Min((Hm - Lo) / 300.0 + 0.5, (Hi - Hm) / 300.0 + 0.5), 0.0, 1.0);
				if (Hash01(Cell.X, Cell.Y, L, i * 13 + 9) >= Pin) { ++St[1]; continue; }
			}
			const FVector Up = (Top - Bottom).GetSafeNormal();
			const double Slope = FMath::RadiansToDegrees(FMath::Acos(FVector::DotProduct(Hit.ImpactNormal, Up)));
			if (Slope > Layer.MaxSlopeDeg) { ++St[4]; continue; }
			if (Layer.PreferSlopeAboveDeg > 0 && Slope < Layer.PreferSlopeAboveDeg &&
			    Hash01(Cell.X, Cell.Y, L, i * 7 + 5) > 0.25) continue;
			const FVector Axis = Layer.bAlignToSlope ? FMath::Lerp(Up, FVector(Hit.ImpactNormal), 0.7).GetSafeNormal() : Up;
			const FQuat Align = FQuat::FindBetweenNormals(FVector::UpVector, Axis);
			const FQuat Yaw(FVector::UpVector, Hash01(Cell.X, Cell.Y, L, i * 5 + 3) * 2.0 * PI);
			float Sc = PlantScale;
			if (bCanopy && Layer.CanopyRefM > 0.f)
			{
				// gercek yukseklik (+-%12 cesitlilik)
				Sc = FMath::Clamp(CanopyH / Layer.CanopyRefM * (0.88f + 0.24f * (float)Hash01(Cell.X, Cell.Y, L, i * 5 + 4)),
				                  Layer.MinScale, Layer.MaxScale);
			}
			const int32 MeshIdx = PlantMesh;
			ByMesh.FindOrAdd(MeshIdx).Add(FTransform(Align * Yaw, Hit.ImpactPoint - Up * 3.0, FVector(Sc)));
			++St[5];
		}
		Attempts += Candidates - St[0] - St[1];
		Misses += St[2];
		if (LoggedCells < 12)
		{
			UE_LOG(LogTemp, Display, TEXT("GROUNDCOVER %s cell(%d,%d) %s aday=%d kapakYok=%d agirlik=%d isinYok=%d etiket=%d egim=%d konan=%d isabet=%s"),
			       *GetActorNameOrLabel(), Cell.X, Cell.Y, *Layer.Name, Candidates, St[0], St[1], St[2], St[3], St[4], St[5], *LastHit);
		}
		for (auto& Pair : ByMesh)
		{
			if (Pair.Key < NumStatic)
			{
				UStaticMesh* Mesh = Layer.Meshes[Pair.Key];
				if (!Mesh) continue;
				if (CVarCoverPool.GetValueOnGameThread() != 0 || (Layer.bPointOriented && CVarCoverOrientPool.GetValueOnGameThread() != 0))
				{
					UInstancedStaticMeshComponent* C = PooledStatic(L, Pair.Key);
					if (!C) continue;
					TArray<FPrimitiveInstanceId> Ids = C->AddInstancesById(Pair.Value, true, false);
					if (const TArray<float>* Sd = Seeds.Find(Pair.Key); Sd && Sd->Num() == Ids.Num()) C->SetCustomDataById(Ids, *Sd);
					NewCell.Statics.Add({C, MoveTemp(Ids)});
				}
				else
				{
					UHierarchicalInstancedStaticMeshComponent* C = MakeComponent(Mesh, Layer);
					C->AddInstances(Pair.Value, false, true);
					if (const TArray<float>* Sd = Seeds.Find(Pair.Key); Sd && Sd->Num() == Pair.Value.Num())
					{
						for (int32 i = 0; i < Sd->Num(); ++i) C->SetCustomDataValue(i, 0, (*Sd)[i], false);
						C->MarkRenderStateDirty();
					}
					NewCell.Components.Add(C);
				}
			}
			else
			{
				UInstancedSkinnedMeshComponent* C = PooledSkinned(L, Pair.Key - NumStatic);
				if (!C) continue;
				TArray<int32> Anim;
				Anim.Init(0, Pair.Value.Num());
				NewCell.Skinned.Add({C, C->AddInstances(Pair.Value, Anim, true, true)});
			}
			NewCell.Instances += Pair.Value.Num();
		}
	}
	++LoggedCells;
	// Arazi henuz yuklenmemis (isinlar bosa gidiyor): hucreyi at, sonra yeniden dene (en fazla 8 kez).
	int32& Tries = Retries.FindOrAdd(Cell);
	if (Attempts > 4 && Misses * 3 > Attempts && ++Tries < 8)
	{
		ReleaseCell(NewCell);
		return false;
	}
	NewCell.bProvisional = bRaycastUsed && !TilesSettled();   // yuzey izgarasi Cesium LOD'una bagli degil
	InstanceCount += NewCell.Instances;
	Cells.Add(Cell, MoveTemp(NewCell));
	return true;
}

int32 AAISimGroundCover::PointTileFor(const FString& Url, int32 X, int32 Y, FPointTile*& Out)
{
	Out = nullptr;
	const FString Key = FString::Printf(TEXT("%s%d-%d.bin"), *Url, X, Y);
	if (FPointTile* T = PointTiles.Find(Key))
	{
		Out = T;
		return 1;
	}
	if (PointMissing.Contains(Key)) return -1;
	if (PointPending.Contains(Key)) return 0;
	if (PointTiles.Num() > 48) PointTiles.Empty();          // ~60 KB/karo; ucusta sinirsiz buyumesin
	if (PointMissing.Num() > 4096) PointMissing.Empty();
	PointPending.Add(Key);
	TWeakObjectPtr<AAISimGroundCover> Self(this);
	FTRFetch::GetBytes(Key, [Self, Key, X, Y](bool bOk, TArray<uint8>&& B)
	{
		AAISimGroundCover* G = Self.Get();
		if (!G) return;
		G->PointPending.Remove(Key);
		uint32 N = 0;
		if (bOk && B.Num() >= 8 && FMemory::Memcmp(B.GetData(), "TRP1", 4) == 0) FMemory::Memcpy(&N, B.GetData() + 4, 4);
		if (N == 0 || B.Num() != 8 + (int64)kPointRecord * N)
		{
			G->PointMissing.Add(Key);                          // agacsiz karo dosyasi yazilmaz (404 = bos)
			return;
		}
		FPointTile T;
		T.LonLat.Reserve(N);
		T.Ground.Reserve(N);
		T.Height.Reserve(N);
		T.Species.Reserve(N);
		T.Dir.Reserve(N);
		T.Ecef.Reserve(N);
		const double Z = double(1 << kPointZoom);
		for (uint32 i = 0; i < N; ++i)
		{
			const uint8* R = B.GetData() + 8 + (int64)kPointRecord * i;
			uint16 Fx, Fy, Hcm;
			float Gz;
			FMemory::Memcpy(&Fx, R, 2);
			FMemory::Memcpy(&Fy, R + 2, 2);
			FMemory::Memcpy(&Gz, R + 4, 4);
			FMemory::Memcpy(&Hcm, R + 10, 2);
			const double Lon = (X + Fx / 65535.0) / Z * 360.0 - 180.0;
			const double Lat = FMath::RadiansToDegrees(FMath::Atan(std::sinh(PI * (1.0 - 2.0 * (Y + Fy / 65535.0) / Z))));
			T.LonLat.Add(FVector2D(Lon, Lat));
			T.Ground.Add(Gz);
			T.Height.Add(Hcm / 100.f);
			T.Species.Add(R[8]);
			T.Dir.Add(R[9]);
			T.Ecef.Add(LlhToEcef(Lon, Lat, 0.0));
		}
		G->PointTiles.Add(Key, MoveTemp(T));
	});
	return 0;
}

void AAISimGroundCover::CellPointTiles(const FIntPoint& Cell, FIntPoint& Min, FIntPoint& Max) const
{
	Min = FIntPoint(MAX_int32, MAX_int32);
	Max = FIntPoint(MIN_int32, MIN_int32);
	const double S = CellM, Z = double(1 << kPointZoom);
	for (int32 c = 0; c < 4; ++c)
	{
		const FVector Llh = EcefToLlh(AnchorEcef + AnchorE * ((Cell.X + (c & 1)) * S) + AnchorN * ((Cell.Y + (c >> 1)) * S));
		const double La = FMath::DegreesToRadians(Llh.Y);
		const FIntPoint T((int32)((Llh.X + 180.0) / 360.0 * Z),
		                  (int32)((1.0 - FMath::Loge(FMath::Tan(La) + 1.0 / FMath::Cos(La)) / PI) / 2.0 * Z));
		Min = Min.ComponentMin(T);
		Max = Max.ComponentMax(T);
	}
}

float AAISimGroundCover::MeshTop(const UObject* Mesh)
{
	if (!Mesh) return 0.f;
	if (const float* F = MeshTopCm.Find(Mesh)) return *F;
	FBoxSphereBounds B(ForceInit);
	if (const UStaticMesh* Sm = Cast<UStaticMesh>(Mesh)) B = Sm->GetBounds();
	else if (const USkeletalMesh* Sk = Cast<USkeletalMesh>(Mesh)) B = Sk->GetBounds();
	const float Top = (float)(B.Origin.Z + B.BoxExtent.Z);
	MeshTopCm.Add(Mesh, Top);
	return Top;
}

int32 AAISimGroundCover::GatherPoints(const FIntPoint& Cell, int32 LayerIdx, int32 NumStatic, int32 NumMeshes, FVector& CellUp,
                                      TMap<int32, TArray<FTransform>>& ByMesh, TMap<int32, TArray<float>>& Seeds)
{
	const FAISimCoverLayer& Layer = CoverLayers[LayerIdx];
	const double S = CellM;
	FIntPoint Min, Max;
	CellPointTiles(Cell, Min, Max);
	int32 Placed = 0;
	FVector East = FVector::ZeroVector, North = FVector::ZeroVector;   // yonlu noktalar icin yerel eksenler (hucre basina)
	for (int32 X = Min.X; X <= Max.X; ++X)
	{
		for (int32 Y = Min.Y; Y <= Max.Y; ++Y)
		{
			FPointTile* T = nullptr;
			if (PointTileFor(Layer.PointsUrl, X, Y, T) != 1) continue;
			// karo noktalari capa izgarasinin hucrelerine (BuildCell ile ayni bolme); capa degisince yeniden
			if (T->BucketVersion != AnchorVersion)
			{
				T->Buckets.Reset();
				for (int32 k = 0; k < T->Ecef.Num(); ++k)
				{
					const FVector D = T->Ecef[k] - AnchorEcef;
					T->Buckets.FindOrAdd(FIntPoint(FMath::FloorToInt32(FVector::DotProduct(D, AnchorE) / S),
					                               FMath::FloorToInt32(FVector::DotProduct(D, AnchorN) / S))).Add(k);
				}
				T->BucketVersion = AnchorVersion;
			}
			const TArray<int32>* Idx = T->Buckets.Find(Cell);
			if (!Idx) continue;
			for (const int32 k : *Idx)
			{
				if (Layer.PointSpecies.Num() > 0 && !Layer.PointSpecies.Contains((int32)T->Species[k])) continue;
				const double Lon = T->LonLat[k].X, Lat = T->LonLat[k].Y;
				bool bSkip = false;
				for (const FVector4& B : ExcludeLonLatBoxes)
				{
					if (Lon >= B.X && Lat >= B.Y && Lon <= B.Z && Lat <= B.W) { bSkip = true; break; }
				}
				if (!bSkip && Layer.LonLatBoxes.Num() > 0)
				{
					bool bIn = false;
					for (const FVector4& B : Layer.LonLatBoxes)
					{
						if (Lon >= B.X && Lat >= B.Y && Lon <= B.Z && Lat <= B.W) { bIn = true; break; }
					}
					bSkip = bIn == Layer.bInvertBoxes;
				}
				if (bSkip) continue;
				if (CellUp.IsZero())
				{
					const FVector A0 = GeoCall(TEXT("TransformLongitudeLatitudeHeightPositionToUnreal"), FVector(Lon, Lat, 0.0));
					const FVector A1 = GeoCall(TEXT("TransformLongitudeLatitudeHeightPositionToUnreal"), FVector(Lon, Lat, 1000.0));
					CellUp = (A1 - A0).GetSafeNormal();
				}
				const int64 Hx = (int64)(Lon * 1e7), Hy = (int64)(Lat * 1e7);
				const int32 MeshIdx = (int32)(Hash01(Hx, Hy, LayerIdx, 7) * NumMeshes) % NumMeshes;
				if (Layer.bPointOriented)
				{
					const FVector P0 = GeoCall(TEXT("TransformLongitudeLatitudeHeightPositionToUnreal"), FVector(Lon, Lat, T->Ground[k]));
					if (East.IsZero())
					{
						const FVector P1 = GeoCall(TEXT("TransformLongitudeLatitudeHeightPositionToUnreal"), FVector(Lon + 1.0e-3, Lat, T->Ground[k]));
						East = (P1 - P0).GetSafeNormal();
						North = FVector::CrossProduct(East, CellUp).GetSafeNormal();         // UE sol el: E x U = N
						const FVector P2 = GeoCall(TEXT("TransformLongitudeLatitudeHeightPositionToUnreal"), FVector(Lon, Lat + 1.0e-3, T->Ground[k]));
						if (FVector::DotProduct(North, P2 - P0) < 0.0) North = -North;
					}
					double Sh, Ch, Sp, Cp;
					FMath::SinCos(&Sh, &Ch, T->Dir[k] * (2.0 * PI / 256.0));
					const uint16 Raw = (uint16)FMath::RoundToInt32(T->Height[k] * 100.f);
					FMath::SinCos(&Sp, &Cp, FMath::DegreesToRadians((int16)Raw * 0.01));
					const FVector Fwd = (East * Sh + North * Ch) * Cp + CellUp * Sp;
					ByMesh.FindOrAdd(MeshIdx).Add(FTransform(FRotationMatrix::MakeFromXZ(Fwd, CellUp).ToQuat(), P0, FVector::OneVector));
					Seeds.FindOrAdd(MeshIdx).Add(Layer.Name.StartsWith(TEXT("Park_")) ? TRPlates::Encode(TRPlates::Nearest(Lon, Lat), (float)SeedHash(Hx, Hy)) : (float)SeedHash(Hx, Hy));
					++Placed;
					continue;
				}
				const UObject* Mesh = MeshIdx < NumStatic ? (const UObject*)Layer.Meshes[MeshIdx].Get()
				                                          : (const UObject*)Layer.SkinnedMeshes[MeshIdx - NumStatic].Get();
				const float Top = MeshTop(Mesh);
				const float Sc = Top > 100.f ? FMath::Clamp(T->Height[k] * 100.f / Top, Layer.MinScale, Layer.MaxScale)
				                             : FMath::Lerp(Layer.MinScale, Layer.MaxScale, (float)Hash01(Hx, Hy, LayerIdx, 4));
				// kit agaci ile ayni: zemin - 0.3 m (build_street_trees.py)
				const FVector Pos = GeoCall(TEXT("TransformLongitudeLatitudeHeightPositionToUnreal"), FVector(Lon, Lat, T->Ground[k] - 0.3));
				const FQuat Align = FQuat::FindBetweenNormals(FVector::UpVector, CellUp);
				const FQuat Yaw(FVector::UpVector, Hash01(Hx, Hy, LayerIdx, 3) * 2.0 * PI);
				const float W = Sc * Layer.PointWidthScale;
				ByMesh.FindOrAdd(MeshIdx).Add(FTransform(Align * Yaw, Pos, FVector(W, W, Sc)));
				++Placed;
			}
		}
	}
	return Placed;
}

void AAISimGroundCover::UpdateKitHide(const FVector& Cam, double RadiusM)
{
	UWorld* World = GetWorld();
	const double Now = World->GetRealTimeSeconds();
	if (!HideTileset.IsValid() && Now - LastHideScan > 3.0)
	{
		LastHideScan = Now;
		TArray<AActor*> Ts;
		FTRGeo::GetTilesets(World, Ts);
		for (AActor* T : Ts)
		{
			if (FTRGeo::LayerOf(T) == HideTilesetLayer.ToLower()) { HideTileset = T; break; }
		}
	}
	AActor* Tileset = HideTileset.Get();
	if (!Tileset) return;
	if (CVarCoverKitHide.GetValueOnGameThread() == 0) RadiusM = 0.0;
	const double R = RadiusM * 100.0;
	const double Keep = R + 500.0;                          // geri acma histerezisi 5 m (sinirda titresmesin)
	TArray<UInstancedStaticMeshComponent*> Comps;
	Tileset->GetComponents(Comps);
	TArray<TPair<int32, FTransform>> Changes;
	for (UInstancedStaticMeshComponent* C : Comps)
	{
		const TWeakObjectPtr<UInstancedStaticMeshComponent> Key(C);
		FKitComp* K = KitHidden.Find(Key);
		const bool bNear = R > 0.0 && FVector::Dist(C->Bounds.Origin, Cam) - C->Bounds.SphereRadius < Keep;
		if (!bNear)
		{
			if (!K) continue;
			if (K->Hidden.Num() == 0)
			{
				KitHidden.Remove(Key);                          // uzaklasti: konum onbellegini birak
				continue;
			}
		}
		const int32 N = C->GetInstanceCount();
		if (!K) K = &KitHidden.Add(Key);
		if (K->Local.Num() != N)
		{
			// Cesium ornekleri bilesen kurulurken bir kez yazar; gizlenmis olanin konumu ozgun donusumden
			K->Local.SetNumUninitialized(N);
			for (int32 i = 0; i < N; ++i)
			{
				FTransform T;
				const FTransform* Orig = K->Hidden.Find(i);
				K->Local[i] = Orig ? Orig->GetLocation() : (C->GetInstanceTransform(i, T, false) ? T.GetLocation() : FVector(1e12));
			}
		}
		const FMatrix Ct = C->GetComponentTransform().ToMatrixWithScale();
		Changes.Reset();
		for (int32 i = 0; i < N; ++i)
		{
			const double D = FVector::Dist(Ct.TransformPosition(K->Local[i]), Cam);
			if (D < R)
			{
				if (K->Hidden.Contains(i)) continue;
				FTransform Local;
				if (!C->GetInstanceTransform(i, Local, false)) continue;
				K->Hidden.Add(i, Local);
				FTransform Tiny = Local;
				Tiny.SetScale3D(Local.GetScale3D() * 1e-3);     // sifir olcek degil (dejenere donusum)
				Changes.Add({i, Tiny});
				++KitHiddenCount;
			}
			else if (D > Keep && K->Hidden.Num() > 0)
			{
				FTransform Orig;
				if (!K->Hidden.RemoveAndCopyValue(i, Orig)) continue;
				Changes.Add({i, Orig});
				--KitHiddenCount;
			}
		}
		for (int32 j = 0; j < Changes.Num(); ++j)
		{
			C->UpdateInstanceTransform(Changes[j].Key, Changes[j].Value, false, j == Changes.Num() - 1, true);
		}
	}
	for (auto It = KitHidden.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid())
		{
			KitHiddenCount -= It.Value().Hidden.Num();        // karo bosaltildi: ornekleri Cesium ile gitti
			It.RemoveCurrent();
		}
	}
}

bool AAISimGroundCover::ShouldSkipActor(AActor* A)
{
	if (const bool* Hit = SkipCache.Find(A)) return *Hit;
	// paketli oyunda etiket yok (AGENTS kural 1): tileset Url klasoru da denetlenir (street_furniture, roads ...)
	const FString Label = A->GetActorNameOrLabel();
	FString Url;
	if (const FStrProperty* P = CastField<FStrProperty>(A->GetClass()->FindPropertyByName(TEXT("Url")))) Url = P->GetPropertyValue_InContainer(A);
	bool bSkip = false;
	for (const FString& Sk : SkipActorLabels)
	{
		if (Label.Contains(Sk) || (!Url.IsEmpty() && Url.Contains(Sk, ESearchCase::IgnoreCase))) { bSkip = true; break; }
	}
	SkipCache.Add(A, bSkip);
	return bSkip;
}

bool AAISimGroundCover::TilesSettled()
{
	// fizik mesh'leri (yol) yuklemeden biraz sonra gelir: 4 s kesintisiz oturmus olmali
	UWorld* World = GetWorld();
	const double Now = World->GetRealTimeSeconds();
	const bool bRaw = TilesSettledRaw();
	if (!bRaw) { SettledSince = -1.0; return false; }
	if (SettledSince < 0.0) SettledSince = Now;
	return Now - SettledSince > 4.0;
}

bool AAISimGroundCover::TilesSettledRaw()
{
	UWorld* World = GetWorld();
	const double Now = World->GetRealTimeSeconds();
	if (Now - LastTilesetScan > 3.0)
	{
		LastTilesetScan = Now;
		Tilesets.Reset();
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			for (UClass* C = It->GetClass(); C; C = C->GetSuperClass())
			{
				if (C->GetName() == TEXT("Cesium3DTileset")) { Tilesets.Add(*It); break; }
			}
		}
	}
	for (const TWeakObjectPtr<AActor>& T : Tilesets)
	{
		AActor* A = T.Get();
		if (!A || A->IsHidden()) continue;
		if (const FFloatProperty* P = FindFProperty<FFloatProperty>(A->GetClass(), TEXT("LoadProgress")))
		{
			if (P->GetPropertyValue_InContainer(A) < 99.f) return false;
		}
	}
	return true;
}

void AAISimGroundCover::ClearAll()
{
	for (auto& Pair : Cells) ReleaseCell(Pair.Value);
	Cells.Reset();
	Retries.Reset();
	InstanceCount = 0;
}

bool AAISimGroundCover::ApplyQualityChange()
{
	const FVector4f Q(CoverRadiusScale(), CVarCoverDensity.GetValueOnGameThread(), (float)CVarCoverSkinned.GetValueOnGameThread(),
	                  (float)CVarCoverShadows.GetValueOnGameThread());
	const float CS = FMath::Clamp(CVarCoverCellScale.GetValueOnGameThread(), 0.5f, 4.f);
	if (Q == AppliedQuality && CS == AppliedCellScale) return false;
	const bool bFirst = AppliedQuality.X < 0.f;
	AppliedQuality = Q;
	AppliedCellScale = CS;
	CellM = CellSizeM * CS;
	++AnchorVersion;                                        // nokta kovalari yeni hucre boyuna
	if (bFirst) return false;
	// yaricap/golge havuz bilesenlerinde de sabit: hucreler + havuz yeniden
	ClearAll();
	for (auto& Pair : SkinPool)
	{
		if (IsValid(Pair.Value)) Pair.Value->DestroyComponent();
	}
	SkinPool.Reset();
	for (auto& Pair : StaticPool)
	{
		if (IsValid(Pair.Value)) Pair.Value->DestroyComponent();
	}
	StaticPool.Reset();
	UE_LOG(LogTemp, Log, TEXT("GROUNDCOVER %s kalite: yaricap x%.2f yogunluk x%.2f iskeletli %d golge %d hucre %.0f m -> yeniden kuruluyor"),
	       *GetActorNameOrLabel(), Q.X, Q.Y, (int32)Q.Z, (int32)Q.W, CellM);
	return true;
}

void AAISimGroundCover::BeginPlay()
{
	Super::BeginPlay();
	if (UTRFloraSubsystem::IsActive())
	{
		// Yakin ot, cali ve tasi TRFlora cizer. Cim yalniz kentte, ormanda ve sulak yerde kalir.
		static const TSet<FString> Replaced = {TEXT("KuruOt"), TEXT("Cakil"), TEXT("Kaya"), TEXT("Cali"), TEXT("OrtaKuruTutam"), TEXT("OrtaCimTutam"), TEXT("OrtaCali")};
		CoverLayers.RemoveAll([](const FAISimCoverLayer& L) { return Replaced.Contains(L.Name); });
		for (FAISimCoverLayer& L : CoverLayers) if (L.Name == TEXT("Cim")) L.OnlyClasses = {10, 50, 90, 95};
	}
	if (CoverLayers.Num() > 0 && CoverLayers[0].PointsUrl.Contains(TEXT("/streetprops/"))) AddScenery();
	// park eden araclar: turler seviyeden degil filo tablosundan (TRTrafficFleet.inl; Tools/gen_vehicle_fleet.py) kurulur,
	// filo degisince seviyeyi yeniden kaydetmek gerekmez. Tur kodu = tablodaki sira.
	if (CoverLayers.Num() == 0 || !CoverLayers[0].PointsUrl.Contains(TEXT("/parkedcars/"))) return;
	const FAISimCoverLayer Proto = CoverLayers[0];
	TArray<FAISimCoverLayer> Fleet;
	const TArray<FString> Names = UTRTrafficSubsystem::FleetNames();
	for (int32 i = 0; i < Names.Num(); ++i)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *UTRTrafficSubsystem::FleetMeshPath(Names[i]));
		if (!Mesh) continue;
		FAISimCoverLayer& L = Fleet.Add_GetRef(Proto);
		L.Name = TEXT("Park_") + Names[i];
		L.Meshes.Reset();
		L.Meshes.Add(Mesh);
		L.PointSpecies = {i};
		if (UStaticMesh* Glass = LoadObject<UStaticMesh>(nullptr, *UTRTrafficSubsystem::FleetGlassPath(Names[i])))      // yakindaki saydam cam
		{
			FAISimCoverLayer G = L;
			G.Name = TEXT("Park_cam_") + Names[i];
			G.Meshes = {Glass};
			G.RadiusM = 60.f;
			G.bCastShadow = false;
			Fleet.Add(MoveTemp(G));
		}
	}
	if (Fleet.Num() > 0) CoverLayers = MoveTemp(Fleet);
}

void AAISimGroundCover::AddScenery()
{
	FString Text;
	TSharedPtr<FJsonObject> Json;
	const TArray<TSharedPtr<FJsonValue>>* Items = nullptr;
	const FString Path = FPaths::ProjectDir() / TEXT("Data/cevre.json");
	if (!FFileHelper::LoadFileToString(Text, *Path) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Json) || !Json->TryGetArrayField(TEXT("modeller"), Items))
	{
		UE_LOG(LogTemp, Error, TEXT("GROUNDCOVER çevre tablosu okunamadı: %s"), *Path);
		return;
	}
	FAISimCoverLayer Proto = CoverLayers[0];
	Proto.PointsUrl.ReplaceInline(TEXT("/streetprops/"), TEXT("/cevre/"));
	TArray<FAISimCoverLayer> Far;
	TSet<int32> Renewed;
	constexpr float NearM = 300.f;      // bundan uzağa görünenler iri hücreli ayrı aktörde durur: hücre sayısı yarıçapın karesiyle artar
	for (const TSharedPtr<FJsonValue>& Value : *Items)
	{
		const FJsonObject& J = *Value->AsObject();
		const FString Place = J.GetStringField(TEXT("yer")), Name = J.GetStringField(TEXT("ad"));
		if (Place != TEXT("streetprops") && Place != TEXT("cevre")) continue;
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *(TEXT("/Game/Cevre/SM_") + Name));
		if (!Mesh)
		{
			UE_LOG(LogTemp, Error, TEXT("GROUNDCOVER %s modeli yok (ecisim.ps1 cevre)"), *Name);
			continue;
		}
		const int32 Kind = J.GetIntegerField(TEXT("kod"));
		const float Radius = J.GetNumberField(TEXT("yaricap"));
		if (Place == TEXT("streetprops"))
		{
			FAISimCoverLayer* L = CoverLayers.FindByPredicate([Kind](const FAISimCoverLayer& E) { return E.PointSpecies.Contains(Kind) && E.PointsUrl.Contains(TEXT("/streetprops/")); });
			if (!L) continue;
			bool bKeep = false;
			J.TryGetBoolField(TEXT("eskisiyle"), bKeep);
			if (!bKeep && !Renewed.Contains(Kind)) L->Meshes.Reset();
			Renewed.Add(Kind);
			L->Meshes.Add(Mesh);
			L->RadiusM = FMath::Max(L->RadiusM, Radius);
			continue;
		}
		FAISimCoverLayer& L = (Radius > NearM ? Far : CoverLayers).Add_GetRef(Proto);
		L.Name = TEXT("Cevre_") + Name;
		L.Meshes = {Mesh};
		L.PointSpecies = {Kind};
		L.RadiusM = Radius;
		L.bCastShadow = true;
	}
	if (Far.IsEmpty()) return;
	FActorSpawnParameters Params;
	Params.Template = this;
	Params.bDeferConstruction = true;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AAISimGroundCover* Other = GetWorld()->SpawnActor<AAISimGroundCover>(GetClass(), GetActorTransform(), Params);
	if (!Other) return;
	Other->CoverLayers = MoveTemp(Far);
	Other->CellSizeM = 512.f;
	Other->MaxAglM = 3500.f;
	Other->FinishSpawning(GetActorTransform());
}

void AAISimGroundCover::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UWorld* World = GetWorld();
	if (!bEnabled || !World || World->ViewLocationsRenderedLastFrame.Num() == 0 || CoverLayers.Num() == 0) return;
	if (!FindGeoreference()) return;
	ApplyQualityChange();
	const APlayerController* const Viewer = FTRGeo::HasFocus() ? World->GetFirstPlayerController() : nullptr;
	const FVector Cam = Viewer ? FTRGeo::GetViewLocation(*Viewer) : World->ViewLocationsRenderedLastFrame[0];
	const FVector Llh = GeoCall(TEXT("TransformUnrealPositionToLongitudeLatitudeHeight"), Cam);
	const FVector CamEcef = LlhToEcef(Llh.X, Llh.Y, 0.0);
	if (!bHasAnchor || FVector::Dist(CamEcef, AnchorEcef) > 20000.0)
	{
		ClearAll();
		AnchorEcef = CamEcef;
		const double Lo = FMath::DegreesToRadians(Llh.X), La = FMath::DegreesToRadians(Llh.Y);
		AnchorE = FVector(-FMath::Sin(Lo), FMath::Cos(Lo), 0.0);
		AnchorN = FVector(-FMath::Sin(La) * FMath::Cos(Lo), -FMath::Sin(La) * FMath::Sin(Lo), FMath::Cos(La));
		bHasAnchor = true;
		++AnchorVersion;                                    // nokta kovalari yeni izgaraya
	}
	float MaxRadius = 0.f, PointRadius = 0.f;
	const float RS = CoverRadiusScale();
	for (const FAISimCoverLayer& L : CoverLayers)
	{
		MaxRadius = FMath::Max(MaxRadius, L.RadiusM * RS);
		if (!L.PointsUrl.IsEmpty()) PointRadius = FMath::Max(PointRadius, L.RadiusM * RS);
	}
	const bool bKitHide = !HideTilesetLayer.IsEmpty() && PointRadius > 0.f;
	// yuksekte (> 2x yaricap) ortu gereksiz. 11 Ekim: esik deniz seviyesinden (Llh.Z < 2500) degil yerden yukseklik:
	// 1000-2000 m kotlu ormanlarda (Bolu, Karadeniz) birkac yuz m AGL'de bile yakin agaclar hic kurulmuyordu; uzak orman
	// katmani 0.95-1.2 km icinde soldugu icin yaklasinca agaclar "yok oluyordu".
	{
		double Gh = 0.0, Gs = 0.0;
		if (SurfaceAt(Llh.X, Llh.Y, Gh, Gs) == 1) LastGroundM = Gh;
	}
	const bool bLow = Llh.Z - LastGroundM < (MaxAglM > 0.f ? (double)MaxAglM : FMath::Max(2500.0, 2.0 * (double)MaxRadius));
	const FVector D = CamEcef - AnchorEcef;
	const double Ce = FVector::DotProduct(D, AnchorE) / CellM;
	const double Cn = FVector::DotProduct(D, AnchorN) / CellM;
	const int32 R = FMath::CeilToInt(MaxRadius / CellM);
	// uzak hucreleri sil
	TArray<FIntPoint> Drop;
	for (auto& Pair : Cells)
	{
		const double Dx = Pair.Key.X + 0.5 - Ce, Dy = Pair.Key.Y + 0.5 - Cn;
		if (!bLow || FMath::Sqrt(Dx * Dx + Dy * Dy) > R + 1.5) Drop.Add(Pair.Key);
	}
	for (const FIntPoint& K : Drop)
	{
		ReleaseCell(Cells[K]);
		InstanceCount -= Cells[K].Instances;
		Cells.Remove(K);
	}
	if (!bLow)
	{
		if (bKitHide) UpdateKitHide(Cam, 0.0);              // kit agaclarini geri ac
		return;
	}
	// kaba LOD'da kurulan hucreler: karolar oturunca (her karede birkac tane) sil -> ince araziye yeniden kurulur
	if (TilesSettled())
	{
		int32 Redo = 0;
		TArray<FIntPoint> Prov;
		for (auto& Pair : Cells)
		{
			if (Pair.Value.bProvisional) Prov.Add(Pair.Key);
			if (Prov.Num() >= CellsPerFrame) break;
		}
		for (const FIntPoint& K : Prov)
		{
			ReleaseCell(Cells[K]);
			InstanceCount -= Cells[K].Instances;
			Cells.Remove(K);
			Retries.Remove(K);
			++Redo;
		}
		if (Redo > 0) LastBuildTime = -1000.0;
	}
	// yeni hucreler: en yakindan baslayarak
	TArray<TPair<double, FIntPoint>> Want;
	for (int32 i = -R; i <= R; ++i)
	{
		for (int32 j = -R; j <= R; ++j)
		{
			const FIntPoint K((int32)FMath::FloorToDouble(Ce) + i, (int32)FMath::FloorToDouble(Cn) + j);
			const double Dx = K.X + 0.5 - Ce, Dy = K.Y + 0.5 - Cn;
			const double Dist = FMath::Sqrt(Dx * Dx + Dy * Dy);
			if (Dist <= R && !Cells.Contains(K)) Want.Add(TPair<double, FIntPoint>(Dist, K));
		}
	}
	Want.Sort([](const TPair<double, FIntPoint>& A, const TPair<double, FIntPoint>& B) { return A.Key < B.Key; });
	if (bKitHide)
	{
		// GR12: kit agaci yalniz butun hucreleri kurulmus yaricapta gizlenir (en yakin eksik hucrenin merkezi - yarim
		// kosegen) ve nokta agaclarinin kirpma mesafesinin 15 m icinde (orada ikisi de gorunur, bosluk olmaz)
		double HideR = PointRadius - 15.0;
		if (Want.Num() > 0) HideR = FMath::Min(HideR, (Want[0].Key - 0.75) * CellM);
		UpdateKitHide(Cam, FMath::Max(0.0, HideR));
	}
	if (Want.Num() == 0) return;
	// 11 Ekim: karolar oturmadan da her karede kur. Eski kapi (oturmamissa MaxWaitForTilesSeconds'ta bir parti) hareket
	// halinde surekli kapali kaliyordu: uzak orman 0.95 km icinde soldugu icin yaklasinca agaclar ~10 s yok oluyordu.
	// Yuzey yerlesimi Cesium LOD'una bagli degil; isinli (kent) hucreler bProvisional olur, oturunca yeniden kurulur.
	LastBuildTime = World->GetRealTimeSeconds();
	int32 Built = 0, Tried = 0;
	const double T0 = FPlatformTime::Seconds();
	for (const auto& W : Want)
	{
		if (Built >= CellsPerFrame || Tried++ >= CellsPerFrame * 3) break;
		if (Tried > 1 && (FPlatformTime::Seconds() - T0) * 1000.0 > BuildBudgetMs) break;   // c28: kare suresi siniri
		if (BuildCell(W.Value)) ++Built;
	}
}

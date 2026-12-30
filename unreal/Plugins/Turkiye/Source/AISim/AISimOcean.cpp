#include "AISimOcean.h"

#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "HAL/IConsoleManager.h"
#include "ProceduralMeshComponent.h"
#include "Engine/Texture2D.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "TRFetch.h"
#include "Modules/ModuleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RHI.h"
#include "Components/PostProcessComponent.h"
#include "Materials/MaterialInterface.h"
#include "TRWeather.h"

namespace
{
constexpr double kOcA = 6378137.0;
constexpr double kOcF = 1.0 / 298.257223563;
constexpr double kOcE2 = kOcF * (2.0 - kOcF);
constexpr double kEarthR = 6371000.0;
constexpr double kG = 9.81;

FVector OceanLlhToEcef(double LonDeg, double LatDeg, double H)
{
	const double Lo = FMath::DegreesToRadians(LonDeg), La = FMath::DegreesToRadians(LatDeg);
	const double N = kOcA / FMath::Sqrt(1.0 - kOcE2 * FMath::Square(FMath::Sin(La)));
	return FVector((N + H) * FMath::Cos(La) * FMath::Cos(Lo), (N + H) * FMath::Cos(La) * FMath::Sin(Lo),
	               (N * (1.0 - kOcE2) + H) * FMath::Sin(La));
}

FVector OceanEcefToLlh(const FVector& P)
{
	// Bowring; derece, derece, metre
	const double B = kOcA * (1.0 - kOcF);
	const double Ep2 = (kOcA * kOcA - B * B) / (B * B);
	const double Pr = FMath::Sqrt(P.X * P.X + P.Y * P.Y);
	const double Th = FMath::Atan2(P.Z * kOcA, Pr * B);
	const double Lon = FMath::Atan2(P.Y, P.X);
	const double Lat = FMath::Atan2(P.Z + Ep2 * B * FMath::Pow(FMath::Sin(Th), 3), Pr - kOcE2 * kOcA * FMath::Pow(FMath::Cos(Th), 3));
	const double N = kOcA / FMath::Sqrt(1.0 - kOcE2 * FMath::Square(FMath::Sin(Lat)));
	return FVector(FMath::RadiansToDegrees(Lon), FMath::RadiansToDegrees(Lat), Pr / FMath::Cos(Lat) - N);
}

// Satirlar: dogu, kuzey, yukari (ECEF birim vektorleri).
void EnuBasis(double LonDeg, double LatDeg, FVector& E, FVector& N, FVector& U)
{
	const double Lo = FMath::DegreesToRadians(LonDeg), La = FMath::DegreesToRadians(LatDeg);
	E = FVector(-FMath::Sin(Lo), FMath::Cos(Lo), 0.0);
	N = FVector(-FMath::Sin(La) * FMath::Cos(Lo), -FMath::Sin(La) * FMath::Sin(Lo), FMath::Cos(La));
	U = FVector(FMath::Cos(La) * FMath::Cos(Lo), FMath::Cos(La) * FMath::Sin(Lo), FMath::Sin(La));
}
}

AAISimOcean::AAISimOcean()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	Mesh = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("OceanMesh"));
	RootComponent = Mesh;
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCastShadow(false);
	Mesh->bUseAsyncCooking = true;
	UnderwaterPP = CreateDefaultSubobject<UPostProcessComponent>(TEXT("UnderwaterPP"));
	UnderwaterPP->SetupAttachment(Mesh);
	UnderwaterPP->bUnbound = true;
	UnderwaterPP->BlendWeight = 0.f;
	UnderwaterPP->Priority = 50.f;
}

void AAISimOcean::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	BuildMesh();
}

void AAISimOcean::BeginPlay()
{
	Super::BeginPlay();
	float Sea = 0.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("-TRSea="), Sea)) { Beaufort = FMath::Clamp(Sea, 0.f, 8.f); bUseBeaufort = true; bSeaStateFromCmd = true; }
	float Dir = 0.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("-TRSeaDir="), Dir)) WindFromDeg = Dir;
	BuildMesh();
}

float AAISimOcean::BeaufortToWind(float B)
{
	// WMO sinif ortalari (m/s), 0..8; kesirli deger dogrusal aradeger
	static const float U[9] = {0.2f, 1.0f, 2.5f, 4.4f, 6.7f, 9.4f, 12.3f, 15.5f, 19.0f};
	B = FMath::Clamp(B, 0.f, 8.f);
	const int32 I = FMath::Min((int32)B, 7);
	return FMath::Lerp(U[I], U[I + 1], B - I);
}

void AAISimOcean::SetSeaState(float InBeaufort, float InWindFromDeg)
{
	Beaufort = FMath::Clamp(InBeaufort, 0.f, 8.f);
	bUseBeaufort = true;
	WindFromDeg = InWindFromDeg;
}

FAISimSeaState AAISimOcean::MakeSeaState() const
{
	FAISimSeaState S;
	// 0.25 m/s adim: hava durumuyla yavas degisen Beaufort her adimda spektrumu yeniden kurdurmasin
	S.WindSpeed = FMath::RoundToFloat((bUseBeaufort ? BeaufortToWind(Beaufort) : WindSpeed) * 4.f) / 4.f;
	// ruzgarin GITTIGI yon (kuzeyden saat yonunde derece) -> dogudan kuzeye dogru aci
	S.WindToRad = FMath::DegreesToRadians(90.f - (WindFromDeg + 180.f));
	S.FetchM = FetchKm * 1000.f;
	S.Choppiness = Choppiness;
	S.SwellHeightM = SwellHeightM;
	S.SwellLengthM = SwellLengthM;
	S.SwellToRad = FMath::DegreesToRadians(90.f - (SwellFromDeg + 180.f));
	return S;
}

void AAISimOcean::EnsureTextures()
{
	const int32 N = FAISimOceanFFT::N;
	if (FftTexA.Num() == FAISimOceanFFT::NumCascades) return;
	FftTexA.Reset();
	FftTexB.Reset();
	for (int32 c = 0; c < FAISimOceanFFT::NumCascades * 2; ++c)
	{
		UTexture2D* T = UTexture2D::CreateTransient(N, N, PF_FloatRGBA);
		T->SRGB = false;
		T->Filter = TF_Bilinear;
		T->AddressX = TA_Wrap;
		T->AddressY = TA_Wrap;
		T->NeverStream = true;
		T->CompressionSettings = TC_HDR;
		// ilk icerik: sifir (duz deniz)
		void* Data = T->GetPlatformData()->Mips[0].BulkData.Lock(LOCK_READ_WRITE);
		FMemory::Memzero(Data, N * N * 8);
		T->GetPlatformData()->Mips[0].BulkData.Unlock();
		T->UpdateResource();
		(c < FAISimOceanFFT::NumCascades ? FftTexA : FftTexB).Add(T);
	}
}

void AAISimOcean::TickSim(float DeltaSeconds)
{
	if (!Sim) Sim = MakeUnique<FAISimOceanFFT>();
	EnsureTextures();
	if (bSimRunning && SimTask.IsCompleted())
	{
		bSimRunning = false;
		Swap(Front, Back);                       // Front = yeni kare
		UploadFrame();
		if (FMath::Abs(SignificantWaveHeightM - Sim->SignificantHeightM) > 0.01f)
			UE_LOG(LogTemp, Display, TEXT("AISIMSEA durum: U10 %.1f m/s, Hs %.2f m, tepe dalga boyu %.0f m, egim varyansi %.4f %.4f %.4f %.4f, FFT %.1f ms"),
				MakeSeaState().WindSpeed, Sim->SignificantHeightM, Sim->PeakWavelengthM, Sim->SlopeVar[0], Sim->SlopeVar[1], Sim->SlopeVar[2], Sim->SlopeVar[3],
				(float)((FPlatformTime::Seconds() - LastSimStart) * 1000.0));
		SignificantWaveHeightM = Sim->SignificantHeightM;
		PeakWavelengthM = Sim->PeakWavelengthM;
		LastSimMs = (float)((FPlatformTime::Seconds() - LastSimStart) * 1000.0);
		static int32 SimCount = 0;
		if (++SimCount % 600 == 300) UE_LOG(LogTemp, Display, TEXT("AISIMSEA FFT adimi %.1f ms (baslatmadan yuklemeye, %d. adim)"), LastSimMs, SimCount);
	}
	const double Now = FPlatformTime::Seconds();
	if (!bSimRunning && (LastSimStart < 0.0 || Now - LastSimStart >= 1.0 / FMath::Max(SimRateHz, 1.f)))
	{
		if (!Back) Back = MakeUnique<FAISimOceanFFT::FFrame>();
		const FAISimSeaState State = MakeSeaState();
		const float Dt = LastSimStart < 0.0 ? 0.033f : (float)FMath::Min(Now - LastSimStart, 0.5);
		const float Time = OceanTime;
		SimChoppiness = State.Choppiness;
		LastSimStart = Now;
		bSimRunning = true;
		FAISimOceanFFT* S = Sim.Get();
		FAISimOceanFFT::FFrame* Out = Back.Get();
		SimTask = UE::Tasks::Launch(TEXT("AISimOceanFFT"), [S, Out, State, Time, Dt]() { S->Simulate(State, Time, Dt, *Out); });
	}
}

void AAISimOcean::UploadFrame()
{
	if (!Front) return;
	const int32 N = FAISimOceanFFT::N;
	for (int32 c = 0; c < FAISimOceanFFT::NumCascades; ++c)
	{
		for (int32 k = 0; k < 2; ++k)
		{
			uint8*& Src = k == 0 ? Front->TexA[c] : Front->TexB[c];
			UTexture2D* T = (k == 0 ? FftTexA : FftTexB).IsValidIndex(c) ? (k == 0 ? FftTexA : FftTexB)[c].Get() : nullptr;
			if (!Src) continue;
			if (!T || !T->GetResource())
			{
				FMemory::Free(Src);
				Src = nullptr;
				continue;
			}
			FUpdateTextureRegion2D* Region = new FUpdateTextureRegion2D(0, 0, 0, 0, N, N);
			T->UpdateTextureRegions(0, 1, Region, N * 8, 8, Src, [](uint8* Data, const FUpdateTextureRegion2D* R)
			{
				FMemory::Free(Data);
				delete R;
			});
			Src = nullptr;                           // sahiplik render komutunda
		}
	}
}

void AAISimOcean::BeginDestroy()
{
	if (bSimRunning) SimTask.Wait();      // editorde oyunsuz yok edilme: is parcacigi Sim'e yaziyor olabilir
	bSimRunning = false;
	Super::BeginDestroy();
}

void AAISimOcean::EndPlay(const EEndPlayReason::Type Reason)
{
	if (bSimRunning) SimTask.Wait();
	bSimRunning = false;
	for (TUniquePtr<FAISimOceanFFT::FFrame>* F : {&Front, &Back})
	{
		if (!F->IsValid()) continue;
		for (int32 c = 0; c < FAISimOceanFFT::NumCascades; ++c)
		{
			if ((*F)->TexA[c]) FMemory::Free((*F)->TexA[c]);
			if ((*F)->TexB[c]) FMemory::Free((*F)->TexB[c]);
			(*F)->TexA[c] = (*F)->TexB[c] = nullptr;
		}
	}
	Super::EndPlay(Reason);
}
void AAISimOcean::BuildMesh()
{
	if (!Mesh) return;
	TArray<FVector> V;
	TArray<int32> T;
	TArray<FVector> N;
	TArray<FVector2D> UV;
	// halkalar: ic kisimda sabit aralik, disarida yaricapla orantili (%3) buyuyen aralik
	TArray<double> Radii;
	double R = 0.0;
	Radii.Add(0.0);
	while (R < RadiusMeters)
	{
		R += FMath::Max((double)InnerSpacingMeters, R * 0.03);
		Radii.Add(FMath::Min(R, (double)RadiusMeters));
	}
	const int32 S = FMath::Max(16, Segments);
	V.Add(FVector::ZeroVector);
	N.Add(FVector::UpVector);
	UV.Add(FVector2D::ZeroVector);
	for (int32 k = 1; k < Radii.Num(); ++k)
	{
		const double Rm = Radii[k];
		const double Drop = Rm * Rm / (2.0 * kEarthR);                 // dunya egriligi (m)
		for (int32 j = 0; j < S; ++j)
		{
			const double A = 2.0 * PI * j / S;
			V.Add(FVector(Rm * FMath::Cos(A) * 100.0, Rm * FMath::Sin(A) * 100.0, -Drop * 100.0));
			N.Add(FVector::UpVector);
			UV.Add(FVector2D(Rm * FMath::Cos(A), Rm * FMath::Sin(A)));
		}
	}
	// yerel eksenler: X dogu, Y guney, Z yukari. Ustten bakildiginda saat yonu = on yuz.
	for (int32 j = 0; j < S; ++j)
	{
		const int32 a = 1 + j, b = 1 + (j + 1) % S;
		if (bFlipWinding) T.Append({0, a, b}); else T.Append({0, b, a});
	}
	for (int32 k = 1; k + 1 < Radii.Num(); ++k)
	{
		const int32 In = 1 + (k - 1) * S, Out = 1 + k * S;
		for (int32 j = 0; j < S; ++j)
		{
			const int32 j2 = (j + 1) % S;
			if (bFlipWinding)
			{
				T.Append({In + j, Out + j, In + j2});
				T.Append({In + j2, Out + j, Out + j2});
			}
			else
			{
				T.Append({In + j, In + j2, Out + j});
				T.Append({In + j2, Out + j2, Out + j});
			}
		}
	}
	Mesh->ClearAllMeshSections();
	Mesh->CreateMeshSection(0, V, T, N, UV, TArray<FColor>(), TArray<FProcMeshTangent>(), false);
	// sinirlar: dalga yer degistirmesi + egrilik icin genis tut
	Mesh->SetBoundsScale(1.2f);
	if (OceanMaterial)
	{
		Material = UMaterialInstanceDynamic::Create(OceanMaterial, this);
		Mesh->SetMaterial(0, Material);
	}
	bMeshBuilt = true;
}

bool AAISimOcean::GetViewLocation(FVector& Out) const
{
	const UWorld* World = GetWorld();
	if (!World || World->ViewLocationsRenderedLastFrame.Num() == 0) return false;
	Out = World->ViewLocationsRenderedLastFrame[0];
	return true;
}

AActor* AAISimOcean::FindGeoreference() const
{
	UWorld* World = GetWorld();
	if (!World) return nullptr;
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		for (UClass* C = It->GetClass(); C; C = C->GetSuperClass())
		{
			if (C->GetName() == TEXT("CesiumGeoreference")) return *It;
		}
	}
	return nullptr;
}

FVector AAISimOcean::GeoCall(const TCHAR* Function, const FVector& In) const
{
	UFunction* F = Georeference ? Georeference->FindFunction(FName(Function)) : nullptr;
	if (!F) return FVector::ZeroVector;
	struct { FVector In; FVector Ret; } Parms{In, FVector::ZeroVector};
	Georeference->ProcessEvent(F, &Parms);
	return Parms.Ret;
}

FMatrix AAISimOcean::GeoEsu(const FVector& UnrealLocation) const
{
	UFunction* F = Georeference ? Georeference->FindFunction(FName(TEXT("ComputeEastSouthUpToUnrealTransformation"))) : nullptr;
	if (!F) return FMatrix::Identity;
	struct { FVector In; FMatrix Ret; } Parms{UnrealLocation, FMatrix::Identity};
	Georeference->ProcessEvent(F, &Parms);
	return Parms.Ret;
}

void AAISimOcean::Follow(const FVector& Camera)
{
	if (!Georeference) Georeference = FindGeoreference();
	if (!Georeference) return;
	const FVector Llh = GeoCall(TEXT("TransformUnrealPositionToLongitudeLatitudeHeight"), Camera);
	const FVector CamEcef = OceanLlhToEcef(Llh.X, Llh.Y, SeaLevelMeters);
	FVector E, Nn, Uu;
	if (!bHasAnchor || FVector::Dist(CamEcef, AnchorEcef) > 60000.0)
	{
		AnchorEcef = CamEcef;
		EnuBasis(Llh.X, Llh.Y, E, Nn, Uu);
		AnchorEnu = FMatrix(E, Nn, Uu, FVector::ZeroVector);
		AnchorLonLat = FVector2D(Llh.X, Llh.Y);
		bHasAnchor = true;
		SeaCenter = FIntPoint(-1, -1);          // yeni capa: esleme yeniden hesaplanir
	}
	E = AnchorEnu.GetScaledAxis(EAxis::X);
	Nn = AnchorEnu.GetScaledAxis(EAxis::Y);
	const FVector D = CamEcef - AnchorEcef;
	const double Step = FMath::Max(0.5, (double)InnerSpacingMeters);
	const double Es = FMath::RoundToDouble(FVector::DotProduct(D, E) / Step) * Step;
	const double Ns = FMath::RoundToDouble(FVector::DotProduct(D, Nn) / Step) * Step;
	PhaseOffsetM = FVector2D(Es, Ns);
	const FVector P = AnchorEcef + E * Es + Nn * Ns;
	FVector PLlh = OceanEcefToLlh(P);
	PLlh.Z = SeaLevelMeters;
	const FVector Location = GeoCall(TEXT("TransformLongitudeLatitudeHeightPositionToUnreal"), PLlh);
	const FMatrix Esu = GeoEsu(Location);
	FTransform X(Esu);
	X.SetLocation(Location);
	X.SetScale3D(FVector::OneVector);
	SetActorTransform(X);
	// kamera deniz seviyesinden cok yuksekse gizle (ufuktaki deniz taban katmanindan gelir)
	SetActorHiddenInGame(Llh.Z - SeaLevelMeters > HideAboveMeters);
	// U8: gizliyken batimetri karolari guncellenmez (kure gorunusunde kaydirirken her merkez degisiminde 9 karo + 1536^2
	// doku yuklemesi ~15 ms teklemesi); inince SeaCenter farki ile yeniden istenir
	if (!IsHidden()) UpdateSeaData(Llh.X, Llh.Y);
}

void AAISimOcean::UpdateSeaData(double Lon, double Lat)
{
	const int32 N = 1 << SeaZoom;
	const double LatR = FMath::DegreesToRadians(Lat);
	const int32 Cx = FMath::Clamp((int32)FMath::FloorToDouble((Lon + 180.0) / 360.0 * N), 1, N - 2);
	const double Tm = (1.0 - FMath::Loge(FMath::Tan(LatR) + 1.0 / FMath::Cos(LatR)) / PI) / 2.0;
	const int32 Cy = FMath::Clamp((int32)FMath::FloorToDouble(Tm * N), 1, N - 2);
	// Karadeniz: 40.9 K ustu ve 27.5 D dogusu (Istanbul Bogazi kuzeyi)
	SeaRegion = (Lat > 40.95 && Lon > 27.6) ? 1.f : 0.f;
	if (FIntPoint(Cx, Cy) == SeaCenter) return;
	SeaCenter = FIntPoint(Cx, Cy);
	// esleme: capa ENU metre (dogu, kuzey) -> 3x3 kompozit UV (dogrusal; 90 km icinde hata < 0.1 piksel)
	const double ALat = FMath::DegreesToRadians(AnchorLonLat.Y);
	const double R = 6371000.0;
	const double Ta = (1.0 - FMath::Loge(FMath::Tan(ALat) + 1.0 / FMath::Cos(ALat)) / PI) / 2.0;
	SeaMap.R = (float)(((AnchorLonLat.X + 180.0) / 360.0 * N - (Cx - 1)) / 3.0);
	SeaMap.G = (float)((180.0 / PI) / (R * FMath::Cos(ALat)) * N / 360.0 / 3.0);
	SeaMap.B = (float)((Ta * N - (Cy - 1)) / 3.0);
	SeaMap.A = (float)(-(1.0 / (2.0 * PI)) / FMath::Cos(ALat) / R * N / 3.0);
	const int32 S = SeaTileSize * 3;
	SeaPixels.SetNumUninitialized(S * S * 4);
	for (int32 i = 0; i < S * S; ++i)            // eksik karo = acik ve derin deniz
	{
		SeaPixels[i * 4 + 0] = 0;   SeaPixels[i * 4 + 1] = 255;
		SeaPixels[i * 4 + 2] = 255; SeaPixels[i * 4 + 3] = 255;
	}
	++SeaGeneration;
	SeaTilesLoaded = 0;
	UE_LOG(LogTemp, Display, TEXT("AISIMSEA center %d %d anchor %.5f %.5f cam %.5f %.5f map %.6f %.9f %.6f %.9f"), Cx, Cy, AnchorLonLat.X, AnchorLonLat.Y, Lon, Lat, SeaMap.R, SeaMap.G, SeaMap.B, SeaMap.A);
	for (int32 j = 0; j < 3; ++j)
		for (int32 i = 0; i < 3; ++i)
			RequestSeaTile(Cx - 1 + i, Cy - 1 + j, i, j, SeaGeneration);
	bSeaDirty = true;
}

void AAISimOcean::RequestSeaTile(int32 X, int32 Y, int32 SlotX, int32 SlotY, int32 Generation)
{
	const FString Url = SeaTileUrl.Replace(TEXT("{x}"), *FString::FromInt(X)).Replace(TEXT("{y}"), *FString::FromInt(Y));
	TWeakObjectPtr<AAISimOcean> Self(this);
	// file:/// ya da http; okuma + PNG cozme is parcaciginda (TRFetch), kopyalama burada (oyun is parcacigi)
	FTRFetch::GetPng(Url, ERGBFormat::BGRA, [Self, SlotX, SlotY, Generation](bool bOk, int32 W, int32 H, TArray<uint8>&& Raw)
	{
		AAISimOcean* O = Self.Get();
		if (!O || Generation != O->SeaGeneration || !bOk) return;
		const int32 T = O->SeaTileSize;
		if (W != T || H != T || Raw.Num() != T * T * 4) return;
		const int32 S = T * 3;
		for (int32 r = 0; r < T; ++r)
		{
			FMemory::Memcpy(&O->SeaPixels[((SlotY * T + r) * S + SlotX * T) * 4], &Raw[r * T * 4], T * 4);
		}
		++O->SeaTilesLoaded;
		O->bSeaDirty = true;
	});
}

static TAutoConsoleVariable<int32> CVarSeaDebug(TEXT("r.AISim.SeaDebug"), 0, TEXT("1: deniz verisi gorunumu (R derinlik/60 m, G kiyi uzakligi/600 m, B sinif)"));

void AAISimOcean::UploadSea()
{
	const int32 S = SeaTileSize * 3;
	if (SeaPixels.Num() != S * S * 4) return;
	if (!SeaTex || SeaTex->GetSizeX() != S)
	{
		SeaTex = UTexture2D::CreateTransient(S, S, PF_B8G8R8A8, TEXT("AISimSeaData"));
		SeaTex->SRGB = true;                      // materyal: Color ornekleyici, kabukta pow(1/2.2) ile geri alinir
		SeaTex->Filter = TF_Bilinear;
		SeaTex->AddressX = TA_Clamp;
		SeaTex->AddressY = TA_Clamp;
		SeaTex->NeverStream = true;
	}
	void* Data = SeaTex->GetPlatformData()->Mips[0].BulkData.Lock(LOCK_READ_WRITE);
	FMemory::Memcpy(Data, SeaPixels.GetData(), SeaPixels.Num());
	SeaTex->GetPlatformData()->Mips[0].BulkData.Unlock();
	SeaTex->UpdateResource();
	bSeaDirty = false;
}

void AAISimOcean::PushParameters()
{
	if (!Material) return;
	if (bSeaDirty) UploadSea();
	if (SeaTex)
	{
		Material->SetTextureParameterValue(TEXT("SeaTex"), SeaTex);
		Material->SetTextureParameterValue(TEXT("SeaTexV"), SeaTex);     // kose: cukur siniri yerel derinlige gore (D5)
		Material->SetVectorParameterValue(TEXT("SeaMap"), SeaMap);
	}
	Material->SetScalarParameterValue(TEXT("SeaRegion"), SeaRegion);
	Material->SetScalarParameterValue(TEXT("SeaDebug"), (float)CVarSeaDebug.GetValueOnGameThread());
	// ruzgar -> beyaz kopuklu dalga tepesi (Beaufort 3 alti yok, 7 ustu bol)
	const float U10 = bUseBeaufort ? BeaufortToWind(Beaufort) : WindSpeed;
	Material->SetScalarParameterValue(TEXT("FoamAmount"), FMath::Clamp((U10 - 3.5f) / 12.f, 0.f, 1.f));
	Material->SetScalarParameterValue(TEXT("WaveHs"), SignificantWaveHeightM);
	Material->SetScalarParameterValue(TEXT("TroughFloorM"), TroughFloorM);
	Material->SetScalarParameterValue(TEXT("OceanTime"), OceanTime);
	Material->SetVectorParameterValue(TEXT("PhaseOffset"), FLinearColor(PhaseOffsetM.X, PhaseOffsetM.Y, 0, 0));
	if (Sim && FftTexA.Num() == FAISimOceanFFT::NumCascades)
	{
		for (int32 c = 0; c < FAISimOceanFFT::NumCascades; ++c)
		{
			Material->SetTextureParameterValue(*FString::Printf(TEXT("FftA%d"), c), FftTexA[c]);
			Material->SetTextureParameterValue(*FString::Printf(TEXT("FftB%d"), c), FftTexB[c]);
		}
		Material->SetVectorParameterValue(TEXT("FftPatch"), FLinearColor(Sim->PatchM[0], Sim->PatchM[1], Sim->PatchM[2], Sim->PatchM[3]));
		Material->SetVectorParameterValue(TEXT("FftMinWave"), FLinearColor(Sim->MinWaveM[0], Sim->MinWaveM[1], Sim->MinWaveM[2], Sim->MinWaveM[3]));
		Material->SetVectorParameterValue(TEXT("FftSlopeVar"), FLinearColor(Sim->SlopeVar[0], Sim->SlopeVar[1], Sim->SlopeVar[2], Sim->SlopeVar[3]));
	}
}

static FAutoConsoleCommandWithWorldAndArgs GSeaCmd(TEXT("tr.sea"),
	TEXT("tr.sea <beaufort 0-8>|auto [ruzgarin geldigi yon derece] [olu deniz Hs m]: deniz durumu (auto = hava durumunu izle)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		if (!World) return;
		for (TActorIterator<AAISimOcean> It(World); It; ++It)
		{
			if (Args.Num() > 0 && Args[0] == TEXT("auto")) It->SetFollowWeather(true);
			else if (Args.Num() > 0) { It->SetSeaState(FCString::Atof(*Args[0]), Args.Num() > 1 ? FCString::Atof(*Args[1]) : It->WindFromDeg); It->SetFollowWeather(false); }
			if (Args.Num() > 2) It->SwellHeightM = FCString::Atof(*Args[2]);
			UE_LOG(LogTemp, Display, TEXT("tr.sea: Beaufort %.1f (U10 %.1f m/s), ruzgar %0.f derece, Hs %.2f m, tepe dalga boyu %.0f m, FFT %.1f ms"),
				It->Beaufort, AAISimOcean::BeaufortToWind(It->Beaufort), It->WindFromDeg, It->SignificantWaveHeightM, It->PeakWavelengthM, It->LastSimMs);
		}
	}));
void AAISimOcean::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bMeshBuilt) BuildMesh();
	OceanTime = GetWorld() ? (float)GetWorld()->GetTimeSeconds() : OceanTime + DeltaSeconds;
	FVector Camera;
	if (GetViewLocation(Camera)) Follow(Camera);
	if (!IsHidden())
	{
		UpdateWeatherCoupling(DeltaSeconds);
		TickSim(DeltaSeconds);
		UpdateShips();
		PushParameters();
	}
	if (GetViewLocation(Camera)) UpdateUnderwater(Camera);
}

float AAISimOcean::GetWaveHeightAt(const FVector& UnrealLocation) const
{
	if (!Front || !Sim) return 0.f;
	const FVector Local = GetActorTransform().InverseTransformPosition(UnrealLocation) / 100.0;   // m, X dogu Y guney
	float H = FAISimOceanFFT::SampleHeight(*Front, Sim->PatchM, SimChoppiness, Local.X + PhaseOffsetM.X, -Local.Y + PhaseOffsetM.Y);
	// D5: cukur siniri materyalde yalniz kiyiya yakin sig suda (yerel derinligin %70'i); acik denizde yok -> burada uygulanmaz
	return H;
}
FVector AAISimOcean::GetWaterSurfacePoint(const FVector& UnrealLocation) const
{
	const FVector Local = GetActorTransform().InverseTransformPosition(UnrealLocation);
	const double R = FVector2D(Local.X, Local.Y).Size() / 100.0;
	const double Drop = R * R / (2.0 * kEarthR);
	const float H = GetWaveHeightAt(UnrealLocation);
	return GetActorTransform().TransformPosition(FVector(Local.X, Local.Y, (H - Drop) * 100.0));
}

// ---------------------------------------------------------------------------------------------- C++ dalga sorgusu

AAISimOcean* AAISimOcean::Get(const UWorld* World)
{
	if (!World) return nullptr;
	for (TActorIterator<AAISimOcean> It(World); It; ++It) return *It;
	return nullptr;
}

FVector AAISimOcean::GetCalmSurfacePoint(const FVector& UnrealLocation) const
{
	const FVector Local = GetActorTransform().InverseTransformPosition(UnrealLocation);
	const double R = FVector2D(Local.X, Local.Y).Size() / 100.0;
	return GetActorTransform().TransformPosition(FVector(Local.X, Local.Y, -R * R / (2.0 * kEarthR) * 100.0));
}

float AAISimOcean::GetSubmergenceM(const FVector& UnrealLocation) const
{
	const FVector Local = GetActorTransform().InverseTransformPosition(UnrealLocation);
	const double R = FVector2D(Local.X, Local.Y).Size() / 100.0;
	const double Surface = GetWaveHeightAt(UnrealLocation) - R * R / (2.0 * kEarthR);
	return (float)(Surface - Local.Z / 100.0);
}

bool AAISimOcean::QueryWave(const FVector& UnrealLocation, float& OutHeightM, FVector& OutSurfacePoint, FVector& OutNormal) const
{
	OutHeightM = 0.f;
	OutSurfacePoint = UnrealLocation;
	OutNormal = GetActorUpVector();
	if (!Front || !Sim) return false;
	const FTransform X = GetActorTransform();
	OutHeightM = GetWaveHeightAt(UnrealLocation);
	OutSurfacePoint = GetWaterSurfacePoint(UnrealLocation);
	// normal: 1 m merkezi fark (yerel X dogu, Y guney)
	const FVector Ex = X.GetUnitAxis(EAxis::X) * 100.0, Ey = X.GetUnitAxis(EAxis::Y) * 100.0;
	const float Dx = (GetWaveHeightAt(UnrealLocation + Ex) - GetWaveHeightAt(UnrealLocation - Ex)) * 0.5f;
	const float Dy = (GetWaveHeightAt(UnrealLocation + Ey) - GetWaveHeightAt(UnrealLocation - Ey)) * 0.5f;
	OutNormal = X.TransformVectorNoScale(FVector(-Dx, -Dy, 1.0).GetSafeNormal());
	return true;
}

void AAISimOcean::SetFollowWeather(bool bFollow)
{
	bFollowWeather = bFollow;
	bSeaStateFromCmd = !bFollow;
}

// ---------------------------------------------------------------------------------------------- gemi etkilesimi

void AAISimOcean::UpdateShips()
{
	if (!Material) return;
	// en yakin 4 gemi: konum/yon dunyaya sabit dalga koordinatinda (dogu, kuzey m). Gemi turu eklenince doldurulur
	struct FShip { double D2; FLinearColor A, B; };
	TArray<FShip, TInlineAllocator<8>> Ships;
	Ships.Sort([](const FShip& P, const FShip& Q) { return P.D2 < Q.D2; });
	for (int32 i = 0; i < 4; ++i)
	{
		const bool bOn = i < Ships.Num();
		Material->SetVectorParameterValue(*FString::Printf(TEXT("Ship%dA"), i), bOn ? Ships[i].A : FLinearColor(0, 0, 1, 0));
		Material->SetVectorParameterValue(*FString::Printf(TEXT("Ship%dB"), i), bOn ? Ships[i].B : FLinearColor(0, 0, 0, 0));
	}
}

// ---------------------------------------------------------------------------------------------- hava durumu baglantisi

void AAISimOcean::UpdateWeatherCoupling(float DeltaSeconds)
{
	if (!bFollowWeather || bSeaStateFromCmd || !bUseBeaufort) return;
	const UWorld* World = GetWorld();
	const UTRWeatherSubsystem* W = World ? World->GetSubsystem<UTRWeatherSubsystem>() : nullptr;
	if (!W) return;
	// on ayar -> Beaufort (acik deniz, tipik): acik hava hafif meltem, firtina/tipi 7-8
	static const TMap<FString, float> Map = {
		{TEXT("Clear_Skies"), 3.f}, {TEXT("Partly_Cloudy"), 3.5f}, {TEXT("Cloudy"), 4.5f}, {TEXT("Overcast"), 5.f},
		{TEXT("Foggy"), 1.5f}, {TEXT("Rain_Light"), 4.5f}, {TEXT("Rain"), 5.5f}, {TEXT("Rain_Thunderstorm"), 7.f},
		{TEXT("Snow_Light"), 3.5f}, {TEXT("Snow"), 5.f}, {TEXT("Snow_Blizzard"), 8.f},
		{TEXT("Sand_Dust_Calm"), 3.f}, {TEXT("Sand_Dust_Storm"), 7.f}};
	const float* B = Map.Find(W->GetPreset());
	const float NewTarget = B ? *B : 3.5f;
	static bool bFirst = true;
	if (bFirst || OceanTime < 2.f) { Beaufort = NewTarget; bFirst = false; }      // acilista bekleme yok
	TargetBeaufort = NewTarget;
	Beaufort = FMath::FInterpConstantTo(Beaufort, TargetBeaufort, DeltaSeconds, SeaResponseBps);
}

// ---------------------------------------------------------------------------------------------- su alti / su hatti

void AAISimOcean::UpdateUnderwater(const FVector& Camera)
{
	CameraSubmergenceM = IsHidden() || !Front ? -100.f : GetSubmergenceM(Camera);
	if (!UnderwaterPP) return;
	if (!UnderwaterMid)
	{
		// Tools/build_underwater.py; yoksa su alti gorunumu kapali
		static bool bTried = false;
		if (bTried) return;
		bTried = true;
		UMaterialInterface* Base = Cast<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Materials/M_Underwater.M_Underwater")).TryLoad());
		if (!Base) return;
		UnderwaterMid = UMaterialInstanceDynamic::Create(Base, this);
		UnderwaterPP->Settings.WeightedBlendables.Array.Add(FWeightedBlendable(1.f, UnderwaterMid));
	}
	// su hattinin +-0.4 m'sinde ve altinda etkin (ustunde maliyet yok)
	const bool bOn = CameraSubmergenceM > -0.4f && CameraSubmergenceM < 400.f;
	UnderwaterPP->BlendWeight = bOn ? 1.f : 0.f;
	if (bOn && (GFrameCounter % 90) == 0)
	{
		const FVector L = GetActorTransform().InverseTransformPosition(Camera) / 100.0;
		UE_LOG(LogTemp, Display, TEXT("AISIMSEA su alti: batma %.2f m, kamera yerel z %.2f m, dalga %.2f m"), CameraSubmergenceM, (float)L.Z, GetWaveHeightAt(Camera));
	}
	if (!bOn) return;
	const FVector Up = GetActorUpVector();
	UnderwaterMid->SetScalarParameterValue(TEXT("Submerge"), CameraSubmergenceM);
	UnderwaterMid->SetVectorParameterValue(TEXT("UpVec"), FLinearColor((float)Up.X, (float)Up.Y, (float)Up.Z, 0.f));
	UnderwaterMid->SetScalarParameterValue(TEXT("SeaRegion"), SeaRegion);
}
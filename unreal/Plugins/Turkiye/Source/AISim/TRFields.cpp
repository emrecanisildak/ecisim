#include "TRFields.h"

#include "Async/Async.h"
#include "Camera/PlayerCameraManager.h"
#include "Dom/JsonObject.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "TRFetch.h"
#include "TRGeo.h"
#include "TRStreamingSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogTRFields, Log, All);

static TAutoConsoleVariable<int32> CVarFields(TEXT("tr.fields"), 1, TEXT("1: yakın zemin parsel penceresinden çizilir."));

namespace
{
	constexpr int32 TilePixels = 1024;
	constexpr double WorldPixels = 4096.0 * TilePixels;  // z12

	FVector2D ToPixel(double Lon, double Lat)
	{
		const double La = FMath::DegreesToRadians(Lat);
		return FVector2D((Lon + 180.0) / 360.0 * WorldPixels, (1.0 - FMath::Loge(FMath::Tan(La) + 1.0 / FMath::Cos(La)) / PI) / 2.0 * WorldPixels);
	}

	FVector2D FromPixel(const FVector2D& P)
	{
		return FVector2D(P.X / WorldPixels * 360.0 - 180.0, FMath::RadiansToDegrees(FMath::Atan(FMath::Sinh(PI * (1.0 - 2.0 * P.Y / WorldPixels)))));
	}

	bool ReadImage(IImageWrapperModule& Module, const FString& Url, ERGBFormat Format, int32 Width, int32 Height, TArray<uint8>& Out)
	{
		TArray<uint8> Bytes;
		if (!FFileHelper::LoadFileToArray(Bytes, *FTRFetch::FileUrlToPath(Url), FILEREAD_Silent)) return false;
		const TSharedPtr<IImageWrapper> Image = Module.CreateImageWrapper(Module.DetectImageFormat(Bytes.GetData(), Bytes.Num()));
		return Image && Image->SetCompressed(Bytes.GetData(), Bytes.Num()) && Image->GetWidth() == Width && Image->GetHeight() == Height && Image->GetRaw(Format, 8, Out);
	}
}

bool UTRFieldsSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const { return WorldType == EWorldType::Game || WorldType == EWorldType::PIE; }

TStatId UTRFieldsSubsystem::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UTRFieldsSubsystem, STATGROUP_Tickables); }

void UTRFieldsSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	Georeference = FTRGeo::FindGeoreference(&InWorld);
	if (!Georeference) return;
	DataTexture = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Materials/T_TarlaVeri"));
	ColorTexture = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Materials/T_TarlaRenk"));
	Collection = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Materials/MPC_AISimNight"));
	if (!DataTexture || !ColorTexture || !Collection || ColorTexture->GetSizeX() != Size || DataTexture->GetSizeX() != Size || ColorTexture->GetNumMips() < Mips)
	{
		UE_LOG(LogTRFields, Warning, TEXT("tarla penceresi yok: ecisim.ps1 zemin çalıştırılmalı"));
		Collection = nullptr;
		return;
	}
	FString Text;
	TSharedPtr<FJsonObject> Json;
	const TArray<TSharedPtr<FJsonValue>>* Items = nullptr;
	if (FFileHelper::LoadFileToString(Text, *(FPaths::ProjectDir() / TEXT("Data/bitki.json"))) && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Json) && Json->TryGetArrayField(TEXT("fields"), Items))
		for (const TSharedPtr<FJsonValue>& Value : *Items)
		{
			const FJsonObject& J = *Value->AsObject();
			const TArray<TSharedPtr<FJsonValue>>*Rgb = nullptr, *Months = nullptr;
			if (!J.TryGetArrayField(TEXT("color"), Rgb) || Rgb->Num() != 3 || !J.TryGetArrayField(TEXT("months"), Months) || Months->Num() != 2) continue;
			FTone& T = Tones.AddDefaulted_GetRef();
			T.Crop = J.GetIntegerField(TEXT("crop"));
			T.From = int32((*Months)[0]->AsNumber()), T.To = int32((*Months)[1]->AsNumber());
			T.Color = FVector3f((*Rgb)[0]->AsNumber(), (*Rgb)[1]->AsNumber(), (*Rgb)[2]->AsNumber());
			T.Amount = J.GetNumberField(TEXT("amount"));
		}
	if (const TArray<TSharedPtr<FJsonValue>>* Green = nullptr; Json && Json->TryGetArrayField(TEXT("season"), Green) && Green->Num() == 12)
		for (const auto& V : *Green) Season.Add(V->AsNumber());
	Slots.Init(FIntPoint(MIN_int32), Blocks * Blocks);
	Pending = Slots;
	Done = MakeShared<TQueue<FBlock, EQueueMode::Mpsc>, ESPMode::ThreadSafe>();
	Loaded = MakeShared<TQueue<FIntPoint, EQueueMode::Mpsc>, ESPMode::ThreadSafe>();
	UTRStreamingSubsystem::OnRebase().AddWeakLambda(this, [this](bool bAfter) { if (bAfter) bFit = false; });
	SetStrength(0);
}

void UTRFieldsSubsystem::Deinitialize()
{
	UTRStreamingSubsystem::OnRebase().RemoveAll(this);
	Super::Deinitialize();
}

void UTRFieldsSubsystem::SetStrength(float Value)
{
	if (Value == Strength) return;
	Strength = Value;
	UKismetMaterialLibrary::SetScalarParameterValue(GetWorld(), Collection, TEXT("TarlaGuc"), Value);
}

/** Dünya konumundan karo pikseline ikinci dereceden bağıntı: 15 km içinde sapma birkaç santimetredir. */
void UTRFieldsSubsystem::FitMap(double Lon, double Lat, double Height, const FIntPoint& Middle)
{
	const FVector2D Mid = FVector2D(Middle) * Side;
	const FIntPoint Base(FMath::FloorToInt32(Mid.X / Size) * Size, FMath::FloorToInt32(Mid.Y / Size) * Size);
	const FVector2D LonLat = FromPixel(Mid);
	const FVector Origin = FTRGeo::ToUnreal(Georeference, LonLat.X, LonLat.Y, Height) / 100.0;
	double M[6][8] = {};
	constexpr double Unit = 7000;  // katsayılar yakın büyüklükte kalsın
	for (int32 I = -2; I <= 2; ++I)
		for (int32 J = -2; J <= 2; ++J)
		{
			const FVector2D P = Mid + FVector2D(I, J) * (Size / 4);
			const FVector2D L = FromPixel(P);
			const FVector W = (FTRGeo::ToUnreal(Georeference, L.X, L.Y, Height) / 100.0 - Origin) / Unit;
			const double Row[8] = {1, W.X, W.Y, W.X * W.Y, W.X * W.X, W.Y * W.Y, P.X - Base.X, P.Y - Base.Y};
			for (int32 R = 0; R < 6; ++R)
				for (int32 C = 0; C < 8; ++C) M[R][C] += Row[R] * Row[C];
		}
	for (int32 K = 0; K < 6; ++K)
	{
		int32 Best = K;
		for (int32 R = K + 1; R < 6; ++R) if (FMath::Abs(M[R][K]) > FMath::Abs(M[Best][K])) Best = R;
		for (int32 C = 0; C < 8; ++C) Swap(M[K][C], M[Best][C]);
		for (int32 R = 0; R < 6; ++R)
		{
			if (R == K) continue;
			const double F = M[R][K] / M[K][K];
			for (int32 C = K; C < 8; ++C) M[R][C] -= F * M[K][C];
		}
	}
	double A[2][6];
	const double Scale[6] = {1, Unit, Unit, Unit * Unit, Unit * Unit, Unit * Unit};
	for (int32 K = 0; K < 6; ++K)
		for (int32 V = 0; V < 2; ++V) A[V][K] = M[K][6 + V] / M[K][K] / Scale[K];
	auto Set = [this](const TCHAR* Name, double X, double Y, double Z, double W) { UKismetMaterialLibrary::SetVectorParameterValue(GetWorld(), Collection, Name, FLinearColor(X, Y, Z, W)); };
	Set(TEXT("TarlaYer"), Origin.X, Origin.Y, Mid.X - Base.X, Mid.Y - Base.Y);
	Set(TEXT("TarlaU"), A[0][0], A[0][1], A[0][2], A[0][3]);
	Set(TEXT("TarlaV"), A[1][0], A[1][1], A[1][2], A[1][3]);
	Set(TEXT("TarlaEgri"), A[0][4], A[0][5], A[1][4], A[1][5]);
	bFit = true;
}

void UTRFieldsSubsystem::Request(const FIntPoint& Middle)
{
	FIntPoint Tile;
	while (Loaded->Dequeue(Tile)) Loading.Remove(Tile);
	if (Loading.Num() >= 2) return;
	constexpr int32 PerTile = TilePixels / Side;
	TMap<FIntPoint, TArray<FIntPoint>> Missing;
	for (int32 I = -Blocks / 2; I < Blocks / 2; ++I)
		for (int32 J = -Blocks / 2; J < Blocks / 2; ++J)
		{
			const FIntPoint Key = Middle + FIntPoint(I, J);
			const int32 Slot = (Key.Y & (Blocks - 1)) * Blocks + (Key.X & (Blocks - 1));
			if (Slots[Slot] != Key && Pending[Slot] != Key) Missing.FindOrAdd(FIntPoint(FMath::FloorToInt32(double(Key.X) / PerTile), FMath::FloorToInt32(double(Key.Y) / PerTile))).Add(Key);
		}
	auto Far = [&](const FIntPoint& T) { return (FVector2D(T) * PerTile + PerTile * 0.5 - FVector2D(Middle)).SizeSquared(); };
	const FIntPoint* Best = nullptr;
	for (const auto& M : Missing) if (!Loading.Contains(M.Key) && (!Best || Far(M.Key) < Far(*Best))) Best = &M.Key;
	if (!Best) return;
	Tile = *Best;
	Loading.Add(Tile);
	TArray<FIntPoint> Keys = Missing[Tile];
	for (const FIntPoint& Key : Keys) Pending[(Key.Y & (Blocks - 1)) * Blocks + (Key.X & (Blocks - 1))] = Key;
	TArray<FTone> Now;
	for (const FTone& T : Tones) if (T.From <= T.To ? Month >= T.From && Month <= T.To : Month >= T.From || Month <= T.To) Now.Add(T);
	IImageWrapperModule* Module = &FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
	Async(EAsyncExecution::ThreadPool, [Module, Tile, Keys = MoveTemp(Keys), Now = MoveTemp(Now), Done = Done, Loaded = Loaded, Root = Root, Version = Version]()
	{
		TArray<uint8> Crop, Cover, Color;
		const FString Name = FString::Printf(TEXT("/12/%d-%d"), Tile.X, Tile.Y);
		const bool bCrop = ReadImage(*Module, Root + TEXT("ekin") + Name + TEXT(".png"), ERGBFormat::Gray, TilePixels, TilePixels * 2, Crop);
		const bool bColor = ReadImage(*Module, Root + TEXT("renk") + Name + TEXT(".jpg"), ERGBFormat::BGRA, TilePixels, TilePixels, Color);
		const bool bCover = ReadImage(*Module, Root + TEXT("cover10") + Name + TEXT(".png"), ERGBFormat::Gray, TilePixels, TilePixels, Cover);
		for (const FIntPoint& Key : Keys)
		{
			FBlock B;
			B.Key = Key, B.Version = Version;
			B.Data.SetNumZeroed(Side * Side);
			B.Color[0].SetNumZeroed(Side * Side);
			const int32 X0 = Key.X * Side - Tile.X * TilePixels, Y0 = Key.Y * Side - Tile.Y * TilePixels;
			if (bCrop && bColor)
				for (int32 Y = 0; Y < Side; ++Y)
					for (int32 X = 0; X < Side; ++X)
					{
						const int32 At = (Y0 + Y) * TilePixels + X0 + X, To = Y * Side + X;
						const uint8 Type = Crop[At];
						B.Data[To] = FColor(Type * 32, Crop[TilePixels * TilePixels + At], bCover ? Cover[At] : 0, 255);
						FVector3f C(Color[At * 4 + 2], Color[At * 4 + 1], Color[At * 4]);
						if (Type != 0)
							for (const FTone& T : Now)
							{
								if (T.Crop != Type) continue;
								const FVector3f L(0.3f, 0.59f, 0.11f);
								C = FMath::Lerp(C, T.Color * FMath::Clamp(((C | L) / 140.f - 1.f) * 0.6f + 1.f, 0.75f, 1.25f), T.Amount);
								break;
							}
						B.Color[0][To] = FColor(FMath::Clamp(FMath::RoundToInt32(C.X), 0, 255), FMath::Clamp(FMath::RoundToInt32(C.Y), 0, 255), FMath::Clamp(FMath::RoundToInt32(C.Z), 0, 255), 255);
					}
			for (int32 M = 1; M < Mips; ++M)
			{
				const int32 S = Side >> M;
				const TArray<FColor>& From = B.Color[M - 1];
				B.Color[M].SetNumUninitialized(S * S);
				for (int32 Y = 0; Y < S; ++Y)
					for (int32 X = 0; X < S; ++X)
					{
						const FColor &P = From[Y * 2 * S * 2 + X * 2], &Q = From[Y * 2 * S * 2 + X * 2 + 1], &R = From[(Y * 2 + 1) * S * 2 + X * 2], &T = From[(Y * 2 + 1) * S * 2 + X * 2 + 1];
						B.Color[M][Y * S + X] = FColor((P.R + Q.R + R.R + T.R + 2) / 4, (P.G + Q.G + R.G + T.G + 2) / 4, (P.B + Q.B + R.B + T.B + 2) / 4, (P.A + Q.A + R.A + T.A + 2) / 4);
					}
			}
			Done->Enqueue(MoveTemp(B));
		}
		Loaded->Enqueue(Tile);
	});
}

void UTRFieldsSubsystem::Upload()
{
	auto Send = [](UTexture2D* Texture, int32 Mip, int32 X, int32 Y, int32 S, TArray<FColor>&& Pixels)
	{
		TArray<FColor>* const Keep = new TArray<FColor>(MoveTemp(Pixels));
		FUpdateTextureRegion2D* const Region = new FUpdateTextureRegion2D(X, Y, 0, 0, S, S);
		Texture->UpdateTextureRegions(Mip, 1, Region, S * sizeof(FColor), sizeof(FColor), reinterpret_cast<uint8*>(Keep->GetData()), [Keep](uint8*, const FUpdateTextureRegion2D* Regions) { delete Keep; delete Regions; });
	};
	FBlock B;
	for (int32 Sent = 0; Sent < (Strength > 0 ? 4 : 16) && Done->Dequeue(B);)
	{
		const int32 Sx = B.Key.X & (Blocks - 1), Sy = B.Key.Y & (Blocks - 1), Slot = Sy * Blocks + Sx;
		if (B.Version != Version || Pending[Slot] != B.Key) continue;
		Send(DataTexture, 0, Sx * Side, Sy * Side, Side, MoveTemp(B.Data));
		for (int32 M = 0; M < Mips; ++M) Send(ColorTexture, M, Sx * (Side >> M), Sy * (Side >> M), Side >> M, MoveTemp(B.Color[M]));
		Slots[Slot] = B.Key;
		++Sent;
	}
}

void UTRFieldsSubsystem::Tick(float DeltaTime)
{
	UWorld* const World = GetWorld();
	const APlayerController* const Player = World ? World->GetFirstPlayerController() : nullptr;
	if (!Collection || !Player || !Player->PlayerCameraManager) return;
	if (CVarFields.GetValueOnGameThread() == 0) { SetStrength(0); return; }
	const UTRStreamingSubsystem* const Streaming = World->GetSubsystem<UTRStreamingSubsystem>();
	if (Root.IsEmpty() && Streaming) Root = Streaming->LayerUrl(TEXT(""));
	if (Root.IsEmpty()) return;
	const FVector Llh = FTRGeo::ToLonLatAlt(Georeference, Player->PlayerCameraManager->GetCameraLocation());
	if (AActor* Sun = FTRGeo::FindActorByClassName(World, TEXT("CesiumSunSky")))
		if (const int32 Now = int32(FTRGeo::GetNumber(Sun, TEXT("Month"), 6)); Now != Month)
		{
			Month = Now;
			UKismetMaterialLibrary::SetScalarParameterValue(World, Collection, TEXT("TarlaMevsim"), Season.IsValidIndex(Month - 1) ? Season[Month - 1] : 0.f);
			++Version;
			Slots.Init(FIntPoint(MIN_int32), Blocks * Blocks);
			Pending = Slots;
		}
	const FVector2D Pixel = ToPixel(Llh.X, Llh.Y) / Side;
	// Yarım parçalık pay: sınırda gidip gelen kamera aynı parçaları tekrar tekrar yükletmesin.
	if (FMath::Abs(Pixel.X - Center.X) > 0.75 || FMath::Abs(Pixel.Y - Center.Y) > 0.75)
	{
		Center = FIntPoint(FMath::RoundToInt32(Pixel.X), FMath::RoundToInt32(Pixel.Y));
		bFit = false;
	}
	if (!bFit) FitMap(Llh.X, Llh.Y, Llh.Z - (Streaming ? FMath::Max(0.f, Streaming->GetCameraAglM()) : 0.f), Center);
	Request(Center);
	Upload();
	bool bReady = true;
	for (int32 I = -6; I < 6 && bReady; ++I)
		for (int32 J = -6; J < 6 && bReady; ++J)
		{
			const FIntPoint Key = Center + FIntPoint(I, J);
			bReady = Slots[(Key.Y & (Blocks - 1)) * Blocks + (Key.X & (Blocks - 1))] == Key;
		}
	SetStrength(bReady ? 1 : 0);
}

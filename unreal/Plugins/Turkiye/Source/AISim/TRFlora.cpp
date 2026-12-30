#include "TRFlora.h"

#include <limits>

#include "Async/Async.h"
#include "Camera/PlayerCameraManager.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "TRFetch.h"
#include "TRGeo.h"
#include "TRStreamingSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogTRFlora, Log, All);

static TAutoConsoleVariable<int32> CVarFlora(TEXT("tr.flora"), 1, TEXT("1: yakın otlar, çalılar, taşlar ve ekinler çizilir."));
static TAutoConsoleVariable<float> CVarFloraDensity(TEXT("tr.flora.density"), 1.f, TEXT("Bitki sıklığı çarpanı (ekinler dışında)."));
static TAutoConsoleVariable<float> CVarFloraRadius(TEXT("tr.flora.radius"), 1.f, TEXT("Bitki yarıçapı çarpanı."));
static TAutoConsoleVariable<float> CVarFloraBudget(TEXT("tr.flora.ms"), 1.2f, TEXT("Kare başına örnek ekleme süresi sınırı, ms."));

namespace
{
	constexpr double Wgs = 6378137.0, Flat = 1.0 / 298.257223563, Ecc = Flat * (2.0 - Flat);
	constexpr int32 Zoom = 12, SurfaceSide = 129;
	constexpr double ZoomTiles = 1 << Zoom;

	FVector ToEcef(double Lon, double Lat, double H)
	{
		const double Lo = FMath::DegreesToRadians(Lon), La = FMath::DegreesToRadians(Lat);
		const double N = Wgs / FMath::Sqrt(1.0 - Ecc * FMath::Square(FMath::Sin(La)));
		return FVector((N + H) * FMath::Cos(La) * FMath::Cos(Lo), (N + H) * FMath::Cos(La) * FMath::Sin(Lo), (N * (1.0 - Ecc) + H) * FMath::Sin(La));
	}

	FVector2D ToLonLat(const FVector& P)
	{
		const double B = Wgs * (1.0 - Flat), Second = (Wgs * Wgs - B * B) / (B * B);
		const double R = FMath::Sqrt(P.X * P.X + P.Y * P.Y), T = FMath::Atan2(P.Z * Wgs, R * B);
		return FVector2D(FMath::RadiansToDegrees(FMath::Atan2(P.Y, P.X)),
			FMath::RadiansToDegrees(FMath::Atan2(P.Z + Second * B * FMath::Pow(FMath::Sin(T), 3), R - Ecc * Wgs * FMath::Pow(FMath::Cos(T), 3))));
	}

	/** Karo düzlemindeki yer: tam kısmı karo, kesri karonun içi. */
	FVector2D ToTile(const FVector2D& LonLat)
	{
		const double La = FMath::DegreesToRadians(LonLat.Y);
		return FVector2D((LonLat.X + 180.0) / 360.0 * ZoomTiles, (1.0 - FMath::Loge(FMath::Tan(La) + 1.0 / FMath::Cos(La)) / PI) / 2.0 * ZoomTiles);
	}

	uint64 Mix(uint64 H)
	{
		H = (H ^ (H >> 30)) * 0xBF58476D1CE4E5B9ull;
		H = (H ^ (H >> 27)) * 0x94D049BB133111EBull;
		return H ^ (H >> 31);
	}

	/** Hücreye ve sıraya bağlı sayı üreteci; aynı yerde hep aynı diziyi verir. */
	struct FDice
	{
		uint64 State;
		FDice(int64 A, int64 B, int64 C) : State(Mix(uint64(A) * 0x9E3779B97F4A7C15ull ^ Mix(uint64(B) + 0xC2B2AE3D27D4EB4Full) ^ Mix(uint64(C) * 0x165667B19E3779F9ull))) {}
		double Next()
		{
			State += 0x9E3779B97F4A7C15ull;
			return (Mix(State) >> 11) * (1.0 / 9007199254740992.0);
		}
		double In(double A, double B) { return A + (B - A) * Next(); }
	};

	double Lattice(int64 X, int64 Y, int64 Seed) { return FDice(X, Y, Seed).Next(); }

	/** Yumuşak gürültü, 0..1; öbekleri ve açıklıkları verir. */
	double Noise(double X, double Y, int64 Seed)
	{
		const double Fx = FMath::FloorToDouble(X), Fy = FMath::FloorToDouble(Y);
		double U = X - Fx, V = Y - Fy;
		U = U * U * (3 - 2 * U), V = V * V * (3 - 2 * V);
		const int64 I = static_cast<int64>(Fx), J = static_cast<int64>(Fy);
		return FMath::Lerp(FMath::Lerp(Lattice(I, J, Seed), Lattice(I + 1, J, Seed), U), FMath::Lerp(Lattice(I, J + 1, Seed), Lattice(I + 1, J + 1, Seed), U), V);
	}

	/** Yerin ECEF konumu ve doğu, kuzey, yukarı yönleri. */
	void Orient(double Lon, double Lat, FVector& Ecef, FVector& East, FVector& North, FVector& Up)
	{
		const double Lo = FMath::DegreesToRadians(Lon), La = FMath::DegreesToRadians(Lat);
		Ecef = ToEcef(Lon, Lat, 0);
		East = FVector(-FMath::Sin(Lo), FMath::Cos(Lo), 0);
		North = FVector(-FMath::Sin(La) * FMath::Cos(Lo), -FMath::Sin(La) * FMath::Sin(Lo), FMath::Cos(La));
		Up = FVector(FMath::Cos(La) * FMath::Cos(Lo), FMath::Cos(La) * FMath::Sin(Lo), FMath::Sin(La));
	}

	/** Rasterleri okuyan yardımcı; son bakılan karoyu elde tutar. */
	struct FReader
	{
		const TMap<FIntPoint, TSharedPtr<FTRFloraTile, ESPMode::ThreadSafe>>& Tiles;
		FIntPoint Key = FIntPoint(MIN_int32, 0);
		const FTRFloraTile* Tile = nullptr;
		double U = 0, V = 0;

		bool Look(const FVector2D& At)
		{
			const FIntPoint K(FMath::FloorToInt32(At.X), FMath::FloorToInt32(At.Y));
			if (K != Key)
			{
				Key = K;
				const auto* Found = Tiles.Find(K);
				Tile = Found ? Found->Get() : nullptr;
			}
			U = At.X - K.X, V = At.Y - K.Y;
			return Tile != nullptr;
		}

		uint8 Cover() const
		{
			if (Tile->Cover.IsEmpty()) return 0;
			return Tile->Cover[FMath::Min(1023, int32(V * 1024)) * 1024 + FMath::Min(1023, int32(U * 1024))];
		}

		/** Bitki izni 0..1; taşıt yolunda 0. Ince yol maskesi varsa yol oradan okunur. */
		double Allowed(bool bCity) const
		{
			if (Road(0, 0)) return 0;
			if (Tile->Mask.IsEmpty()) return 1;
			const uint8 M = Tile->Mask[FMath::Min(1023, int32(V * 1024)) * 1024 + FMath::Min(1023, int32(U * 1024))];
			if (M < 13) return Tile->Road.IsEmpty() ? 0 : bCity ? 0.3 : 1;  // kaba piksel yola değiyor, ince maske burada yol yok diyor
			return FMath::Clamp((M / 255.0 - 0.06) / 0.94, 0.0, 1.0);
		}

		bool Road(int32 Dx, int32 Dy) const  // adım yaklaşık 1,9 m
		{
			if (Tile->Road.IsEmpty()) return false;
			const int32 X = int32(U * 4096) + Dx, Y = int32(V * 4096) + Dy;
			return X >= 0 && Y >= 0 && X < 4096 && Y < 4096 && (Tile->Road[Y * 512 + (X >> 3)] & (0x80 >> (X & 7))) != 0;
		}

		/** Komşu dokuz piksel ağırlıkla oylanır: parsel kenarı basamaklı değil düz çıkar; zemin malzemesi de sınırı böyle çizer
		 *  (Araclar/zemin_malzemesi.py, TARLA). Margin: 0 sınırda, 1 içeride. */
		void Crop(int32& Type, int32& Angle, double& Margin) const
		{
			Type = 0, Angle = 0, Margin = 1;
			if (Tile->Crop.IsEmpty()) return;
			const double X = U * 1024, Y = V * 1024;
			const int32 I = FMath::Clamp(int32(X), 1, 1022), J = FMath::Clamp(int32(Y), 1, 1022);
			const double Fx = FMath::Clamp(X - I, 0.0, 1.0), Fy = FMath::Clamp(Y - J, 0.0, 1.0);
			const double Wx[3] = {0.5 * FMath::Square(1 - Fx), 0.75 - FMath::Square(Fx - 0.5), 0.5 * FMath::Square(Fx)};
			const double Wy[3] = {0.5 * FMath::Square(1 - Fy), 0.75 - FMath::Square(Fy - 0.5), 0.5 * FMath::Square(Fy)};
			int32 Id[9], Seen = 0;
			double Sum[9];
			for (int32 K = 0; K < 9; ++K)
			{
				const int32 At = (J + K / 3 - 1) * 1024 + I + K % 3 - 1;
				const uint8 T = Tile->Crop[At];
				const int32 Now = T == 0 ? 0 : T << 8 | Tile->Crop[1024 * 1024 + At];
				int32 L = 0;
				while (L < Seen && Id[L] != Now) ++L;
				if (L == Seen) Id[Seen] = Now, Sum[Seen++] = 0;
				Sum[L] += Wx[K % 3] * Wy[K / 3];
			}
			int32 Winner = 0;
			for (int32 L = 1; L < Seen; ++L) if (Sum[L] > Sum[Winner]) Winner = L;
			double Second = 0;
			for (int32 L = 0; L < Seen; ++L) if (L != Winner) Second = FMath::Max(Second, Sum[L]);
			Type = Id[Winner] >> 8, Angle = Id[Winner] & 255, Margin = Sum[Winner] - Second;
		}

		double Lush() const
		{
			if (Tile->Crop.IsEmpty()) return 0.5;
			const int32 At = FMath::Min(1023, int32(V * 1024)) * 1024 + FMath::Min(1023, int32(U * 1024));
			return Tile->Crop[At] != 0 && Tile->Crop[At] != 7 ? 0.5 : Tile->Crop[1024 * 1024 + At] / 255.0;
		}

		/** Taban arazisinin z12 üçgenleri: yükseklik (elipsoit, m) ve eğim (doğu, kuzey). */
		bool Ground(double Latitude, double& Height, FVector2D& Slope) const
		{
			if (Tile->Surface.IsEmpty()) return false;
			const double Gx = U * (SurfaceSide - 1), Gy = V * (SurfaceSide - 1);
			const int32 I = FMath::Clamp(int32(Gx), 0, SurfaceSide - 2), J = FMath::Clamp(int32(Gy), 0, SurfaceSide - 2);
			const double S = Gx - I, T = Gy - J;
			auto At = [this](int32 Row, int32 Column)
			{
				const uint8* P = Tile->Surface.GetData() + (Row * SurfaceSide + Column) * 4;
				return P[0] * 256.0 + P[1] + P[2] / 256.0 - 32768.0;
			};
			const double A = At(J, I), B = At(J, I + 1), C = At(J + 1, I), D = At(J + 1, I + 1);
			const double Step = 40075016.686 * FMath::Cos(FMath::DegreesToRadians(Latitude)) / ZoomTiles / (SurfaceSide - 1);
			if (S + T <= 1) Height = A + S * (B - A) + T * (C - A), Slope = FVector2D((B - A) / Step, (A - C) / Step);
			else Height = D + (1 - S) * (C - D) + (1 - T) * (B - D), Slope = FVector2D((D - C) / Step, (B - D) / Step);
			return true;
		}
	};

	template <typename T> void ReadList(const FJsonObject& From, const TCHAR* Name, TArray<T>& Out)
	{
		const TArray<TSharedPtr<FJsonValue>>* Items = nullptr;
		if (From.TryGetArrayField(Name, Items)) for (const auto& V : *Items) Out.Add(static_cast<T>(V->AsNumber()));
	}
}

bool UTRFloraSubsystem::IsActive()
{
	static const bool bOn = [] { int32 V = 1; FParse::Value(FCommandLine::Get(), TEXT("-TRFlora="), V); return V != 0 && FPaths::FileExists(FPaths::ProjectDir() / TEXT("Data/bitki.json")); }();
	return bOn;
}

bool UTRFloraSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const { return WorldType == EWorldType::Game || WorldType == EWorldType::PIE; }

TStatId UTRFloraSubsystem::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UTRFloraSubsystem, STATGROUP_Tickables); }

bool UTRFloraSubsystem::LoadShapes()
{
	const FString Path = FPaths::ProjectDir() / TEXT("Data/kaya.json");
	FString Text;
	TSharedPtr<FJsonObject> Json;
	if (!FFileHelper::LoadFileToString(Text, *Path) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Json))
	{
		UE_LOG(LogTRFlora, Warning, TEXT("kaya biçimleri okunamadı, kayalara çarpılmaz: %s (ecisim.ps1 bitki)"), *Path);
		return true;
	}
	for (const auto& Pair : Json->Values)
	{
		const FJsonObject& J = *Pair.Value->AsObject();
		FTRSolidShape& S = Shapes.AddDefaulted_GetRef();
		S.Name = Pair.Key;
		S.X0 = J.GetNumberField(TEXT("x0")), S.Y0 = J.GetNumberField(TEXT("y0"));
		S.StepX = J.GetNumberField(TEXT("step_x")), S.StepY = J.GetNumberField(TEXT("step_y"));
		S.Rows = J.GetIntegerField(TEXT("rows")), S.Columns = J.GetIntegerField(TEXT("columns"));
		for (const auto& V : J.GetArrayField(TEXT("top")))
		{
			const int32 At = S.Top.Num();
			const float Z = V->IsNull() ? -std::numeric_limits<float>::infinity() : float(V->AsNumber());
			S.Top.Add(Z);
			if (V->IsNull()) continue;
			S.Height = FMath::Max(S.Height, double(Z));
			S.Reach = FMath::Max(S.Reach, FMath::Sqrt(FMath::Square(S.X0 + At / S.Columns * S.StepX) + FMath::Square(S.Y0 + At % S.Columns * S.StepY)));
		}
	}
	return true;
}

bool UTRFloraSubsystem::LoadConfig()
{
	const FString Path = FPaths::ProjectDir() / TEXT("Data/bitki.json");
	FString Text;
	TSharedPtr<FJsonObject> Json;
	const TArray<TSharedPtr<FJsonValue>>* Items = nullptr;
	if (!FFileHelper::LoadFileToString(Text, *Path) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Json) || !Json->TryGetArrayField(TEXT("layers"), Items))
	{
		UE_LOG(LogTRFlora, Error, TEXT("bitki tablosu okunamadı: %s"), *Path);
		return false;
	}
	for (const TSharedPtr<FJsonValue>& Value : *Items)
	{
		const FJsonObject& J = *Value->AsObject();
		FTRFloraLayer& L = Layers.AddDefaulted_GetRef();
		L.Name = J.GetStringField(TEXT("name"));
		TArray<FString> Names;
		J.TryGetStringArrayField(TEXT("meshes"), Names);
		for (const FString& Name : Names)
		{
			const FString Asset = Name.StartsWith(TEXT("/")) ? Name : TEXT("/Game/Bitki/SM_") + Name;
			if (UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Asset)) L.Meshes.Add(Mesh), Meshes.Add(Mesh);
			else UE_LOG(LogTRFlora, Error, TEXT("%s: %s yok (ecisim.ps1 bitki)"), *L.Name, *Asset);
		}
		J.TryGetNumberField(TEXT("density"), L.Density);
		J.TryGetNumberField(TEXT("inner_m"), L.Inner);
		J.TryGetNumberField(TEXT("radius_m"), L.Radius);
		J.TryGetNumberField(TEXT("cell_m"), L.Cell);
		TArray<double> Pair;
		ReadList(J, TEXT("scale"), Pair);
		if (Pair.Num() == 2) L.MinScale = Pair[0], L.MaxScale = Pair[1];
		Pair.Reset();
		ReadList(J, TEXT("slope_deg"), Pair);
		if (Pair.Num() == 2) L.MinSlope = Pair[0], L.MaxSlope = Pair[1];
		Pair.Reset();
		ReadList(J, TEXT("grid_m"), Pair);
		if (Pair.Num() == 2) L.Grid = Pair[0], L.GridAcross = Pair[1];
		Pair.Reset();
		ReadList(J, TEXT("months"), Pair);
		if (Pair.Num() == 2) L.FromMonth = Pair[0], L.ToMonth = Pair[1];
		Pair.Reset();
		ReadList(J, TEXT("color"), Pair);
		if (Pair.Num() == 3) L.Color = FLinearColor(Pair[0], Pair[1], Pair[2]);
		ReadList(J, TEXT("cover"), L.Classes);
		ReadList(J, TEXT("crops"), L.Crops);
		J.TryGetNumberField(TEXT("lush"), L.Lush);
		J.TryGetNumberField(TEXT("clump"), L.Clump);
		J.TryGetNumberField(TEXT("clump_m"), L.ClumpSize);
		J.TryGetNumberField(TEXT("clump_at"), L.ClumpAt);
		J.TryGetNumberField(TEXT("skew"), L.Skew);
		J.TryGetNumberField(TEXT("stray_m"), L.Stray);
		Pair.Reset();
		ReadList(J, TEXT("band_m"), Pair);
		if (Pair.Num() == 2) L.Band = Pair[0], L.BandShare = Pair[1];
		Pair.Reset();
		ReadList(J, TEXT("hollow_m"), Pair);
		if (Pair.Num() == 2) L.Hollow = Pair[0], L.HollowDepth = Pair[1];
		J.TryGetNumberField(TEXT("verge_m"), L.Verge);
		J.TryGetNumberField(TEXT("tint"), L.Tint);
		J.TryGetNumberField(TEXT("wind_m"), L.Wind);
		if (J.TryGetBoolField(TEXT("solid"), L.bSolid) && L.bSolid)
			for (const FString& Name : Names)
			{
				const int32 Shape = Shapes.IndexOfByPredicate([&](const FTRSolidShape& S) { return S.Name == Name; });
				if (Shape == INDEX_NONE && !Shapes.IsEmpty()) UE_LOG(LogTRFlora, Error, TEXT("%s: %s modelinin biçimi yok (ecisim.ps1 bitki)"), *L.Name, *Name);
				L.Shapes.Add(Shape);
				L.Reach.Add(Shape == INDEX_NONE ? 0 : Shapes[Shape].Reach);
			}
		J.TryGetBoolField(TEXT("shadow"), L.bShadow);
		J.TryGetBoolField(TEXT("burns"), L.bBurns);
		J.TryGetBoolField(TEXT("airfield"), L.bAirfield);
		J.TryGetBoolField(TEXT("season"), L.bSeason);
		if (L.Meshes.IsEmpty() || L.Cell <= 0 || L.Radius <= L.Inner) Layers.Pop();
	}
	ReadList(*Json, TEXT("season"), Season);
	Cells.SetNum(Layers.Num());
	return Layers.Num() > 0;
}

void UTRFloraSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	if (!IsActive() || !FTRGeo::FindGeoreference(&InWorld) || !LoadShapes() || !LoadConfig()) return;
	SolidDone = MakeShared<FSolidQueue, ESPMode::ThreadSafe>();
	Georeference = FTRGeo::FindGeoreference(&InWorld);
	Done = MakeShared<TQueue<FDone, EQueueMode::Mpsc>, ESPMode::ThreadSafe>();
	FActorSpawnParameters Spawn;
	Spawn.ObjectFlags |= RF_Transient;
	Holder = InWorld.SpawnActor<AActor>(Spawn);
	USceneComponent* Base = NewObject<USceneComponent>(Holder);
	Holder->SetRootComponent(Base);
	Base->RegisterComponent();
	UTRStreamingSubsystem::OnRebase().AddWeakLambda(this, [this](bool bAfter) { if (bAfter) Clear(), bFrame = false; });
	UE_LOG(LogTRFlora, Display, TEXT("bitki: %d katman"), Layers.Num());
}

void UTRFloraSubsystem::Deinitialize()
{
	UTRStreamingSubsystem::OnRebase().RemoveAll(this);
	Super::Deinitialize();
}

void UTRFloraSubsystem::Clear()
{
	++Version;
	for (UTRFloraComponent* Pool : Pools) if (IsValid(Pool)) Pool->DestroyComponent();
	Pools.Reset();
	PoolIndex.Reset();
	for (auto& Map : Cells) Map.Reset();
	Ready.Reset();
	Instances = 0;
}

void UTRFloraSubsystem::MoveFrame(double Longitude, double Latitude)
{
	Clear();
	// Bölge belliyse yerleşim onun ortasından kurulur. Yoksa başlangıç yuvarlanır: kamera nereden gelirse gelsin aynı yerde aynı bitkiler çıkar.
	const double Lon = bHome ? Anchor.X : FMath::RoundToDouble(Longitude * 10) / 10, Lat = bHome ? Anchor.Y : FMath::RoundToDouble(Latitude * 10) / 10;
	Orient(Lon, Lat, Frame.Ecef, Frame.East, Frame.North, Frame.Up);
	Frame.Origin = FTRGeo::ToUnreal(Georeference, Lon, Lat, 0);
	const FMatrix M = FTRGeo::EsuToUnreal(Georeference, Frame.Origin);
	Frame.UeEast = M.GetScaledAxis(EAxis::X).GetSafeNormal();
	Frame.UeNorth = -M.GetScaledAxis(EAxis::Y).GetSafeNormal();
	Frame.UeUp = M.GetScaledAxis(EAxis::Z).GetSafeNormal();
	bFrame = true;
}

void UTRFloraSubsystem::SetAnchor(double Longitude, double Latitude)
{
	Anchor = FVector2D(Longitude, Latitude);
	bAnchor = true, bFrame = false;
	Orient(Longitude, Latitude, Home.Ecef, Home.East, Home.North, Home.Up);
	Home.Origin = FVector::ZeroVector, Home.UeEast = FVector(1, 0, 0), Home.UeNorth = FVector(0, -1, 0), Home.UeUp = FVector(0, 0, 1);
	SolidCells.Reset();
	SolidTiles.Reset();
	SolidDone = MakeShared<FSolidQueue, ESPMode::ThreadSafe>();  // eski bölgenin yoldaki hücreleri düşer
}

bool UTRFloraSubsystem::CollectSolids(TConstArrayView<FVector2D> Places, double Near, double Radius, TArray<FTRSolid>& Out)
{
	if (!bAnchor || !Holder || Shapes.IsEmpty() || Root.IsEmpty()) return true;
	TPair<FIntVector, TArray<FTRSolid>> Next;
	while (SolidDone->Dequeue(Next))
	{
		SolidCells.Add(Next.Key, true);
		Out.Append(MoveTemp(Next.Value));
	}
	constexpr double Least = 0.45;  // m; bundan alçak taşın üstünden geçilir
	TArray<double> Heights;
	for (const FTRSolidShape& Shape : Shapes) Heights.Add(Shape.Height);
	bool bWaiting = false;
	// Çevredeki bütün hücreler verilmişse true; istenmemiş olanları başlatır.
	const auto Ask = [&](double Reach)
	{
		bool bAll = true;
		for (int32 L = 0; L < Layers.Num(); ++L)
		{
			if (!Layers[L].bSolid) continue;
			const double S = Layers[L].Cell;
			for (const FVector2D& Place : Places)
			{
				const FVector D = ToEcef(Place.X, Place.Y, 0) - Home.Ecef;
				const FVector2D At(D | Home.East, D | Home.North);
				for (int32 I = FMath::FloorToInt32((At.X - Reach) / S); I <= FMath::FloorToInt32((At.X + Reach) / S); ++I)
					for (int32 J = FMath::FloorToInt32((At.Y - Reach) / S); J <= FMath::FloorToInt32((At.Y + Reach) / S); ++J)
					{
						const FIntVector Key(L, I, J);
						if (const bool* bDone = SolidCells.Find(Key)) { bAll &= *bDone; continue; }
						bAll = false;
						if (SolidRunning >= 32) continue;
						FTiles Around;
						if (!TilesFor(Home, S, FIntPoint(I, J), SolidTiles, Around)) { bWaiting = true; continue; }
						SolidCells.Add(Key, false);
						++SolidRunning;
						Async(EAsyncExecution::ThreadPool, [Self = TWeakObjectPtr<UTRFloraSubsystem>(this), Queue = SolidDone, Layer = Layers[L], Key, In = Home, Around = MoveTemp(Around), Heights]()
						{
							FBatch Batch;
							Scatter(Layer, Key.X, FIntPoint(Key.Y, Key.Z), In, Around, 1, 6, Batch);
							TArray<FTRSolid> Found;
							for (int32 K = 0; K < Batch.ByMesh.Num(); ++K)
								for (const FTransform& T : Batch.ByMesh[K])
								{
									if (Layer.Shapes[K] == INDEX_NONE || Heights[Layer.Shapes[K]] * T.GetScale3D().Z < Least) continue;
									const FVector P = T.GetLocation() / 100.0;
									const FVector2D LonLat = ToLonLat(In.Ecef + In.East * P.X - In.North * P.Y + In.Up * P.Z);
									Found.Add({LonLat.X, LonLat.Y, T.GetRotation(), T.GetScale3D(), Layer.Shapes[K]});
								}
							Queue->Enqueue({Key, MoveTemp(Found)});
							AsyncTask(ENamedThreads::GameThread, [Self] { if (Self.IsValid()) --Self->SolidRunning; });
						});
					}
			}
		}
		return bAll;
	};
	const bool bNear = Ask(Near);  // önce herkesin yakını
	if (bNear) Ask(Radius);
	if (!bWaiting && SolidRunning == 0 && SolidTiles.Num() > 9) SolidTiles.Reset();
	return bNear;
}

bool UTRFloraSubsystem::TilesFor(const FFrame& In, double S, const FIntPoint& Cell, FTiles& From, FTiles& Out)
{
	FIntPoint Min(MAX_int32), Max(MIN_int32);
	for (int32 K = 0; K < 4; ++K)
	{
		const FVector2D T = ToTile(ToLonLat(In.Ecef + In.East * ((Cell.X + (K & 1)) * S) + In.North * ((Cell.Y + (K >> 1)) * S)));
		Min = Min.ComponentMin(FIntPoint(FMath::FloorToInt32(T.X), FMath::FloorToInt32(T.Y)));
		Max = Max.ComponentMax(FIntPoint(FMath::FloorToInt32(T.X), FMath::FloorToInt32(T.Y)));
	}
	bool bReady = true;
	for (int32 X = Min.X; X <= Max.X; ++X)
		for (int32 Y = Min.Y; Y <= Max.Y; ++Y)
		{
			TSharedPtr<FTRFloraTile, ESPMode::ThreadSafe>& Tile = From.FindOrAdd(FIntPoint(X, Y));
			if (const auto* Shared = Tile ? nullptr : Tiles.Find(FIntPoint(X, Y))) Tile = *Shared;
			if (!Tile)
			{
				Tile = MakeShared<FTRFloraTile, ESPMode::ThreadSafe>();
				auto Load = [this, X, Y, Tile](const TCHAR* Layer, TArray<uint8> FTRFloraTile::* Into, int32 Bytes, ERGBFormat Format, const TCHAR* Second)
				{
					++Tile->Waiting;
					FTRFetch::GetPng(FString::Printf(TEXT("%s%s/12/%d-%d.png"), *Root, Layer, X, Y), Format, [this, Tile, Into, Bytes, Format, Second, X, Y](bool bOk, int32, int32, TArray<uint8>&& Raw)
					{
						if (bOk && Raw.Num() == Bytes) (*Tile).*Into = MoveTemp(Raw);
						else if (Second)
						{
							FTRFetch::GetPng(FString::Printf(TEXT("%s%s/12/%d-%d.png"), *Root, Second, X, Y), Format, [Tile, Into, Bytes](bool bFound, int32, int32, TArray<uint8>&& Other)
							{
								if (bFound && Other.Num() == Bytes) (*Tile).*Into = MoveTemp(Other);
								--Tile->Waiting;
							});
							return;
						}
						--Tile->Waiting;
					});
				};
				Load(TEXT("cover10"), &FTRFloraTile::Cover, 1024 * 1024, ERGBFormat::Gray, nullptr);
				Load(TEXT("vegmask"), &FTRFloraTile::Mask, 1024 * 1024, ERGBFormat::Gray, nullptr);
				Load(TEXT("ekin"), &FTRFloraTile::Crop, 2 * 1024 * 1024, ERGBFormat::Gray, nullptr);
				Load(TEXT("roadmask"), &FTRFloraTile::Road, 512 * 4096, ERGBFormat::Gray, TEXT("trackmask"));
				Load(TEXT("surface"), &FTRFloraTile::Surface, SurfaceSide * SurfaceSide * 4, ERGBFormat::RGBA, nullptr);
			}
			bReady &= Tile->Waiting == 0;
			Out.Add(FIntPoint(X, Y), Tile);
		}
	return bReady;
}

void UTRFloraSubsystem::Scatter(const FTRFloraLayer& Layer, int32 LayerIndex, const FIntPoint& Cell, const FFrame& Frame, const FTiles& Tiles, double Density, int32 Month, FBatch& Out)
{
	const int32 Kinds = Layer.Meshes.Num();
	Out.ByMesh.SetNum(Kinds);
	Out.Data.SetNum(Kinds);
	const double S = Layer.Cell, E0 = Cell.X * S, N0 = Cell.Y * S;
	FReader Read{Tiles};
	const FQuat Upright = FQuat::FindBetweenNormals(FVector::UpVector, Frame.UeUp);
	const FQuat ToNorth = FRotationMatrix::MakeFromXZ(Frame.UeEast, Frame.UeUp).ToQuat();
	const int64 Seed = 1000 + LayerIndex;

	auto Put = [&](double E, double N, double Latitude, FDice& Dice, const FQuat& Turn, double Tone, double Size)
	{
		double Height = 0;
		FVector2D Slope;
		if (!Read.Ground(Latitude, Height, Slope)) return;
		const double Steep = FMath::RadiansToDegrees(FMath::Atan(Slope.Size()));
		if (Steep > Layer.MaxSlope || Steep < Layer.MinSlope) return;
		FQuat Yaw = Turn;
		if (Layer.Band > 0)
		{
			// Tabaka kot boyunca sürer, hafif eğik ve dalgalıdır; sert tabaka yamacı kuşak kuşak deler.
			const double Level = Height + 0.03 * E + 9 * Noise(E / 210, N / 210, 21) + 2.5 * Noise(E / 37, N / 37, 22);
			if (FMath::Frac(Level / Layer.Band) > Layer.BandShare) return;
			Yaw = FQuat(Frame.UeUp, FMath::Atan2(Slope.X, Slope.Y) + Dice.In(-0.35, 0.35) + (Dice.Next() < 0.5 ? PI : 0)) * Upright;
		}
		// Yerel düzlemden sapma: yerin eğriliği uzaklığın karesiyle büyür, burada tam konumdan hesaplanır.
		const FVector Level = Frame.Ecef + Frame.East * E + Frame.North * N;
		const FVector2D LonLat = ToLonLat(Level);
		const FVector D = ToEcef(LonLat.X, LonLat.Y, Height) - Frame.Ecef;
		const FVector At = Frame.Origin + (Frame.UeEast * (D | Frame.East) + Frame.UeNorth * (D | Frame.North) + Frame.UeUp * (D | Frame.Up)) * 100.0;
		const FVector Normal = (Frame.UeUp - Frame.UeEast * Slope.X - Frame.UeNorth * Slope.Y).GetSafeNormal();
		const FQuat Tilt = FQuat::FindBetweenNormals(Frame.UeUp, FMath::Lerp(Frame.UeUp, Normal, 0.85).GetSafeNormal());
		const int32 Kind = FMath::Min(Kinds - 1, int32(Dice.Next() * Kinds));
		const double Scale = Size * FMath::Lerp(Layer.MinScale, Layer.MaxScale, FMath::Pow(Dice.Next(), Layer.Skew));
		if (Layer.bSolid && Layer.Reach.IsValidIndex(Kind))
		{
			// Gövdesi yola taşan kaya konmaz: araçlar ona çarpar.
			const double Reach = Layer.Reach[Kind] * Scale + 1.0;
			const int32 Steps = FMath::CeilToInt32(Reach / 1.9);
			for (int32 I = -Steps; I <= Steps; ++I)
				for (int32 J = -Steps; J <= Steps; ++J)
					if (I * I + J * J <= Steps * Steps && Read.Road(I, J)) return;
		}
		Out.ByMesh[Kind].Emplace(Tilt * Yaw, At, FVector(Scale, Scale, Scale * Dice.In(0.92, 1.08)));
		const double Light = Tone * Dice.In(1 - Layer.Tint, 1 + Layer.Tint), Warm = Dice.In(-0.5, 0.5) * Layer.Tint;
		Out.Data[Kind].Append({float(Layer.Color.R * Light * (1 + Warm)), float(Layer.Color.G * Light), float(Layer.Color.B * Light * (1 - Warm))});
	};

	if (Layer.Grid > 0)
	{
		// Ekin: her parselin kendi yönünde kesintisiz ızgara. Önce hücreye düşen parseller bulunur.
		TArray<FIntPoint, TInlineAllocator<8>> Fields;
		const int32 Probes = FMath::Max(2, FMath::CeilToInt32(S / 4));
		for (int32 I = 0; I <= Probes; ++I)
			for (int32 J = 0; J <= Probes; ++J)
			{
				if (!Read.Look(ToTile(ToLonLat(Frame.Ecef + Frame.East * (E0 + S * I / Probes) + Frame.North * (N0 + S * J / Probes))))) continue;
				int32 Type, Angle;
				double Margin;
				Read.Crop(Type, Angle, Margin);
				if (Layer.Crops.Contains(Type)) Fields.AddUnique(FIntPoint(Type, Angle));
			}
		for (const FIntPoint& Field : Fields)
		{
			double Sin, Cos;
			FMath::SinCos(&Sin, &Cos, Field.Y * PI / 256);
			double U0 = 1e18, U1 = -1e18, V0 = 1e18, V1 = -1e18;
			for (int32 K = 0; K < 4; ++K)
			{
				const double E = E0 + (K & 1) * S, N = N0 + (K >> 1) * S, U = E * Cos + N * Sin, V = N * Cos - E * Sin;
				U0 = FMath::Min(U0, U), U1 = FMath::Max(U1, U), V0 = FMath::Min(V0, V), V1 = FMath::Max(V1, V);
			}
			const FQuat Along = FQuat(Frame.UeUp, -Field.Y * PI / 256) * ToNorth;
			for (int64 I = FMath::FloorToInt64(U0 / Layer.Grid); I <= FMath::CeilToInt64(U1 / Layer.Grid); ++I)
				for (int64 J = FMath::FloorToInt64(V0 / Layer.GridAcross); J <= FMath::CeilToInt64(V1 / Layer.GridAcross); ++J)
				{
					FDice Stray(J, I, Seed * 1024 + Field.Y);
					const double U = (I + 0.5) * Layer.Grid + Stray.In(-1, 1) * Layer.Stray, V = (J + 0.5) * Layer.GridAcross + Stray.In(-1, 1) * Layer.Stray * 0.3;
					const double E = U * Cos - V * Sin, N = U * Sin + V * Cos;
					if (E < E0 || N < N0 || E >= E0 + S || N >= N0 + S) continue;
					const FVector2D LonLat = ToLonLat(Frame.Ecef + Frame.East * E + Frame.North * N);
					if (!Read.Look(ToTile(LonLat))) continue;
					int32 Type, Angle;
					double Margin;
					Read.Crop(Type, Angle, Margin);
					if (Type != Field.X || Angle != Field.Y || Margin < 0.10 || Read.Allowed(false) < 0.5) continue;
					if (Layer.Clump > 0 && Noise(E / Layer.ClumpSize, N / Layer.ClumpSize, 41) < Layer.ClumpAt) continue;  // tarlaların bir bölümünde yoktur: balya toplanmış, su kapalı
					FDice Dice(I, J, Seed * 512 + Field.Y);
					if (Dice.Next() > Density * Layer.Density) continue;  // ilk zar sıradır: seyrek halkadaki bitkiler sık halkanın alt kümesidir
					// Tarlada verim yer yer değişir: cılız yerde bitki kısa ve soluk, en zayıf yerde tek tük boşluk vardır.
					const double Vigor = Noise(E / 23, N / 23, 77);
					if (Dice.Next() < 0.10 - Vigor) continue;
					Put(E, N, LonLat.Y, Dice, (Dice.Next() < 0.5 ? FQuat::Identity : FQuat(Frame.UeUp, PI)) * Along, 0.90 + 0.2 * Vigor, FMath::Lerp(0.72, 1.0, FMath::SmoothStep(0.0, 0.35, Vigor)));
				}
		}
		return;
	}

	const int32 Count = FMath::CeilToInt32(Layer.Density * Density * S * S);
	for (int32 I = 0; I < Count; ++I)
	{
		FDice Dice(Cell.X, Cell.Y, Seed * 100003 + I);
		const double E = E0 + Dice.Next() * S, N = N0 + Dice.Next() * S, Chance = Dice.Next();
		const FVector2D LonLat = ToLonLat(Frame.Ecef + Frame.East * E + Frame.North * N);
		// Sınıf sınırları 7 metrelik kareler gibi durmasın diye bakılan yer biraz kaydırılır.
		const double Shift = 6.0 / 111320.0;
		const FVector2D Near(LonLat.X + (Noise(E / 5, N / 5, 11) - 0.5) * 2 * Shift, LonLat.Y + (Noise(E / 5, N / 5, 12) - 0.5) * 2 * Shift);
		if (!Read.Look(ToTile(Near))) continue;
		int32 Class = Read.Cover();
		const double Lush = Read.Lush();
		if (!Read.Look(ToTile(LonLat))) continue;
		int32 Type, Angle;
		double Margin;
		Read.Crop(Type, Angle, Margin);
		if (Type == 7)
		{
			if (!Layer.bAirfield) continue;
			Type = 0, Class = 30;
		}
		double Weight = 1;
		if (Layer.Verge > 0)
		{
			// Tarla sınırı: iki parselin arasındaki sürülmeyen şerit. Yol kenarı: ince yol maskesine yakın yer.
			const int32 Steps = FMath::Max(1, FMath::RoundToInt32(Layer.Verge / 1.9));
			bool bSide = Type > 0 && Margin < 0.10 + Layer.Verge * 0.05;
			for (int32 K = 1; K <= Steps && !bSide; ++K) bSide = Read.Road(K, 0) || Read.Road(-K, 0) || Read.Road(0, K) || Read.Road(0, -K);
			if (!bSide) continue;
		}
		else if (!Layer.Crops.IsEmpty()) { if (!Layer.Crops.Contains(Type)) continue; }
		else if (Type > 0 && Margin >= 0.10) continue;  // ekili tarlada yabani bitki yok
		if (!Layer.Classes.IsEmpty() && !Layer.Classes.Contains(Class)) continue;
		if (Layer.Lush > 0) Weight *= FMath::Clamp(FMath::Lerp(1.0, Lush * 1.7, Layer.Lush), 0.0, 1.0);
		else if (Layer.Lush < 0) Weight *= FMath::Clamp(FMath::Lerp(1.0, (1 - Lush) * 1.7, -Layer.Lush), 0.0, 1.0);
		if (Layer.Clump > 0)
		{
			const double Big = Noise(E / Layer.ClumpSize, N / Layer.ClumpSize, Seed), Small = Noise(E / Layer.ClumpSize * 3.1, N / Layer.ClumpSize * 3.1, Seed + 1);
			Weight *= FMath::Lerp(1.0, FMath::SmoothStep(Layer.ClumpAt - 0.12, Layer.ClumpAt + 0.12, Big * 0.7 + Small * 0.3), Layer.Clump);
		}
		if (Weight <= Chance) continue;
		if (Layer.Hollow > 0)
		{
			double Here = 0, Around = 0, Height = 0;
			FVector2D Unused;
			int32 Seen = 0;
			if (!Read.Ground(LonLat.Y, Here, Unused)) continue;
			for (const FVector2D& Step : {FVector2D(1, 0), FVector2D(-1, 0), FVector2D(0, 1), FVector2D(0, -1)})
			{
				const FVector2D Side = ToLonLat(Frame.Ecef + Frame.East * (E + Step.X * Layer.Hollow) + Frame.North * (N + Step.Y * Layer.Hollow));
				if (Read.Look(ToTile(Side)) && Read.Ground(Side.Y, Height, Unused)) Around += Height, ++Seen;
			}
			if (Seen == 0 || !Read.Look(ToTile(LonLat))) continue;
			Weight *= FMath::SmoothStep(0.3, 1.0, (Around / Seen - Here) / Layer.HollowDepth);
			if (Weight <= Chance) continue;
		}
		if (Weight * Read.Allowed(Class == 50) <= Chance) continue;
		const FQuat Turn = FQuat(Frame.UeUp, Dice.Next() * 2 * PI) * Upright;
		Put(E, N, LonLat.Y, Dice, Turn, 0.88 + 0.24 * Noise(E / 31, N / 31, 5), 1);
	}
}

UTRFloraComponent* UTRFloraSubsystem::Pool(int32 LayerIndex, int32 MeshIndex)
{
	const uint64 Key = uint64(LayerIndex) << 32 | uint32(MeshIndex);
	if (const int32* Found = PoolIndex.Find(Key)) return Pools[*Found];
	const FTRFloraLayer& Layer = Layers[LayerIndex];
	UTRFloraComponent* C = NewObject<UTRFloraComponent>(Holder);
	C->SetStaticMesh(Layer.Meshes[MeshIndex]);
	C->SetNumCustomDataFloats(3);
	C->SetMobility(EComponentMobility::Movable);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(Layer.bShadow);
	C->bAffectDistanceFieldLighting = false;
	C->bAffectDynamicIndirectLighting = false;
	C->bVisibleInRayTracing = false;
	C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;  // rüzgâr gölge sayfalarını her kare bozmasın
	C->SetCullDistances(0, int32((Layer.Radius * AppliedRadius + Layer.Cell) * 100));
	C->SetWorldPositionOffsetDisableDistance(int32(FMath::Max(1.0, Layer.Wind) * 100));
	if (Layer.Wind <= 0) C->SetEvaluateWorldPositionOffset(false);
	C->SetupAttachment(Holder->GetRootComponent());
	C->RegisterComponent();
	PoolIndex.Add(Key, Pools.Add(C));
	return C;
}

int32 UTRFloraSubsystem::Request(int32 LayerIndex, const FVector2D& At, double Agl, int32 Room)
{
	const FTRFloraLayer& Layer = Layers[LayerIndex];
	TMap<FIntPoint, FCell>& Map = Cells[LayerIndex];
	const double S = Layer.Cell, Radius = Layer.Radius * AppliedRadius, Inner = Layer.Inner * AppliedRadius;
	const bool bShown = Agl < Radius && (Layer.FromMonth <= Layer.ToMonth ? Month >= Layer.FromMonth && Month <= Layer.ToMonth : Month >= Layer.FromMonth || Month <= Layer.ToMonth);
	auto Distance = [&](const FIntPoint& C) { return FMath::Sqrt(FMath::Square((C.X + 0.5) * S - At.X) + FMath::Square((C.Y + 0.5) * S - At.Y)); };
	for (auto It = Map.CreateIterator(); It; ++It)
	{
		const double D = Distance(It.Key());
		if (bShown && D < Radius + S && (Inner <= 0 || D > Inner - S)) continue;
		for (auto& P : It.Value().Placed)
		{
			Pools[P.Key]->RemoveInstancesById(P.Value, false);
			Instances -= P.Value.Num();
		}
		It.RemoveCurrent();
	}
	if (!bShown || Room <= 0) return 0;
	// Ekinin kenarı çember gibi kesilmesin: hücre uzaklaştıkça seyrekleşir. Kademe değişen hücre yeniden dikilir, yenisi gelene kadar eskisi durur.
	auto TierAt = [&](double D)
	{
		if (Layer.Grid <= 0) return 0;
		const double T = D / Radius;
		return T < 0.52 ? 0 : T < 0.68 ? 1 : T < 0.82 ? 2 : 3;
	};
	TArray<TPair<double, FIntPoint>> Missing;
	const int32 R = FMath::CeilToInt32(Radius / S);
	const FIntPoint Mid(FMath::FloorToInt32(At.X / S), FMath::FloorToInt32(At.Y / S));
	for (int32 I = -R; I <= R; ++I)
		for (int32 J = -R; J <= R; ++J)
		{
			const FIntPoint C = Mid + FIntPoint(I, J);
			const double D = Distance(C);
			if (D > Radius || (Inner > 0 && D < Inner)) continue;
			const FCell* const Old = Map.Find(C);
			if (!Old || (Old->bReady && Old->Tier != TierAt(D) && Old->Tier != TierAt(D + 0.12 * S) && Old->Tier != TierAt(D - 0.12 * S))) Missing.Emplace(D, C);
		}
	Missing.Sort([](const auto& A, const auto& B) { return A.Key < B.Key; });
	FTRFloraLayer Dressed = Layer;
	if (Layer.bSeason && Season.IsValidIndex(Month - 1)) Dressed.Color *= FMath::Lerp(FLinearColor::White, FLinearColor(0.50f, 0.84f, 0.58f), float(Season[Month - 1]));
	int32 Sent = 0;
	for (const auto& Next : Missing)
	{
		if (Sent >= Room) break;
		FTiles Near;
		if (!TilesFor(Frame, S, Next.Value, Tiles, Near)) return Sent;
		FCell& Planted = Map.FindOrAdd(Next.Value);
		Planted.bReady = false;
		Planted.Tier = TierAt(Next.Key);
		constexpr double Keep[] = {1.0, 0.62, 0.32, 0.12};
		++Sent;
		++Running;
		Async(EAsyncExecution::ThreadPool, [Queue = Done, Layer = Dressed, LayerIndex, Cell = Next.Value, Frame = Frame, Near = MoveTemp(Near), Density = AppliedDensity * Keep[Planted.Tier], Month = Month, Version = Version]()
		{
			FDone Result;
			Result.Layer = LayerIndex, Result.Version = Version, Result.Cell = Cell;
			Scatter(Layer, LayerIndex, Cell, Frame, Near, Density, Month, Result.Batch);
			Queue->Enqueue(MoveTemp(Result));
		});
	}
	return Sent;
}

bool UTRFloraSubsystem::IsBare(const FVector& At) const
{
	const FVector D = (At - Frame.Origin) / 100;
	const FVector2D P(D | Frame.UeEast, D | Frame.UeNorth);
	for (const FBare& B : Bares)
	{
		const FVector C = B.Ecef - Frame.Ecef;
		const double Far = FVector2D::Distance(P, FVector2D(C | Frame.East, C | Frame.North)) / B.Radius;
		// Kenarda seyrekleşir: hangi bitkinin kalacağı yerinden belli olur.
		if (Far < 1 && Far < 0.62 + 0.38 * FMath::Frac(FMath::Abs(FMath::Sin(P.X * 12.9898 + P.Y * 78.233)) * 43758.5453)) return true;
	}
	return false;
}

void UTRFloraSubsystem::Bare(double Longitude, double Latitude, double Radius)
{
	if (Radius <= 0)
	{
		if (!Bares.IsEmpty() || !Burnt.IsEmpty()) Bares.Reset(), Burnt.Reset(), Clear();
		return;
	}
	if (Bares.Num() >= 24) Bares.RemoveAt(0);
	Bares.Add({ToEcef(Longitude, Latitude, 0), Radius});
	if (!bFrame) return;
	const FVector C = Bares.Last().Ecef - Frame.Ecef;
	const FVector2D Mid(C | Frame.East, C | Frame.North);
	for (int32 L = 0; L < Layers.Num(); ++L)
		if (!Layers[L].bSolid) Sweep(L, FBox2D(Mid - FVector2D(Radius), Mid + FVector2D(Radius)), [this](const FVector& At) { return IsBare(At); });  // çarpışan kaya simülasyonda da yerinde durur
}

void UTRFloraSubsystem::Sweep(int32 L, const FBox2D& Area, TFunctionRef<bool(const FVector&)> Gone)
{
	const double S = Layers[L].Cell;
	for (int32 I = FMath::FloorToInt32(Area.Min.X / S); I <= FMath::FloorToInt32(Area.Max.X / S); ++I)
		for (int32 J = FMath::FloorToInt32(Area.Min.Y / S); J <= FMath::FloorToInt32(Area.Max.Y / S); ++J)
			if (FCell* const Cell = Cells[L].Find(FIntPoint(I, J)))
				for (auto& [Which, Ids] : Cell->Placed)
				{
					UTRFloraComponent* const Pool = Pools[Which];
					TArray<FPrimitiveInstanceId> Out;
					for (int32 K = Ids.Num() - 1; K >= 0; --K)
						if (FTransform Place; Pool->GetInstanceTransform(Pool->GetInstanceIndexForId(Ids[K]), Place, true) && Gone(Place.GetLocation()))
						{
							Out.Add(Ids[K]);
							Ids.RemoveAtSwap(K, 1, EAllowShrinking::No);
						}
					if (Out.IsEmpty()) continue;
					Pool->RemoveInstancesById(Out, false);
					Instances -= Out.Num();
				}
}

bool UTRFloraSubsystem::IsBurnt(const FVector& At) const
{
	return Burnt.ContainsByPredicate([&](const auto& One) { return One.Value(At); });
}

void UTRFloraSubsystem::Burn(uint32 Fire, const FBox& Area, TFunction<bool(const FVector&)> Gone)
{
	Burnt.RemoveAll([Fire](const auto& One) { return One.Key == Fire; });
	if (Burnt.Num() >= 12) Burnt.RemoveAt(0);
	Burnt.Emplace(Fire, MoveTemp(Gone));
	if (!bFrame || !Area.IsValid) return;
	FBox2D Within(ForceInit);
	for (int32 K = 0; K < 4; ++K)
	{
		const FVector D = (FVector(K & 1 ? Area.Max.X : Area.Min.X, K & 2 ? Area.Max.Y : Area.Min.Y, Area.GetCenter().Z) - Frame.Origin) / 100;
		Within += FVector2D(D | Frame.UeEast, D | Frame.UeNorth);
	}
	for (int32 L = 0; L < Layers.Num(); ++L)
		if (Layers[L].bBurns) Sweep(L, Within, Burnt.Last().Value);
}

FIntPoint UTRFloraSubsystem::CoverAt(double Longitude, double Latitude) const
{
	FReader Read{Tiles};
	if (!Read.Look(ToTile(FVector2D(Longitude, Latitude))) || Read.Tile->Waiting != 0) return FIntPoint(-1, 0);
	int32 Type = 0, Angle = 0;
	double Margin = 0;
	Read.Crop(Type, Angle, Margin);
	return FIntPoint(Read.Cover(), Type);
}

void UTRFloraSubsystem::Place()
{
	FDone Next;
	while (Done->Dequeue(Next))
	{
		--Running;
		if (Next.Version == Version) Ready.Add(MoveTemp(Next));
	}
	const double Start = FPlatformTime::Seconds(), Limit = CVarFloraBudget.GetValueOnGameThread() / 1000.0;
	int32 Used = 0;
	for (; Used < Ready.Num() && FPlatformTime::Seconds() - Start < Limit; ++Used)
	{
		FDone& D = Ready[Used];
		FCell* const Cell = Cells[D.Layer].Find(D.Cell);
		if (!Cell) continue;  // kamera bu arada uzaklaştı
		Cell->bReady = true;
		for (auto& P : Cell->Placed)
		{
			Pools[P.Key]->RemoveInstancesById(P.Value, false);
			Instances -= P.Value.Num();
		}
		Cell->Placed.Reset();
		for (int32 K = 0; K < D.Batch.ByMesh.Num(); ++K)
		{
			TArray<FTransform>& Places = D.Batch.ByMesh[K];
			TArray<float>& Colors = D.Batch.Data[K];
			const bool bBare = !Bares.IsEmpty() && !Layers[D.Layer].bSolid, bBurnt = !Burnt.IsEmpty() && Layers[D.Layer].bBurns;
			if (bBare || bBurnt)
				for (int32 I = Places.Num() - 1; I >= 0; --I)
					if (const FVector At = Places[I].GetLocation(); (bBare && IsBare(At)) || (bBurnt && IsBurnt(At)))
					{
						Places.RemoveAtSwap(I, 1, EAllowShrinking::No);
						Colors.RemoveAtSwap(I * 3, 3, EAllowShrinking::No);
					}
			if (Places.IsEmpty()) continue;
			UTRFloraComponent* const C = Pool(D.Layer, K);
			TArray<FPrimitiveInstanceId> Ids = C->AddInstancesById(D.Batch.ByMesh[K], true, false);
			// Dizi alan biçim bütün örneklere aynı değeri verir; her örneğin rengi ayrı yazılır.
			for (int32 I = 0; I < Ids.Num(); ++I) C->SetCustomDataById(Ids[I], MakeArrayView(D.Batch.Data[K].GetData() + I * 3, 3));
			Instances += Ids.Num();
			Cell->Placed.Emplace(PoolIndex[uint64(D.Layer) << 32 | uint32(K)], MoveTemp(Ids));
		}
	}
	Ready.RemoveAt(0, Used);
}

void UTRFloraSubsystem::Tick(float DeltaTime)
{
	UWorld* World = GetWorld();
	const APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
	if (!Holder || !Georeference || !Player || !Player->PlayerCameraManager) return;
	const double Density = FMath::Clamp(CVarFloraDensity.GetValueOnGameThread(), 0.f, 4.f), Radius = FMath::Clamp(CVarFloraRadius.GetValueOnGameThread(), 0.1f, 3.f);
	const bool bOn = CVarFlora.GetValueOnGameThread() != 0;
	Holder->SetActorHiddenInGame(!bOn);
	if (!bOn) return;
	if (Root.IsEmpty())
	{
		const auto* Streaming = World->GetSubsystem<UTRStreamingSubsystem>();
		Root = Streaming ? Streaming->LayerUrl(TEXT("")) : FString();
		if (Root.IsEmpty()) return;
	}
	const FVector Camera = FTRGeo::GetViewLocation(*Player), Llh = FTRGeo::ToLonLatAlt(Georeference, Camera);
	const FVector Below = ToEcef(Llh.X, Llh.Y, 0);
	const bool bNear = bAnchor && FVector::Dist(Below, Home.Ecef) < 90000;
	if (!bFrame || bNear != bHome || (!bHome && FVector::Dist(Below, Frame.Ecef) > 14000)) bHome = bNear, MoveFrame(Llh.X, Llh.Y);
	int32 Now = Month;
	if (AActor* Sun = FTRGeo::FindActorByClassName(World, TEXT("CesiumSunSky"))) Now = int32(FTRGeo::GetNumber(Sun, TEXT("Month"), Month));
	if (Density != AppliedDensity || Radius != AppliedRadius || Now != Month) Clear();
	AppliedDensity = Density, AppliedRadius = Radius, Month = Now;

	Place();
	FReader Read{Tiles};
	double Ground = 0;
	FVector2D Slope;
	if (Read.Look(ToTile(FVector2D(Llh.X, Llh.Y))) && Read.Tile->Waiting == 0) Read.Ground(Llh.Y, Ground, Slope);
	else { FTiles Unused; const FVector D = Below - Frame.Ecef; TilesFor(Frame, Layers[0].Cell, FIntPoint(FMath::FloorToInt32((D | Frame.East) / Layers[0].Cell), FMath::FloorToInt32((D | Frame.North) / Layers[0].Cell)), Tiles, Unused); return; }
	if (Tiles.Num() > 24)
		for (auto It = Tiles.CreateIterator(); It; ++It)
			if (FVector2D::Distance(FVector2D(It.Key()) + 0.5, ToTile(FVector2D(Llh.X, Llh.Y))) > 2.5 && It.Value()->Waiting == 0) It.RemoveCurrent();
	const FVector D = Below - Frame.Ecef;
	const FVector2D At(D | Frame.East, D | Frame.North);
	for (int32 L = 0; L < Layers.Num(); ++L) Request(L, At, Llh.Z - Ground, 48 - Running);

	if (FPlatformTime::Seconds() > NextLog)
	{
		NextLog = FPlatformTime::Seconds() + 20;
		UE_LOG(LogTRFlora, Log, TEXT("bitki: %d örnek, %d havuz, %d hücre bekliyor, ay %d, yerden %.0f m"), Instances, Pools.Num(), Running + Ready.Num(), Month, Llh.Z - Ground);
	}
}

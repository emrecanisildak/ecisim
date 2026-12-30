#include "SimField.h"

#include "Components/DecalComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

using namespace SimBridge;

namespace
{
	constexpr int32 Grid = FSimFieldMap::N;
	constexpr float Far = 1e6f;  // alev buraya varmaz
	constexpr double SpreadBudget = 0.003, SweepEvery = 1;  // s
	constexpr int32 MaxTongues = 1400, MaxDrawn = 650;

	/** 0-1 arası yumuşak değişen sayı; deseni tohumdan gelir. */
	double Smooth(const FVector2D& P, double Seed)
	{
		return 0.5 + 0.5 * FMath::PerlinNoise2D(P + FVector2D(Seed * 713, Seed * 391)) * 1.35;
	}
}

/** Data/aniz.json. */
struct FSimFieldLook
{
	struct FFuel { int32 Kind; int32 From, To; double Share; };

	double WindShare, Calm, BackSpeed, Most, Uneven, PatchSize, Slope, Lighting, RainSlows, SnowStops;
	double Burn, High, Wide, PerMetre, Lean, Nits, Candela;
	FLinearColor Smoke;
	double Dense, Rise, RiseTime, Widen, Life, Source;
	double Dark, Ash, Ember, Unburnt;
	double FrontHeat, GroundHeat, Cooling, Veil;
	TArray<FFuel> Crops, Covers;

	FSimFieldLook()
	{
		TSharedPtr<FJsonObject> Root;
		FString Text;
		const FString File = FPaths::ProjectDir() / TEXT("Data/aniz.json");
		if (!FFileHelper::LoadFileToString(Text, *File) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root)
		{
			UE_LOG(LogSimCore, Error, TEXT("anız yangınının ayarları okunamadı, varsayılanlar kullanılıyor: %s"), *File);
			Root = MakeShared<FJsonObject>();
		}
		const auto Part = [&](const TCHAR* Name) -> const FJsonObject&
		{
			const TSharedPtr<FJsonObject>* Found = nullptr;
			static const TSharedPtr<FJsonObject> None = MakeShared<FJsonObject>();
			return Root->TryGetObjectField(Name, Found) ? **Found : *None;
		};
		using SimJson::Number;
		const FJsonObject& S = Part(TEXT("spread"));
		WindShare = FMath::Clamp(Number(S, TEXT("wind_share"), 0.15), 0.0, 1.0);
		Calm = FMath::Clamp(Number(S, TEXT("calm_mps"), 0.12), 0.01, 2.0);
		BackSpeed = FMath::Clamp(Number(S, TEXT("back_mps"), 0.05), 0.005, 1.0);
		Most = FMath::Clamp(Number(S, TEXT("most_mps"), 2.8), 0.05, 10.0);
		Uneven = FMath::Clamp(Number(S, TEXT("uneven"), 0.6), 0.0, 1.0);
		PatchSize = FMath::Clamp(Number(S, TEXT("patch_m"), 14), 2.0, 200.0);
		Slope = FMath::Clamp(Number(S, TEXT("slope"), 3.9), 0.0, 8.0);
		Lighting = FMath::Clamp(Number(S, TEXT("light_mps"), 2.5), 0.1, 100.0);
		RainSlows = FMath::Clamp(Number(S, TEXT("rain_slows"), 0.9), 0.0, 1.0);
		SnowStops = Number(S, TEXT("snow_stops"), 0.25);
		const FJsonObject& F = Part(TEXT("flame"));
		Burn = FMath::Clamp(Number(F, TEXT("burn_s"), 6), 0.5, 60.0);
		High = FMath::Clamp(Number(F, TEXT("height_m"), 2.0), 0.1, 10.0);
		Wide = FMath::Clamp(Number(F, TEXT("width_m"), 1.8), 0.2, 8.0);
		PerMetre = FMath::Clamp(Number(F, TEXT("per_m"), 1.3), 0.05, 4.0);
		Lean = FMath::Clamp(Number(F, TEXT("lean"), 0.15), 0.0, 1.0);
		Nits = FMath::Max(Number(F, TEXT("cd_m2"), 60000), 0.0);
		Candela = FMath::Max(Number(F, TEXT("candela"), 5200), 0.0);
		const FJsonObject& D = Part(TEXT("smoke"));
		Smoke = SimJson::Color(D, TEXT("color"), FLinearColor(0.44f, 0.40f, 0.36f));
		Dense = FMath::Clamp(Number(D, TEXT("density"), 0.7), 0.0, 10.0);
		Rise = FMath::Clamp(Number(D, TEXT("rise_mps"), 2.6), 0.2, 15.0);
		RiseTime = FMath::Clamp(Number(D, TEXT("rise_s"), 8), 0.5, 60.0);
		Widen = FMath::Clamp(Number(D, TEXT("widen"), 0.16), 0.02, 0.6);
		Life = FMath::Clamp(Number(D, TEXT("life_s"), 48), 3.0, 200.0);
		Source = FMath::Clamp(Number(D, TEXT("source_m"), 1.6), 0.3, 10.0);
		const FJsonObject& G = Part(TEXT("ground"));
		Dark = FMath::Clamp(Number(G, TEXT("dark"), 0.95), 0.0, 1.0);
		Ash = FMath::Clamp(Number(G, TEXT("ash"), 0.5), 0.0, 1.0);
		Ember = FMath::Clamp(Number(G, TEXT("ember_s"), 40), 0.5, 1000.0);
		Unburnt = FMath::Clamp(Number(G, TEXT("unburnt"), 0.05), 0.0, 1.0);
		const FJsonObject& H = Part(TEXT("heat"));
		FrontHeat = Number(H, TEXT("front_k"), 420);
		GroundHeat = Number(H, TEXT("ground_k"), 85);
		Cooling = FMath::Max(Number(H, TEXT("fade_s"), 90), 1.0);
		Veil = FMath::Clamp(Number(H, TEXT("veil"), 0.22), 0.0, 1.0);
		const auto Read = [&](const TCHAR* List, const TCHAR* Key, TArray<FFuel>& Out)
		{
			SimJson::Each(Part(TEXT("fuel")), List, [&](const FJsonObject& Item)
			{
				FFuel One{static_cast<int32>(Number(Item, Key, -1)), 1, 12, FMath::Clamp(Number(Item, TEXT("share"), 1), 0.0, 3.0)};
				if (const TArray<TSharedPtr<FJsonValue>>* Months = nullptr; Item.TryGetArrayField(TEXT("months"), Months) && Months->Num() == 2)
					One.From = static_cast<int32>((*Months)[0]->AsNumber()), One.To = static_cast<int32>((*Months)[1]->AsNumber());
				Out.Add(One);
			});
		};
		Read(TEXT("crops"), TEXT("crop"), Crops);
		Read(TEXT("covers"), TEXT("cover"), Covers);
	}
};

bool FSimFieldMap::IsBurnt(const FVector& At) const
{
	const FVector D = (At - Middle) / 100;
	const int32 X = FMath::FloorToInt32((D.X + Half) / Cell()), Y = FMath::FloorToInt32((D.Y + Half) / Cell());
	if (X < 0 || Y < 0 || X >= N || Y >= N) return false;
	const int32 I = Y * N + X;
	return Kinds[I] == Burns && Arrives[I] < Age - 1;
}

FSimField::FSimField(AActor& Holder, UMaterialInterface& Ground, const FSimWorldState& State, const simcore::Effect& E, double InSeed)
	: Look(MakeUnique<FSimFieldLook>()), Id(E.number), Began(E.start), Duration(E.duration), Reach(E.size), Line(E.width), Seed(InSeed), Core(E.position), Random(static_cast<int32>(InSeed * 1e6))
{
	const simcore::WeatherSample Air = State.World->Weather() ? State.World->Weather()->At(Core, Began) : simcore::WeatherSample{State.World->GetEnvironment().wind};
	At = State.Place(Core, {}).GetLocation();
	Wind = FVector2D(Air.wind.x, -Air.wind.y);
	bGlobe = State.Run && State.Globe.Frame;
	if (bGlobe)
	{
		const simcore::Geodetic Where = State.Run->Where().frame.ToGeodetic(Core);
		Latitude = Where.latitude;
		Longitude = Where.longitude;
		Frame = State.Globe.Frame(Latitude, Longitude, Where.height);
		Wind = FVector2D(Frame.TransformVectorNoScale(FVector(Air.wind.x, -Air.wind.y, 0)));
		Month = State.Run->Now().month;
	}
	Way = Wind.Size() > 0.1 ? Wind.GetSafeNormal() : FVector2D(1, 0);
	const double Wet = Air.snow > Look->SnowStops ? 0 : 1 - Look->RainSlows * FMath::Clamp(FMath::Max(Air.rain, 0.6 * Air.wetness), 0.0, 1.0);
	Head = FMath::Min(E.speed > 0 ? E.speed : Look->Calm + Look->WindShare * Wind.Size(), Look->Most) * Wet;
	Back = FMath::Min(Look->BackSpeed * Wet, Head);
	if (Head <= 1e-3) UE_LOG(LogSimCore, Display, TEXT("anız yangını: yer karla kaplı, ateş tutmaz"));

	// Harita rüzgârın önüne doğru uzanır: alev en çok oraya gider.
	Map->Half = FMath::Max(0.62 * Reach, 0.5 * Line + 0.35 * Reach);
	const double Behind = FMath::Min(0.17 * Reach, Back * Duration) + 0.05 * Reach;
	Map->Middle = At + FVector(Way * (Map->Half - Behind) * 100, 0);
	Map->Arrives.Init(Far, Grid * Grid);
	Map->Rises.Init(0, Grid * Grid);
	Map->Kinds.Init(FSimFieldMap::Unknown, Grid * Grid);
	Slopes.Init(FVector2f::ZeroVector, Grid * Grid);
	Speeds.Init(0.3f, Grid * Grid);
	Shares.Init(1, Grid * Grid);
	Patch.SetNum(Grid * Grid);
	for (int32 I = 0; I < Grid * Grid; ++I)
	{
		const FVector2D P = Map->CenterOf(I);
		const double Rough = 0.6 * Smooth(P / Look->PatchSize, Seed) + 0.4 * Smooth(P / (0.31 * Look->PatchSize), Seed + 0.37);
		Patch[I] = static_cast<float>(FMath::Exp(2.2 * Look->Uneven * (Rough - 0.5)));
	}
	const auto Texture = [](TStrongObjectPtr<UTexture2D>& Out)
	{
		Out.Reset(UTexture2D::CreateTransient(Grid, Grid, PF_A32B32G32R32F));
		Out->SRGB = false;
		Out->Filter = TF_Bilinear;
		Out->AddressX = Out->AddressY = TA_Clamp;
		Out->NeverStream = true;
		Out->UpdateResource();
	};
	Texture(ArriveMap);
	Texture(WideMap);

	auto* Decal = NewObject<UDecalComponent>(&Holder);
	Paint = UMaterialInstanceDynamic::Create(&Ground, Decal);
	Paint->SetTextureParameterValue(TEXT("Varis"), ArriveMap.Get());
	Decal->SetDecalMaterial(Paint);
	Decal->DecalSize = FVector(1000, Map->Half * 100, Map->Half * 100);
	Decal->FadeScreenSize = 0;
	Decal->SortOrder = -5;  // çukurlar ve isler bunun üstünde durur
	Decal->SetUsingAbsoluteLocation(true);
	Decal->SetUsingAbsoluteRotation(true);
	Decal->SetupAttachment(Holder.GetRootComponent());
	Decal->SetWorldLocationAndRotation(Map->Middle, FRotator(-90, 0, 0));
	Decal->SetVisibility(false);
	Decal->RegisterComponent();
	Mark = Decal;
}

FSimField::~FSimField()
{
	if (UDecalComponent* Decal = Mark.Get()) Decal->DestroyComponent();
}

FLinearColor FSimField::SmokeColor() const { return Look->Smoke; }

double FSimField::Fuel(const FIntPoint& Cover) const
{
	if (Cover.X < 0 || Cover == Own) return 1;  // karosu yüklenmemiş yer ateşin verildiği yer gibi sayılır
	const auto Find = [this](const TArray<FSimFieldLook::FFuel>& List, int32 Kind)
	{
		for (const FSimFieldLook::FFuel& F : List)
			if (F.Kind == Kind && (F.From <= F.To ? Month >= F.From && Month <= F.To : Month >= F.From || Month <= F.To)) return F.Share;
		return 0.0;
	};
	return Cover.Y > 0 ? Find(Look->Crops, Cover.Y) : Find(Look->Covers, Cover.X);
}

bool FSimField::Settle(const FSimWorldState& State)
{
	if (bPlaced) return true;
	if (bGlobe)
	{
		const double Now = State.World->Time();
		if (Now - Asked < 0.5) return false;
		Asked = Now;
		if (State.Globe.Surface)
		{
			const TOptional<FSimGround> Ground = State.Globe.Surface(Latitude, Longitude, Core.z);
			if (!Ground) return false;  // zemin karosu yolda
			At = State.Globe.Frame(Latitude, Longitude, Ground->Height).GetLocation();
			Map->Middle.Z = At.Z;
		}
		if (State.Globe.Cover) Own = State.Globe.Cover(Latitude, Longitude);
	}
	bPlaced = true;
	// Ateş rüzgâra dik bir çizgi boyunca, ortasından iki yana yürünerek verilir.
	const FVector2D Side(-Way.Y, Way.X), From = FVector2D(At - Map->Middle) / 100;
	const double Touch = FMath::Max(0.75 * Map->Cell(), 1.2);
	for (int32 I = 0; I < Grid * Grid; ++I)
	{
		const FVector2D D = Map->CenterOf(I) - From;
		const double Along = D | Side, Off = FVector2D(D | Way, FMath::Max(FMath::Abs(Along) - Line / 2, 0.0)).Size();
		if (Off > Touch) continue;
		Map->Arrives[I] = static_cast<float>(FMath::Abs(Along) / Look->Lighting);
		Open.HeapPush({Map->Arrives[I], I});
	}
	return true;
}

/** Yakıtını ve yüksekliğini öğrenir. */
void FSimField::Ask(const FSimWorldState& State, int32 I)
{
	const FVector2D P = Map->CenterOf(I), From = P - FVector2D(At - Map->Middle) / 100;
	uint8& Kind = Map->Kinds[I];
	Kind = FSimFieldMap::Burns;
	const int32 X = I % Grid, Y = I / Grid;
	// Yangının bittiği yer düz bir çizgi değildir.
	if ((From | Way) > Reach * (0.80 + 0.25 * Smooth(P / 19, Seed + 0.71)) || X < 2 || Y < 2 || X >= Grid - 2 || Y >= Grid - 2) Kind = FSimFieldMap::Never;
	if (!bGlobe)
	{
		const FVector World = Map->Middle + FVector(P * 100, 0);
		Map->Rises[I] = static_cast<float>(State.World->GetEnvironment().terrain->Sample(World.X / 100, -World.Y / 100).height - Map->Middle.Z / 100);
		return;
	}
	const FVector Local = Frame.InverseTransformVectorNoScale(FVector(From, 0));  // kuzey, doğu; birkaç yüz metrede düzlem yeter
	const double Lat = Latitude + Local.X / 111050, Lon = Longitude + Local.Y / (111320 * FMath::Cos(FMath::DegreesToRadians(Latitude)));
	const TOptional<FSimGround> Ground = State.Globe.Surface ? State.Globe.Surface(Lat, Lon, Core.z) : TOptional<FSimGround>();
	double Height = 0;
	if (Ground)
	{
		Height = Ground->Height;
		if (!Ground->bLoose || Ground->bWater) Kind = FSimFieldMap::Never;
		if (Ground->Normal.Z > 0.2) Slopes[I] = FVector2f(-Ground->Normal.X / Ground->Normal.Z, -Ground->Normal.Y / Ground->Normal.Z);
	}
	else
	{
		const simcore::Vec3 There = State.Run->Where().frame.ToWorld({Lat, Lon, 0});
		Height = State.World->GetEnvironment().terrain->Sample(There.x, There.y).height;
	}
	Map->Rises[I] = static_cast<float>((State.Globe.Frame(Lat, Lon, Height).GetLocation().Z - Map->Middle.Z) / 100);
	if (Kind == FSimFieldMap::Never || !State.Globe.Cover) return;
	Shares[I] = static_cast<float>(Fuel(State.Globe.Cover(Lat, Lon)));
	if (Shares[I] < 0.02f) Kind = FSimFieldMap::Never;
}

/** En erken varılan yerden başlayarak komşulara yayılır. Alevin yöne göre hızı bir elipstir: rüzgâr önünde uzar, arkasında kısalır. */
void FSimField::Spread(const FSimWorldState& State, double Seconds)
{
	static const FIntPoint Steps[] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}, {2, 1}, {2, -1}, {-2, 1}, {-2, -1}, {1, 2}, {1, -2}, {-1, 2}, {-1, -2}};
	const double Until = FPlatformTime::Seconds() + Seconds, Side = Map->Cell();
	const double Narrow = (Head - Back) / FMath::Max(Head + Back, 1e-6);
	while (!Open.IsEmpty())
	{
		FStep Now;
		Open.HeapPop(Now, EAllowShrinking::No);
		if (Now.T > Map->Arrives[Now.Cell] || Map->Kinds[Now.Cell] != FSimFieldMap::Unknown) continue;
		if (Now.T > Duration || Head <= 1e-3) { Open.Reset(); break; }
		Ask(State, Now.Cell);
		if (Map->Kinds[Now.Cell] == FSimFieldMap::Burns)
			for (const FIntPoint& Step : Steps)
			{
				const int32 X = Now.Cell % Grid + Step.X, Y = Now.Cell / Grid + Step.Y;
				if (X < 0 || Y < 0 || X >= Grid || Y >= Grid) continue;
				const int32 There = Y * Grid + X;
				if (Map->Kinds[There] != FSimFieldMap::Unknown) continue;
				if (FMath::Abs(Step.X) + FMath::Abs(Step.Y) == 3)
				{
					// Uzun adım dar bir yolun üstünden atlamasın.
					const int32 A = (Now.Cell / Grid + Step.Y / 2) * Grid + Now.Cell % Grid + Step.X / 2, B = (Now.Cell / Grid + (Step.Y - Step.Y / 2)) * Grid + Now.Cell % Grid + Step.X - Step.X / 2;
					if (Map->Kinds[A] == FSimFieldMap::Never || Map->Kinds[B] == FSimFieldMap::Never) continue;
				}
				const FVector2D D = FVector2D(Step).GetSafeNormal();
				const double Climb = FMath::Clamp(D.X * Slopes[Now.Cell].X + D.Y * Slopes[Now.Cell].Y, -0.35, 0.55);
				const double Speed = Head * (1 - Narrow) / (1 - Narrow * (D | Way)) * Patch[There] * Shares[Now.Cell] * FMath::Exp(Look->Slope * Climb);
				const float T = static_cast<float>(Now.T + FVector2D(Step).Size() * Side / FMath::Max(Speed, 1e-4));
				if (T >= Map->Arrives[There]) continue;
				Map->Arrives[There] = T;
				Open.HeapPush({T, There});
			}
		if (FPlatformTime::Seconds() > Until) return;
	}
	Finish();
}

/** Yanmayan yerlere de sürekli bir değer yazar, hattın her yerdeki hızını ve yönünü bulur. */
void FSimField::Finish()
{
	TArray<float>& T = Map->Arrives;
	TArray<FStep> Edge;
	for (int32 I = 0; I < Grid * Grid; ++I)
	{
		if (Map->Kinds[I] == FSimFieldMap::Burns) { Edge.HeapPush({T[I], I}); Order.Add(I); }
		else T[I] = Far, Map->Kinds[I] = FSimFieldMap::Never;
	}
	Order.Sort([&](int32 A, int32 B) { return T[A] < T[B]; });
	const double Side = Map->Cell();
	while (!Edge.IsEmpty())
	{
		FStep Now;
		Edge.HeapPop(Now, EAllowShrinking::No);
		if (Now.T > T[Now.Cell]) continue;
		for (int32 Dy = -1; Dy <= 1; ++Dy)
			for (int32 Dx = -1; Dx <= 1; ++Dx)
			{
				const int32 X = Now.Cell % Grid + Dx, Y = Now.Cell / Grid + Dy, There = Y * Grid + X;
				if ((!Dx && !Dy) || X < 0 || Y < 0 || X >= Grid || Y >= Grid || Map->Kinds[There] == FSimFieldMap::Burns) continue;
				const float Later = static_cast<float>(Now.T + Side * FMath::Sqrt(double(Dx * Dx + Dy * Dy)) / 0.3);
				if (Later >= T[There]) continue;
				T[There] = Later;
				Map->Rises[There] = Map->Rises[Now.Cell];
				Edge.HeapPush({Later, There});
			}
	}
	Open.Empty();
	bReady = true;
	Upload(true);
	if (UDecalComponent* Decal = Mark.Get(); Decal && !Order.IsEmpty())
	{
		float Low = 0, High = 0;
		for (const int32 I : Order) Low = FMath::Min(Low, Map->Rises[I]), High = FMath::Max(High, Map->Rises[I]);
		Decal->DecalSize.X = FMath::Max(-Low, High) * 100 + 300;
		Decal->MarkRenderStateDirty();
	}
	UE_LOG(LogSimCore, Display, TEXT("anız yangını %u: rüzgâr önünde %.2f m/s, yanacak yer %.1f dönüm, son varış %.0f s"), Id, Head, Order.Num() * Side * Side / 1000, Order.IsEmpty() ? 0.0 : double(T[Order.Last()]));
}

void FSimField::Upload(bool bWide)
{
	const auto Send = [](UTexture2D& Texture, TArray<FVector4f>&& Pixels)
	{
		auto* Region = new FUpdateTextureRegion2D(0, 0, 0, 0, Grid, Grid);
		auto* Data = new TArray<FVector4f>(MoveTemp(Pixels));
		Texture.UpdateTextureRegions(0, 1, Region, Grid * sizeof(FVector4f), sizeof(FVector4f), reinterpret_cast<uint8*>(Data->GetData()),
			[Data](uint8*, const FUpdateTextureRegion2D* Used) { delete Used; delete Data; });
	};
	TArray<FVector4f> Fine;
	Fine.SetNum(Grid * Grid);
	for (int32 I = 0; I < Grid * Grid; ++I) Fine[I] = FVector4f(Map->Arrives[I], Map->Kinds[I] == FSimFieldMap::Burns ? 1 : 0, Map->Rises[I], Shares[I]);
	Send(*ArriveMap, MoveTemp(Fine));
	if (!bWide) return;

	// Duman hattın küçük girintilerini izlemez: varış anı yumuşatılır.
	TArray<float> Soft = Map->Arrives, Work = Soft;
	for (int32 Pass = 0; Pass < 4; ++Pass)
	{
		const int32 Stride = Pass % 2 ? Grid : 1;
		for (int32 I = 0; I < Grid * Grid; ++I)
		{
			const int32 K = Stride == 1 ? I % Grid : I / Grid;
			double Sum = 0;
			for (int32 D = -2; D <= 2; ++D) Sum += Soft[I + (FMath::Clamp(K + D, 0, Grid - 1) - K) * Stride];
			Work[I] = static_cast<float>(Sum / 5);
		}
		Swap(Soft, Work);
	}
	TArray<FVector4f> Out;
	Out.SetNum(Grid * Grid);
	const double Side = Map->Cell();
	for (int32 I = 0; I < Grid * Grid; ++I)
	{
		const int32 X = I % Grid, Y = I / Grid, X0 = FMath::Max(X - 1, 0), X1 = FMath::Min(X + 1, Grid - 1), Y0 = FMath::Max(Y - 1, 0), Y1 = FMath::Min(Y + 1, Grid - 1);
		const FVector2D G((Soft[Y * Grid + X1] - Soft[Y * Grid + X0]) / ((X1 - X0) * Side), (Soft[Y1 * Grid + X] - Soft[Y0 * Grid + X]) / ((Y1 - Y0) * Side));  // s/m
		const double Speed = FMath::Clamp(1 / FMath::Max(G.Size(), 1e-3), 0.03, FMath::Max(1.3 * Head, 0.05));  // ateşin verildiği çizgide eğim sıfırdır
		Speeds[I] = static_cast<float>(Speed);
		const FVector2D V = G.GetSafeNormal() * Speed;
		Out[I] = FVector4f(Soft[I], Map->Rises[I], V.X, V.Y);
	}
	Send(*WideMap, MoveTemp(Out));
}

double FSimField::Arrival(const FVector2D& P) const
{
	const FVector2D C = (P + FVector2D(Map->Half)) / Map->Cell() - FVector2D(0.5);
	const int32 X = FMath::Clamp(FMath::FloorToInt32(C.X), 0, Grid - 2), Y = FMath::Clamp(FMath::FloorToInt32(C.Y), 0, Grid - 2);
	return FMath::BiLerp(Map->Arrives[Y * Grid + X], Map->Arrives[Y * Grid + X + 1], Map->Arrives[(Y + 1) * Grid + X], Map->Arrives[(Y + 1) * Grid + X + 1], FMath::Clamp(C.X - X, 0.0, 1.0), FMath::Clamp(C.Y - Y, 0.0, 1.0));
}

void FSimField::Update(const FSimWorldState& State, double Now)
{
	const double Age = Map->Age = Now - Began;
	if (!Settle(State)) return;
	UDecalComponent* const Decal = Mark.Get();
	if (!bReady)
	{
		Spread(State, SpreadBudget);
		if (!bReady && FMath::Abs(Now - Sent) > 0.4) Upload(false), Sent = Now;
	}
	if (!Decal) return;
	if (!Decal->IsVisible()) Decal->SetVisibility(true);
	Decal->SetWorldLocation(Map->Middle);
	Paint->SetVectorParameterValue(TEXT("Merkez"), FLinearColor(Map->Middle.X, Map->Middle.Y, Map->Middle.Z, Map->Half));
	Paint->SetVectorParameterValue(TEXT("Hal"), FLinearColor(FMath::Min(Age, 1e5), Look->Burn, Seed, Look->Ember));
	Paint->SetVectorParameterValue(TEXT("Kul"), FLinearColor(Look->Dark, Look->Ash, Look->Unburnt, 0));
	if (!bReady) return;

	const double Side = Map->Cell();
	for (; Next < Order.Num() && Map->Arrives[Order[Next]] < Age + 0.5 * Side / Head; ++Next)
	{
		const int32 I = Order[Next];
		const FVector2D P = Map->CenterOf(I);
		const FVector World = Map->Middle + FVector(P * 100, Map->Rises[I] * 100);
		Burnt += P;
		Fresh += World;
		// Yavaş ilerleyen hatta diller küçük ve seyrek değil, küçük ve sıktır.
		const double Speed = Speeds[I], Many = FMath::Min(Look->PerMetre / (Speed * Look->Burn), 3.0) * Side * Side;
		for (double Owed = Many + Random.FRand(); Owed >= 1 && Lit.Num() < MaxTongues; --Owed)
		{
			const FVector2D Off(Random.FRandRange(-0.5, 0.5) * Side, Random.FRandRange(-0.5, 0.5) * Side);
			FTongue One;
			One.At = World + FVector(Off * 100, 0);
			One.Begins = static_cast<float>(Arrival(P + Off));
			One.Life = static_cast<float>(Look->Burn * Random.FRandRange(0.6, 1.4));
			One.High = static_cast<float>(FMath::Max(Look->High * FMath::Sqrt(Speed) * Random.FRandRange(0.55, 1.35), 0.25));
			One.Wide = static_cast<float>(Look->Wide * (0.45 + 0.55 * FMath::Min(FMath::Sqrt(Speed), 1.3)) * Random.FRandRange(0.7, 1.3));
			One.Seed = static_cast<float>(Random.FRandRange(0.01, 0.99));
			One.Rank = static_cast<float>(Random.FRand());
			if (One.Begins + One.Life > Age && One.Begins < Duration) Lit.Add(One);
		}
	}
	Lit.RemoveAllSwap([Age](const FTongue& One) { return One.Begins + One.Life < Age; }, EAllowShrinking::No);

	if (State.Globe.Strip && Fresh.IsValid && Now - Swept > SweepEvery)
	{
		Swept = Now;
		State.Globe.Strip(Id, Fresh.ExpandBy(Side * 100), [Map = Map](const FVector& Place) { return Map->IsBurnt(Place); });
		// Sınırdaki bitki bir sonraki geçişte yeniden sorulur.
		Fresh.Init();
		for (int32 I = Next - 1; I >= 0 && Map->Arrives[Order[I]] > Age - 2.5; --I) Fresh += Map->Middle + FVector(Map->CenterOf(Order[I]) * 100, Map->Rises[Order[I]] * 100);
	}
}

void FSimField::Flames(const FSimGlare& Glare, double Dark, TArray<FSimSprite>& Fire, TArray<FSimSprite>& Bright, TArray<FLamp>& Lamps, TArray<FVector>& Sparks) const
{
	if (Lit.IsEmpty()) return;
	const double Age = Map->Age, Lean = FMath::Min(Look->Lean * Wind.Size(), 1.2);
	const FVector Rises = FVector(Way * Lean, 1).GetSafeNormal();
	const FLinearColor Color(1, 0.46f, 0.14f);
	struct FNear { double Far; const FTongue* One; };
	TArray<FNear> Near;
	for (const FTongue& One : Lit)
	{
		const double T = Age - One.Begins;
		if (T < 0) continue;
		const FVector ToEye = Glare.Eye - One.At;
		const double Distance = ToEye.Size() / 100, Keep = FMath::Clamp(90 / FMath::Max(Distance, 1.0), 0.10, 1.0);
		if (One.Rank > Keep) continue;
		const double Power = FMath::SmoothStep(0.0, 0.6, T) * (1 - FMath::SmoothStep(0.55 * One.Life, double(One.Life), T));
		// Uzaktan görülen hat sürekli bir parıltıdır: seyreltilen dillerin ışığı kalanlara eklenir.
		if (Distance > 220) Glare.Add(Bright, One.At + Rises * One.High * 50, Look->Candela * One.High * Power * 0.35 / Keep, Color);
		if (Distance > 3000 || Fire.Num() >= MaxDrawn) continue;
		Near.Add({Distance, &One});
		const double More = 1 / Keep, High = One.High * FMath::Min(1 + 0.12 * (More - 1), 1.6), Wide = One.Wide * FMath::Min(1 + 0.45 * (More - 1), 4.0);
		// Yukarıdan bakınca diller yassılmasın: göze doğru biraz döner.
		const FVector Eye = ToEye.GetSafeNormal(), Facing = (Rises - Eye * (Rises | Eye)).GetSafeNormal(), Up = FMath::Lerp(Rises, Facing, 0.65).GetSafeNormal();
		const FVector Right = (Up ^ Eye).GetSafeNormal();
		const double Tall = High * 1.55;
		Fire.Add({FTransform(FRotationMatrix::MakeFromXY(Right, Up).ToQuat(), One.At + Up * (Tall * 0.5 - 0.12 * High) * 100, FVector(Wide * 1.5, Tall, 1)),
			{One.Seed, static_cast<float>(T), One.Life, static_cast<float>(High), static_cast<float>(Wide), static_cast<float>(Power), static_cast<float>(Look->Nits)}, ToEye.SizeSquared()});
		if (Distance < 250 && Random.FRand() < 0.02) Sparks.Add(One.At + Rises * One.High * Random.FRandRange(20, 90));
	}
	if (Dark < 0.03 || Near.IsEmpty()) return;
	// En yakın dört öbek çevreyi aydınlatır.
	Near.Sort([](const FNear& A, const FNear& B) { return A.Far < B.Far; });
	const double Apart = FMath::Max(1200.0, Near[0].Far * 25);
	for (int32 K = 0; K < 4; ++K)
	{
		const FNear* First = Near.FindByPredicate([&](const FNear& One) { return !Lamps.ContainsByPredicate([&](const FLamp& L) { return FVector::Dist(L.At, One.One->At) < Apart; }); });
		if (!First) break;
		FVector Sum = FVector::ZeroVector;
		double Weight = 0;
		for (const FNear& One : Near)
			if (FVector::Dist(One.One->At, First->One->At) < Apart) Sum += One.One->At * One.One->High, Weight += One.One->High;
		Lamps.Add({Sum / Weight + FVector(0, 0, 140 + FMath::Min(Near[0].Far * 9, 1600.0)),  // uzaktan bakınca ışık tek noktada toplanmaz
			 Look->Candela * FMath::Min(Weight, 40.0)});
	}
}

bool FSimField::Describe(FSimHeatPlumeCloud& Out) const
{
	const double Age = Map->Age, Life = Look->Life, Last = Order.IsEmpty() ? 0 : FMath::Min(Duration, double(Map->Arrives[Order.Last()]) + Look->Burn);
	if (!bReady || !Burnt.bIsValid || Age <= 0 || Age > Last + Life) return false;
	const FVector2D Air = Wind.Size() < 0.5 ? Way * 0.5 : Wind;
	const double T = FMath::Min(Age, Life), Speed = Air.Size(), Along = Speed * (T - 1.6 * (1 - FMath::Exp(-T / 3.2)));
	const double Up = Look->Rise * Look->RiseTime * (1 - FMath::Exp(-T / Look->RiseTime)) + 0.22 * Look->Rise * T, Thick = (Look->Source + Look->Widen * (Up + 0.25 * Along)) * 1.5;
	FBox Box(FVector(Burnt.Min, -4), FVector(Burnt.Max, 0));
	Box += Box.ShiftBy(FVector(Air.GetSafeNormal() * Along, Up * 1.22));
	Box = Box.ExpandBy(FVector(Thick, Thick, 0));
	Box.Max.Z += Thick;
	const FVector Centre = Box.GetCenter();
	Out.Middle = Map->Middle + Centre * 100;
	Out.Half = FVector4f(FVector3f(Box.GetExtent()), 0);
	Out.Spot = FVector4f(FVector3f(-Centre), 0);
	Out.K0 = FVector4f(3, Age, Last, Seed);
	Out.K1 = FVector4f(Air.X, Air.Y, Look->Rise, Look->RiseTime);
	Out.K2 = FVector4f(Look->Source, Look->Widen, Look->Dense, Look->High * FMath::Sqrt(Head));
	Out.K3 = FVector4f(Life, Map->Half, Look->Burn, 0);
	Out.Rise = 190;
	Out.Veil = Look->Veil;
	return true;
}

void FSimField::AddHeat(FSimSensorFrame& Out, const FVector& Eye) const
{
	const auto Resource = [](const TStrongObjectPtr<UTexture2D>& Texture) { return Texture.IsValid() ? Texture->TextureReference.TextureReferenceRHI : FTextureReferenceRHIRef(); };
	Out.Field.Map = Resource(ArriveMap);
	Out.Field.Wide = Resource(WideMap);
	Out.Field.Middle = Map->Middle;
	Out.Field.Half = Map->Half;
	Out.Field.Age = Map->Age;
	Out.Field.Burn = Look->Burn;
	Out.Field.Front = Look->FrontHeat;
	Out.Field.Ground = Look->GroundHeat;
	Out.Field.Cooling = Look->Cooling;
	// Diller yerin üstünde de görünür: en yakınları sıcak şerit olarak çizilir.
	TArray<TPair<double, const FTongue*>> Near;
	for (const FTongue& One : Lit)
		if (Map->Age > One.Begins + 0.3) Near.Emplace(FVector::DistSquared(One.At, Eye) * (0.4 + One.Rank), &One);
	Near.Sort([](const auto& A, const auto& B) { return A.Key < B.Key; });
	const FVector Rises = FVector(Way * FMath::Min(Look->Lean * Wind.Size(), 1.2), 1).GetSafeNormal();
	for (int32 I = 0; I < FMath::Min(Near.Num(), 40); ++I)
	{
		const FTongue& One = *Near[I].Value;
		const float Share = static_cast<float>(1 - FMath::SmoothStep(0.5 * One.Life, double(One.Life), Map->Age - One.Begins));
		Out.Fires.Add({One.At, One.At + Rises * One.High * 95, One.Wide * 0.42f, 0.10f, static_cast<float>(Look->FrontHeat) * Share, static_cast<float>(Look->FrontHeat) * 0.45f * Share, 0.75f * Share, 0.25f * Share, false});
	}
}

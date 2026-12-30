// Yayalar: kamera cevresinde kaldirim hatlari (MapServer/data/tr/walks/13/<x>-<y>.bin, Tools/build_walks.py) uzerinde yuruyen,
// duran, konusan insanlar. Kisi basina bir StaticMeshComponent (3 ayrinti modeli, uzakliga gore); hareket M_Yaya koselerinde
// (Araclar/yaya_uret.py kemik dokusu; kisiler Data/yayalar.json), bilesen ozel verisi 0 klip, 1 faz, 2 cevrim/s, 3 renk tohumu.
// Konsol: tr.people <0..3> (yogunluk carpani). Komut satiri -TRPeople=<carpan> (0 kapali).
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "TRPeople.generated.h"

class UStaticMesh;
class UStaticMeshComponent;

UCLASS()
class AISIM_API UTRPeopleSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void Deinitialize() override;

	/** Tasit yolunu gecen yayalar (ECEF): TRTraffic bunlara yol verir. */
	const TArray<FVector>& Crossing() const { return OnRoad; }
	/** Isı kamerası için: kişiler özel derinliğe bu numarayla çizilir; 0 kapatır. */
	void MarkForSensor(uint8 Stencil);

private:
	struct FPath
	{
		TArray<FVector> P;              // ECEF (m)
		TArray<float> S;
		float Len = 0.f, Half = 0.9f, Dens = 1.f;   // Dens: kisi / 100 m
		uint8 Flags = 0;                // 1 yol sagda, 2 yaya yolu
		FIntPoint Tile;
	};
	struct FPed
	{
		int32 Type = 0, Path = -1, Next = -1, Lod = -1;
		int8 Dir = 1, NextDir = 1;
		uint8 Clip = 0;
		bool bActive = false, bLink = false, bRoad = false;
		float S = 0.f, Lat = 0.f, LatGoal = 0.f, V = 0.f, Seed = 0.f, LinkS = 0.f, LinkLen = 1.f;
		FVector A, B, Pos, Fwd;
	};

	bool Setup();
	void LoadTiles(double Lon, double Lat);
	void Parse(const FIntPoint& Tile, const TArray<uint8>& B);
	void AddEnds(int32 Id, const FPath& P);
	void Populate(const FVector& Cam, const FVector& View);
	void Walk(float Dt);
	void Draw(const FVector& Cam, const FVector& CamEcef);
	bool PickNext(FPed& C, const FPath& P);
	FVector At(const FPath& P, float S, float Lat, FVector* Tangent = nullptr) const;
	void Start(FPed& C, int32 Slot, uint8 Clip);
	void Clear();

	TMap<int32, FPath> Paths;
	TMap<FIntVector, TArray<int32>> Ends;            // 8 m hucre -> kimlik * 2 + uc (1: son)
	TMap<FIntPoint, int32> Tiles;                    // 0 bekliyor, 1 yuklu, -1 yok
	TArray<int32> Near;
	TArray<FPed> Peds;
	TArray<FVector> OnRoad;
	uint8 Marked = 0;
	UPROPERTY() TObjectPtr<AActor> Holder;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Comps;
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Meshes;       // tur * 3 + ayrinti
	TWeakObjectPtr<AActor> Geo;
	FRandomStream Rng{20261223};
	double Clock = 0.0, NextPopulate = 0.0;
	int32 NextId = 0, Active = 0, Target = 0;
	bool bTried = false, bFirstFill = true, bHidden = false;
	float Night = 0.f, Ms = 0.f;
	FVector AnchorEcef = FVector::ZeroVector;
};

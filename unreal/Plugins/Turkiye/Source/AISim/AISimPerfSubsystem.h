// Turkiye sahnesi icin bagimsiz oyun kipinde (-game) kare suresi olcumu.
//
// Yalnizca komut satirinda -AISimPerf=<secenek.json> (eski: -AnkaraPerf=) varsa etkinlesir; normal oyun
// ve editor oturumlarinda hic olusturulmaz. Python -game kipinde calismadigi ve PIE
// penceresinin boyutu betikle ayarlanamadigi icin olcum burada yapilir: gercek
// cozunurluk, editor yuku yok.
//
// Secenek dosyasi Tools/perf-options.json ile ayni bicimdedir; sonuc JSON'u
// Tools/perf_report.py ile okunur.

#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "AISimPerfSubsystem.generated.h"

class FJsonObject;

UCLASS()
class AISIM_API UAISimPerfSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

private:
	enum class EPhase : uint8 { Boot, Next, Settle, Measure, Done };

	struct FSample
	{
		float FrameMs = 0.f;
		float GameMs = 0.f;
		float RenderMs = 0.f;
		float GpuMs = 0.f;
	};

	bool Tick(float DeltaTime);
	UWorld* GetGameWorld() const;
	bool AllTilesetsLoaded(UWorld* World) const;
	bool PlaceCamera(UWorld* World, const TSharedPtr<FJsonObject>& View);
	void ApplyVariant(UWorld* World, const TSharedPtr<FJsonObject>& Variant);
	void RecordResult(const FString& Variant, const FString& View);
	void WriteReport() const;
	void Finish();

	FTSTicker::FDelegateHandle TickHandle;
	TSharedPtr<FJsonObject> Options;
	TArray<TSharedPtr<FJsonObject>> Views;
	TArray<TSharedPtr<FJsonObject>> Variants;
	TArray<TSharedPtr<FJsonObject>> Results;
	TMap<FString, FVector> SnappedLocations;
	TArray<FSample> Samples;
	FString OutputPath;
	EPhase Phase = EPhase::Boot;
	int32 Step = -1;
	int32 CurrentVariant = -1;
	int32 ExpectedTilesets = 5;
	double PhaseStart = 0.0;
	double BootStart = 0.0;
	double SettleSeconds = 5.0;
	double MeasureSeconds = 6.0;
	FString Viewport;
};

#include "AISimPerfSubsystem.h"

#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMemory.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Dom/JsonObject.h"
#include "RenderTimer.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	// Cesium tileset'ine derleme bagimliligi eklememek icin yansima kullanilir: AISim
	// modulu CesiumRuntime'a baglanmaz, sinif ve uyeler adlariyla bulunur.
	UClass* TilesetClass()
	{
		return FindObject<UClass>(nullptr, TEXT("/Script/CesiumRuntime.Cesium3DTileset"));
	}

	TArray<AActor*> Tilesets(UWorld* World)
	{
		TArray<AActor*> Out;
		if (UClass* Class = TilesetClass())
		{
			UGameplayStatics::GetAllActorsOfClass(World, Class, Out);
		}
		return Out;
	}

	FString TilesetUrl(AActor* Tileset)
	{
		if (const FStrProperty* Prop = FindFProperty<FStrProperty>(Tileset->GetClass(), TEXT("Url")))
		{
			return Prop->GetPropertyValue_InContainer(Tileset);
		}
		return FString();
	}

	float TilesetProgress(AActor* Tileset)
	{
		if (const FFloatProperty* Prop = FindFProperty<FFloatProperty>(Tileset->GetClass(), TEXT("LoadProgress")))
		{
			return Prop->GetPropertyValue_InContainer(Tileset);
		}
		return 0.f;
	}

	void CallWithObject(UObject* Target, const TCHAR* FunctionName, UObject* Argument)
	{
		UFunction* Function = Target->FindFunction(FunctionName);
		if (!Function)
		{
			return;
		}
		uint8* Params = static_cast<uint8*>(FMemory_Alloca(FMath::Max<int32>(Function->ParmsSize, 1)));
		FMemory::Memzero(Params, Function->ParmsSize);
		for (TFieldIterator<FProperty> It(Function); It && It->HasAnyPropertyFlags(CPF_Parm); ++It)
		{
			if (FObjectPropertyBase* ObjectProp = CastField<FObjectPropertyBase>(*It))
			{
				ObjectProp->SetObjectPropertyValue_InContainer(Params, Argument);
			}
		}
		Target->ProcessEvent(Function, Params);
	}

	void CallNoArgs(UObject* Target, const TCHAR* FunctionName)
	{
		if (UFunction* Function = Target->FindFunction(FunctionName))
		{
			Target->ProcessEvent(Function, nullptr);
		}
	}

	FVector ReadVector(const TSharedPtr<FJsonObject>& Object, const TCHAR* Field)
	{
		const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
		if (Object->TryGetArrayField(Field, Values) && Values->Num() == 3)
		{
			return FVector((*Values)[0]->AsNumber(), (*Values)[1]->AsNumber(), (*Values)[2]->AsNumber());
		}
		return FVector::ZeroVector;
	}

	FRotator ReadRotator(const TSharedPtr<FJsonObject>& Object, const TCHAR* Field)
	{
		const TSharedPtr<FJsonObject>* Rot = nullptr;
		if (Object->TryGetObjectField(Field, Rot))
		{
			return FRotator((*Rot)->GetNumberField(TEXT("pitch")), (*Rot)->GetNumberField(TEXT("yaw")),
			                (*Rot)->GetNumberField(TEXT("roll")));
		}
		return FRotator::ZeroRotator;
	}

	double Percentile(TArray<float> Values, double Q)
	{
		if (Values.Num() == 0)
		{
			return 0.0;
		}
		Values.Sort();
		return Values[FMath::Clamp(static_cast<int32>(Q * Values.Num()), 0, Values.Num() - 1)];
	}
}

bool UAISimPerfSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	FString Path;
	return FParse::Value(FCommandLine::Get(), TEXT("AISimPerf="), Path) || FParse::Value(FCommandLine::Get(), TEXT("AnkaraPerf="), Path);
}

void UAISimPerfSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	FString OptionsPath;
	if (!FParse::Value(FCommandLine::Get(), TEXT("AISimPerf="), OptionsPath)) FParse::Value(FCommandLine::Get(), TEXT("AnkaraPerf="), OptionsPath);
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *OptionsPath) ||
	    !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Options) || !Options.IsValid())
	{
		UE_LOG(LogTemp, Error, TEXT("AISIM_PERF secenek dosyasi okunamadi: %s"), *OptionsPath);
		return;
	}

	for (const TSharedPtr<FJsonValue>& Value : Options->GetArrayField(TEXT("views")))
	{
		Views.Add(Value->AsObject());
	}
	for (const TSharedPtr<FJsonValue>& Value : Options->GetArrayField(TEXT("variants")))
	{
		Variants.Add(Value->AsObject());
	}
	Options->TryGetNumberField(TEXT("settle_seconds"), SettleSeconds);
	Options->TryGetNumberField(TEXT("measure_seconds"), MeasureSeconds);
	Options->TryGetNumberField(TEXT("tilesets"), ExpectedTilesets);
	OutputPath = Options->GetStringField(TEXT("output"));

	BootStart = FPlatformTime::Seconds();
	TickHandle = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &UAISimPerfSubsystem::Tick));
	UE_LOG(LogTemp, Display, TEXT("AISIM_PERF basladi: %d gorus x %d varyant"), Views.Num(), Variants.Num());
}

void UAISimPerfSubsystem::Deinitialize()
{
	if (TickHandle.IsValid())
	{
		FTSTicker::GetCoreTicker().RemoveTicker(TickHandle);
	}
	Super::Deinitialize();
}

UWorld* UAISimPerfSubsystem::GetGameWorld() const
{
	UGameInstance* GameInstance = GetGameInstance();
	UWorld* World = GameInstance ? GameInstance->GetWorld() : nullptr;
	return (World && World->HasBegunPlay()) ? World : nullptr;
}

bool UAISimPerfSubsystem::AllTilesetsLoaded(UWorld* World) const
{
	const TArray<AActor*> All = Tilesets(World);
	if (All.Num() != ExpectedTilesets)
	{
		return false;
	}
	for (AActor* Tileset : All)
	{
		if (TilesetProgress(Tileset) < 99.9f)
		{
			return false;
		}
	}
	return true;
}

bool UAISimPerfSubsystem::PlaceCamera(UWorld* World, const TSharedPtr<FJsonObject>& View)
{
	APlayerController* Controller = World->GetFirstPlayerController();
	APawn* Pawn = Controller ? Controller->GetPawn() : nullptr;
	if (!Pawn)
	{
		return false;
	}
	const FString Name = View->GetStringField(TEXT("name"));
	FVector Location = ReadVector(View, TEXT("camera_location"));
	const FRotator Rotation = ReadRotator(View, TEXT("camera_rotation"));

	double Offset = 0.0;
	if (View->TryGetNumberField(TEXT("ground_offset_cm"), Offset))
	{
		if (const FVector* Cached = SnappedLocations.Find(Name))
		{
			Location = *Cached;
		}
		else
		{
			// Bina tileset'inde carpisma acik: yok sayilmazsa isin catiya carpar.
			FCollisionQueryParams Query(TEXT("AISimPerfGround"), true);
			for (AActor* Tileset : Tilesets(World))
			{
				if (TilesetUrl(Tileset).Contains(TEXT("/buildings/")))
				{
					Query.AddIgnoredActor(Tileset);
				}
			}
			FHitResult Hit;
			const FVector Start(Location.X, Location.Y, Location.Z + 500000.0);
			const FVector End(Location.X, Location.Y, Location.Z - 500000.0);
			if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Query))
			{
				Location = FVector(Location.X, Location.Y, Hit.Location.Z + Offset);
				SnappedLocations.Add(Name, Location);
			}
		}
	}
	Pawn->SetActorLocation(Location, false, nullptr, ETeleportType::None);
	Pawn->SetActorRotation(Rotation);
	Controller->SetControlRotation(Rotation);
	return true;
}

void UAISimPerfSubsystem::ApplyVariant(UWorld* World, const TSharedPtr<FJsonObject>& Variant)
{
	const TArray<TSharedPtr<FJsonValue>>* Commands = nullptr;
	if (Variant->TryGetArrayField(TEXT("commands"), Commands))
	{
		for (const TSharedPtr<FJsonValue>& Command : *Commands)
		{
			GEngine->Exec(World, *Command->AsString());
		}
	}
	// materials: { "<url parcasi>": "<materyal yolu ya da bos>" }. Bos = Cesium varsayilani.
	const TSharedPtr<FJsonObject>* Materials = nullptr;
	if (Variant->TryGetObjectField(TEXT("materials"), Materials))
	{
		for (const auto& Pair : (*Materials)->Values)
		{
			const FString Path = Pair.Value->AsString();
			UMaterialInterface* Material = Path.IsEmpty() ? nullptr : LoadObject<UMaterialInterface>(nullptr, *Path);
			for (AActor* Tileset : Tilesets(World))
			{
				if (TilesetUrl(Tileset).Contains(Pair.Key))
				{
					CallWithObject(Tileset, TEXT("SetMaterial"), Material);
					CallNoArgs(Tileset, TEXT("RefreshTileset"));
				}
			}
		}
	}
}

void UAISimPerfSubsystem::RecordResult(const FString& Variant, const FString& View)
{
	TArray<float> Frame, Game, Render, Gpu;
	// Ilk kareler varyant/gorus gecisinin gurultusunu tasir.
	for (int32 Index = FMath::Min(5, Samples.Num()); Index < Samples.Num(); ++Index)
	{
		Frame.Add(Samples[Index].FrameMs);
		Game.Add(Samples[Index].GameMs);
		Render.Add(Samples[Index].RenderMs);
		Gpu.Add(Samples[Index].GpuMs);
	}
	TSharedPtr<FJsonObject> Result = MakeShared<FJsonObject>();
	Result->SetStringField(TEXT("variant"), Variant);
	Result->SetStringField(TEXT("view"), View);
	Result->SetNumberField(TEXT("frames"), Frame.Num());
	Result->SetStringField(TEXT("viewport"), Viewport);
	Result->SetNumberField(TEXT("frame_median_ms"), Percentile(Frame, 0.5));
	Result->SetNumberField(TEXT("frame_p95_ms"), Percentile(Frame, 0.95));
	Result->SetNumberField(TEXT("game_median_ms"), Percentile(Game, 0.5));
	Result->SetNumberField(TEXT("render_median_ms"), Percentile(Render, 0.5));
	Result->SetNumberField(TEXT("gpu_median_ms"), Percentile(Gpu, 0.5));
	Result->SetNumberField(TEXT("gpu_p95_ms"), Percentile(Gpu, 0.95));
	Result->SetNumberField(TEXT("ram_used_mb"), FPlatformMemory::GetStats().UsedPhysical / (1024.0 * 1024.0));
	Results.Add(Result);
	UE_LOG(LogTemp, Display, TEXT("AISIM_PERF %s/%s kare %.2f ms, GPU %.2f ms"), *Variant, *View,
	       Percentile(Frame, 0.5), Percentile(Gpu, 0.5));
}

void UAISimPerfSubsystem::WriteReport() const
{
	TSharedPtr<FJsonObject> Root = MakeShared<FJsonObject>();
	TArray<TSharedPtr<FJsonValue>> Array;
	for (const TSharedPtr<FJsonObject>& Result : Results)
	{
		Array.Add(MakeShared<FJsonValueObject>(Result));
	}
	Root->SetArrayField(TEXT("results"), Array);
	Root->SetStringField(TEXT("viewport"), Viewport);
	Root->SetStringField(TEXT("rhi"), GDynamicRHI ? GDynamicRHI->GetName() : TEXT("?"));
	Root->SetStringField(TEXT("adapter"), GRHIAdapterName);
	FString Text;
	FJsonSerializer::Serialize(Root, TJsonWriterFactory<>::Create(&Text));
	FFileHelper::SaveStringToFile(Text, *OutputPath);
}

void UAISimPerfSubsystem::Finish()
{
	WriteReport();
	Phase = EPhase::Done;
	FPlatformMisc::RequestExit(false, TEXT("AISimPerf"));
}

bool UAISimPerfSubsystem::Tick(float DeltaTime)
{
	if (Phase == EPhase::Done)
	{
		return false;
	}
	UWorld* World = GetGameWorld();
	if (!World)
	{
		if (FPlatformTime::Seconds() - BootStart > 300.0)
		{
			UE_LOG(LogTemp, Error, TEXT("AISIM_PERF oyun dunyasi baslamadi"));
			Finish();
		}
		return true;
	}

	if (Phase == EPhase::Boot)
	{
		const TArray<TSharedPtr<FJsonValue>>* Base = nullptr;
		if (Options->TryGetArrayField(TEXT("base_commands"), Base))
		{
			for (const TSharedPtr<FJsonValue>& Command : *Base)
			{
				GEngine->Exec(World, *Command->AsString());
			}
		}
		if (UGameViewportClient* ViewportClient = World->GetGameViewport())
		{
			FVector2D Size;
			ViewportClient->GetViewportSize(Size);
			Viewport = FString::Printf(TEXT("%.0fx%.0f"), Size.X, Size.Y);
		}
		Phase = EPhase::Next;
		return true;
	}

	if (Phase == EPhase::Next)
	{
		++Step;
		if (Step >= Views.Num() * Variants.Num())
		{
			Finish();
			return false;
		}
		const int32 VariantIndex = Step / Views.Num();
		if (VariantIndex != CurrentVariant)
		{
			CurrentVariant = VariantIndex;
			ApplyVariant(World, Variants[VariantIndex]);
		}
		PhaseStart = FPlatformTime::Seconds();
		Phase = EPhase::Settle;
		return true;
	}

	const TSharedPtr<FJsonObject>& View = Views[Step % Views.Num()];
	const TSharedPtr<FJsonObject>& Variant = Variants[CurrentVariant];
	PlaceCamera(World, View);
	const double Elapsed = FPlatformTime::Seconds() - PhaseStart;

	if (Phase == EPhase::Settle)
	{
		if (AllTilesetsLoaded(World) && Elapsed > SettleSeconds)
		{
			// Cozunurluk konsol komutuyla (r.SetRes) sonradan degisebilir: her olcumde oku.
			if (UGameViewportClient* ViewportClient = World->GetGameViewport())
			{
				FVector2D Size;
				ViewportClient->GetViewportSize(Size);
				Viewport = FString::Printf(TEXT("%.0fx%.0f"), Size.X, Size.Y);
			}
			Samples.Reset();
			PhaseStart = FPlatformTime::Seconds();
			Phase = EPhase::Measure;
		}
		else if (Elapsed > 240.0)
		{
			UE_LOG(LogTemp, Warning, TEXT("AISIM_PERF tile yukleme zaman asimi: %s"), *View->GetStringField(TEXT("name")));
			Phase = EPhase::Next;
		}
		return true;
	}

	// Measure: stat unit'in gosterdigi sayaclarin aynisi.
	FSample Sample;
	Sample.FrameMs = DeltaTime * 1000.f;
	Sample.GameMs = FPlatformTime::ToMilliseconds(GGameThreadTime);
	Sample.RenderMs = FPlatformTime::ToMilliseconds(GRenderThreadTime);
	Sample.GpuMs = FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
	Samples.Add(Sample);
	if (Elapsed > MeasureSeconds)
	{
		RecordResult(Variant->GetStringField(TEXT("name")), View->GetStringField(TEXT("name")));
		WriteReport();
		Phase = EPhase::Next;
	}
	return true;
}

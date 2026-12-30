#include "SimFronts.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "SimWorldSubsystem.h"
#include "TRGeo.h"

namespace
{
	constexpr int32 MaxShown = 6;    // en yakındaki bölgeler
	constexpr int32 MaxCorners = 8;  // malzemenin aldığı köşe sayısı
	constexpr double Below = 350;    // m; kutu alçaktaki zemine kadar iner

	double Triangle(const FVector2D& A, const FVector2D& B, const FVector2D& C) { return FMath::Abs(FVector2D::CrossProduct(B - A, C - A)); }

	/** Biçimi en az değiştiren köşeler atılır. */
	void Simplify(TArray<FVector2D>& Border)
	{
		while (Border.Num() > MaxCorners)
		{
			int32 Least = 0;
			double Smallest = MAX_dbl;
			for (int32 I = 0, N = Border.Num(); I < N; ++I)
				if (const double Area = Triangle(Border[(I + N - 1) % N], Border[I], Border[(I + 1) % N]); Area < Smallest) Smallest = Area, Least = I;
			Border.RemoveAt(Least);
		}
	}

	/** Sınırdan içeriye uzaklık; dışarıda eksi. */
	double Inside(const TArray<FVector2D>& Border, const FVector2D& P)
	{
		double Nearest = MAX_dbl;
		bool bIn = false;
		for (int32 I = 0, J = Border.Num() - 1; I < Border.Num(); J = I++)
		{
			const FVector2D &A = Border[J], &B = Border[I];
			Nearest = FMath::Min(Nearest, FVector2D::Distance(P, FMath::ClosestPointOnSegment2D(P, A, B)));
			if ((A.Y > P.Y) != (B.Y > P.Y) && P.X < (B.X - A.X) * (P.Y - A.Y) / (B.Y - A.Y) + A.X) bIn = !bIn;
		}
		return bIn ? Nearest : -Nearest;
	}
}

UStaticMeshComponent* FSimFronts::Box(UWorld& World, int32 Index)
{
	AActor* Actor = Holder.Get();
	if (!Actor)
	{
		FActorSpawnParameters How;
		How.ObjectFlags |= RF_Transient;
		Holder = Actor = World.SpawnActor<AActor>(How);
		if (!Actor) return nullptr;
		auto* Root = NewObject<USceneComponent>(Actor);
		Actor->SetRootComponent(Root);
		Root->RegisterComponent();
	}
	TInlineComponentArray<UStaticMeshComponent*> Boxes(Actor);
	if (Boxes.IsValidIndex(Index)) return Boxes[Index];
	UMaterialInterface* Look = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_HavaBolgesi.M_HavaBolgesi"));
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (!Look || !Cube) return nullptr;
	auto* Made = NewObject<UStaticMeshComponent>(Actor);
	Made->SetStaticMesh(Cube);
	Made->SetMaterial(0, UMaterialInstanceDynamic::Create(Look, Made));
	Made->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Made->SetCastShadow(false);
	Made->SetTranslucentSortPriority(-50);  // öbür saydamlar bunun önünde çizilir
	Made->SetUsingAbsoluteLocation(true);
	Made->SetUsingAbsoluteRotation(true);
	Made->SetUsingAbsoluteScale(true);
	Made->SetupAttachment(Actor->GetRootComponent());
	Made->RegisterComponent();
	return Made;
}

void FSimFronts::Tick(UWorld& World, AActor& Georeference, const USimWorldSubsystem& Sim)
{
	const APlayerController* Player = World.GetFirstPlayerController();
	TArray<FSimWeatherZone> Zones = Sim.GetWeatherZones();
	if (!Player || !Player->PlayerCameraManager || (Zones.IsEmpty() && !Holder.IsValid())) return;
	const FVector Eye = Player->PlayerCameraManager->GetCameraLocation();
	const FSimWeather Around = Sim.GetGeneralWeather();
	const double Now = World.GetTimeSeconds();

	int32 Shown = 0;
	Flashes.SetNum(MaxShown);
	for (const FSimWeatherZone& Zone : Zones)
	{
		if (Shown >= MaxShown) break;
		const FSimWeather& W = Zone.Weather;
		const double Thick = 3.912 / FMath::Max(W.Visibility, 50.0);  // havanın ışığı kesme gücü, 1/m
		const bool bDust = W.Dust > 0.1 && W.Dust > Around.Dust + 0.05, bFalls = FMath::Max(W.Rain, W.Snow) > 0.03;
		const bool bFog = !bDust && !bFalls && W.Visibility < 2500 && W.Visibility < 0.5 * Around.Visibility;
		const double Cloud = W.Cloud > Around.Cloud + 0.25 ? FMath::Clamp(W.Cloud, 0.0, 1.0) : 0;
		if (!bDust && !bFalls && !bFog && Cloud <= 0) continue;

		TArray<FVector2D> Border;
		FVector Middle = FVector::ZeroVector;
		for (const FVector2D& Corner : Zone.Border) Middle += FTRGeo::ToUnreal(&Georeference, Corner.Y, Corner.X, Zone.Ground) / Zone.Border.Num();
		for (const FVector2D& Corner : Zone.Border) Border.Emplace(FVector2D(FTRGeo::ToUnreal(&Georeference, Corner.Y, Corner.X, Zone.Ground) - Middle) / 100);
		const FVector2D Where = FVector2D(Eye - Middle) / 100;
		const double Depth = Inside(Border, Where), Up = (Eye.Z - Middle.Z) / 100, U = FMath::Clamp(Depth / FMath::Max(Zone.Edge, 1.0), 0.0, 1.0), Weight = U * U * (3 - 2 * U);

		const double DustTop = 500 + 900 * W.Dust, Base = FMath::Clamp(W.CloudBase, 150.0, 6000.0), Deep = W.bThunder ? 5200 : bFalls ? 2600 : 1100;
		const double Top = FMath::Min(Zone.Top - Zone.Ground, Cloud > 0 ? Base + Deep * 1.25 : bFalls ? Base + 150 : bDust ? DustTop * 1.3 : 400);
		if (Top < 50) continue;
		// Bölgenin içindeyken havayı gökyüzü çizer; üstüne çıkınca bölge yeniden görünür.
		const double High = bDust && Cloud <= 0 ? FMath::SmoothStep(0.9 * DustTop, 1.4 * DustTop, Up) : bFog ? FMath::SmoothStep(180.0, 320.0, Up) : 0;
		const double Strength = 1 - FMath::SmoothStep(0.08, 0.70, Weight) * (1 - High);
		if (Strength < 0.01) continue;

		UStaticMeshComponent* const Mesh = Box(World, Shown);
		auto* Look = Mesh ? Cast<UMaterialInstanceDynamic>(Mesh->GetMaterial(0)) : nullptr;
		if (!Look) return;
		FFlash& Flash = Flashes[Shown++];

		const double Beyond = Cloud > 0 ? 0.45 * Zone.Edge + 700 : bDust ? 750 : 250;
		FBox2D Bounds(Border);
		// Kutunun ortası bölgenin ortasına taşınır.
		const FVector2D Shift = Bounds.GetCenter(), Half = Bounds.GetExtent() + FVector2D(Beyond);
		const double HalfUp = (Top + Below) / 2;
		const FVector Center = Middle + FVector(Shift.X, Shift.Y, HalfUp - Below) * 100;
		Mesh->SetWorldTransform(FTransform(FQuat::Identity, Center, FVector(Half.X, Half.Y, HalfUp) * 2));
		if (!Mesh->IsVisible()) Mesh->SetVisibility(true);

		const bool bRound = Zone.Radius > 0;
		if (!bRound) Simplify(Border);
		const auto Corner = [&](int32 I) { return Border.IsValidIndex(I) ? Border[I] - Shift : FVector2D::ZeroVector; };
		for (int32 I = 0; I < 4; ++I)
		{
			const FVector2D A = Corner(2 * I), B = Corner(2 * I + 1);
			Look->SetVectorParameterValue(*FString::Printf(TEXT("K%d"), I), FLinearColor(A.X, A.Y, B.X, B.Y));
		}
		Look->SetVectorParameterValue(TEXT("Bicim"), FLinearColor(bRound ? 0 : Border.Num(), Zone.Radius, Zone.Edge, Beyond));
		Look->SetVectorParameterValue(TEXT("Yari"), FLinearColor(Half.X, Half.Y, HalfUp, Below - HalfUp));
		Look->SetVectorParameterValue(TEXT("Toz"), FLinearColor(bDust ? Thick : 0, DustTop, 0, 0));
		Look->SetVectorParameterValue(TEXT("Yagis"), FLinearColor(bFalls ? FMath::Max(Thick, 0.0004) : 0, W.Snow > W.Rain ? 1 : 0, W.Snow > W.Rain ? 1.4 : 7.5, 0));
		Look->SetVectorParameterValue(TEXT("Sis"), FLinearColor(bFog ? Thick : 0, 190, 0, 0));
		Look->SetVectorParameterValue(TEXT("Bulut"), FLinearColor(Base, Deep, Cloud, W.bThunder ? 1 : W.Rain > 0.3 ? 0.7 : 0.2));
		// Sahnede x doğu, y güneydir.
		Look->SetVectorParameterValue(TEXT("Ruzgar"), FLinearColor(W.Wind.Y, -W.Wind.X, 0, 0));
		Look->SetScalarParameterValue(TEXT("Guc"), Strength);
		Look->SetScalarParameterValue(TEXT("Pus"), 0.6 * 3.912 / FMath::Max(Around.Visibility, 500.0));

		double Bright = 0;
		if (W.bThunder && Cloud > 0)
		{
			if (Now >= Flash.Next)
			{
				Flash.Start = Now;
				Flash.Next = Now + FMath::FRandRange(2.5, 9.0);
				const double Turn = FMath::FRandRange(0.0, UE_DOUBLE_TWO_PI), Away = FMath::Sqrt(FMath::FRand()) * 0.7;
				Flash.Place = FVector(FMath::Cos(Turn) * Away * (Half.X - Beyond), FMath::Sin(Turn) * Away * (Half.Y - Beyond), Below - HalfUp + Base + Deep * FMath::FRandRange(0.08, 0.5));
			}
			// Bir şimşek birkaç kez art arda çakar.
			const double T = Now - Flash.Start;
			for (const double At : {0.0, 0.11, 0.27}) if (T >= At) Bright += FMath::Exp(-(T - At) / 0.055) * (At > 0.2 ? 0.6 : 1.0);
		}
		Look->SetVectorParameterValue(TEXT("Simsek"), FLinearColor(Flash.Place.X, Flash.Place.Y, Flash.Place.Z, Bright * 9));
	}
	if (AActor* Actor = Holder.Get())
	{
		TInlineComponentArray<UStaticMeshComponent*> Boxes(Actor);
		for (int32 I = Shown; I < Boxes.Num(); ++I) if (Boxes[I]->IsVisible()) Boxes[I]->SetVisibility(false);
	}
}

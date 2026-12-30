// Efektlerin ortak çizimi: her karede uzaktan yakına sıralanan düz parçalar.
#pragma once

#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "SimVisual.h"

struct FSimSprite
{
	FTransform Place;    // 1 m'lik düzlem
	float Data[10] = {};  // malzemenin parça başına okuduğu sayılar
	double Far = 0;      // göze uzaklığın karesi

	/** Duman tanesi (M_Duman). Frame: -1 izin bir parçası, -2 izin araca bakan ucu: orada yavaşça belirir. */
	static FSimSprite Smoke(const FTransform& Place, const FLinearColor& Color, double Opacity, int32 Frame, double Far)
	{
		// Yere değdiği yerde boyuyla orantılı yumuşar.
		return {Place, {Color.R, Color.G, Color.B, static_cast<float>(Opacity), static_cast<float>(Frame), static_cast<float>(Frame < 0 ? 35 : FMath::Max(35.0, Place.GetScale3D().X * 40))}, Far};
	}
};

class FSimSprites
{
public:
	/** Malzeme yoksa false; sorun yükleyiciye bildirilir. */
	bool Create(const FSimVisualLoader& Loader, const TCHAR* Material)
	{
		UMaterialInterface* Look = Loader.Material(Material);
		if (!Look) return false;
		Create(Loader.Owner, Loader.Mesh, *Look);
		Loader.Keep(Mesh);
		return true;
	}

	void Create(AActor& Owner, USceneComponent& Parent, UMaterialInterface& Look, int32 Priority = 0)
	{
		Mesh = NewObject<UInstancedStaticMeshComponent>(&Owner);
		Mesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
		Mesh->SetMaterial(0, &Look);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCastShadow(false);
		Mesh->SetNumCustomDataFloats(UE_ARRAY_COUNT(FSimSprite::Data));
		Mesh->SetVisibility(false);
		Mesh->SetTranslucentSortPriority(Priority);
		Mesh->SetupAttachment(&Parent);
		Mesh->SetUsingAbsoluteLocation(true);
		Mesh->SetUsingAbsoluteRotation(true);
		Mesh->SetUsingAbsoluteScale(true);
		Mesh->RegisterComponent();
	}

	void Draw(TArray<FSimSprite>& Shown)
	{
		const bool bAny = !Shown.IsEmpty();
		if (Mesh->IsVisible() != bAny) Mesh->SetVisibility(bAny);
		if (!bAny) return;
		Shown.Sort([](const FSimSprite& A, const FSimSprite& B) { return A.Far > B.Far; });  // uzaktaki önce çizilir

		TArray<FTransform> Places;
		Places.Reserve(FMath::Max(Shown.Num(), Mesh->GetInstanceCount()));
		for (const FSimSprite& S : Shown) Places.Add(S.Place);
		// Kullanılmayanlar silinmez, boyları sıfırlanır.
		while (Places.Num() < Mesh->GetInstanceCount()) Places.Emplace(FQuat::Identity, Shown.Last().Place.GetTranslation(), FVector::ZeroVector);
		if (const int32 Missing = Places.Num() - Mesh->GetInstanceCount(); Missing > 0)
		{
			TArray<FTransform> More;
			More.Init(FTransform(Shown.Last().Place.GetTranslation()), Missing);
			Mesh->AddInstances(More, false, true, false);
		}
		for (int32 I = 0; I < Shown.Num(); ++I) Mesh->SetCustomData(I, MakeArrayView(Shown[I].Data), false);
		Mesh->BatchUpdateInstancesTransforms(0, Places, true, true, true);
		Mesh->UpdateBounds();
	}

private:
	UInstancedStaticMeshComponent* Mesh = nullptr;
};

/** Işığa bakan gözün gördüğü parıltı (M_Hale): gücü uzaklığın karesiyle azalır, ekranda birkaç pikselden küçülmez. */
struct FSimGlare
{
	FVector Eye;
	double Angle;  // rad; noktanın gözdeki yayılması
	double White;  // cd/m²; o anki pozlamada beyaz, yaklaşık

	FSimGlare(const APlayerCameraManager& Camera, double Dark)
		: Eye(Camera.GetCameraLocation()), Angle(0.0011 * FMath::Tan(FMath::DegreesToRadians(Camera.GetFOVAngle() / 2)) / 0.767), White(4000 * FMath::Pow(0.0005, Dark)) {}

	/** Candela: göze doğru güç. Tail: parıltının uzandığı yön ve boy, cm; alev kuyruğu için. */
	void Add(TArray<FSimSprite>& Out, const FVector& At, double Candela, const FLinearColor& Color, const FVector& Tail = FVector::ZeroVector) const
	{
		const FVector ToEye = Eye - At;
		const double Distance = ToEye.Size();
		if (Distance < 50) return;
		const double Core = Candela / FMath::Square(Distance / 100) / (UE_TWO_PI * Angle * Angle), Excess = Core / White;
		if (Excess < 0.02) return;
		// Güçlü ışık gözde daha geniş yayılır.
		const double Wide = 3 + 4.5 * FMath::LogX(10.0, 1 + Excess);
		const FVector Toward = ToEye / Distance, Along = Tail - Toward * (Tail | Toward);  // ekranda görünen boyu
		const double Size = 2 * Wide * Angle * Distance / 100, Long = Along.Size() / 100;
		const FQuat Face = (Long > 0.01 ? FRotationMatrix::MakeFromZX(Toward, Along) : FRotationMatrix::MakeFromZ(Toward)).ToQuat();
		Out.Add({FTransform(Face, At + Along / 2 + Toward * FMath::Min(12.0, Distance * 0.2), FVector(Size + Long, Size, Size)),
			{Color.R, Color.G, Color.B, static_cast<float>(Core), static_cast<float>(1 / Wide)}, Distance * Distance});
	}
};

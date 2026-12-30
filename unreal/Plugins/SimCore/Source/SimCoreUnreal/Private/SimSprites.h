// Efektlerin ortak çizimi: her karede uzaktan yakına sıralanan düz parçalar.
#pragma once

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "SimVisual.h"

struct FSimSprite
{
	FTransform Place;    // 1 m'lik düzlem
	float Data[6] = {};  // malzemenin parça başına okuduğu sayılar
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
		Mesh = NewObject<UInstancedStaticMeshComponent>(&Loader.Owner);
		Mesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
		Mesh->SetMaterial(0, Look);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCastShadow(false);
		Mesh->SetNumCustomDataFloats(UE_ARRAY_COUNT(FSimSprite::Data));
		Mesh->SetVisibility(false);
		Mesh->SetupAttachment(&Loader.Mesh);
		Mesh->SetUsingAbsoluteLocation(true);
		Mesh->SetUsingAbsoluteRotation(true);
		Mesh->SetUsingAbsoluteScale(true);
		Mesh->RegisterComponent();
		Loader.Keep(Mesh);
		return true;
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

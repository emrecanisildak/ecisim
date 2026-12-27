// Duman, toz ve buhar: lastik, egzoz, rotor rüzgârı, tekerin yere değmesi, kanat ucundaki iz.
// Ne zaman ve ne kadar çıkacağını yalnızca paketteki değerler belirler; biçimleri ve süreleri görsel tahmindir.
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "SimVisual.h"

namespace
{
	constexpr int32 MaxSprites = 420;     // bir araçta aynı anda
	constexpr double FarAway = 150000.0;  // cm; bundan uzakta yeni duman çıkmaz

	FVector2D Range(const FJsonObject& Item, const TCHAR* Name, const FVector2D& Default)
	{
		const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
		if (Item.TryGetArrayField(Name, List) && List->Num() == 2) return {(*List)[0]->AsNumber(), (*List)[1]->AsNumber()};
		return Item.HasField(Name) ? FVector2D(Item.GetNumberField(Name)) : Default;
	}

	class FSimEffects final : public FSimVisualPart
	{
	public:
		explicit FSimEffects(const FSimVisualLoader& Loader)
		{
			Loader.Each(TEXT("effects"), [&](const FJsonObject& Item)
			{
				FEmitter E;
				SimJson::Each(Item, TEXT("when"), [&](const FJsonObject& When) { E.When.Add(Loader.Signal(When)); });
				const TSharedPtr<FJsonObject>* Part = nullptr;
				if (Item.TryGetObjectField(TEXT("burst"), Part))
				{
					E.Burst = Loader.Signal(**Part);
					E.BurstAbove = SimJson::Number(**Part, TEXT("above"));
					E.BurstCount = SimJson::Number(**Part, TEXT("count"), 12);
				}
				if (Item.TryGetObjectField(TEXT("drop"), Part)) E.Drop = Loader.Signal(**Part);
				E.Rate = SimJson::Number(Item, TEXT("rate_per_s"));
				E.Velocity = SimJson::Vector(Item, TEXT("velocity_mps")) * 100;
				E.Spread = SimJson::Number(Item, TEXT("spread_mps")) * 100;
				E.Carry = SimJson::Number(Item, TEXT("carry"));
				E.Drag = SimJson::Number(Item, TEXT("drag_per_s"), 1);
				E.Box = SimJson::Vector(Item, TEXT("box_m")) * 100;
				E.Ring = SimJson::Number(Item, TEXT("ring_m")) * 100;
				E.Outward = SimJson::Number(Item, TEXT("outward_mps")) * 100;
				E.Life = Range(Item, TEXT("life_s"), {1, 1});
				E.Size = Range(Item, TEXT("size_m"), {0.3, 1}) * 100;
				E.Opacity = SimJson::Number(Item, TEXT("opacity"), 0.3);
				E.Color = SimJson::Color(Item, TEXT("color"), FLinearColor(0.8f, 0.8f, 0.8f));
				E.bTrail = SimJson::Flag(Item, TEXT("trail"));
				const TArray<TSharedPtr<FJsonValue>>* Places = nullptr;
				TArray<FVector> At;
				if (Item.TryGetArrayField(TEXT("places_m"), Places))
					for (const TSharedPtr<FJsonValue>& P : *Places)
						if (const TArray<TSharedPtr<FJsonValue>>& V = P->AsArray(); V.Num() == 3) At.Emplace(V[0]->AsNumber(), V[1]->AsNumber(), V[2]->AsNumber());
				if (At.IsEmpty()) At.Add(SimJson::Vector(Item, TEXT("at_m")));
				for (const FVector& Place : At)
				{
					FEmitter One = E;
					One.Anchor = NewObject<USceneComponent>(&Loader.Owner);
					Loader.Place(*One.Anchor, SimJson::Text(Item, TEXT("bone")), FTransform(Place * 100));
					Emitters.Add(MoveTemp(One));
				}
			});
			if (Emitters.IsEmpty()) return;
			UMaterialInterface* Look = Loader.Material(TEXT("/Game/AssetStore/Ana/M_Duman"));
			if (!Look)
			{
				Emitters.Empty();
				return;
			}
			Sprites = NewObject<UInstancedStaticMeshComponent>(&Loader.Owner);
			Sprites->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
			Sprites->SetMaterial(0, Look);
			Sprites->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Sprites->SetCastShadow(false);
			Sprites->SetNumCustomDataFloats(5);
			Sprites->SetVisibility(false);
			Sprites->SetupAttachment(&Loader.Mesh);
			Sprites->SetUsingAbsoluteLocation(true);
			Sprites->SetUsingAbsoluteRotation(true);
			Sprites->SetUsingAbsoluteScale(true);
			Sprites->RegisterComponent();
			Loader.Keep(Sprites);
			Random.Initialize(Loader.Owner.GetUniqueID());
		}
		bool IsEmpty() const { return Emitters.IsEmpty(); }

		virtual void Update(const FSimVisualContext& Context) override
		{
			const APlayerController* Player = Context.Owner.GetWorld()->GetFirstPlayerController();
			if (!Player || !Player->PlayerCameraManager) return;
			const FVector Eye = Player->PlayerCameraManager->GetCameraLocation();
			const bool bNear = FVector::DistSquared(Eye, Context.Mesh.GetComponentLocation()) < FMath::Square(FarAway);
			const FVector Speed = SimBridge::ToUnreal(Context.State.Current.state.velocity);  // cm/s
			for (FEmitter& E : Emitters) Emit(E, Context, Speed, bNear);

			for (int32 I = Puffs.Num() - 1; I >= 0; --I)
			{
				FPuff& P = Puffs[I];
				if ((P.Age += Context.Dt) >= P.Life) { Puffs.RemoveAtSwap(I); continue; }
				P.Velocity = P.Still + (P.Velocity - P.Still) * FMath::Exp(-P.Drag * Context.Dt);
				P.At += P.Velocity * Context.Dt;
			}
			Draw(Eye);
		}

	private:
		struct FEmitter
		{
			TArray<FSimSignal> When;  // hepsinin payı çarpılır
			FSimSignal Burst, Drop;   // Burst eşiği geçince bir kerede çıkar; Drop: çıkış yeri bu kadar metre aşağıdadır
			double BurstAbove = 0, BurstCount = 0;
			double Rate = 0, Spread = 0, Carry = 0, Drag = 1, Ring = 0, Outward = 0, Opacity = 0;
			FVector Velocity = FVector::ZeroVector, Box = FVector::ZeroVector;  // aracın ekseninde
			FVector2D Life, Size;
			FLinearColor Color;
			bool bTrail = false;
			USceneComponent* Anchor = nullptr;
			FVector Last = FVector::ZeroVector;
			double Owed = 0, Quiet = 0;
			bool bStarted = false, bWasAbove = true;
			struct FPoint { FVector At; double Age, Strength; };
			TArray<FPoint> Points;  // yalnızca iz; sonuncusu en yenisi
		};
		struct FPuff
		{
			FVector At, Velocity, Still;  // Still: sürüklenme bitince kalan hız
			FLinearColor Color;
			double Age, Life, From, To, Opacity, Drag, Angle;
			int32 Frame;
		};
		struct FSprite
		{
			FTransform Place;
			FLinearColor Color;
			double Opacity, Far;
			int32 Frame;  // -1 izin bir parçası, -2 izin araca bakan ucu: orada yavaşça belirir
		};

		void Emit(FEmitter& E, const FSimVisualContext& Context, const FVector& Speed, bool bNear)
		{
			double Share = 1;
			for (const FSimSignal& When : E.When) Share *= When.Share(Context.State);
			FVector At = E.Anchor->GetComponentLocation();
			if (E.Drop.IsSet()) At.Z -= E.Drop.Raw(Context.State) * 100;
			// Araç ışınlandıysa (başa dönme) arası dumanla doldurulmaz.
			if (!E.bStarted || FVector::Dist(At, E.Last) > 500 + Speed.Size() * Context.Dt * 4) E.Last = At, E.Points.Empty();
			E.bStarted = true;

			if (E.bTrail)
			{
				for (FEmitter::FPoint& P : E.Points) P.Age += Context.Dt;
				E.Points.RemoveAll([&](const FEmitter::FPoint& P) { return P.Age > E.Life.Y; });
				const bool bSpaced = E.Points.Num() < 2 || E.Points[E.Points.Num() - 2].Age - E.Points.Last().Age >= E.Life.Y / 48;
				if (bSpaced && (Share > 0 || (!E.Points.IsEmpty() && E.Points.Last().Strength > 0))) E.Points.Add({At, 0, Share});
				else if (!E.Points.IsEmpty() && E.Points.Last().Strength > 0) E.Points.Last() = {At, 0, Share};  // ucu araçla birlikte ilerler
				E.Last = At;
				return;
			}

			E.Owed = FMath::Min(E.Owed + E.Rate * Share * Context.Dt, 40.0);
			if (E.Burst.IsSet())
			{
				const bool bAbove = E.Burst.Raw(Context.State) > E.BurstAbove;
				if (bAbove && !E.bWasAbove && E.Quiet > 0.4) E.Owed += E.BurstCount * Share;
				E.Quiet = bAbove ? 0 : E.Quiet + Context.Dt;
				E.bWasAbove = bAbove;
			}
			const int32 Count = FMath::FloorToInt32(E.Owed);
			E.Owed -= Count;
			const FQuat Facing = Context.Mesh.GetComponentQuat();
			for (int32 I = 0; I < Count && bNear && Puffs.Num() < MaxSprites; ++I)
			{
				FPuff& P = Puffs.AddDefaulted_GetRef();
				const double Moment = (I + Random.FRand()) / Count;  // karenin hangi anında çıktı
				P.At = FMath::Lerp(E.Last, At, Moment);
				P.At += Facing.RotateVector(FVector(Random.FRandRange(-1, 1), Random.FRandRange(-1, 1), Random.FRandRange(-1, 1)) * E.Box);
				P.Still = FVector(0, 0, FMath::Min(E.Velocity.Z, 60.0) * 0.4);
				P.Velocity = Speed * E.Carry + Facing.RotateVector(E.Velocity) + Random.VRand() * E.Spread * Random.FRand();
				if (E.Ring > 0)
				{
					const double Angle = Random.FRandRange(0, UE_TWO_PI);
					const FVector Out(FMath::Cos(Angle), FMath::Sin(Angle), 0);
					P.At += Out * E.Ring * Random.FRandRange(0.7, 1.15);
					P.Velocity += Out * E.Outward * Random.FRandRange(0.6, 1.2);
				}
				P.At += P.Velocity * (1 - Moment) * Context.Dt;
				P.Color = E.Color * Random.FRandRange(0.85, 1.1);
				P.Age = 0;
				P.Life = Random.FRandRange(E.Life.X, E.Life.Y);
				P.From = E.Size.X;
				P.To = E.Size.Y * Random.FRandRange(0.8, 1.2);
				P.Opacity = E.Opacity * Random.FRandRange(0.7, 1.0) * FMath::Clamp(Share * 1.5, 0.3, 1.0);
				P.Drag = E.Drag;
				P.Angle = Random.FRandRange(0, UE_TWO_PI);
				P.Frame = Random.RandRange(0, 15);
			}
			E.Last = At;
		}

		void Draw(const FVector& Eye)
		{
			TArray<FSprite> Shown;
			Shown.Reserve(Puffs.Num() + 96);
			for (const FPuff& P : Puffs)
			{
				const double T = P.Age / P.Life, Size = FMath::Lerp(P.From, P.To, FMath::Sqrt(T));
				const FVector ToEye = (Eye - P.At).GetSafeNormal();
				const FQuat Face = FRotationMatrix::MakeFromZ(ToEye).ToQuat() * FQuat(FVector::ZAxisVector, P.Angle + T * 0.6);
				const double Fade = FMath::Min(T * 8, 1.0) * FMath::Square(1 - T);
				Shown.Add({FTransform(Face, P.At, FVector(Size / 100)), P.Color, P.Opacity * Fade, FVector::DistSquared(Eye, P.At), P.Frame});
			}
			for (const FEmitter& E : Emitters)
			{
				for (int32 I = 1; I < E.Points.Num(); ++I)
				{
					const FEmitter::FPoint &A = E.Points[I - 1], &B = E.Points[I];
					const FVector Middle = (A.At + B.At) / 2, Along = B.At - A.At;
					const double Length = Along.Size(), T = FMath::Clamp((A.Age + B.Age) / 2 / E.Life.Y, 0.0, 1.0), Strength = (A.Strength + B.Strength) / 2;
					if (Length < 1 || Strength <= 0) continue;
					const FQuat Face = FRotationMatrix::MakeFromXZ(Along, Eye - Middle).ToQuat();
					const double Width = FMath::Lerp(E.Size.X, E.Size.Y, T);
					Shown.Add({FTransform(Face, Middle, FVector(Length / 100, Width / 100, 1)), E.Color, E.Opacity * Strength * (1 - T), FVector::DistSquared(Eye, Middle), I == E.Points.Num() - 1 && E.Life.Y > 2 ? -2 : -1});
				}
			}
			const bool bAny = !Shown.IsEmpty();
			if (Sprites->IsVisible() != bAny) Sprites->SetVisibility(bAny);
			if (!bAny) return;
			Shown.Sort([](const FSprite& A, const FSprite& B) { return A.Far > B.Far; });  // uzaktaki önce çizilir

			TArray<FTransform> Places;
			Places.Reserve(Shown.Num());
			for (const FSprite& S : Shown) Places.Add(S.Place);
			// Kullanılmayanlar silinmez, boyları sıfırlanır.
			while (Places.Num() < Sprites->GetInstanceCount()) Places.Emplace(FQuat::Identity, Shown.Last().Place.GetTranslation(), FVector::ZeroVector);
			if (const int32 Missing = Places.Num() - Sprites->GetInstanceCount(); Missing > 0)
			{
				TArray<FTransform> More;
				More.Init(FTransform(Shown.Last().Place.GetTranslation()), Missing);
				Sprites->AddInstances(More, false, true, false);
			}
			for (int32 I = 0; I < Shown.Num(); ++I)
			{
				const FSprite& S = Shown[I];
				const float Data[] = {S.Color.R, S.Color.G, S.Color.B, static_cast<float>(S.Opacity), static_cast<float>(S.Frame)};
				Sprites->SetCustomData(I, MakeArrayView(Data), false);
			}
			Sprites->BatchUpdateInstancesTransforms(0, Places, true, true, true);
			Sprites->UpdateBounds();
		}

		TArray<FEmitter> Emitters;
		TArray<FPuff> Puffs;
		UInstancedStaticMeshComponent* Sprites = nullptr;
		FRandomStream Random;
	};
}

TUniquePtr<FSimVisualPart> MakeSimEffects(const FSimVisualLoader& Loader)
{
	auto Effects = MakeUnique<FSimEffects>(Loader);
	if (Effects->IsEmpty()) return nullptr;
	return Effects;
}

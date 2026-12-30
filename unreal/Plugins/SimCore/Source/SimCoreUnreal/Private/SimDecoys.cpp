// Aldatıcı atıcıları: çekirdeğin saydığı her fişek ve folyo için gövdedeki kovandan bir tane çıkarır. Sonrasını SimPyro.cpp yürütür.
// Sis bombaları önde bir yay üstüne düşer; perdeyi SimSmoke.cpp çizer.
#include "Components/PoseableMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "SimPyro.h"
#include "SimSmoke.h"

namespace
{
	class FSimDecoys final : public FSimVisualPart
	{
	public:
		explicit FSimDecoys(const FSimVisualLoader& Loader)
		{
			for (const TCHAR* Name : {TEXT("flare_fired"), TEXT("chaff_fired")})
				if (const simcore::Readout* Found = Loader.State.Current.Find(TCHAR_TO_UTF8(Name))) Fired[Name[0] == TEXT('c')] = Found->value, bAny = true;
			const FBox Body = Loader.Mesh.GetSkinnedAsset()->GetBounds().GetBox();
			if (const simcore::Readout* Found = Loader.State.Current.Find("smoke_fired"))
			{
				Bombs = Found->value;
				bAny = bBombs = true;
				Roof = FVector(Body.GetCenter().X + 0.12 * Body.GetSize().X, 0.30 * Body.GetSize().Y, Body.Min.Z + 0.80 * Body.GetSize().Z);
				return;
			}
			if (!bAny) return;
			Span = Body.GetSize().Y;
			Loader.Each(TEXT("decoys"), [&](const FJsonObject& Item)
			{
				// Kovanın ağzı ve attığı yön, modelin ekseninde; öbür yandaki aynasıdır.
				for (const double Side : {1.0, -1.0})
				{
					if (Side < 0 && !SimJson::Flag(Item, TEXT("mirror"), true)) break;
					const FVector One(1, Side, 1);
					Ports.Add({SimJson::Vector(Item, TEXT("at_m")) * 100 * One, SimJson::Vector(Item, TEXT("way"), FVector(-0.1, 0.5, -0.85)).GetSafeNormal() * One, SimJson::Number(Item, TEXT("speed_mps"), 26) * 100});
				}
			});
			if (!Ports.IsEmpty()) return;
			// Yeri yazılmamış uçakta lülenin önündeki alt yanlar.
			FVector Tail(Body.Min.X + 0.22 * Body.GetSize().X, 0.045 * Body.GetSize().X, Body.Min.Z + 0.42 * Body.GetSize().Z);
			bool bJet = false;
			Loader.Each(TEXT("burners"), [&](const FJsonObject& Item)
			{
				const FVector Exit = SimJson::Vector(Item, TEXT("at_m")) * 100;
				if (!bJet || FMath::Abs(Exit.Y) > Tail.Y) Tail = FVector(Exit.X + 190, FMath::Abs(Exit.Y) + 35, Exit.Z - 42), bJet = true;
			});
			for (const double Side : {1.0, -1.0}) Ports.Add({Tail * FVector(1, Side, 1), FVector(-0.1, Side * 0.45, -0.88).GetSafeNormal(), 2600});
		}
		bool IsEmpty() const { return !bAny; }

		virtual void Update(const FSimVisualContext& Context) override
		{
			FSimPyro* const Pyro = Context.Owner.GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetPyro();
			if (!Pyro) return;
			const FTransform& Model = Context.Mesh.GetComponentTransform();
			const FVector Speed = Context.Owner.GetVelocity();
			if (bBombs) return Smoke(Context, *Pyro, Model, Speed);
			Quiet += Context.Flow;
			for (const int32 Kind : {0, 1})
			{
				const simcore::Readout* Found = Context.State.Current.Find(Kind ? "chaff_fired" : "flare_fired");
				if (!Found) continue;
				const int32 New = FMath::Clamp(FMath::RoundToInt32(Found->value - Fired[Kind]), 0, 12);  // sayaç geri gittiyse başa dönülmüştür
				Fired[Kind] = Found->value;
				for (int32 I = 0; I < New; ++I)
				{
					const FPort& Port = Ports[Next[Kind]++ % Ports.Num()];
					FSimPyro::FLaunch From;
					From.Velocity = Speed + Model.TransformVectorNoScale(Port.Way) * Port.Speed;
					From.At = Model.TransformPosition(Port.At) - From.Velocity * Context.Flow * (static_cast<double>(I) / New) * 0.5;
					From.Wind = Context.Wind;
					From.Owner = Context.State.Id;
					if (Context.Ground.bKnown) From.Floor = Context.Ground.At.Z;
					if (Kind) Pyro->Chaff(From); else Pyro->Flare(From);
					Quiet = 0;
				}
			}
			if (Quiet > 12) return;
			// Kanadın taşıdığı ağırlık arkada dönen bir hava bırakır: güç = 4 W / (π ρ V b).
			const simcore::Readout *Mass = Context.State.Current.Find("mass"), *Load = Context.State.Current.Find("load_factor");
			const double V = FMath::Max((Speed - Context.Wind).Size() / 100, 35.0), B = FMath::Max(Span / 100, 6.0);
			const double Weight = (Mass ? Mass->value : 8000) * 9.81 * FMath::Clamp(Load ? Load->value : 1.0, 0.0, 9.0);
			Pyro->Trace(Context.State.Id, Context.Owner.GetActorLocation(), Model.TransformVectorNoScale(FVector::YAxisVector), Model.TransformVectorNoScale(FVector::ZAxisVector), B * 100, 4 * Weight / (UE_DOUBLE_PI * V * B) * 1e4);
		}

	private:
		void Smoke(const FSimVisualContext& Context, FSimPyro& Pyro, const FTransform& Model, const FVector& Speed)
		{
			const simcore::Readout* Found = Context.State.Current.Find("smoke_fired");
			const int32 New = Found ? FMath::Clamp(FMath::RoundToInt32(Found->value - Bombs), 0, 12) : 0;
			if (Found) Bombs = Found->value;
			if (New == 0) return;
			const FVector Ahead = Model.TransformVectorNoScale(FVector::XAxisVector).GetSafeNormal2D(), Side = FVector::UpVector ^ Ahead;
			constexpr double Flight = 1.35, Reach = 3000;  // s, cm: bomba bu sürede otuz metre öteye gider
			for (int32 I = 0; I < New; ++I)
			{
				// SimPlume.ush içindeki yayın aynı açıları
				const double Turn = New > 1 ? -0.95 + 1.9 * I / (New - 1) : 0;
				const FVector Way = Ahead * FMath::Cos(Turn) + Side * FMath::Sin(Turn);
				FSimPyro::FLaunch From;
				From.At = Model.TransformPosition(FVector(Roof.X, Roof.Y * FMath::Sign(Turn + 1e-6), Roof.Z));
				From.Velocity = Speed + Way * (Reach / Flight) + FVector(0, 0, 0.5 * 981 * Flight - (From.At.Z - Model.GetLocation().Z) / Flight * 0.6);
				From.Wind = Context.Wind;
				From.Floor = Context.Ground.bKnown ? Context.Ground.At.Z : Model.GetLocation().Z;
				Pyro.Canister(From, Flight);
			}
			const FVector Foot = Context.Ground.bKnown ? FVector(Model.GetLocation().X, Model.GetLocation().Y, Context.Ground.At.Z) : Model.GetLocation();
			if (FSimSmoke* const Clouds = Context.Owner.GetWorld()->GetSubsystem<USimWorldSubsystem>()->GetSmoke()) Clouds->Screen(Foot + Speed * Flight, Ahead, Context.Wind, New, Flight);
		}

		struct FPort { FVector At, Way; double Speed; };  // cm, cm/s
		TArray<FPort> Ports;
		double Fired[2] = {}, Span = 0, Quiet = 1000;
		int32 Next[2] = {};
		bool bAny = false, bBombs = false;
		double Bombs = 0;                    // son görülen sayaç
		FVector Roof = FVector::ZeroVector;  // sis havanlarının yeri, modelin ekseninde
	};
}

TUniquePtr<FSimVisualPart> MakeSimDecoys(const FSimVisualLoader& Loader)
{
	auto Decoys = MakeUnique<FSimDecoys>(Loader);
	if (Decoys->IsEmpty()) return nullptr;
	return Decoys;
}

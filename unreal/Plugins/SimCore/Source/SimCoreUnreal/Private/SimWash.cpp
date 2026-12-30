// Yerden kalkan toz: rotorun ve alçaktan geçen kanadın yere bastırdığı hava, arazide giden tekerlek ve palet.
// Toprakta toz, suda serpinti ve köpük, karda savrulan kar çıkar. Havanın hızı itkiden, ağırlıktan ve boyutlardan hesaplanır;
// tanelerin sayısı, boyu ve koyuluğu görsel tahmindir.
#include "Camera/PlayerCameraManager.h"
#include "Dom/JsonObject.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "SimSprites.h"

namespace
{
	constexpr int32 MaxPuffs = 1000;       // bir araçta aynı anda
	constexpr int32 MaxAll = 3500;         // bütün araçlarda: kol halinde giden araçlar ekran kartını doldurmasın
	int32 InAll = 0;
	constexpr double FarAway = 400000.0;  // cm; bundan uzakta yenisi çıkmaz
	constexpr double AirDensity = 1.1;    // kg/m³, Konya ovasında

	enum class ESurface : uint8 { Soil, Hard, Water, Snow };
	struct FMatter
	{
		FLinearColor Color;
		double Many, Opacity, Falls;  // tane payı; koyuluk; düşme hızı, m/s
	};
	const FMatter& Matter(ESurface Surface)
	{
		static const FMatter All[] = {{FLinearColor(0.77f, 0.66f, 0.51f), 1.0, 0.85, 0.25}, {FLinearColor(0.80f, 0.76f, 0.70f), 0.3, 0.11, 0.25},
		                              {FLinearColor(0.80f, 0.84f, 0.87f), 1.35, 0.40, 1.3}, {FLinearColor(0.88f, 0.90f, 0.93f), 1.0, 0.80, 0.5}};
		return All[static_cast<int32>(Surface)];
	}

	class FSimWash final : public FSimVisualPart
	{
	public:
		explicit FSimWash(const FSimVisualLoader& Loader)
		{
			Loader.Each(TEXT("wash"), [&](const FJsonObject& Item)
			{
				const TArray<TSharedPtr<FJsonValue>>* Wheels = nullptr;
				if (Item.TryGetArrayField(TEXT("wheels_m"), Wheels))
				{
					for (const TSharedPtr<FJsonValue>& W : *Wheels)
					{
						const TArray<TSharedPtr<FJsonValue>>& V = W->AsArray();
						if (V.Num() != 2) { Loader.Problem(TEXT("wash: wheels_m öğesi [ileri, yan] olmalı")); continue; }
						FSource& S = Sources.AddDefaulted_GetRef();
						S.bWheel = true;
						S.Reach = SimJson::Number(Item, TEXT("width_m"), 0.3);
						S.Part = SimJson::Number(Item, TEXT("share"), 1);
						S.Anchor = NewObject<USceneComponent>(&Loader.Owner);
						Loader.Place(*S.Anchor, SimJson::Text(Item, TEXT("bone")), FTransform(FVector(V[0]->AsNumber(), V[1]->AsNumber(), 0) * 100));
					}
					return;
				}
				FSource& S = Sources.AddDefaulted_GetRef();
				S.bRotor = Item.HasField(TEXT("radius_m"));
				S.Reach = S.bRotor ? SimJson::Number(Item, TEXT("radius_m")) : SimJson::Number(Item, TEXT("span_m"));
				S.Part = SimJson::Number(Item, TEXT("share"), 1);
				S.Load = Loader.Signal(Item);  // rotorda itki (N), kanatta kütle (kg)
				S.Anchor = NewObject<USceneComponent>(&Loader.Owner);
				Loader.Place(*S.Anchor, FString(), FTransform(SimJson::Vector(Item, TEXT("at_m")) * 100));
				if (S.Reach <= 0) Loader.Problem(TEXT("wash: radius_m veya span_m yok"));
			});
			Sources.RemoveAll([](const FSource& S) { return S.Reach <= 0; });
			if (!Sources.IsEmpty() && (!Dust.Create(Loader, TEXT("/Game/AssetStore/Ana/M_Duman")) || !Marks.Create(Loader, TEXT("/Game/AssetStore/Ana/M_SuIzi")))) Sources.Empty();
			Random.Initialize(Loader.Owner.GetUniqueID() + 7);
		}
		virtual ~FSimWash() override { InAll -= Puffs.Num(); }
		bool IsEmpty() const { return Sources.IsEmpty(); }

		virtual void Update(const FSimVisualContext& Context) override
		{
			const APlayerController* Player = Context.Owner.GetWorld()->GetFirstPlayerController();
			if (!Player || !Player->PlayerCameraManager) return;
			const FVector Eye = Player->PlayerCameraManager->GetCameraLocation();
			const bool bNear = FVector::DistSquared(Eye, Context.Mesh.GetComponentLocation()) < FMath::Square(FarAway);
			const FSimSurface& Ground = Context.Ground;
			const ESurface Surface = Ground.bWater ? ESurface::Water : Context.Snow > 0.4 ? ESurface::Snow : Context.Wet > 0.4 ? ESurface::Hard : Ground.Loose > 0.5 ? ESurface::Soil : ESurface::Hard;
			Glare = FMath::Lerp(1.0, 0.25, Context.Dark);
			for (FSource& S : Sources)
			{
				const FVector From = S.Anchor->GetComponentLocation();
				S.Blow = 0;
				double Height = 0;
				FVector Below = From;
				if (Ground.bKnown)
				{
					Below = FVector::PointPlaneProject(From, Ground.At, Ground.Normal);
					Height = FMath::Max(0.0, FVector::DotProduct(From - Below, Ground.Normal) / 100);
				}
				// Araç ışınlandıysa (başa dönme) arası doldurulmaz.
				if (!S.bStarted || FVector::Dist(Below, S.Below) > 1000 + Context.Owner.GetVelocity().Size() * Context.Flow * 4) S.Below = Below, S.Trail.Empty();
				S.bStarted = true;
				const FVector Was = S.Below;
				S.Below = Below;
				S.Normal = Ground.Normal;
				if (S.bWheel)
				{
					if (Ground.bKnown && bNear && !Ground.bWater && Height < 0.6) Wheel(S, Context, Surface, Was, FVector::Dist(Eye, Below) / 100);
					continue;
				}
				if (Ground.bKnown && bNear) S.bRotor ? Rotor(S, Context, Surface, Height) : Wing(S, Context, Surface, Height, Was);
				Lay(S, Context, Ground.bKnown && bNear && !S.bRotor && Surface == ESurface::Water);
			}
			Move(Context);
			Draw(Eye);
		}

	private:
		struct FSource
		{
			bool bRotor = false, bWheel = false, bStarted = false;
			double Reach = 0;  // rotorun yarıçapı, kanat açıklığı veya tekerin eni, m
			double Part = 1;
			FSimSignal Load;
			USceneComponent* Anchor = nullptr;
			double Blow = 0;   // rotorda yerdeki en büyük hız, m/s; kanatta etkinin payı
			double Foam = 0;   // suyun üstündeki izin gücü, 0-1
			double Owed = 0;
			FVector Below = FVector::ZeroVector, Normal = FVector::UpVector;
			struct FPoint { FVector At, Side; double Age, Strength; };
			TArray<FPoint> Trail;  // sonuncusu en yenisi
		};
		struct FPuff
		{
			FVector At, Velocity;
			FLinearColor Color;
			double Age, Life, From, To, Opacity, Drag, Falls, Angle, Lively;
			int32 Frame, Source;  // Source < 0: rotorun akışında değil
			double Rise = 0;      // s; bu sürede belirir, 0 ise ömrünün yedide birinde
		};

		FPuff* Add(ESurface Surface, double Strength)
		{
			if (Puffs.Num() >= MaxPuffs || InAll >= MaxAll) return nullptr;
			const FMatter& M = Matter(Surface);
			FPuff& P = Puffs.AddDefaulted_GetRef();
			++InAll;
			P.Color = M.Color * Random.FRandRange(0.86, 1.1) * Glare;
			P.Color.A = 1;
			P.Opacity = M.Opacity * Random.FRandRange(0.6, 1.0) * FMath::Clamp(0.3 + 0.7 * Strength, 0.0, 1.0);
			P.Falls = M.Falls;
			P.Age = 0;
			P.Angle = Random.FRandRange(0, UE_TWO_PI);
			P.Lively = Random.FRandRange(0.65, 1.3);
			P.Frame = Random.RandRange(0, 15);
			P.Source = -1;
			return &P;
		}

		void Rotor(FSource& S, const FSimVisualContext& Context, ESurface Surface, double Height)
		{
			// Rotorun içinden geçen havanın hızı itkiden ve alandan çıkar; yerde yana dönerken biraz hızlanır.
			const double Thrust = FMath::Max(0.0, S.Load.Raw(Context.State)) * S.Part, Area = UE_PI * S.Reach * S.Reach;
			S.Blow = 1.6 * FMath::Sqrt(Thrust / (2 * AirDensity * Area)) * (1 - FMath::SmoothStep(0.8 * S.Reach, 3.2 * S.Reach, Height));
			const double Strength = FMath::Clamp((S.Blow - 4) / 9, 0.0, 1.0);  // toprak yaklaşık 4-5 m/s'de kalkmaya başlar
			S.Foam = Surface == ESurface::Water ? FMath::Clamp((S.Blow - 2) / 12, 0.0, 1.0) : 0;
			S.Owed = FMath::Min(S.Owed + 250 * S.Part * Matter(Surface).Many * Strength * Context.Flow, 30.0);
			for (; S.Owed >= 1; S.Owed -= 1)
			{
				FPuff* const P = Add(Surface, Strength);
				if (!P) break;
				const double Angle = Random.FRandRange(0, UE_TWO_PI);
				const FVector Out = FVector::VectorPlaneProject(FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0), S.Normal).GetSafeNormal();
				P->Source = static_cast<int32>(&S - Sources.GetData());
				P->From = 18 * S.Reach * Random.FRandRange(0.7, 1.2);
				P->To = P->From * (Surface == ESurface::Water ? 3.6 : 5.2);
				P->Life = (Surface == ESurface::Water ? 1.9 : 3.8) * Random.FRandRange(0.6, 1.4);
				P->Drag = 3.2;
				P->At = S.Below + Out * S.Reach * 100 * Random.FRandRange(0.75, 1.5) + S.Normal * P->From * 0.3;
				P->Velocity = Out * S.Blow * 60;
			}
		}

		void Wing(FSource& S, const FSimVisualContext& Context, ESurface Surface, double Height, const FVector& Was)
		{
			// Taşıyan kanat havayı ağırlığıyla orantılı bir hızla aşağı iter; yerde bu hava iki yana yayılıp kıvrılır.
			const double Span = S.Reach, Speed = Context.Owner.GetVelocity().Size() / 100;
			S.Foam = 0;
			if (Speed < 30) return;
			const double Down = 2 * S.Load.Raw(Context.State) * 9.81 / (UE_PI * AirDensity * Speed * Span * Span);
			const bool bWater = Surface == ESurface::Water;
			const double Far = bWater ? FMath::Max(1.3 * Span, 22.0) : FMath::Max(0.8 * Span, 9.0);
			S.Blow = FMath::Clamp((Down - 0.25) / 1.4, 0.0, 1.0) * (1 - FMath::SmoothStep(0.25 * Span, Far, Height));
			S.Foam = bWater ? S.Blow : 0;
			if (Surface == ESurface::Hard || S.Blow < 0.02) return;
			const double Grain = Span < 10 ? Span : 10 + (Span - 10) * 0.35;  // büyük uçakta tane sayısı da artar
			const FVector Along = Context.Owner.GetVelocity().GetSafeNormal(), Side = FVector::CrossProduct(S.Normal, Along).GetSafeNormal();
			S.Owed = FMath::Min(S.Owed + 3 * Speed * Context.Flow / ((bWater ? 0.13 : 0.24) * Grain) * (0.35 + 0.65 * S.Blow), 60.0);
			const int32 Count = FMath::FloorToInt32(S.Owed);
			S.Owed -= Count;
			for (int32 I = 0; I < Count; ++I)
			{
				FPuff* const P = Add(Surface, S.Blow);
				if (!P) break;
				const double Moment = (I + Random.FRand()) / Count;  // karenin hangi anında çıktı
				const int32 Row = Random.RandRange(-1, 1);           // iki kanat ucunun ve gövdenin altı
				P->From = 9 * Grain * Random.FRandRange(0.6, 1.3);
				P->To = P->From * (bWater ? 6.0 : 6.5);
				P->Life = (bWater ? 2.3 : 3.2) * Random.FRandRange(0.6, 1.4);
				P->Drag = 1.9;
				P->At = FMath::Lerp(Was, S.Below, Moment) + Side * Span * 100 * (0.39 * Row + Random.FRandRange(-0.12, 0.12)) + S.Normal * P->From * 0.3;
				P->Velocity = Along * Speed * Random.FRandRange(6, 20) + Side * Row * 420 * S.Blow * P->Lively + S.Normal * (bWater ? 1050 : 420) * S.Blow * P->Lively;
				P->At += P->Velocity * (1 - Moment) * Context.Flow;
			}
		}

		/** Tekerin savurduğu toz iki türlüdür: dibinden fışkıran yoğun, kısa ömürlü tutam ve aracın ardında asılı kalıp rüzgârla sürüklenen bulut. */
		void Wheel(FSource& S, const FSimVisualContext& Context, ESurface Surface, const FVector& Was, double Away)
		{
			const FVector Speed = Context.Owner.GetVelocity();
			const double Fast = Speed.Size() / 100, Loose = Surface == ESurface::Snow ? 0.12 + 0.88 * Context.Ground.Loose : (0.07 + 0.93 * Context.Ground.Loose) * (1 - Context.Wet);  // asfaltta yalnızca üstündeki ince toz
			const double Strength = FMath::SmoothStep(0.5, 12.0, Fast) * Loose;
			if (Strength < 0.02) return;
			// Tane sayısı gidilen yola bağlıdır: hızlanınca bulut seyrekleşmez. Uzakta az ama iri tane yeter.
			const double Coarse = 1 + FMath::Clamp((Away - 60) / 160, 0.0, 3.0), Wide = 0.55 + 0.45 * S.Reach / 0.3;
			S.Owed = FMath::Min(S.Owed + FVector::Dist(Was, S.Below) / 100 * 2.6 * S.Part * (0.3 + 0.7 * Strength) / Coarse, 24.0);
			const int32 Count = FMath::FloorToInt32(S.Owed);
			S.Owed -= Count;
			const FVector Along = Speed.GetSafeNormal(), Side = FVector::CrossProduct(S.Normal, Along).GetSafeNormal();
			for (int32 I = 0; I < Count; ++I)
			{
				const bool bPlume = Random.FRand() < 0.55;
				if (!bPlume && Away > 220) continue;
				FPuff* const P = Add(Surface, Strength);
				if (!P) break;
				const double Moment = (I + Random.FRand()) / Count;
				const FVector From = FMath::Lerp(Was, S.Below, Moment) + Side * S.Reach * 100 * Random.FRandRange(-0.6, 0.6);
				P->Falls = Surface == ESurface::Snow ? 0.35 : 0.06;
				P->Rise = 0.12;
				if (bPlume)
				{
					P->From = 75 * Wide * Random.FRandRange(0.7, 1.3) * FMath::Sqrt(Coarse);
					P->To = P->From * Random.FRandRange(4.5, 7.5) * (0.55 + 0.45 * Strength);
					P->Life = Random.FRandRange(4.0, 10.0) * (0.45 + 0.55 * Strength);
					P->Drag = 1.1;
					P->Opacity *= 0.46;
					P->Velocity = Speed * Random.FRandRange(0.10, 0.34) + Side * Random.FRandRange(-150, 150) + S.Normal * Random.FRandRange(70, 250) * (0.4 + Strength);
				}
				else
				{
					P->From = 26 * Wide * Random.FRandRange(0.7, 1.3);
					P->To = P->From * Random.FRandRange(3.5, 6.0);
					P->Life = Random.FRandRange(0.6, 1.5);
					P->Drag = 2.4;
					P->Opacity *= 0.75;
					P->Velocity = Speed * Random.FRandRange(-0.05, 0.22) + Side * Random.FRandRange(-120, 120) + S.Normal * Random.FRandRange(80, 330) * (0.35 + Strength);
				}
				P->At = From + S.Normal * P->From * 0.3 + P->Velocity * (1 - Moment) * Context.Flow;
			}
		}

		/** Suyun yüzeyinde kalan köpüklü şerit. */
		void Lay(FSource& S, const FSimVisualContext& Context, bool bOnWater)
		{
			constexpr double Lasts = 7;
			for (FSource::FPoint& P : S.Trail) P.Age += Context.Flow;
			S.Trail.RemoveAll([](const FSource::FPoint& P) { return P.Age > Lasts; });
			const double Strength = bOnWater ? S.Foam : 0;
			const bool bOpen = !S.Trail.IsEmpty() && S.Trail.Last().Strength > 0;
			if (Strength <= 0 && !bOpen) return;
			const FSource::FPoint Now{S.Below + S.Normal * 14, FVector::CrossProduct(S.Normal, Context.Owner.GetVelocity()).GetSafeNormal(), 0, Strength};
			if (S.Trail.Num() < 2 || S.Trail[S.Trail.Num() - 2].Age - S.Trail.Last().Age >= Lasts / 60) S.Trail.Add(Now);
			else S.Trail.Last() = Now;  // ucu uçakla birlikte ilerler
		}

		void Move(const FSimVisualContext& Context)
		{
			for (int32 I = Puffs.Num() - 1; I >= 0; --I)
			{
				FPuff& P = Puffs[I];
				if ((P.Age += Context.Flow) >= P.Life) { Puffs.RemoveAtSwap(I); --InAll; continue; }
				FVector Air = Context.Wind * 0.7 - FVector::UpVector * P.Falls * 100;
				const double Size = FMath::Lerp(P.From, P.To, FMath::Sqrt(P.Age / P.Life));
				if (P.Source >= 0)
				{
					const FSource& S = Sources[P.Source];
					const FVector Away = P.At - S.Below;
					const double R = S.Reach * 100, Z = FVector::DotProduct(Away, S.Normal);
					const FVector Flat = Away - S.Normal * Z;
					const double Rho = Flat.Size() / R, Zeta = FMath::Max(Z, 0.0) / R;
					// Yerde dışa doğru yayılan ince akım, onun ucunda kıvrılıp yükselen ve yukarıdan rotora geri dönen halka.
					double Out = FMath::Exp(-Zeta / 0.25) * (Rho < 1 ? Rho : FMath::Pow(Rho, -0.9)), Up = 0;
					const double DRho = Rho - 1.95, DZeta = Zeta - 0.6, S2 = (DRho * DRho + DZeta * DZeta) / 0.27;
					const double Swirl = 0.62 * FMath::Exp(0.5 * (1 - S2)) / 0.52;
					Out -= Swirl * DZeta;
					Up += Swirl * DRho;
					if (Rho < 1) Up -= 0.5 * FMath::Min(Zeta * 2, 1.0);
					Air += (Flat.GetSafeNormal() * Out + S.Normal * Up) * S.Blow * 100 * P.Lively;
					P.Velocity = Air + (P.Velocity - Air) * FMath::Exp(-P.Drag * Context.Flow);
					P.At += P.Velocity * Context.Flow;
					if (const double Low = Size * 0.22 - FVector::DotProduct(P.At - S.Below, S.Normal); Low > 0 && Rho < 6) P.At += S.Normal * Low;
				}
				else
				{
					P.Velocity = Air + (P.Velocity - Air) * FMath::Exp(-P.Drag * Context.Flow);
					P.At += P.Velocity * Context.Flow;
				}
			}
		}

		void Draw(const FVector& Eye)
		{
			TArray<FSimSprite> Shown;
			Shown.Reserve(Puffs.Num());
			for (const FPuff& P : Puffs)
			{
				const double T = P.Age / P.Life, Size = FMath::Lerp(P.From, P.To, FMath::Sqrt(T));
				const FQuat Face = FRotationMatrix::MakeFromZ((Eye - P.At).GetSafeNormal()).ToQuat() * FQuat(FVector::ZAxisVector, P.Angle + T * 0.8 * (P.Lively - 1) * 4);
				Shown.Add(FSimSprite::Smoke(FTransform(Face, P.At, FVector(Size / 100)), P.Color, P.Opacity * FMath::Min(P.Rise > 0 ? P.Age / P.Rise : T * 7, 1.0) * (1 - T), P.Frame, FVector::DistSquared(Eye, P.At)));
			}
			Dust.Draw(Shown);

			Shown.Reset();
			for (const FSource& S : Sources)
			{
				const double Seven = 7;
				for (int32 I = 1; I < S.Trail.Num(); ++I)
				{
					const FSource::FPoint &A = S.Trail[I - 1], &B = S.Trail[I];
					const FVector Middle = (A.At + B.At) / 2, Along = B.At - A.At;
					if (Along.Size() < 1 || A.Strength + B.Strength <= 0) continue;
					const double T0 = A.Age / Seven, T1 = B.Age / Seven, Wide = S.Reach * FMath::Lerp(1.15, 2.6, FMath::Sqrt((T0 + T1) / 2));
					const FQuat Face = FRotationMatrix::MakeFromXZ(Along, S.Normal).ToQuat();
					Shown.Add({FTransform(Face, Middle, FVector(Along.Size() / 100, Wide, 1)), {0, static_cast<float>(A.Strength), static_cast<float>(B.Strength), static_cast<float>(T0), static_cast<float>(T1), static_cast<float>(S.Reach)}, FVector::DistSquared(Eye, Middle)});
				}
				if (S.bRotor && S.Foam > 0.02)
					Shown.Add({FTransform(FRotationMatrix::MakeFromZX(S.Normal, FVector::XAxisVector).ToQuat(), S.Below + S.Normal * 14, FVector(S.Reach * 7, S.Reach * 7, 1)), {1, static_cast<float>(S.Foam), static_cast<float>(S.Blow), 0, 0, static_cast<float>(S.Reach)}, FVector::DistSquared(Eye, S.Below)});
			}
			Marks.Draw(Shown);
		}

		double Glare = 1;  // gece aracın kendi farı yakındaki tozu bembeyaz patlatmasın
		TArray<FSource> Sources;
		TArray<FPuff> Puffs;
		FSimSprites Dust, Marks;
		FRandomStream Random;
	};
}

TUniquePtr<FSimVisualPart> MakeSimWash(const FSimVisualLoader& Loader)
{
	auto Wash = MakeUnique<FSimWash>(Loader);
	if (Wash->IsEmpty()) return nullptr;
	return Wash;
}

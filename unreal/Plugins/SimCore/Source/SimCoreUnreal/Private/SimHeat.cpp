// Isı kamerasında görünen sıcak yerler: motor bölmesi, egzoz, lüle, dişli kutusu, tekerlek, palet, fren.
// Yerleri görünüm dosyasındaki egzoz, lüle ve kemiklerden çıkar; ne kadar ısındıklarını paketteki motor, hız ve fren değerleri belirler.
// Isınma ve soğuma gecikmelidir: motoru yeni duran araç dakikalarca seçilir. Sıcaklık artışları görsel tahmindir.
#include "Components/PoseableMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkinnedAsset.h"
#include "SimSensor.h"
#include "SimVisual.h"

namespace
{
	class FSimHeat final : public FSimVisualPart
	{
	public:
		explicit FSimHeat(const FSimVisualLoader& Loader)
		{
			const ASimEntity& Owner = Loader.Owner;
			const FBoxSphereBounds Bounds = Loader.Mesh.GetSkinnedAsset()->GetBounds();
			const FVector3f Low(FVector(Bounds.Origin - Bounds.BoxExtent) / 100), High(FVector(Bounds.Origin + Bounds.BoxExtent) / 100);
			const bool bGround = Owner.HasControl(TEXT("steer")), bHelicopter = Owner.IsHelicopter(), bDrone = Owner.HasControl(TEXT("stick_throttle"));
			bool bTracked = false;
			Loader.Each(TEXT("tracks"), [&](const FJsonObject&) { bTracked = true; });
			Body.Half = (High - Low) / 2;
			Body.Skin = Owner.HasControl(TEXT("move_forward")) ? ESimHeatSkin::Person : bTracked || Loader.Mesh.GetBoneIndex(TEXT("Turret")) != INDEX_NONE ? ESimHeatSkin::Armour : ESimHeatSkin::Panel;
			if (Body.Skin == ESimHeatSkin::Person) return;

			AddWheels(Loader, bGround, bTracked);

			Loader.Each(TEXT("burners"), [&](const FJsonObject& Item)
			{
				const FVector3f Exit(SimJson::Vector(Item, TEXT("at_m")));
				const float R = SimJson::Number(Item, TEXT("radius_m"), 0.4), Inside = SimJson::Number(Item, TEXT("inside_m"), 0.2);
				const bool bPod = Inside < 0.5f;  // kanat altındaki motor: soğuk hava sıcak çekirdeği sarar
				FSimSignal Flame, Heat;
				if (Item.HasField(TEXT("readout"))) Flame = Loader.Signal(Item);
				SimJson::Each(Item, TEXT("heat"), [&](const FJsonObject& H) { Heat = Loader.Signal(H); });
				const FVector3f X(1, 0, 0);
				Add(Exit + X * (0.3f * Inside + 0.1f), Exit + X * (Inside + 0.3f), R * 0.85f, 250, 480, 330, Heat, Flame, 4, 40);  // türbin çıkışı
				Add(Exit - X * 0.05f, Exit + X * R * 1.2f, R * 1.35f, bPod ? 45 : 95, bPod ? 120 : 230, 170, Heat, Flame, 8, 90);     // lüle
				Add(Exit + X * R * 2, Exit + X * (bPod ? R * 5 : R * 9), R * (bPod ? 1.8f : 2.4f), bPod ? 8 : 16, bPod ? 14 : 34, 22, Heat, Flame, 60, 400);  // motor bölmesi
				AddPlume(Exit, -X, R * (bPod ? 0.75f : 0.9f), R * (bPod ? 16 : 26), bPod ? 150 : 210, bPod ? 260 : 420, 950, bPod ? 120 : 220, Heat, Flame);
			});

			// Egzoz ağzı görünüm dosyasında dumanın çıktığı yerdir; aynı yer rölanti ve yük için iki kez yazılıdır.
			TArray<FVector3f> Known;
			Loader.Each(TEXT("effects"), [&](const FJsonObject& Item)
			{
				FSimSignal Running;
				SimJson::Each(Item, TEXT("when"), [&](const FJsonObject& When) { if (SimJson::Text(When, TEXT("readout")).StartsWith(TEXT("engine_running"))) Running = Loader.Signal(When); });
				if (!Running.IsSet() || !Item.HasField(TEXT("at_m"))) return;
				const FVector3f At(SimJson::Vector(Item, TEXT("at_m"))), Way = FVector3f(SimJson::Vector(Item, TEXT("velocity_mps"), -FVector::XAxisVector)).GetSafeNormal(UE_SMALL_NUMBER, -FVector3f::XAxisVector);
				if (Known.ContainsByPredicate([&](const FVector3f& K) { return FVector3f::Dist(K, At) < 0.15f; })) return;
				Known.Add(At);
				FSimSignal Load;
				Load.Name = bHelicopter ? "control.collective" : Loader.State.Current.Find("control.throttle") ? "control.throttle" : "throttle_position";
				const float Length = High.X - Low.X;
				if (!bGround)
				{
					// Turboşaft ve turboprop: egzozu sıcak, önünde motor bölmesi.
					const float R = bHelicopter ? 0.24f : FMath::Clamp(Length * 0.012f, 0.1f, 0.24f);
					Add(At, At - Way * 0.35f, R, 230, 330, 0, Running, Load, 6, 70);
					Add(At + FVector3f(0.3f, -At.Y * 0.12f, 0), At + FVector3f(bHelicopter ? 1.7f : 1.2f, -At.Y * 0.2f, 0), R * 2.1f, 24, 40, 0, Running, Load, 80, 500);
					Add(At + FVector3f(-0.4f, -At.Y * 0.35f, -0.1f), At + FVector3f(-2.6f, -At.Y * 0.6f, -0.2f), 0.5f, 7, 13, 0, Running, Load, 15, 120);
					AddPlume(At, Way, R, bHelicopter ? 5.5f : 5, bHelicopter ? 150 : 200, bHelicopter ? 250 : 330, 0, 45, Running, Load);
				}
				else if (Body.Skin == ESimHeatSkin::Armour)
				{
					const bool bRear = At.X < Low.X + 0.3f * Length;
					const FVector3f Bay(At.X + (bRear ? 0.9f : 0), At.Y * 0.45f, FMath::Max(At.Z, 1.1f));
					Add(At, At - Way * 0.25f, 0.24f, 110, 270, 0, Running, Load, 15, 200);
					Add(Bay - FVector3f(0.5f, 0, 0), Bay + FVector3f(0.7f, 0, 0), 0.95f, 17, 30, 0, Running, Load, 240, 1500);
					AddPlume(At, Way, 0.24f, 5, 120, 300, 0, 14, Running, Load);
				}
				else
				{
					const float Front = Axles.IsEmpty() ? High.X - 0.9f : Axles[0];
					const bool bBus = Length > 9 && At.X < Low.X + 1 && At.Z < 0.6f, bStack = At.Z > 1.2f;
					const FVector3f Bay = bBus ? FVector3f(At.X + 0.7f, 0, 1.0f) : FVector3f(Front + 0.15f, 0, bStack ? 1.1f : 0.78f);
					Add(At, At - Way * 0.2f, bStack ? 0.12f : 0.07f, 60, 190, 0, Running, Load, 15, 160);
					Add(Bay - FVector3f(0, 0.4f, 0), Bay + FVector3f(0, 0.4f, 0), bStack || bBus ? 0.8f : 0.6f, 17, 28, 0, Running, Load, 200, 1200);
					Add(bStack ? FVector3f(At.X, At.Y, 1) : FVector3f(Front - 0.7f, At.Y * 0.6f, 0.24f), At, 0.16f, 28, 70, 0, Running, Load, 60, 500);
					if (!bBus) Add(FVector3f(High.X - 0.1f, -0.3f, Bay.Z - 0.15f), FVector3f(High.X - 0.1f, 0.3f, Bay.Z - 0.15f), 0.28f, 9, 15, 0, Running, Load, 120, 600);
					AddPlume(At, Way, bStack ? 0.1f : 0.045f, bStack ? 2.5f : 0.9f, 70, 200, 0, 9, Running, Load);
				}
			});

			// Rotorun altındaki dişli kutusu; egzozu yazılmamış pervanenin motoru.
			bool bHub = false;
			Loader.Each(TEXT("blurs"), [&](const FJsonObject& Item)
			{
				const int32 Bone = Loader.Mesh.GetBoneIndex(*SimJson::Text(Item, TEXT("bone")));
				if (Bone == INDEX_NONE) return;
				const FVector3f At(Loader.RestOf(Bone).GetTranslation() / 100);
				const float R = SimJson::Number(Item, TEXT("radius_m"), 1);
				FSimSignal Turning = Loader.Signal(Item);
				Turning.To = bDrone ? 500 : bHelicopter ? 20 : 100;
				if (bHelicopter && R > 3) Add(At - FVector3f(0, 0, 0.75f), At - FVector3f(0, 0, 0.2f), 0.42f, 0, 26, 0, Turning, {}, 150, 900);
				else if (bHelicopter) Add(At, At, 0.24f, 0, 15, 0, Turning, {}, 120, 600);
				else if (bDrone) Add(At - FVector3f(0, 0, 0.02f), At, 0.03f, 0, 22, 0, Turning, {}, 30, 120);
				else if (Known.IsEmpty() && !bHub)
				{
					// İtici pervanede motor önde, çekicide arkadadır.
					const float Side = At.X < (Low.X + High.X) / 2 ? 1 : -1, Size = FMath::Clamp(R * 0.42f, 0.1f, 0.5f);
					Add(At + FVector3f(Side * Size * 0.8f, 0, 0), At + FVector3f(Side * Size * 2.6f, 0, 0), Size, 0, 42, 0, Turning, {}, 60, 500);
					Add(At + FVector3f(Side * Size, 0, -Size * 0.9f), At + FVector3f(Side * Size * 1.6f, 0, -Size * 0.9f), Size * 0.3f, 0, 130, 0, Turning, {}, 20, 120);
					bHub = true;
				}
			});
			if (bDrone) Add(FVector3f(0, 0, High.Z * 0.4f), FVector3f(0, 0, High.Z * 0.4f), 0.07f, 9, 9, 0, {}, {}, 60, 300);
		}

		virtual void Update(const FSimVisualContext& Context) override
		{
			UPoseableMeshComponent& Mesh = Context.Mesh;
			const TArray<FTransform>& Rest = Context.State.RestPose;
			const FTransform Root = Rest.IsEmpty() || Mesh.BoneSpaceTransforms.IsEmpty() ? FTransform::Identity : Rest[0].Inverse() * Mesh.BoneSpaceTransforms[0];
			Body.World = FTransform(FQuat::Identity, FVector::ZeroVector, FVector(100)) * Root * Mesh.GetComponentTransform();
			Body.Travel = FVector3f(Mesh.GetComponentTransform().InverseTransformVectorNoScale(Context.Owner.GetVelocity() - Context.Wind) / 100);
			Context.State.Heat = &Body;
			if (Body.Skin == ESimHeatSkin::Person) return;

			const double Speed = Context.Owner.GetVelocity().Size() / 100, Dt = Context.Flow;
			const auto Read = [&](const char* Name) { const simcore::Readout* const R = Context.State.Current.Find(Name); return R ? R->value : 0.0; };
			const double Brake = FMath::Max3(Read("control.brake"), Read("control.brake_left"), Read("control.brake_right"));
			for (int32 I = 0; I < Parts.Num(); ++I)
			{
				FPart& P = Parts[I];
				double Wanted = 0;
				if (P.bRolling)
				{
					Wanted = P.Full * FMath::Pow(Speed * (P.bLow || IsRolling(Context) ? 1.0 : 0.0), 1.05);
					P.Now += Brake * FMath::Min(Speed, 80.0) * P.Braked * Dt;
				}
				else Wanted = Level(P, Context);
				if (bFirst) P.Now = Wanted;
				else P.Now += (Wanted - P.Now) * (1 - FMath::Exp(-Dt / (Wanted > P.Now ? P.Up : P.Down)));
				Body.Sources[I].Rise = static_cast<float>(P.Now);
			}
			for (int32 I = 0; I < Flows.Num(); ++I)
			{
				FPart& P = Flows[I];
				P.Now = bFirst ? Level(P, Context) : P.Now + (Level(P, Context) - P.Now) * (1 - FMath::Exp(-Dt / 0.8));
				FSimHeatPlume& Out = Body.Plumes[I];
				Out.Rise = static_cast<float>(P.Now);
				const float Afterburn = P.Extra > 0 && P.Second.IsSet() ? static_cast<float>(P.Second.Share(Context.State)) : 0;
				Out.Length = P.Length * (1 + 0.7f * Afterburn);
				// Hareket hâlinde egzoz geriye yatar.
				Out.Way = (P.Way * Out.Speed - Body.Travel).GetSafeNormal(UE_SMALL_NUMBER, P.Way);
			}
			bFirst = false;
		}

	private:
		struct FPart
		{
			float Idle = 0, Full = 0, Extra = 0;  // K: boşta, tam yükte, art yakıcıyla eklenen
			FSimSignal First, Second;              // çalışıyor mu (veya ısı payı), yük (veya alev)
			double Up = 10, Down = 60, Now = 0;    // s, s, K
			bool bRolling = false, bLow = false;
			double Braked = 0;
			FVector3f Way = FVector3f::ZeroVector;
			float Length = 0;
		};
		FSimHeatBody Body;
		TArray<FPart> Parts, Flows;
		TArray<float> Axles;  // önden arkaya, m
		bool bFirst = true;

		static double Level(const FPart& P, const FSimVisualContext& Context)
		{
			const double Running = P.First.IsSet() ? P.First.Share(Context.State) : 1;
			const double Load = P.Second.IsSet() ? P.Second.Share(Context.State) : 0;
			if (P.Extra > 0) return Running > 0.02 ? FMath::Lerp(P.Idle, P.Full, Running) + P.Extra * Load : 0;
			return P.Idle > 0 ? Running * FMath::Lerp(P.Idle, P.Full, Load) : Running * P.Full;
		}

		static bool IsRolling(const FSimVisualContext& Context)
		{
			const simcore::Readout* const Height = Context.State.Current.Find("radar_altitude");
			return !Height || Height->value < 0.5;
		}

		void Add(const FVector3f& From, const FVector3f& To, float Radius, float Idle, float Full, float Extra, const FSimSignal& First, const FSimSignal& Second, double Up, double Down)
		{
			Body.Sources.Add({From, To, Radius, 0});
			FPart& P = Parts.AddDefaulted_GetRef();
			P.Idle = Idle, P.Full = Full, P.Extra = Extra, P.First = First, P.Second = Second, P.Up = Up, P.Down = Down;
		}

		void AddPlume(const FVector3f& Exit, const FVector3f& Way, float Radius, float Length, float Idle, float Full, float Extra, float Speed, const FSimSignal& First, const FSimSignal& Second)
		{
			FSimHeatPlume& Plume = Body.Plumes.AddDefaulted_GetRef();
			Plume.Exit = Exit, Plume.Way = Way, Plume.Radius = Radius, Plume.Length = Length, Plume.Speed = Speed;
			FPart& P = Flows.AddDefaulted_GetRef();
			P.Idle = Idle, P.Full = Full, P.Extra = Extra, P.First = First, P.Second = Second, P.Way = Way, P.Length = Length;
		}

		void AddWheels(const FSimVisualLoader& Loader, bool bGround, bool bTracked)
		{
			TArray<FVector3f> Hubs;
			SimJson::Each(Loader.Rig, TEXT("bones"), [&](const FJsonObject& Item)
			{
				const FString Readout = SimJson::Text(Item, TEXT("readout"));
				if (Readout != TEXT("wheel_distance") && !(Readout.StartsWith(TEXT("wheel.")) && Readout.EndsWith(TEXT(".spin")))) return;
				if (const int32 Bone = Loader.Mesh.GetBoneIndex(*SimJson::Text(Item, TEXT("bone"))); Bone != INDEX_NONE)
					if (const FVector3f At(Loader.RestOf(Bone).GetTranslation() / 100); !Hubs.ContainsByPredicate([&](const FVector3f& H) { return FVector3f::Dist(H, At) < 0.1f; })) Hubs.Add(At);
			});
			Hubs.Sort([](const FVector3f& A, const FVector3f& B) { return A.X > B.X; });
			for (const FVector3f& H : Hubs)
				if (bGround && (Axles.IsEmpty() || Axles.Last() - H.X > 0.3f)) Axles.Add(H.X);
			const auto Roll = [&](const FVector3f& From, const FVector3f& To, float Radius, float PerSpeed, double Braked)
			{
				Add(From, To, Radius, 0, PerSpeed, 0, {}, {}, 90, 500);
				Parts.Last().bRolling = true, Parts.Last().bLow = bGround, Parts.Last().Braked = Braked;
			};
			if (bTracked && Hubs.Num() > 3)
			{
				// Palet baklaları ve yol tekerleklerinin lastiği sürtünmeyle ısınır; en sıcak yer yere değen bölümdür.
				for (const float Side : {-1.f, 1.f})
				{
					float Front = -1e3f, Rear = 1e3f, Y = 0;
					for (const FVector3f& H : Hubs)
						if (H.Y * Side > 0) Front = FMath::Max(Front, H.X), Rear = FMath::Min(Rear, H.X), Y = H.Y;
					if (Front < Rear) continue;
					Roll(FVector3f(Rear, Y, 0.12f), FVector3f(Front, Y, 0.12f), 0.3f, 1.5f, 0.02);
					Roll(FVector3f(Rear, Y, 0.38f), FVector3f(Front, Y, 0.38f), 0.42f, 0.9f, 0.03);
				}
				return;
			}
			for (const FVector3f& H : Hubs)
			{
				const float R = FMath::Clamp(H.Z, 0.12f, 0.75f);
				Roll(H, H, R * 1.05f, bGround ? 0.62f : 0.35f, bGround ? 0.05 : 0.09);
				if (Hubs.Num() <= 10) Roll(H, H, R * 0.42f, bGround ? 0.5f : 0.2f, bGround ? 0.16 : 0.2);  // göbek ve fren
			}
		}
	};
}

TUniquePtr<FSimVisualPart> MakeSimHeat(const FSimVisualLoader& Loader)
{
	return MakeUnique<FSimHeat>(Loader);
}

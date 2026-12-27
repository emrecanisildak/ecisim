// Dönen palet: modelde her bakla bir sonrakinin yerine kayan bir biçim hedefidir. Araç bir bakla boyu ilerleyince hedef başa döner;
// baklalar aynı olduğu için palet kesintisiz akıyor görünür.
#include "Animation/MorphTarget.h"
#include "Components/PoseableMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "SimVisual.h"

namespace
{
	class FSimTracks final : public FSimVisualPart
	{
	public:
		explicit FSimTracks(const FSimVisualLoader& Loader)
		{
			USkinnedAsset* const Asset = Loader.Mesh.GetSkinnedAsset();
			Loader.Each(TEXT("tracks"), [&](const FJsonObject& Item)
			{
				const FString Name = SimJson::Text(Item, TEXT("morph"));
				FTrack T;
				T.Shape = Cast<USkeletalMesh>(Asset) ? Cast<USkeletalMesh>(Asset)->FindMorphTarget(*Name) : nullptr;
				if (!T.Shape) return Loader.Problem(FString::Printf(TEXT("modelde '%s' biçim hedefi yok"), *Name));
				T.Travel = Loader.Signal(Item);
				T.Pitch = SimJson::Number(Item, TEXT("pitch_m"));
				if (T.Pitch <= 0) return Loader.Problem(FString::Printf(TEXT("'%s' için pitch_m gerekli"), *Name));
				Tracks.Add(T);
			});
		}
		bool IsEmpty() const { return Tracks.IsEmpty(); }

		virtual void Update(const FSimVisualContext& Context) override
		{
			UPoseableMeshComponent& Mesh = Context.Mesh;
			Mesh.ActiveMorphTargets.Reset();
			Mesh.MorphTargetWeights.SetNumZeroed(Tracks.Num());
			for (int32 I = 0; I < Tracks.Num(); ++I)
			{
				const FTrack& T = Tracks[I];
				const simcore::Readout* const Before = Context.State.Previous.Find(T.Travel.Name);
				const double Now = T.Travel.Raw(Context.State);
				Mesh.MorphTargetWeights[I] = static_cast<float>(FMath::Frac(FMath::Lerp(Before ? Before->value : Now, Now, Context.Alpha) / T.Pitch));
				Mesh.ActiveMorphTargets.Add(T.Shape, I);
			}
		}

	private:
		struct FTrack
		{
			const UMorphTarget* Shape = nullptr;  // modelle birlikte yaşar
			FSimSignal Travel;                    // m, paletin aldığı yol
			double Pitch = 0;                     // m, bakla boyu
		};
		TArray<FTrack> Tracks;
	};
}

TUniquePtr<FSimVisualPart> MakeSimTracks(const FSimVisualLoader& Loader)
{
	auto Tracks = MakeUnique<FSimTracks>(Loader);
	if (Tracks->IsEmpty()) return nullptr;
	return Tracks;
}

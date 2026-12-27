#include "SimHuman.h"

#include "Animation/AnimSequence.h"
#include "Engine/SkeletalMesh.h"

namespace
{
	/** "Bip01 L Hand" aktarılırken "Bip01-L-Hand" olur; ikisi de "L Hand" sayılır. */
	FName ShortName(const FName& Bone)
	{
		FString Name = Bone.ToString();
		if (Name.StartsWith(TEXT("Bip01"))) Name.RightChopInline(6);
		return FName(Name.Replace(TEXT("_"), TEXT(" ")).Replace(TEXT("-"), TEXT(" ")));
	}
}

TSharedPtr<FSimHumanModel> FSimHumanModel::Get(USkeletalMesh& Mesh)
{
	static TMap<FString, TWeakPtr<FSimHumanModel>> Known;
	TWeakPtr<FSimHumanModel>& Slot = Known.FindOrAdd(Mesh.GetPathName());
	if (TSharedPtr<FSimHumanModel> Found = Slot.Pin()) return Found;

	auto Model = MakeShared<FSimHumanModel>();
	const FReferenceSkeleton& Skeleton = Mesh.GetRefSkeleton();
	Model->Rest = Skeleton.GetRefBonePose();
	for (int32 Bone = 0; Bone < Skeleton.GetNum(); ++Bone)
	{
		Model->Names.Add(ShortName(Skeleton.GetBoneName(Bone)));
		Model->Parents.Add(Skeleton.GetParentIndex(Bone));
	}
	Model->Prefix = Mesh.GetPackage()->GetName() + TEXT("Armature_");
	Slot = Model;
	return Model;
}

const FSimHumanClip* FSimHumanModel::Clip(const FString& Name)
{
	if (const TUniquePtr<FSimHumanClip>* Found = Clips.Find(Name)) return (*Found)->Frames ? Found->Get() : nullptr;
	FSimHumanClip& Clip = *Clips.Add(Name, MakeUnique<FSimHumanClip>());
	const bool bOwn = !Name.StartsWith(TEXT("/"));
	const auto* Sequence = LoadObject<UAnimSequence>(nullptr, *(bOwn ? Prefix + Name : Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Sequence) return nullptr;

	Clip.Seconds = Sequence->GetPlayLength();
	Clip.Frames = FMath::Max(2, FMath::RoundToInt32(Clip.Seconds * 30) + 1);
	const FReferenceSkeleton& Source = Sequence->GetSkeleton()->GetReferenceSkeleton();
	const int32 Count = Rest.Num(), Pelvis = Bone(TEXT("Pelvis")), Foot = Bone(TEXT("L Foot"));
	Clip.Samples.Init(FTransform::Identity, Clip.Frames * Count);
	TArray<int32> From;
	for (const FName Wanted : Names)
	{
		int32 Found = INDEX_NONE;
		for (int32 I = 0; I < Source.GetNum() && Found == INDEX_NONE; ++I)
			if (ShortName(Source.GetBoneName(I)) == Wanted) Found = I;
		From.Add(Found);
	}
	double Best = -UE_MAX_FLT;
	FSimHumanPose Pose(*this);
	for (int32 Frame = 0; Frame < Clip.Frames; ++Frame)
	{
		const FAnimExtractContext At(Clip.Seconds * Frame / (Clip.Frames - 1));
		for (int32 I = 0; I < Count; ++I)
		{
			FTransform Sample = Rest[I];
			if (From[I] != INDEX_NONE) Sequence->GetBoneTransform(Sample, FSkeletonPoseBoneIndex(From[I]), At, false);
			// Başka boydaki kişinin klibinden yalnızca açılar alınır; kemik boyları modelin kendisinindir.
			if (!bOwn && I != Pelvis) Sample.SetTranslation(Rest[I].GetTranslation());
			Clip.Samples[Frame * Count + I] = Pose.Bones[I] = Sample;
		}
		if (Foot == INDEX_NONE || Pelvis == INDEX_NONE) continue;
		const double Forward = Pose.InModel(Foot).GetTranslation().Y - Pose.InModel(Pelvis).GetTranslation().Y;
		if (Forward > Best) { Best = Forward; Clip.LeftForward = static_cast<double>(Frame) / (Clip.Frames - 1); }
	}
	return &Clip;
}

void FSimHumanPose::Set(const FSimHumanClip& Clip, double Phase)
{
	const int32 Count = Bones.Num();
	const double At = FMath::Frac(Phase) * (Clip.Frames - 1);
	const int32 First = FMath::Clamp(FMath::FloorToInt32(At), 0, Clip.Frames - 2);
	for (int32 I = 0; I < Count; ++I) Bones[I].Blend(Clip.Samples[First * Count + I], Clip.Samples[(First + 1) * Count + I], static_cast<float>(At - First));
}

void FSimHumanPose::Blend(const FSimHumanPose& Other, double Weight, const TArray<bool>* Only)
{
	if (Weight <= 0.001) return;
	const float W = static_cast<float>(FMath::Min(Weight, 1.0));
	for (int32 I = 0; I < Bones.Num(); ++I)
		if (!Only || (*Only)[I]) Bones[I].BlendWith(Other.Bones[I], W);
}

FTransform FSimHumanPose::InModel(int32 Bone) const
{
	FTransform Out = Bones[Bone];
	for (int32 Up = Model->Parents[Bone]; Up != INDEX_NONE; Up = Model->Parents[Up]) Out *= Bones[Up];
	return Out;
}

void FSimHumanPose::SetRotationInModel(int32 Bone, const FQuat& Rotation)
{
	const int32 Up = Model->Parents[Bone];
	Bones[Bone].SetRotation(((Up == INDEX_NONE ? FQuat::Identity : InModel(Up).GetRotation().Inverse()) * Rotation).GetNormalized());
}

void FSimHumanPose::Turn(int32 Bone, const FQuat& Rotation)
{
	if (Bone != INDEX_NONE) SetRotationInModel(Bone, Rotation * InModel(Bone).GetRotation());
}

void FSimHumanPose::Reach(int32 Upper, int32 Lower, int32 End, const FVector& Target, const FVector& Pole)
{
	if (Upper == INDEX_NONE || Lower == INDEX_NONE || End == INDEX_NONE) return;
	const FQuat Kept = InModel(End).GetRotation();
	const FVector S = InModel(Upper).GetTranslation(), E = InModel(Lower).GetTranslation(), H = InModel(End).GetTranslation();
	const double A = FVector::Dist(S, E), B = FVector::Dist(E, H);
	const FVector Way = (Target - S).GetSafeNormal();
	const double D = FMath::Clamp(FVector::Dist(S, Target), FMath::Abs(A - B) + 0.5, A + B - 0.5);
	const FVector Side = (Pole - Way * (Pole | Way)).GetSafeNormal();
	const double Cos = FMath::Clamp((A * A + D * D - B * B) / (2 * A * D), -1.0, 1.0);
	const FVector Bend = S + Way * (A * Cos) + Side * (A * FMath::Sqrt(1 - Cos * Cos));
	Turn(Upper, FQuat::FindBetweenVectors(E - S, Bend - S));
	const FVector Joint = InModel(Lower).GetTranslation();
	Turn(Lower, FQuat::FindBetweenVectors(InModel(End).GetTranslation() - Joint, S + Way * D - Joint));
	SetRotationInModel(End, Kept);
}

// İnsan iskeletinin duruşu: hazır klipler karıştırılır, sonra kemikler hedefe göre çevrilir (bakış, eğilme, elin kumandaya uzanması).
// Kişiler (SimPeople.cpp) ve araçtaki mürettebat (SimCrew.cpp) bunu kullanır.
#pragma once

#include "CoreMinimal.h"

class UAnimSequence;
class USkeletalMesh;

/** Bir klibin bütün kareleri. Klip başka bir kişinin dosyasından gelebilir: iskeletler aynı, boylar farklıdır. */
struct FSimHumanClip
{
	int32 Frames = 0;
	double Seconds = 0;
	double LeftForward = 0;       // sol ayağın en önde olduğu an, 0-1; yürüyüşler buna göre eşlenir
	TArray<FTransform> Samples;   // [kare * kemik sayısı + kemik], üst kemiğe göre
};

/** Bir modelin iskeleti ve klipleri. Aynı modeli kullanan kişiler paylaşır. */
class FSimHumanModel
{
public:
	static TSharedPtr<FSimHumanModel> Get(USkeletalMesh& Mesh);
	/** Adı "/" ile başlamıyorsa klip bu modelindir. Yoksa nullptr. */
	const FSimHumanClip* Clip(const FString& Name);
	int32 Bone(const TCHAR* Name) const { return Names.IndexOfByKey(FName(Name)); }  // "Bip01 " öneki yazılmaz

	TArray<int32> Parents;
	TArray<FTransform> Rest;

private:
	TArray<FName> Names;
	FString Prefix;
	TMap<FString, TUniquePtr<FSimHumanClip>> Clips;  // adresleri değişmez, kişiler işaretçi tutar
};

/** Üst kemiğe göre yazılmış bir duruş. Model ekseninde kişi +Y'ye bakar, solu +X, yukarısı +Z'dir (santimetre). */
class FSimHumanPose
{
public:
	explicit FSimHumanPose(const FSimHumanModel& InModel) : Model(&InModel), Bones(InModel.Rest) {}

	void Set(const FSimHumanClip& Clip, double Phase);                      // evre 0-1, başa sarar
	void Blend(const FSimHumanPose& Other, double Weight, const TArray<bool>* Only = nullptr);
	FTransform InModel(int32 Bone) const;
	/** Kemiği ve altındakileri kendi yerinde, model ekseninde çevirir. */
	void Turn(int32 Bone, const FQuat& Rotation);
	void SetRotationInModel(int32 Bone, const FQuat& Rotation);
	/** Kol veya bacak: uç kemik hedefe değer, dirsek veya diz Pole yönüne bakar. Ucun yönü korunur. */
	void Reach(int32 Upper, int32 Lower, int32 End, const FVector& Target, const FVector& Pole);

	const FSimHumanModel* Model;
	TArray<FTransform> Bones;
};

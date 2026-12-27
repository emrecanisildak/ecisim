// Çekirdeğin başlıkları yalnızca buradan alınır. Eksen ve birim çevrimi de yalnızca burada yapılır (Design.md 3.6):
// çekirdek x ileri, y sol, z yukarı, metre; Unreal x ileri, y sağ, z yukarı, santimetre.
#pragma once

#include "CoreMinimal.h"
#include "SimEntity.h"

THIRD_PARTY_INCLUDES_START
#pragma push_macro("check")
#undef check
#include "simcore/entity.h"
#include "simcore/helicopter_pilot.h"
#include "simcore/pilot_api.h"
#include "simcore/world.h"
#pragma pop_macro("check")
THIRD_PARTY_INCLUDES_END

namespace SimBridge
{
	inline FVector ToUnreal(const simcore::Vec3& V) { return FVector(V.x, -V.y, V.z) * 100.0; }
	inline simcore::Vec3 ToCore(const FVector& V) { return {V.X / 100.0, -V.Y / 100.0, V.Z / 100.0}; }

	// y aynalanınca x ve z eksenleri çevresindeki dönüşlerin yönü tersine döner.
	inline FQuat ToUnreal(const simcore::Quat& Q) { return FQuat(-Q.x, Q.y, -Q.z, Q.w).GetNormalized(); }

	inline FString ToUnreal(const std::string& S) { return FString(UTF8_TO_TCHAR(S.c_str())); }
	inline std::string ToCore(const FString& S) { return std::string(TCHAR_TO_UTF8(*S)); }
	inline FString Reason(const simcore::CommandResult& R) { return ToUnreal(R.reason); }
}

struct FSimWorldState
{
	std::shared_ptr<const simcore::EntityLibrary> Library;
	std::unique_ptr<simcore::World> World;
};

struct FSimEntityState
{
	// Bir kemiği durum paketindeki bir değere bağlar.
	struct FDriver
	{
		int32 Bone = INDEX_NONE;
		FString BoneName, ReadoutName;
		std::string Readout;
		bool bRotate = true;
		FVector Axis = FVector::ZAxisVector;  // dönmede kemiğin kendi ekseni, kaymada üst kemiğin ekseni
		double Scale = 1, Bias = 0;
		double From = 0, To = 0;              // farklıysa değer önce bu aralıkta 0-1'e çevrilir
		double Previous = 0, Current = 0;
	};

	// Modelin hazır klibini durum paketindeki bir değere göre belli bir anda durdurur (iniş takımı, amortisör, egzoz).
	struct FClip
	{
		std::string Readout;
		double From = 0, To = 1;             // klibin başına ve sonuna denk gelen değerler
		TArray<int32> Bones;
		TArray<TArray<FTransform>> Samples;  // [kemik][an], üst kemiğe göre
		double Previous = 0, Current = 0;    // 0-1
	};
	// Yalnızca değer From'u geçince görünen parça; To'ya doğru uzar (art yakıcı alevi).
	struct FAttachment
	{
		std::string Readout;
		double From = 0, To = 1;
		UStaticMeshComponent* Mesh = nullptr;  // sahibi aktör
	};

	simcore::EntityId Id = 0;
	simcore::StartState Start;
	simcore::StatePacket Previous, Current;
	TArray<FDriver> Drivers;
	TArray<FTransform> RestPose;                 // üst kemiğe göre
	TArray<FClip> Clips;
	TArray<FAttachment> Attachments;
	TMap<FString, TArray<int32>> MountBones;      // takma noktası -> yalnızca o doluyken görünen kemikler
	TMap<FString, TArray<int32>> MountMaterials;  // takma noktası -> yalnızca o doluyken görünen malzemeler
	std::unique_ptr<simcore::HelicopterPilot> Pilot;  // ilk manevra istenince kurulur
	FSimWorldState* World = nullptr;

	simcore::Entity& Entity() const { return World->World->Get(Id); }
};

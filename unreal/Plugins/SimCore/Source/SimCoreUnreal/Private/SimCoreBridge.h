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

class FSimVisualPart;

struct FSimEntityState
{
	FSimEntityState();
	~FSimEntityState();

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
		bool bIntegrate = false;              // değer konum değil hızdır (rad/s veya m/s): fan, pervane
		double Rate = 0;                      // o anki hız
		std::string While;                    // boş değilse parça yalnızca bu değer 0 değilken döner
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

	simcore::EntityId Id = 0;
	simcore::StartState Start;
	simcore::StatePacket Previous, Current;
	TArray<FDriver> Drivers;
	TArray<FTransform> RestPose;                 // üst kemiğe göre
	TArray<FClip> Clips;
	// Paketteki ek gövdelerin (römork) modeldeki kemiği. FromBody: gövdenin ekseninden kemiğe, model çizildiği duruştayken.
	struct FExtraBody
	{
		int32 Bone = INDEX_NONE;
		FTransform FromBody;
	};
	TArray<FExtraBody> ExtraBodies;
	TMap<FString, TArray<int32>> MountBones;      // takma noktası -> yalnızca o doluyken görünen kemikler
	TMap<FString, TArray<int32>> MountMaterials;  // takma noktası -> yalnızca o doluyken görünen malzemeler
	TArray<TUniquePtr<FSimVisualPart>> Parts;     // lambalar, göstergeler, efektler (SimVisual.h)
	std::unique_ptr<simcore::HelicopterPilot> Pilot;  // ilk manevra istenince kurulur
	FSimWorldState* World = nullptr;

	simcore::Entity& Entity() const { return World->World->Get(Id); }
};

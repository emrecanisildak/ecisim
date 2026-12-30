// Modeli durum paketiyle canlandıran bölümlerin (lamba, gösterge, efekt, kişi) ortak parçaları.
// Bölümler tür adı bilmez: neyi neye bağlayacaklarını unreal/Data/visuals.json söyler, yalnızca paketteki değerleri okurlar.
#pragma once

#include "SimCoreBridge.h"

class FJsonObject;
class FJsonValue;
class UMaterialInstanceDynamic;
class UPoseableMeshComponent;

namespace SimJson
{
	double Number(const FJsonObject& Object, const TCHAR* Name, double Default = 0);
	bool Flag(const FJsonObject& Object, const TCHAR* Name, bool Default = false);
	FString Text(const FJsonObject& Object, const TCHAR* Name, const TCHAR* Default = TEXT(""));
	FVector Vector(const FJsonObject& Object, const TCHAR* Name, const FVector& Default = FVector::ZeroVector);
	FLinearColor Color(const FJsonObject& Object, const TCHAR* Name, const FLinearColor& Default = FLinearColor::White);
	TArray<FString> Names(const FJsonObject& Object, const TCHAR* Name);
	void Each(const FJsonObject& Object, const TCHAR* Name, TFunctionRef<void(const FJsonObject&)> Do);
}

/** Paketteki bir değer: {"light": ad} veya {"readout": ad, "from": a, "to": b}. from ve to yazılmazsa 0 ve 1'dir. */
struct FSimSignal
{
	std::string Name;
	double From = 0, To = 1;

	bool IsSet() const { return !Name.empty(); }
	double Raw(const FSimEntityState& State, double Default = 0) const;
	double Share(const FSimEntityState& State) const;  // 0-1
};

struct FSimVisualContext
{
	ASimEntity& Owner;
	FSimEntityState& State;
	UPoseableMeshComponent& Mesh;
	double Alpha = 1, Dt = 0;
	double Flow = 0;   // bu karede geçen simülasyon süresi, s: duman ve toz duraklatınca donar, hızlı oynatınca hızlanır
	double Dark = 0;   // 0 gündüz, 1 gece: karanlığa alışmış gözde kısılan ışıklar için
	const FSimSurface& Ground;
	double Wet = 0, Snow = 0;            // zeminin ıslaklığı ve karı, 0-1
	double Damp = 0;                     // havanın nemi, 0-1: yoğuşma için
	FVector Wind = FVector::ZeroVector;  // cm/s, sahnenin ekseninde
};

class FSimVisualPart
{
public:
	virtual ~FSimVisualPart() = default;
	virtual void Pose(const FSimVisualContext& Context, TArray<FTransform>& Bones) {}  // kemikler hesaplanmadan önce; üst kemiğe göre
	virtual void Update(const FSimVisualContext& Context) {}  // kemikler yerine oturduktan sonra, her kare
};

/** visuals.json'daki bir türün bölümlerini kurarken kullanılır. */
struct FSimVisualLoader
{
	ASimEntity& Owner;
	FSimEntityState& State;
	UPoseableMeshComponent& Mesh;
	const FJsonObject& Visual;
	const FJsonObject& Rig;
	TFunctionRef<void(const FString&)> Problem;

	/** Listeyi önce iskeletten (rigs), sonra türden okur. */
	void Each(const TCHAR* Name, TFunctionRef<void(const FJsonObject&)> Do) const;
	FSimSignal Signal(const FJsonObject& Item) const;                // paketinde olmayan değer sorun olarak bildirilir
	int32 MaterialSlot(const FString& Name) const;                   // yoksa bildirilir, INDEX_NONE
	UMaterialInstanceDynamic* DynamicMaterial(int32 Slot) const;     // yuvada zaten varsa o
	/** Takılan sabit parçalarda bu adı taşıyan yuvaların malzemesi (parçalar lambalardan önce kurulur). */
	TArray<UMaterialInstanceDynamic*> PartMaterials(const FString& Name) const;
	UMaterialInterface* Material(const FString& Path) const;         // yoksa bildirilir, nullptr
	void Keep(UObject* Object) const;                                // aktör yaşadıkça silinmez
	/** Kemiğin modelin çizildiği duruştaki yeri, model ekseninde. */
	FTransform RestOf(int32 Bone) const;
	/** Model eksenindeki yere (m) bağlar; "bone" yazılmışsa parça o kemikle birlikte hareket eder. */
	void Place(USceneComponent& Part, const FString& Bone, const FTransform& InModel) const;
};

TUniquePtr<FSimVisualPart> MakeSimLamps(const FSimVisualLoader& Loader);
TUniquePtr<FSimVisualPart> MakeSimDisplays(const FSimVisualLoader& Loader);
TUniquePtr<FSimVisualPart> MakeSimMirrors(const FSimVisualLoader& Loader);
TUniquePtr<FSimVisualPart> MakeSimParts(const FSimVisualLoader& Loader);
TUniquePtr<FSimVisualPart> MakeSimBurners(const FSimVisualLoader& Loader);
TUniquePtr<FSimVisualPart> MakeSimEffects(const FSimVisualLoader& Loader);
TUniquePtr<FSimVisualPart> MakeSimWash(const FSimVisualLoader& Loader);
TUniquePtr<FSimVisualPart> MakeSimVapors(const FSimVisualLoader& Loader);
TUniquePtr<FSimVisualPart> MakeSimBlurs(const FSimVisualLoader& Loader);
TUniquePtr<FSimVisualPart> MakeSimTracks(const FSimVisualLoader& Loader);
TUniquePtr<FSimVisualPart> MakeSimDecoys(const FSimVisualLoader& Loader);
TUniquePtr<FSimVisualPart> MakeSimHeat(const FSimVisualLoader& Loader);
TUniquePtr<FSimVisualPart> MakeSimPerson(const FSimVisualLoader& Loader);
TUniquePtr<FSimVisualPart> MakeSimCrew(const FSimVisualLoader& Loader);

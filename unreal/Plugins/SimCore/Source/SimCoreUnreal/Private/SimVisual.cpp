#include "SimVisual.h"

#include "Components/PoseableMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInstanceDynamic.h"

using namespace SimBridge;

FSimEntityState::FSimEntityState() = default;
FSimEntityState::~FSimEntityState() = default;

double SimJson::Number(const FJsonObject& Object, const TCHAR* Name, double Default)
{
	Object.TryGetNumberField(Name, Default);
	return Default;
}

bool SimJson::Flag(const FJsonObject& Object, const TCHAR* Name, bool Default)
{
	Object.TryGetBoolField(Name, Default);
	return Default;
}

FString SimJson::Text(const FJsonObject& Object, const TCHAR* Name, const TCHAR* Default)
{
	FString Value = Default;
	Object.TryGetStringField(Name, Value);
	return Value;
}

FVector SimJson::Vector(const FJsonObject& Object, const TCHAR* Name, const FVector& Default)
{
	const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
	if (!Object.TryGetArrayField(Name, Values) || Values->Num() != 3) return Default;
	return FVector((*Values)[0]->AsNumber(), (*Values)[1]->AsNumber(), (*Values)[2]->AsNumber());
}

FLinearColor SimJson::Color(const FJsonObject& Object, const TCHAR* Name, const FLinearColor& Default)
{
	return FLinearColor(Vector(Object, Name, FVector(Default.R, Default.G, Default.B)));
}

TArray<FString> SimJson::Names(const FJsonObject& Object, const TCHAR* Name)
{
	TArray<FString> Values;
	Object.TryGetStringArrayField(Name, Values);
	return Values;
}

void SimJson::Each(const FJsonObject& Object, const TCHAR* Name, TFunctionRef<void(const FJsonObject&)> Do)
{
	const TArray<TSharedPtr<FJsonValue>>* Items = nullptr;
	if (Object.TryGetArrayField(Name, Items))
		for (const TSharedPtr<FJsonValue>& Item : *Items) Do(*Item->AsObject());
}

double FSimSignal::Raw(const FSimEntityState& State, double Default) const
{
	const simcore::Readout* Found = State.Current.Find(Name);
	return Found ? Found->value : Default;
}

double FSimSignal::Share(const FSimEntityState& State) const
{
	return FMath::Clamp((Raw(State, From) - From) / (To - From), 0.0, 1.0);
}

void FSimVisualLoader::Each(const TCHAR* Name, TFunctionRef<void(const FJsonObject&)> Do) const
{
	SimJson::Each(Rig, Name, Do);
	SimJson::Each(Visual, Name, Do);
}

FSimSignal FSimVisualLoader::Signal(const FJsonObject& Item) const
{
	const FString Light = SimJson::Text(Item, TEXT("light"));
	const FString Name = Light.IsEmpty() ? SimJson::Text(Item, TEXT("readout")) : TEXT("light.") + Light;
	FSimSignal Signal{ToCore(Name), SimJson::Number(Item, TEXT("from"), 0), SimJson::Number(Item, TEXT("to"), 1)};
	if (!State.Current.Find(Signal.Name)) Problem(FString::Printf(TEXT("durum paketinde '%s' yok"), *Name));
	if (Signal.From == Signal.To) Problem(FString::Printf(TEXT("'%s' için from ve to aynı"), *Name));
	return Signal;
}

int32 FSimVisualLoader::MaterialSlot(const FString& Name) const
{
	const int32 Slot = Mesh.GetSkinnedAsset()->GetMaterials().IndexOfByPredicate([&](const FSkeletalMaterial& M) { return M.MaterialSlotName.ToString() == Name; });
	if (Slot == INDEX_NONE) Problem(FString::Printf(TEXT("modelde '%s' malzemesi yok"), *Name));
	return Slot;
}

UMaterialInstanceDynamic* FSimVisualLoader::DynamicMaterial(int32 Slot) const
{
	if (auto* Existing = Cast<UMaterialInstanceDynamic>(Mesh.GetMaterial(Slot))) return Existing;
	return Mesh.CreateDynamicMaterialInstance(Slot);
}

TArray<UMaterialInstanceDynamic*> FSimVisualLoader::PartMaterials(const FString& Name) const
{
	TArray<UMaterialInstanceDynamic*> Found;
	for (UActorComponent* Component : Owner.GetComponents())
		if (auto* Part = Cast<UStaticMeshComponent>(Component))
			if (const int32 Slot = Part->GetMaterialIndex(FName(*Name)); Slot != INDEX_NONE)
			{
				auto* Existing = Cast<UMaterialInstanceDynamic>(Part->GetMaterial(Slot));
				Found.Add(Existing ? Existing : Part->CreateDynamicMaterialInstance(Slot));
			}
	return Found;
}

UMaterialInterface* FSimVisualLoader::Material(const FString& Path) const
{
	auto* Found = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Found) Problem(FString::Printf(TEXT("'%s' yok; önce `ecisim.ps1 aktar` çalıştırın"), *Path));
	return Found;
}

void FSimVisualLoader::Keep(UObject* Object) const { Owner.Keep(Object); }

FTransform FSimVisualLoader::RestOf(int32 Bone) const
{
	const FReferenceSkeleton& Skeleton = Mesh.GetSkinnedAsset()->GetRefSkeleton();
	FTransform Rest = FTransform::Identity;
	for (; Bone != INDEX_NONE; Bone = Skeleton.GetParentIndex(Bone)) Rest = Rest * State.RestPose[Bone];
	return Rest;
}

void FSimVisualLoader::Place(USceneComponent& Part, const FString& Bone, const FTransform& InModel) const
{
	FTransform Local = InModel;
	if (!Bone.IsEmpty())
	{
		if (Mesh.GetBoneIndex(*Bone) == INDEX_NONE) Problem(FString::Printf(TEXT("modelde '%s' kemiği yok"), *Bone));
		else
		{
			// Modelin çizildiği duruştaki yer korunur, sonra kemikle birlikte oynar.
			Local = InModel * RestOf(Mesh.GetBoneIndex(*Bone)).Inverse();
		}
	}
	Part.SetupAttachment(&Mesh, Bone.IsEmpty() ? NAME_None : FName(*Bone));
	Part.SetRelativeTransform(Local);
	Part.RegisterComponent();
	Keep(&Part);
}

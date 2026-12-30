#include "TRGeo.h"

#include "GameFramework/PlayerController.h"
#include "Camera/CameraComponent.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "UObject/Class.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogTRGeo, Log, All);

namespace
{
	FProperty* Prop(const UStruct* S, const TCHAR* Name) { return S ? S->FindPropertyByName(FName(Name)) : nullptr; }

	bool SetStructValue(const UStruct* Outer, void* Data, const TCHAR* Name, const UScriptStruct* ValueStruct, const void* Value)
	{
		FStructProperty* P = CastField<FStructProperty>(Prop(Outer, Name));
		if (!P || P->Struct != ValueStruct) return false;
		P->Struct->CopyScriptStruct(P->ContainerPtrToValuePtr<void>(Data), Value);
		return true;
	}

	void SetStructNumber(const UStruct* Outer, void* Data, const TCHAR* Name, double Value)
	{
		if (FNumericProperty* N = CastField<FNumericProperty>(Prop(Outer, Name)))
		{
			void* A = N->ContainerPtrToValuePtr<void>(Data);
			if (N->IsFloatingPoint()) N->SetFloatingPointPropertyValue(A, Value);
			else N->SetIntPropertyValue(A, (int64)Value);
		}
	}

	bool SetStructEnumContaining(const UStruct* Outer, void* Data, const TCHAR* Name, const TCHAR* Contains)
	{
		FProperty* P = Prop(Outer, Name);
		UEnum* En = nullptr;
		FNumericProperty* Under = nullptr;
		if (FEnumProperty* EP = CastField<FEnumProperty>(P)) { En = EP->GetEnum(); Under = EP->GetUnderlyingProperty(); }
		else if (FByteProperty* BP = CastField<FByteProperty>(P)) { En = BP->Enum; Under = BP; }
		if (!En || !Under) return false;
		for (int32 i = 0; i < En->NumEnums(); ++i)
		{
			if (En->GetNameStringByIndex(i).Contains(Contains))
			{
				Under->SetIntPropertyValue(P->ContainerPtrToValuePtr<void>(Data), En->GetValueByIndex(i));
				return true;
			}
		}
		return false;
	}

	UObject* GetStructObject(const UStruct* Outer, const void* Data, const TCHAR* Name)
	{
		FObjectPropertyBase* OP = CastField<FObjectPropertyBase>(Prop(Outer, Name));
		return OP ? OP->GetObjectPropertyValue_InContainer(Data) : nullptr;
	}

	void SetStructObject(const UStruct* Outer, void* Data, const TCHAR* Name, UObject* Value)
	{
		if (FObjectPropertyBase* OP = CastField<FObjectPropertyBase>(Prop(Outer, Name))) OP->SetObjectPropertyValue_InContainer(Data, Value);
	}

	/** Sahnedeki ACesiumCameraManager; yoksa ACesiumCameraManager::GetDefaultCameraManager(World). */
	AActor* CesiumCameraManager(UWorld* World)
	{
		if (AActor* M = FTRGeo::FindActorByClassName(World, TEXT("CesiumCameraManager"))) return M;
		UClass* C = FindObject<UClass>(nullptr, TEXT("/Script/CesiumRuntime.CesiumCameraManager"));
		UFunction* F = C ? C->FindFunctionByName(FName(TEXT("GetDefaultCameraManager"))) : nullptr;
		if (!F) return nullptr;
		TArray<uint8> Parms;
		Parms.SetNumZeroed(F->ParmsSize);
		for (TFieldIterator<FProperty> It(F); It; ++It)
		{
			FObjectPropertyBase* OP = CastField<FObjectPropertyBase>(*It);
			if (OP && It->HasAnyPropertyFlags(CPF_Parm) && !It->HasAnyPropertyFlags(CPF_ReturnParm))
				OP->SetObjectPropertyValue_InContainer(Parms.GetData(), World);
		}
		C->GetDefaultObject()->ProcessEvent(F, Parms.GetData());
		for (TFieldIterator<FProperty> It(F); It; ++It)
		{
			if (!It->HasAnyPropertyFlags(CPF_ReturnParm)) continue;
			if (FObjectPropertyBase* OP = CastField<FObjectPropertyBase>(*It))
				return Cast<AActor>(OP->GetObjectPropertyValue_InContainer(Parms.GetData()));
		}
		return nullptr;
	}

	bool CallVectorToVector(UObject* Obj, const TCHAR* Function, const FVector& In, FVector& Out)
	{
		UFunction* F = Obj ? Obj->FindFunction(FName(Function)) : nullptr;
		if (!F) return false;
		struct { FVector In; FVector Ret; } Parms{In, FVector::ZeroVector};
		Obj->ProcessEvent(F, &Parms);
		Out = Parms.Ret;
		return true;
	}
}

AActor* FTRGeo::FindActorByClassName(UWorld* World, const TCHAR* ClassName)
{
	if (!World) return nullptr;
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		for (UClass* C = It->GetClass(); C; C = C->GetSuperClass())
		{
			if (C->GetName() == ClassName) return *It;
		}
	}
	return nullptr;
}

bool FTRGeo::IsTileset(const AActor* A)
{
	for (UClass* C = A ? A->GetClass() : nullptr; C; C = C->GetSuperClass())
	{
		if (C->GetName() == TEXT("Cesium3DTileset")) return true;
	}
	return false;
}

void FTRGeo::GetTilesets(UWorld* World, TArray<AActor*>& Out)
{
	if (!World) return;
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		if (IsTileset(*It)) Out.Add(*It);
	}
}

FString FTRGeo::LayerOf(const AActor* Tileset)
{
	if (!Tileset) return FString();
	if (const FStrProperty* P = CastField<FStrProperty>(Tileset->GetClass()->FindPropertyByName(TEXT("Url"))))
	{
		FString Url = P->GetPropertyValue_InContainer(Tileset);
		int32 Q = INDEX_NONE;
		if (Url.FindChar(TEXT('?'), Q)) Url.LeftInline(Q);
		TArray<FString> Parts;
		Url.ParseIntoArray(Parts, TEXT("/"));
		if (Parts.Num() >= 2 && Parts.Last().EndsWith(TEXT(".json")))
		{
			FString Layer = Parts[Parts.Num() - 2].ToLower();
			Layer.RemoveFromEnd(TEXT("_opt"));            // optimize veri seti ayni katmandir
			return Layer;
		}
	}
	return Tileset->GetName().ToLower();
}

FVector FTRGeo::ToUnreal(AActor* Geo, double Lon, double Lat, double Alt)
{
	FVector Out = FVector::ZeroVector;
	CallVectorToVector(Geo, TEXT("TransformLongitudeLatitudeHeightPositionToUnreal"), FVector(Lon, Lat, Alt), Out);
	return Out;
}

FVector FTRGeo::ToLonLatAlt(AActor* Geo, const FVector& Unreal)
{
	FVector Out = FVector::ZeroVector;
	CallVectorToVector(Geo, TEXT("TransformUnrealPositionToLongitudeLatitudeHeight"), Unreal, Out);
	return Out;
}

FMatrix FTRGeo::EsuToUnreal(AActor* Geo, const FVector& Unreal)
{
	UFunction* F = Geo ? Geo->FindFunction(FName(TEXT("ComputeEastSouthUpToUnrealTransformation"))) : nullptr;
	if (!F) return FMatrix::Identity;
	struct { FVector In; FMatrix Ret; } Parms{Unreal, FMatrix::Identity};
	Geo->ProcessEvent(F, &Parms);
	return Parms.Ret;
}

void FTRGeo::SetOrigin(AActor* Geo, double Lon, double Lat, double Alt)
{
	UFunction* F = Geo ? Geo->FindFunction(FName(TEXT("SetOriginLongitudeLatitudeHeight"))) : nullptr;
	if (!F) return;
	struct { FVector In; } Parms{FVector(Lon, Lat, Alt)};
	Geo->ProcessEvent(F, &Parms);
}

bool FTRGeo::SetNumber(UObject* Obj, const TCHAR* Name, double Value)
{
	FNumericProperty* N = Obj ? CastField<FNumericProperty>(Obj->GetClass()->FindPropertyByName(FName(Name))) : nullptr;
	if (!N) return false;
	void* Addr = N->ContainerPtrToValuePtr<void>(Obj);
	if (N->IsFloatingPoint()) N->SetFloatingPointPropertyValue(Addr, Value);
	else N->SetIntPropertyValue(Addr, (int64)FMath::RoundToDouble(Value));
	return true;
}

double FTRGeo::GetNumber(UObject* Obj, const TCHAR* Name, double Default)
{
	FNumericProperty* N = Obj ? CastField<FNumericProperty>(Obj->GetClass()->FindPropertyByName(FName(Name))) : nullptr;
	if (!N) return Default;
	const void* Addr = N->ContainerPtrToValuePtr<void>(Obj);
	return N->IsFloatingPoint() ? N->GetFloatingPointPropertyValue(Addr) : (double)N->GetSignedIntPropertyValue(Addr);
}

UObject* FTRGeo::GetObjectRef(UObject* Obj, const TCHAR* Name)
{
	const FObjectPropertyBase* P = Obj ? FindFProperty<FObjectPropertyBase>(Obj->GetClass(), Name) : nullptr;
	return P ? P->GetObjectPropertyValue_InContainer(Obj) : nullptr;
}

bool FTRGeo::SetBool(UObject* Obj, const TCHAR* Name, bool Value)
{
	FBoolProperty* B = Obj ? CastField<FBoolProperty>(Obj->GetClass()->FindPropertyByName(FName(Name))) : nullptr;
	if (!B) return false;
	B->SetPropertyValue_InContainer(Obj, Value);
	return true;
}

bool FTRGeo::CallNoArgs(UObject* Obj, const TCHAR* Function)
{
	UFunction* F = Obj ? Obj->FindFunction(FName(Function)) : nullptr;
	if (!F || F->ParmsSize > 0) return false;
	Obj->ProcessEvent(F, nullptr);
	return true;
}

bool FTRGeo::SyncCesiumCamera(UWorld* World, UCameraComponent* Camera, const FVector2D& ViewportSize, bool bAdd)
{
	AActor* Mgr = (World && Camera) ? CesiumCameraManager(World) : nullptr;
	FArrayProperty* AP = Mgr ? CastField<FArrayProperty>(Mgr->GetClass()->FindPropertyByName(FName(TEXT("AdditionalCameras")))) : nullptr;
	FStructProperty* SP = AP ? CastField<FStructProperty>(AP->Inner) : nullptr;
	if (!SP) return false;
	FScriptArrayHelper Arr(AP, AP->ContainerPtrToValuePtr<void>(Mgr));
	int32 Found = INDEX_NONE;
	for (int32 i = 0; i < Arr.Num(); ++i)
	{
		if (GetStructObject(SP->Struct, Arr.GetRawPtr(i), TEXT("CameraComponent")) == Camera) { Found = i; break; }
	}
	if (!bAdd)
	{
		if (Found != INDEX_NONE) Arr.RemoveValues(Found, 1);
		return true;
	}
	if (Found == INDEX_NONE) Found = Arr.AddValue();
	uint8* E = Arr.GetRawPtr(Found);
	SetStructObject(SP->Struct, E, TEXT("CameraComponent"), Camera);
	SetStructEnumContaining(SP->Struct, E, TEXT("ParameterSource"), TEXT("Component"));
	SetStructValue(SP->Struct, E, TEXT("ViewportSize"), TBaseStructure<FVector2D>::Get(), &ViewportSize);
	const FVector Loc = Camera->GetComponentLocation();
	const FRotator Rot = Camera->GetComponentRotation();
	SetStructValue(SP->Struct, E, TEXT("Location"), TBaseStructure<FVector>::Get(), &Loc);
	SetStructValue(SP->Struct, E, TEXT("Rotation"), TBaseStructure<FRotator>::Get(), &Rot);
	SetStructNumber(SP->Struct, E, TEXT("FieldOfViewDegrees"), Camera->FieldOfView);
	return true;
}

bool FTRGeo::ClearCesiumRequestCache()
{
	UClass* Cls = FindObject<UClass>(nullptr, TEXT("/Script/CesiumRuntime.CesiumRuntimeSettings"));
	UFunction* F = Cls ? Cls->FindFunctionByName(TEXT("ClearRequestCache")) : nullptr;
	if (!F || F->ParmsSize > 0) return false;
	const double T0 = FPlatformTime::Seconds();
	Cls->GetDefaultObject()->ProcessEvent(F, nullptr);
	UE_LOG(LogTRGeo, Log, TEXT("Cesium istek onbellegi bosaltildi (%.2f s)"), FPlatformTime::Seconds() - T0);
	return true;
}

static TOptional<TPair<FVector, FRotator>> GFocus;

void FTRGeo::SetFocus(const FVector& Location, const FRotator& Rotation) { GFocus.Emplace(Location, Rotation); }
void FTRGeo::ClearFocus() { GFocus.Reset(); }
bool FTRGeo::HasFocus() { return GFocus.IsSet(); }

void FTRGeo::GetView(const APlayerController& Player, FVector& Location, FRotator& Rotation)
{
	if (GFocus) Location = GFocus->Key, Rotation = GFocus->Value;
	else Player.GetPlayerViewPoint(Location, Rotation);
}

FVector FTRGeo::GetViewLocation(const APlayerController& Player)
{
	FVector Location;
	FRotator Rotation;
	GetView(Player, Location, Rotation);
	return Location;
}

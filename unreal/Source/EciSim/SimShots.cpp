#include "SimShots.h"

#include "Dom/JsonObject.h"
#include "InputCoreTypes.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	FVector ReadPoint(const FJsonObject& Object, const TCHAR* Name)
	{
		const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
		if (!Object.TryGetArrayField(Name, Values) || Values->Num() != 3) return FVector::ZeroVector;
		return FVector((*Values)[0]->AsNumber(), (*Values)[1]->AsNumber(), (*Values)[2]->AsNumber());
	}
}

TArray<FSimShot> FSimShot::FromCommandLine(const TCHAR* Args)
{
	TArray<FSimShot> Shots;
	FString List;
	if (!FParse::Value(Args, TEXT("SimCekimler="), List))
	{
		FSimShot Shot;
		if (!FParse::Value(Args, TEXT("SimResim="), Shot.File)) return Shots;
		FParse::Value(Args, TEXT("SimResimAn="), Shot.Time);
		FParse::Value(Args, TEXT("SimKamera="), Shot.Camera);
		FParse::Value(Args, TEXT("SimArac="), Shot.Type);
		FParse::Value(Args, TEXT("SimDonanim="), Shot.Fit);
		Shot.bAir = FParse::Param(Args, TEXT("SimHava"));
		Shots.Add(MoveTemp(Shot));
		return Shots;
	}

	FString Text;
	TArray<TSharedPtr<FJsonValue>> Items;
	if (!FFileHelper::LoadFileToString(Text, *List) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Items))
	{
		UE_LOG(LogTemp, Error, TEXT("çekim listesi okunamadı: %s"), *List);
		return Shots;
	}
	for (const TSharedPtr<FJsonValue>& Value : Items)
	{
		const FJsonObject& Item = *Value->AsObject();
		FSimShot& Shot = Shots.AddDefaulted_GetRef();
		Shot.File = Item.GetStringField(TEXT("dosya"));
		Item.TryGetStringField(TEXT("arac"), Shot.Type);
		Item.TryGetStringField(TEXT("donanim"), Shot.Fit);
		Item.TryGetNumberField(TEXT("kamera"), Shot.Camera);
		Item.TryGetNumberField(TEXT("an"), Shot.Time);
		Item.TryGetNumberField(TEXT("algilayici"), Shot.Sensor);
		Item.TryGetStringField(TEXT("konsol"), Shot.Console);
		if (Item.HasField(TEXT("nokta"))) Shot.Aim = ReadPoint(Item, TEXT("nokta"));
		Item.TryGetNumberField(TEXT("gunes"), Shot.Sun);
		Item.TryGetNumberField(TEXT("aci"), Shot.Fov);
		Item.TryGetNumberField(TEXT("hiz"), Shot.Speed);
		Item.TryGetNumberField(TEXT("yukseklik"), Shot.Height);
		Item.TryGetNumberField(TEXT("olc"), Shot.Measure);
		Item.TryGetBoolField(TEXT("hava"), Shot.bAir);
		Item.TryGetBoolField(TEXT("yazi"), Shot.bHud);
		Shot.Eye = ReadPoint(Item, TEXT("goz"));
		Shot.Target = ReadPoint(Item, TEXT("bakis"));
		TArray<FString> Keys;
		if (Item.TryGetStringArrayField(TEXT("tuslar"), Keys))
			for (const FString& Key : Keys) Shot.Keys.Add(FKey(*Key));
		const TSharedPtr<FJsonObject>* Commands = nullptr;
		if (Item.TryGetObjectField(TEXT("komutlar"), Commands))
			for (const auto& Pair : (*Commands)->Values) Shot.Commands.Emplace(FString(Pair.Key), Pair.Value->AsString());
	}
	return Shots;
}

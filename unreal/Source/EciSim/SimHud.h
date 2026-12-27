#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "SimHud.generated.h"

class AEciSimPlayerController;
class ASimEntity;

/** Sürücünün göstergeleri: yalnızca durum paketindeki değerleri yazar. */
UCLASS()
class ASimHud : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;

private:
	void DrawAircraft(const ASimEntity& Aircraft, const AEciSimPlayerController& Player);
	void DrawHelicopter(const ASimEntity& Helicopter, const AEciSimPlayerController& Player);
	void DrawDrone(const ASimEntity& Drone, const AEciSimPlayerController& Player);
	void DrawPerson(const ASimEntity& Person, const AEciSimPlayerController& Player);
	void DrawList(const AEciSimPlayerController& Player);
	void DrawEquipment(const ASimEntity& Vehicle, double Y);
	void Write(const FString& Text, double X, double Y, int32 Size, const FLinearColor& Color = FLinearColor(0.9f, 0.92f, 0.95f));
};

#pragma once

#include "CoreMinimal.h"

/** Çekimden sonra kare süresini ölçer ve günlüğe yazar. -SimProfil verilirse ardından geçişlerin dökümünü de alır. */
class FSimMeter
{
public:
	/** Her karede çağrılır; Seconds kadar ölçülüp yazılınca true. */
	bool Step(UWorld& World, double Seconds, const FString& Name);

private:
	bool Finish(const FString& Name);

	double From = 0;  // s, gerçek saat
	bool bProfiled = false;
	TArray<float> FrameMs, GameMs, RenderMs, GpuMs, Detail;
};

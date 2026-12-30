// Dünyanın dışından gelen araçlar: akan trafik bunları engel sayar. Listeyi görüntü üretici doldurur.
#pragma once

#include "CoreMinimal.h"

class AActor;

struct AISIM_API FTRActors
{
	static TArray<TWeakObjectPtr<AActor>>& List();
};

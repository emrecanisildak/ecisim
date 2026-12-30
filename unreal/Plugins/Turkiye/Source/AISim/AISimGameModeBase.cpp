#include "AISimGameModeBase.h"

#include "TRFlyPawn.h"

AAISimGameModeBase::AAISimGameModeBase()
{
	DefaultPawnClass = ATRFlyPawn::StaticClass();
}

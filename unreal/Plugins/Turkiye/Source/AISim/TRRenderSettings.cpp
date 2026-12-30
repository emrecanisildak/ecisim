#include "TRRenderSettings.h"

UTRRenderSettings::UTRRenderSettings()
{
	// rooftops/facades fizigi kapali: zemin ortusu isini catiya degil binaya (buildings) carpar ve orayi atlar.
	NoPhysicsLayers = {TEXT("roads"), TEXT("street_furniture"), TEXT("lamplight"), TEXT("facades"), TEXT("rooftops"), TEXT("forest"), TEXT("minarets"), TEXT("chimneys"), TEXT("travertine"), TEXT("power"), TEXT("powerwires"), TEXT("streettrees"), TEXT("barriers"), TEXT("orchards"), TEXT("nightlights")};
	MajorLayers = {TEXT("base"), TEXT("buildings"), TEXT("roads")};
	NightOnlyLayers = {TEXT("nightlights")};
	HighAltitudeHiddenLayers = {TEXT("street_furniture"), TEXT("lamplight"), TEXT("facades"), TEXT("powerwires"), TEXT("barriers")};
}

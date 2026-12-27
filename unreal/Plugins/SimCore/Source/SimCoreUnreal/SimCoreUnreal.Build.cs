using UnrealBuildTool;

public class SimCoreUnreal : ModuleRules
{
	public SimCoreUnreal(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new[] { "Json", "SimCoreLibrary" });

		// Çekirdek hataları istisna ile bildirir; hepsi bu modülde yakalanır, dışarı çıkmaz.
		bEnableExceptions = true;
	}
}

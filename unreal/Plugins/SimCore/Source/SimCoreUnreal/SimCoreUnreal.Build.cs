using UnrealBuildTool;

public class SimCoreUnreal : ModuleRules
{
	public SimCoreUnreal(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		bUseUnity = false;  // dosyaların kendi içindeki yardımcılar aynı adı taşır; tek dosyada birleştirilince çakışır
		PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new[] { "Json", "SimCoreLibrary", "RHI", "RenderCore", "Slate", "SlateCore", "SimSensor" });

		// Çekirdek hataları istisna ile bildirir; hepsi bu modülde yakalanır, dışarı çıkmaz.
		bEnableExceptions = true;
	}
}

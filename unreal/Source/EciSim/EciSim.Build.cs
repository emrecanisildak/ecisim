using UnrealBuildTool;

public class EciSim : ModuleRules
{
	public EciSim(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		bUseUnity = false;  // dosyaların kendi içindeki yardımcılar aynı adı taşır; tek dosyada birleştirilince çakışır
		PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "InputCore", "ImageCore", "Json", "RHI", "SlateCore", "SimCoreUnreal", "SimSensor", "AISim", "RenderCore" });
	}
}

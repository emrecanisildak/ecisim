using UnrealBuildTool;

public class EciSim : ModuleRules
{
	public EciSim(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "InputCore", "ImageCore", "Json", "RHI", "SlateCore", "SimCoreUnreal", "AISim", "RenderCore" });
	}
}

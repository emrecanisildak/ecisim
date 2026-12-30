using UnrealBuildTool;

// Gölgeleyiciler motor açılırken derlenir: modül bu yüzden PostConfigInit'te yüklenir.
public class SimSensor : ModuleRules
{
	public SimSensor(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new[] { "Projects", "RenderCore", "Renderer", "RHI" });
	}
}

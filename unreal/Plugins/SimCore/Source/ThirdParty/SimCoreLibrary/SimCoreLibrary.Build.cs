using System.IO;
using UnrealBuildTool;

// CMake ile derlenen bağımsız kitaplık. Derlemeyi SimCore.uplugin içindeki PreBuildSteps başlatır.
public class SimCoreLibrary : ModuleRules
{
	public SimCoreLibrary(ReadOnlyTargetRules Target) : base(Target)
	{
		Type = ModuleType.External;
		string Root = Path.GetFullPath(Path.Combine(PluginDirectory, "..", "..", "..", "sim-core"));
		PublicSystemIncludePaths.Add(Path.Combine(Root, "include"));
		PublicSystemIncludePaths.Add(Path.Combine(Root, "third_party"));
		string Built = Path.Combine(Root, "build", "Release");
		PublicAdditionalLibraries.Add(Path.Combine(Built, "simcore.lib"));
		// Uçakların hareket denklemleri. LGPL olduğu için ayrı DLL'dir ve değiştirilebilir kalır.
		PublicAdditionalLibraries.Add(Path.Combine(Built, "JSBSim.lib"));
		RuntimeDependencies.Add("$(BinaryOutputDir)/JSBSim.dll", Path.Combine(Built, "JSBSim.dll"));
	}
}

using UnrealBuildTool;

// Modülün adı AISim kalır: Turkiye.umap içindeki aktörler sınıflarını /Script/AISim yolundan bulur.
// Cesium'a derleme bağımlılığı yoktur; sınıflarına çalışırken yansımayla erişilir (TRGeo).
public class AISim : ModuleRules
{
	public AISim(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicIncludePaths.Add(ModuleDirectory);
		PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "InputCore", "DeveloperSettings" });
		PrivateDependencyModuleNames.AddRange(new[] { "RenderCore", "RHI", "Json", "ProceduralMeshComponent", "HTTP", "ImageWrapper" });
	}
}

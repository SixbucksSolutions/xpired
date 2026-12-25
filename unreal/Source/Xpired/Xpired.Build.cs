using UnrealBuildTool;

public class Xpired : ModuleRules
{
	public Xpired(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PrivateDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "RHI" });
	}
}

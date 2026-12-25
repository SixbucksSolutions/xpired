// Unreal asks for this form, so this file looks much like one in Epic's template TP_Blank: lines 4 to 24 of
// Templates/TP_Blank/Source/TP_Blank/TP_Blank.Build.cs, in the folder of an installed Unreal Engine 5.9.0.
// We wrote ours ourselves, and thank Epic for the template. NOTICE.md at the top of this repository says
// how to reach us if something in here should go.

using UnrealBuildTool;

public class Xpired : ModuleRules
{
	public Xpired(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PrivateDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "RHI" });
	}
}

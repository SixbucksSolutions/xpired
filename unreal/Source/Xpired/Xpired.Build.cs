// Unreal asks for this form, so this file looks much like one in Epic's template TP_Blank: lines 4 to 24 of
// Templates/TP_Blank/Source/TP_Blank/TP_Blank.Build.cs, in the folder of an installed Unreal Engine 5.9.0.
// We wrote ours ourselves, and thank Epic for the template. NOTICE.md at the top of this repository says
// how to reach us if something in here should go.

using System.IO;
using UnrealBuildTool;

public class Xpired : ModuleRules
{
	public Xpired(ReadOnlyTargetRules Target) : base(Target)
	{
		// Only for our own files. Those of Unreal keep the settings of Epic.
		bWarningsAsErrors = true;

		PrivateDependencyModuleNames.AddRange(
			new[] { "Core", "CoreUObject", "Engine", "InputCore", "Json", "MeshDescription", "PhysicsCore",
				"RHI", "RenderCore", "Slate", "SlateCore", "StaticMeshDescription" });

		// The library with the `SimMediator`. unreal/build.py has built it before. The game loads it by its path,
		// so nothing is linked here. If a file were not listed, the game would only work on this computer.
		string Rust = Path.GetFullPath(Path.Combine(ModuleDirectory, "../../../engine"));
		PrivateIncludePaths.Add(Path.Combine(Rust, "adapter/include"));
		foreach (string File in new[] { "xpired_adapter.dll", "xpired_adapter.pdb" })
		{
			RuntimeDependencies.Add("$(BinaryOutputDir)/" + File, Path.Combine(Rust, "target/release", File));
		}

		// The font, with the license that has to be with it
		string Inter = Path.GetFullPath(Path.Combine(ModuleDirectory, "../../../vendored/typefaces/inter"));
		RuntimeDependencies.Add(
			"$(BinaryOutputDir)/Inter-Medium.ttf", Path.Combine(Inter, "Inter-Medium.ttf"));
		RuntimeDependencies.Add(
			"$(BinaryOutputDir)/Inter-SemiBold.ttf", Path.Combine(Inter, "Inter-SemiBold.ttf"));
		RuntimeDependencies.Add("$(BinaryOutputDir)/Inter-LICENSE.txt", Path.Combine(Inter, "LICENSE.txt"));
	}
}

// Unreal asks for this form, so this file looks much like one in Epic's template TP_Blank: lines 4 to 16 of
// Templates/TP_Blank/Source/TP_BlankEditor.Target.cs, in the folder of an installed Unreal Engine 5.9.0.
// We wrote ours ourselves, and thank Epic for the template. NOTICE.md at the top of this repository says
// how to reach us if something in here should go.

using UnrealBuildTool;

public class XpiredEditorTarget : TargetRules
{
	public XpiredEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Xpired");
	}
}

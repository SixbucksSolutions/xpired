#include "Styles.h"

namespace
{
constexpr EShape Round = EShape::Cylinder;
constexpr EShape Cone = EShape::Cone;
constexpr EShape Ball = EShape::Ball;

/** The kinds have the names that the map generator gives them. test_unreal.py notices when one is missing. */
// NOLINTNEXTLINE(readability-function-size): One line for each kind
const TMap<FString, FStyle>& AllStyles()
{
	static const TMap<FString, FStyle> Styles = {
		// Tiles
		{TEXT("cobbles"), {Colors::Street}},
		{TEXT("creek"), {Colors::Water}},
		{TEXT("crops"), {Colors::Crops}},
		{TEXT("deck"), {Colors::Floor}},
		{TEXT("deep snow"), {Colors::Snow}},
		{TEXT("dirt"), {Colors::Dirt}},
		{TEXT("floor"), {Colors::Floor}},
		{TEXT("ford"), {Colors::Water}},
		{TEXT("grass"), {Colors::Grass}},
		{TEXT("mud"), {Colors::Dirt}},
		{TEXT("pavement"), {Colors::Pavement}},
		{TEXT("roof"), {Colors::Roof}},
		{TEXT("sand"), {Colors::Sand}},
		{TEXT("snow"), {Colors::Snow}},
		{TEXT("stairs"), {Colors::Floor}},
		{TEXT("steep roof"), {Colors::Roof}},
		{TEXT("street"), {Colors::Street}},
		{TEXT("track"), {Colors::Dirt}},
		{TEXT("water"), {Colors::Water}},

		// Walls, and what else stands between two tiles
		{TEXT("berm"), {Colors::Stone}},
		{TEXT("canvas"), {Colors::Wall}},
		{TEXT("fence"), {Colors::Wood}},
		{TEXT("glass wall"), {Colors::Glass, EShape::Box, 0.8f, false, true}},
		{TEXT("half-glass door"), {Colors::Door, EShape::Box, 0.8f, true}},
		{TEXT("hedge"), {Colors::Bush}},
		{TEXT("iron bars"), {Colors::Metal}},
		{TEXT("mud wall"), {Colors::Wall}},
		{TEXT("paper wall"), {Colors::Wall}},
		{TEXT("parapet"), {Colors::Wall}},
		{TEXT("railing"), {Colors::Metal}},
		{TEXT("steel door"), {Colors::Door}},
		{TEXT("stone wall"), {Colors::Stone}},
		{TEXT("trellis"), {Colors::Bush}},
		{TEXT("wall"), {Colors::Wall}},
		{TEXT("window"), {Colors::Glass, EShape::Box, 0.8f, true}},
		{TEXT("wire fence"), {Colors::Metal}},
		{TEXT("wooden door"), {Colors::Door}},
		{TEXT("wooden wall"), {Colors::Wood}},

		// What stands on a tile
		{TEXT("altar"), {Colors::Stone, EShape::Box, 0.7f}},
		{TEXT("bamboo"), {Colors::Bush, Round, 0.7f}},
		{TEXT("barrel"), {Colors::Wood, Round, 0.56f}},
		{TEXT("bed"), {Colors::Wood, EShape::Box, 0.78f}},
		{TEXT("beehive"), {Colors::Wood, EShape::Box, 0.5f}},
		{TEXT("bench"), {Colors::Wood, EShape::Box, 0.5f}},
		{TEXT("bicycle rack"), {Colors::Metal, EShape::Box, 0.5f}},
		{TEXT("boat"), {Colors::Metal, EShape::Box, 0.84f}},
		{TEXT("boiler"), {Colors::Metal, Round, 0.92f}},
		{TEXT("boulder"), {Colors::Stone, Ball, 0.8f}},
		{TEXT("bus"), {Colors::Metal, EShape::Box, 0.98f}},
		{TEXT("bush"), {Colors::Bush, Ball, 0.8f}},
		{TEXT("cactus"), {Colors::Bush, Round, 0.4f}},
		{TEXT("campfire"), {Colors::Wood, Cone, 0.5f}},
		{TEXT("car"), {Colors::Metal, EShape::Box, 0.86f}},
		{TEXT("cart"), {Colors::Wood, EShape::Box, 0.66f}},
		{TEXT("climbing frame"), {Colors::Wood, EShape::Box, 0.7f}},
		{TEXT("container"), {Colors::Metal, EShape::Box, 0.98f}},
		{TEXT("conveyor"), {Colors::Metal, EShape::Box, 0.86f}},
		{TEXT("counter"), {Colors::Wood, EShape::Box, 0.84f}},
		{TEXT("crate"), {Colors::Wood, EShape::Box, 0.92f}},
		{TEXT("dumpster"), {Colors::Metal, EShape::Box, 0.8f}},
		{TEXT("flower bed"), {Colors::Bush, EShape::Box, 0.7f}},
		{TEXT("fountain"), {Colors::Stone, Round, 0.86f}},
		{TEXT("fuel pump"), {Colors::Metal, EShape::Box, 0.6f}},
		{TEXT("generator"), {Colors::Metal, EShape::Box, 0.78f}},
		{TEXT("gravestone"), {Colors::Stone, EShape::Box, 0.46f}},
		{TEXT("hay bale"), {Colors::Wood, EShape::Box, 0.72f}},
		{TEXT("jar"), {Colors::Wood, Round, 0.56f}},
		{TEXT("log"), {Colors::Wood, EShape::Box, 0.56f}},
		{TEXT("machine"), {Colors::Metal, EShape::Box, 0.92f}},
		{TEXT("market stall"), {Colors::Wood, EShape::Box, 0.86f}},
		{TEXT("pallets"), {Colors::Wood, EShape::Box, 0.74f}},
		{TEXT("palm tree"), {Colors::Bush, Cone, 0.88f}},
		{TEXT("pew"), {Colors::Wood, EShape::Box, 0.6f}},
		{TEXT("pillar"), {Colors::Stone, Round, 0.6f}},
		{TEXT("pipes"), {Colors::Metal, EShape::Box, 0.8f}},
		{TEXT("planter"), {Colors::Bush, EShape::Box, 0.76f}},
		{TEXT("radio mast"), {Colors::Metal, Cone, 0.5f}},
		{TEXT("rubble"), {Colors::Stone, Cone, 0.9f}},
		{TEXT("scaffolding"), {Colors::Wood, EShape::Box, 0.8f}},
		{TEXT("scooter"), {Colors::Metal, EShape::Box, 0.46f}},
		{TEXT("shelves"), {Colors::Wood, EShape::Box, 0.92f}},
		{TEXT("shrine"), {Colors::Wood, EShape::Box, 0.84f}},
		{TEXT("silo"), {Colors::Metal, Round, 0.98f}},
		{TEXT("snowdrift"), {Colors::Snow, Ball, 0.9f}},
		{TEXT("snowmobile"), {Colors::Metal, EShape::Box, 0.74f}},
		{TEXT("sofa"), {Colors::Wood, EShape::Box, 0.72f}},
		{TEXT("standing stone"), {Colors::Stone, EShape::Box, 0.7f}},
		{TEXT("statue"), {Colors::Stone, Round, 0.7f}},
		{TEXT("stone lantern"), {Colors::Stone, Round, 0.5f}},
		{TEXT("stove"), {Colors::Metal, EShape::Box, 0.72f}},
		{TEXT("table"), {Colors::Wood, EShape::Box, 0.66f}},
		{TEXT("termite mound"), {Colors::Stone, Cone, 0.86f}},
		{TEXT("tractor"), {Colors::Metal, EShape::Box, 0.94f}},
		{TEXT("tree"), {Colors::Bush, Cone, 0.95f}},
		{TEXT("van"), {Colors::Metal, EShape::Box, 0.94f}},
		{TEXT("water tank"), {Colors::Metal, Round, 0.74f}},
		{TEXT("well"), {Colors::Stone, Round, 0.7f}},
		{TEXT("wood pile"), {Colors::Wood, EShape::Box, 0.72f}},
		{TEXT("wreck"), {Colors::Metal, EShape::Box, 0.94f}},
	};
	return Styles;
}
} // namespace

const FStyle& StyleOf(const FString& Name)
{
	static const FStyle Plain{Colors::Stone};
	const FStyle* Style = AllStyles().Find(Name);
	return Style ? *Style : Plain;
}

FLinearColor Colors::Linear(uint32 Color)
{
	constexpr uint32 Opaque = 0xff000000;
	return FLinearColor::FromSRGBColor(FColor(Opaque | Color));
}

double Colors::Luminance(uint32 Color)
{
	const FLinearColor Parts = Linear(Color);
	return 0.2126 * Parts.R + 0.7152 * Parts.G + 0.0722 * Parts.B;
}

uint32 Colors::WithLuminance(uint32 Color, double Wanted)
{
	FLinearColor Parts = Linear(Color) * static_cast<float>(Wanted / Luminance(Color));
	Parts.A = 0.0f;
	return Parts.ToFColorSRGB().DWColor();
}

uint32 Colors::GroundOutOfView(uint32 Color)
{
	return WithLuminance(Color, Luminance(Color) < 0.1 ? 0.01 : 0.045);
}

uint32 Colors::ThingOutOfView(uint32 Color)
{
	return WithLuminance(Color, 0.15);
}

uint32 Colors::Dead(uint32 Color)
{
	return WithLuminance(Color, FMath::Min(0.15, Luminance(Color) / 3));
}

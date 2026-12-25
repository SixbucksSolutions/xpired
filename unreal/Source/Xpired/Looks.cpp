#include "Looks.h"

namespace
{
constexpr EShape Round = EShape::Cylinder;
constexpr EShape Cone = EShape::Cone;
constexpr EShape Ball = EShape::Sphere;

/** The kinds have the names that the map generator gives them. test_unreal.py notices when one is missing. */
const TMap<FString, FLook>& AllLooks()
{
	static const TMap<FString, FLook> Looks = {
		// Tiles. They are dull, so that whatever stands on them can be seen.
		{TEXT("cobbles"), {0x77736c}},
		{TEXT("creek"), {0x3f7f96}},
		{TEXT("crops"), {0x8c8a45}},
		{TEXT("deck"), {0x7d6448}},
		{TEXT("deep snow"), {0xdfe6ea}},
		{TEXT("dirt"), {0x7a6248}},
		{TEXT("floor"), {0x9a8f80}},
		{TEXT("ford"), {0x5f8f98}},
		{TEXT("grass"), {0x5c7a4a}},
		{TEXT("mud"), {0x4f4032}},
		{TEXT("pavement"), {0x85898c}},
		{TEXT("roof"), {0x6b5f5c}},
		{TEXT("sand"), {0xb8a478}},
		{TEXT("snow"), {0xc3ccd2}},
		{TEXT("stairs"), {0xb09c74}},
		{TEXT("steep roof"), {0x7d4f45}},
		{TEXT("street"), {0x55585c}},
		{TEXT("track"), {0x6b563f}},
		{TEXT("water"), {0x2b5f80}},

		// Walls, and what else stands between two tiles
		{TEXT("berm"), {0x8a7850}},
		{TEXT("canvas"), {0xa9b087}},
		{TEXT("fence"), {0xa07a48}},
		{TEXT("glass wall"), {0xc9f1f7, EShape::Box, 0.8f, false, true}},
		{TEXT("half-glass door"), {0xb5651d, EShape::Box, 0.8f, true}},
		{TEXT("hedge"), {0x4f7f36}},
		{TEXT("iron bars"), {0x8d9aa6}},
		{TEXT("mud wall"), {0xb98a5e}},
		{TEXT("paper wall"), {0xe9dfc3}},
		{TEXT("parapet"), {0xa39a87}},
		{TEXT("railing"), {0x8d9aa6}},
		{TEXT("steel door"), {0x5d7488}},
		{TEXT("stone wall"), {0x9a958a}},
		{TEXT("trellis"), {0x7f9a5a}},
		{TEXT("wall"), {0xd8d3c8}},
		{TEXT("window"), {0xa8d5df, EShape::Box, 0.8f, true}},
		{TEXT("wire fence"), {0xaab7c0}},
		{TEXT("wooden door"), {0xb5651d}},
		{TEXT("wooden wall"), {0xb98d5a}},

		// What stands on a tile
		{TEXT("altar"), {0xb9b2a4, EShape::Box, 0.7f}},
		{TEXT("bamboo"), {0x8fb04f, Round, 0.7f}},
		{TEXT("barrel"), {0xa8603a, Round, 0.56f}},
		{TEXT("bed"), {0xb7c0cf, EShape::Box, 0.78f}},
		{TEXT("beehive"), {0xd9b04a, EShape::Box, 0.5f}},
		{TEXT("bench"), {0x9a7748, EShape::Box, 0.5f}},
		{TEXT("bicycle rack"), {0x9fb1bd, EShape::Box, 0.5f}},
		{TEXT("boat"), {0xc9d6dc, EShape::Box, 0.84f}},
		{TEXT("boiler"), {0x9c7b6b, Round, 0.92f}},
		{TEXT("boulder"), {0x77797c, Ball, 0.8f}},
		{TEXT("bus"), {0xd8a63c, EShape::Box, 0.98f}},
		{TEXT("bush"), {0x4a8a34, Ball, 0.8f}},
		{TEXT("cactus"), {0x5f9a5f, Round, 0.4f}},
		{TEXT("campfire"), {0xe08a3c, Cone, 0.5f}},
		{TEXT("car"), {0x8c2f2a, EShape::Box, 0.86f}},
		{TEXT("cart"), {0x96744a, EShape::Box, 0.66f}},
		{TEXT("climbing frame"), {0xd0793b, EShape::Box, 0.7f}},
		{TEXT("container"), {0xb0562f, EShape::Box, 0.98f}},
		{TEXT("conveyor"), {0x6d7780, EShape::Box, 0.86f}},
		{TEXT("counter"), {0xb08d5c, EShape::Box, 0.84f}},
		{TEXT("crate"), {0xa8783c, EShape::Box, 0.92f}},
		{TEXT("dumpster"), {0x3f7f6a, EShape::Box, 0.8f}},
		{TEXT("flower bed"), {0xc4a03c, EShape::Box, 0.7f}},
		{TEXT("fountain"), {0x7fa9b5, Round, 0.86f}},
		{TEXT("fuel pump"), {0xc05040, EShape::Box, 0.6f}},
		{TEXT("generator"), {0xc2a03a, EShape::Box, 0.78f}},
		{TEXT("gravestone"), {0x9aa0a6, EShape::Box, 0.46f}},
		{TEXT("hay bale"), {0xc79b3e, EShape::Box, 0.72f}},
		{TEXT("jar"), {0xa5684a, Round, 0.56f}},
		{TEXT("log"), {0x7a5a3c, EShape::Box, 0.56f}},
		{TEXT("machine"), {0x7f8c99, EShape::Box, 0.92f}},
		{TEXT("market stall"), {0xc9805a, EShape::Box, 0.86f}},
		{TEXT("pallets"), {0xa98553, EShape::Box, 0.74f}},
		{TEXT("palm tree"), {0x5aa05a, Cone, 0.88f}},
		{TEXT("pew"), {0x8a5f3b, EShape::Box, 0.6f}},
		{TEXT("pillar"), {0xcfc8ba, Round, 0.6f}},
		{TEXT("pipes"), {0x8fa0a8, EShape::Box, 0.8f}},
		{TEXT("planter"), {0x7f9a5a, EShape::Box, 0.76f}},
		{TEXT("radio mast"), {0xc4ccd2, Cone, 0.5f}},
		{TEXT("rubble"), {0x8b857a, Cone, 0.9f}},
		{TEXT("scaffolding"), {0xb7a27a, EShape::Box, 0.8f}},
		{TEXT("scooter"), {0xc2a53c, EShape::Box, 0.46f}},
		{TEXT("shelves"), {0x8f7a66, EShape::Box, 0.92f}},
		{TEXT("shrine"), {0xb0483c, EShape::Box, 0.84f}},
		{TEXT("silo"), {0xb4bcc4, Round, 0.98f}},
		{TEXT("snowdrift"), {0xe8eef2, Ball, 0.9f}},
		{TEXT("snowmobile"), {0xd9823b, EShape::Box, 0.74f}},
		{TEXT("sofa"), {0x7a5a58, EShape::Box, 0.72f}},
		{TEXT("standing stone"), {0x8a8f8c, EShape::Box, 0.7f}},
		{TEXT("statue"), {0xa9b3ad, Round, 0.7f}},
		{TEXT("stone lantern"), {0xa7aba2, Round, 0.5f}},
		{TEXT("stove"), {0xaab2b8, EShape::Box, 0.72f}},
		{TEXT("table"), {0xa07a50, EShape::Box, 0.66f}},
		{TEXT("termite mound"), {0xa8623f, Cone, 0.86f}},
		{TEXT("tractor"), {0xa8443a, EShape::Box, 0.94f}},
		{TEXT("tree"), {0x2f6a3c, Cone, 0.95f}},
		{TEXT("van"), {0xd5d9de, EShape::Box, 0.94f}},
		{TEXT("water tank"), {0x6f98a5, Round, 0.74f}},
		{TEXT("well"), {0x8d9499, Round, 0.7f}},
		{TEXT("wood pile"), {0x80603f, EShape::Box, 0.72f}},
		{TEXT("wreck"), {0x6e5148, EShape::Box, 0.94f}},
	};
	return Looks;
}
}

const FLook& LookOf(const FString& Name)
{
	static const FLook Plain{0xa39a87};
	const FLook* Look = AllLooks().Find(Name);
	return Look ? *Look : Plain;
}

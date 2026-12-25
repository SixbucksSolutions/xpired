#include "BattleHud.h"

#include "BattleController.h"
#include "BattleScene.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Looks.h"

namespace
{
/** How far above somebody's feet their name is, in centimeters. */
constexpr double AboveFeet = 235.0;
constexpr float Margin = 16.0f;

const TCHAR* const Keys[] = {
	TEXT("Click: choose a soldier, walk, shoot, or use a door    Tab: next soldier    Enter: end the turn    Space: skip to the end"),
	TEXT("W A S D: move    Q E: turn    R F: look from higher or lower    Wheel: zoom    Page Up and Down: show more or fewer floors    "
		 "N: new battle    Esc: quit"),
};

FLinearColor InColor(uint32 Color)
{
	return FLinearColor::FromSRGBColor(FColor(0xff000000 | Color));
}
}

float ABattleHud::Write(const FString& Text, const FLinearColor& Color, float X, float Y, bool bIsAbove)
{
	UFont* Font = GEngine->GetMediumFont();
	float Width = 0.0f;
	float Height = 0.0f;
	GetTextSize(Text, Width, Height, Font);
	const float Left = bIsAbove ? X - Width / 2 : X;
	if (bIsAbove)
	{
		Y -= Height;
	}
	DrawRect(FLinearColor(0.0f, 0.0f, 0.0f, 0.6f), Left - 4.0f, Y - 1.0f, Width + 8.0f, Height + 2.0f);
	DrawText(Text, Color, Left, Y, Font);
	return Height + 4.0f;
}

void ABattleHud::DrawHUD()
{
	Super::DrawHUD();
	const ABattleController* Player = Cast<ABattleController>(GetOwningPlayerController());
	if (!Player || !Player->BattleScene)
	{
		return;
	}
	for (const TPair<FString, FThing>& Thing : Player->BattleScene->GetThings())
	{
		if (Thing.Value.Label.IsEmpty())
		{
			continue;
		}
		const FVector Point = Project(Thing.Value.Place + FVector(0.0, 0.0, AboveFeet));
		// It is 0 for what is behind the camera.
		if (Point.Z > 0.0)
		{
			const FString& Team = Thing.Value.Team;
			const uint32 Color = Team.IsEmpty() ? Colors::Collapse
				: Team == TEXT("soldiers")		? 0xa9d3ff
												: 0xffa3ea;
			Write(Thing.Value.Label, InColor(Color), Point.X, Point.Y, /* bIsAbove */ true);
		}
	}
	float Y = Margin;
	Y += Write(Player->GetTurn(), InColor(Colors::Chosen), Margin, Y);
	for (const FString& Line : Player->GetLines())
	{
		Y += Write(Line, FLinearColor::White, Margin, Y);
	}
	Y = Canvas->SizeY - Margin - 40.0f;
	for (const TCHAR* Line : Keys)
	{
		Y += Write(Line, FLinearColor(0.7f, 0.7f, 0.7f), Margin, Y);
	}
}

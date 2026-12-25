#include "BattleHud.h"

#include "BattleController.h"
#include "BattleScene.h"
#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Font.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Misc/Paths.h"
#include "Styles.h"

namespace
{
/** How far above somebody's feet their name is, in centimeters. */
constexpr double AboveFeet = 235.0;
/** The size of everything below is for a window that is 1080 pixels high. In a smaller one, texts stay readable. */
constexpr double UsualHeight = 1080.0;
constexpr double SmallestText = 16.0;
constexpr double UsualText = 18.0;
constexpr double Margin = 16.0;
/** Between a text and the edge of its plate */
constexpr double Padding = 5.0;
/** Of the small bars for health, compared with the size of the text */
constexpr double BarWidthPart = 0.5;
constexpr double BarHeightPart = 0.45;
constexpr double BarGapPart = 0.17;
/** Nobody counts more bars than this, so a number takes their place. */
constexpr int32 MostBars = 12;

/** What the keys do. Each stays in one line. */
const TCHAR* const Keys[] = {
	TEXT("Click: choose a soldier, walk, shoot, or use a door"),
	TEXT("Tab: next soldier"),
	TEXT("Enter: end the turn"),
	TEXT("Space: skip to the end"),
	TEXT("W A S D: move"),
	TEXT("Q E: turn"),
	TEXT("R F: look from higher or lower"),
	TEXT("Wheel: zoom"),
	TEXT("Page Up and Down: show more or fewer floors"),
	TEXT("N: new battle"),
	TEXT("Esc: quit"),
};

FLinearColor InColor(uint32 Color)
{
	return FLinearColor::FromSRGBColor(FColor(0xff000000 | Color));
}
}

ABattleHud::ABattleHud()
{
	Inter = CreateDefaultSubobject<UFont>(TEXT("Inter"));
	Inter->FontCacheType = EFontCacheType::Runtime;
	FTypeface& Weights = Inter->GetMutableInternalCompositeFont().DefaultTypeface;
	for (const TCHAR* Weight : {TEXT("Medium"), TEXT("SemiBold")})
	{
		// From a file beside the game, so that it needs no asset
		const FString File = FPaths::ProjectDir() / FString::Printf(TEXT("Binaries/Win64/Inter-%s.ttf"), Weight);
		Weights.AppendFont(
			Weight, FPaths::ConvertRelativePathToFull(File), EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
	}
}

FVector2D ABattleHud::Measure(const FString& Text, const FSlateFontInfo& Font) const
{
	return FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(Text, Font);
}

void ABattleHud::DrawLine(const FString& Line, const FSlateFontInfo& Font, uint32 Color, const FVector2D& Corner)
{
	FCanvasTextItem Item(Corner, FText::FromString(Line), Font, InColor(Color));
	// Without this too, Unreal draws nothing.
	Item.Font = Inter;
	Canvas->DrawItem(Item);
}

TArray<FString> ABattleHud::Wrap(const FString& Text, float Width) const
{
	TArray<FString> Words;
	Text.ParseIntoArray(Words, TEXT(" "));
	TArray<FString> Lines;
	for (const FString& Word : Words)
	{
		const FString Longer = Lines.IsEmpty() ? Word : Lines.Last() + TEXT(" ") + Word;
		if (Lines.IsEmpty() || Measure(Longer, Medium).X > Width)
		{
			Lines.Add(Word);
		}
		else
		{
			Lines.Last() = Longer;
		}
	}
	return Lines;
}

float ABattleHud::Write(const TArray<FString>& Lines, const FSlateFontInfo& Font, uint32 Color, const FVector2D& Corner)
{
	FVector2D Size = FVector2D::ZeroVector;
	for (const FString& Line : Lines)
	{
		const FVector2D Of = Measure(Line, Font);
		Size = FVector2D(FMath::Max(Size.X, Of.X), Size.Y + Of.Y);
	}
	const FVector2D Plate = Size + FVector2D(Padding * 2);
	DrawRect(InColor(Colors::Outline), Corner.X, Corner.Y, Plate.X, Plate.Y);
	Plates.Add(FBox2D(Corner, Corner + Plate));
	FVector2D At = Corner + FVector2D(Padding);
	for (const FString& Line : Lines)
	{
		DrawLine(Line, Font, Color, At);
		At.Y += Measure(Line, Font).Y;
	}
	return Plate.Y;
}

bool ABattleHud::FindRoom(FVector2D& Corner, const FVector2D& Size, bool bIsUp) const
{
	FVector2D At = Corner;
	const auto IsInTheWay = [&](const FBox2D& Other) { return Other.Intersect(FBox2D(At, At + Size)); };
	while (const FBox2D* Other = Plates.FindByPredicate(IsInTheWay))
	{
		At.Y = bIsUp ? Other->Min.Y - Size.Y - 2.0 : Other->Max.Y + 2.0;
	}
	if (At.Y < 0.0 || At.Y + Size.Y > Canvas->SizeY)
	{
		return false;
	}
	Corner = At;
	return true;
}

void ABattleHud::WriteLabel(const FThing& Thing, const FVector2D& Middle)
{
	const int32 Bars = Thing.FullHealth > MostBars ? 0 : Thing.FullHealth;
	const FString Label = Thing.FullHealth > MostBars
		? FString::Printf(TEXT("%s  %d of %d health"), *Thing.Label, Thing.Health, Thing.FullHealth)
		: Thing.Label;
	const FVector2D Text = Measure(Label, SemiBold);
	const double BarWidth = FMath::RoundToDouble(TextSize * BarWidthPart);
	const double BarHeight = FMath::RoundToDouble(TextSize * BarHeightPart);
	const double BarGap = FMath::RoundToDouble(TextSize * BarGapPart);
	const double BarsWidth = Bars * (BarWidth + BarGap) - BarGap;
	const double BarsHeight = Bars ? BarHeight + BarGap : 0.0;
	const FVector2D Size(FMath::Max(Text.X, BarsWidth) + Padding * 2, Text.Y + BarsHeight + Padding * 2);
	FVector2D Corner(Middle.X - Size.X / 2, Middle.Y - Size.Y);
	Corner.X = FMath::Clamp(Corner.X, 0.0, FMath::Max(0.0, Canvas->SizeX - Size.X));
	Corner.Y = FMath::Max(Corner.Y, 0.0);
	if (!FindRoom(Corner, Size, /* bIsUp */ true) && !FindRoom(Corner, Size, /* bIsUp */ false))
	{
		return;
	}
	DrawRect(InColor(Colors::Outline), Corner.X, Corner.Y, Size.X, Size.Y);
	Plates.Add(FBox2D(Corner, Corner + Size));
	const uint32 Color = Thing.Team == TEXT("soldiers") ? Colors::Soldier : Colors::Alien;
	// The red of the aliens is not bright enough for letters.
	DrawLine(Label, SemiBold, Thing.Team.IsEmpty() ? Colors::Warning : Colors::Text, Corner + FVector2D((Size.X - Text.X) / 2, Padding));
	const double Top = Corner.Y + Padding + Text.Y + BarGap;
	for (int32 Point = 0; Point < Bars; Point++)
	{
		const double Left = Corner.X + (Size.X - BarsWidth) / 2 + Point * (BarWidth + BarGap);
		DrawRect(InColor(Color), Left, Top, BarWidth, BarHeight);
		// What is lost is only a frame.
		if (Point >= Thing.Health)
		{
			DrawRect(InColor(Colors::Outline), Left + 1.5, Top + 1.5, BarWidth - 3.0, BarHeight - 3.0);
		}
	}
}

void ABattleHud::DrawHUD()
{
	Super::DrawHUD();
	const ABattleController* Player = Cast<ABattleController>(GetOwningPlayerController());
	if (!Player || !Player->BattleScene)
	{
		return;
	}
	TextSize = FMath::Max(SmallestText, UsualText * Canvas->SizeY / UsualHeight);
	// Slate counts in points, and has 96 pixels for 72 of them.
	const float Points = static_cast<float>(TextSize * 72.0 / 96.0);
	Medium = FSlateFontInfo(Inter, Points, TEXT("Medium"));
	SemiBold = FSlateFontInfo(Inter, Points, TEXT("SemiBold"));
	Plates.Reset();

	const float Width = Canvas->SizeX - (Margin + Padding) * 2;
	FVector2D Corner(Margin, Margin);
	if (!Player->GetTurn().IsEmpty())
	{
		Corner.Y += Write({Player->GetTurn()}, SemiBold, Colors::Text, Corner);
	}
	TArray<FString> Happened;
	for (const FString& Line : Player->GetLines())
	{
		Happened.Append(Wrap(Line, Width));
	}
	if (!Happened.IsEmpty())
	{
		Write(Happened, Medium, Colors::Text, Corner);
	}
	TArray<FString> Help;
	for (const TCHAR* Key : Keys)
	{
		const FString Longer = Help.IsEmpty() ? Key : Help.Last() + TEXT("     ") + Key;
		if (Help.IsEmpty() || Measure(Longer, Medium).X > Width)
		{
			Help.Add(Key);
		}
		else
		{
			Help.Last() = Longer;
		}
	}
	const double Height = Measure(Help[0], Medium).Y * Help.Num() + Padding * 2;
	Write(Help, Medium, Colors::Text, FVector2D(Margin, Canvas->SizeY - Margin - Height));

	// From the lowest one up, so that whoever is in front keeps the place right above their head.
	TArray<TPair<FVector2D, const FThing*>> Labels;
	for (const TPair<FString, FThing>& Thing : Player->BattleScene->GetThings())
	{
		// Z is 0 for what is behind the camera. Whoever is in the window has a name, even if their head is not.
		const FVector Feet = Project(Thing.Value.Place);
		const FVector Point = Project(Thing.Value.Place + FVector(0.0, 0.0, AboveFeet));
		const FBox2D Window(FVector2D::ZeroVector, FVector2D(Canvas->SizeX, Canvas->SizeY));
		const bool bIsInWindow = Feet.Z > 0.0 && Point.Z > 0.0 && (Window.IsInside(FVector2D(Feet)) || Window.IsInside(FVector2D(Point)));
		if (!Thing.Value.Label.IsEmpty() && bIsInWindow)
		{
			Labels.Add({FVector2D(Point), &Thing.Value});
		}
	}
	Labels.Sort([](const auto& One, const auto& Other) { return One.Key.Y > Other.Key.Y; });
	for (const auto& [Point, Thing] : Labels)
	{
		WriteLabel(*Thing, Point);
	}
}

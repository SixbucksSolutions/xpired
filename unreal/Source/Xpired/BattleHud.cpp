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

/** What there is no button for. Each stays in one line. */
const TCHAR* const Help[] = {
	TEXT("Click: choose a soldier, walk, shoot, or use a door"),
	TEXT("W A S D: move"),
	TEXT("Q E: turn"),
	TEXT("Z X: look from higher or lower"),
	TEXT("Wheel: zoom"),
	TEXT("Page Up and Down: show more or fewer floors"),
};

/** What is written on the key itself */
FString NameOf(const FKey& Key)
{
	if (Key == EKeys::Escape)
	{
		return TEXT("Esc");
	}
	return Key == EKeys::SpaceBar ? TEXT("Space") : Key.ToString();
}
} // namespace

ABattleHud::ABattleHud() : Inter(CreateDefaultSubobject<UFont>(TEXT("Inter")))
{
	Inter->FontCacheType = EFontCacheType::Runtime;
	FTypeface& Weights = Inter->GetMutableInternalCompositeFont().DefaultTypeface;
	for (const TCHAR* Weight : {TEXT("Medium"), TEXT("SemiBold")})
	{
		// From a file beside the game, so that it needs no asset
		const FString File =
			FPaths::ProjectDir() / FString::Printf(TEXT("Binaries/Win64/Inter-%s.ttf"), Weight);
		Weights.AppendFont(Weight, FPaths::ConvertRelativePathToFull(File), EFontHinting::Default,
			EFontLoadingPolicy::LazyLoad);
	}
}

FVector2D ABattleHud::Measure(const FString& Text, const FSlateFontInfo& Font)
{
	return FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(Text, Font);
}

void ABattleHud::DrawLine(
	const FString& Line, const FSlateFontInfo& Font, uint32 Color, const FVector2D& Corner)
{
	FCanvasTextItem Item(Corner, FText::FromString(Line), Font, Colors::Linear(Color));
	Canvas->DrawItem(Item);
	Texts.Add(Line);
}

TArray<FString> ABattleHud::Wrap(const FString& Text, const FSlateFontInfo& Font, float Width)
{
	TArray<FString> Words;
	Text.ParseIntoArray(Words, TEXT(" "));
	TArray<FString> Lines;
	for (const FString& Word : Words)
	{
		const FString Longer = Lines.IsEmpty() ? Word : Lines.Last() + TEXT(" ") + Word;
		if (Lines.IsEmpty() || Measure(Longer, Font).X > Width)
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

float ABattleHud::Write(
	const TArray<FString>& Lines, const FSlateFontInfo& Font, uint32 Color, const FVector2D& Corner)
{
	FVector2D Size = FVector2D::ZeroVector;
	for (const FString& Line : Lines)
	{
		const FVector2D Of = Measure(Line, Font);
		Size = FVector2D(FMath::Max(Size.X, Of.X), Size.Y + Of.Y);
	}
	const FVector2D Plate = Size + FVector2D(Padding * 2);
	DrawRect(Colors::Linear(Colors::Outline), Corner.X, Corner.Y, Plate.X, Plate.Y);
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

const FButton* ABattleHud::ButtonAt(const FVector2D& Point) const
{
	for (const auto& [Button, Plate] : Buttons)
	{
		if (Plate.IsInside(Point))
		{
			return Button;
		}
	}
	return nullptr;
}

double ABattleHud::WriteButtons(const ABattleController& Player, double Bottom)
{
	Buttons.Reset();
	const double Height = Measure(TEXT("X"), SemiBold).Y + Padding * 4;
	double Left = Margin;
	for (const FButton& Button : ABattleController::AllButtons())
	{
		if (!Player.IsOffered(Button))
		{
			continue;
		}
		const FString Key = NameOf(Button.Key);
		const FVector2D KeySize = Measure(Key, Medium);
		const double Width = KeySize.X + Measure(Button.Text, SemiBold).X + Padding * 6;
		if (Left + Width > Canvas->SizeX - Margin)
		{
			Left = Margin;
			Bottom -= Height + Padding;
		}
		const FBox2D Plate(FVector2D(Left, Bottom - Height), FVector2D(Left + Width, Bottom));
		// A bright frame, so that nobody takes it for a text that only says something
		DrawRect(Colors::Linear(Colors::Text), Plate.Min.X, Plate.Min.Y, Width, Height);
		DrawRect(
			Colors::Linear(Colors::Outline), Plate.Min.X + 1.5, Plate.Min.Y + 1.5, Width - 3.0, Height - 3.0);
		DrawLine(Key, Medium, Colors::Warning, Plate.Min + FVector2D(Padding * 2));
		DrawLine(
			Button.Text, SemiBold, Colors::Text, Plate.Min + FVector2D(KeySize.X + Padding * 4, Padding * 2));
		Buttons.Add({&Button, Plate});
		Plates.Add(Plate);
		Left += Width + Padding;
	}
	return Bottom - Height - Padding;
}

void ABattleHud::WriteLabel(const FThing& Thing, const FVector2D& Middle)
{
	const int32 Bars = Thing.FullHealth > MostBars ? 0 : Thing.FullHealth;
	const FString Label = Thing.FullHealth > MostBars ? FString::Printf(TEXT("%s  %d of %d health"),
															*Thing.Label, Thing.Health, Thing.FullHealth)
													  : Thing.Label;
	const FVector2D Text = Measure(Label, SemiBold);
	const FVector2D Odds = Thing.Odds.IsEmpty() ? FVector2D::ZeroVector : Measure(Thing.Odds, SemiBold);
	const double BarWidth = FMath::RoundToDouble(TextSize * BarWidthPart);
	const double BarHeight = FMath::RoundToDouble(TextSize * BarHeightPart);
	const double BarGap = FMath::RoundToDouble(TextSize * BarGapPart);
	const double BarsWidth = Bars * (BarWidth + BarGap) - BarGap;
	const double BarsHeight = Bars > 0 ? BarHeight + BarGap : 0.0;
	const FVector2D Size(
		FMath::Max3(Text.X, Odds.X, BarsWidth) + Padding * 2, Text.Y + Odds.Y + BarsHeight + Padding * 2);
	FVector2D Corner(Middle.X - Size.X / 2, Middle.Y - Size.Y);
	Corner.X = FMath::Clamp(Corner.X, 0.0, FMath::Max(0.0, Canvas->SizeX - Size.X));
	Corner.Y = FMath::Max(Corner.Y, 0.0);
	if (!FindRoom(Corner, Size, /* bIsUp */ true) && !FindRoom(Corner, Size, /* bIsUp */ false))
	{
		return;
	}
	DrawRect(Colors::Linear(Colors::Outline), Corner.X, Corner.Y, Size.X, Size.Y);
	Plates.Add(FBox2D(Corner, Corner + Size));
	const uint32 Color = Thing.Team == TEXT("soldiers") ? Colors::Soldier : Colors::Alien;
	// The red of the aliens is not bright enough for letters.
	DrawLine(Label, SemiBold, Thing.Team.IsEmpty() ? Colors::Warning : Colors::Text,
		Corner + FVector2D((Size.X - Text.X) / 2, Padding));
	if (!Thing.Odds.IsEmpty())
	{
		DrawLine(
			Thing.Odds, SemiBold, Colors::Text, Corner + FVector2D((Size.X - Odds.X) / 2, Padding + Text.Y));
	}
	const double Top = Corner.Y + Padding + Text.Y + Odds.Y + BarGap;
	for (int32 Point = 0; Point < Bars; Point++)
	{
		const double Left = Corner.X + (Size.X - BarsWidth) / 2 + Point * (BarWidth + BarGap);
		DrawRect(Colors::Linear(Color), Left, Top, BarWidth, BarHeight);
		// What is lost is only a frame.
		if (Point >= Thing.Health)
		{
			DrawRect(Colors::Linear(Colors::Outline), Left + 1.5, Top + 1.5, BarWidth - 3.0, BarHeight - 3.0);
		}
	}
}

double ABattleHud::WriteHelp(float Width)
{
	TArray<FString> Lines;
	for (const TCHAR* Key : Help)
	{
		const FString Longer = Lines.IsEmpty() ? Key : Lines.Last() + TEXT("     ") + Key;
		if (Lines.IsEmpty() || Measure(Longer, Medium).X > Width)
		{
			Lines.Add(Key);
		}
		else
		{
			Lines.Last() = Longer;
		}
	}
	const double Height = Measure(Lines[0], Medium).Y * Lines.Num() + Padding * 2;
	const double Top = Canvas->SizeY - Margin - Height;
	Write(Lines, Medium, Colors::Text, FVector2D(Margin, Top));
	return Top;
}

void ABattleHud::WriteNews(const ABattleController& Player, float Width, double Top, double Bottom)
{
	News = FBox2D(ForceInit);
	if (const FString Said = Player.GetNews(); !Said.IsEmpty())
	{
		// Twice as large as everything else, so that nobody overlooks it
		FSlateFontInfo Large = SemiBold;
		Large.Size *= 2;
		const TArray<FString> Text = Wrap(Said, Large, Width * (Player.IsEnding() ? 0.8 : 0.45));
		FVector2D Size(Padding * 2);
		for (const FString& Line : Text)
		{
			const FVector2D Of = Measure(Line, Large);
			Size = FVector2D(FMath::Max(Size.X, Of.X + Padding * 2), Size.Y + Of.Y);
		}
		// What a question is about is mostly in the middle.
		const FVector2D Where =
			Player.IsEnding()
				? FVector2D((Canvas->SizeX - Size.X) / 2, FMath::Max(Top + Margin, Canvas->SizeY * 0.2))
				: FVector2D(Canvas->SizeX - Margin - Size.X, Bottom - Size.Y);
		Write(Text, Large, Colors::Warning, Where);
		News = Plates.Last();
	}
}

void ABattleHud::WriteLabels(const ABattleScene& Scene)
{
	// From the lowest one up, so that whoever is in front keeps the place right above their head.
	TArray<TPair<FVector2D, const FThing*>> Labels;
	for (const TPair<FString, FThing>& Thing : Scene.GetThings())
	{
		// Z is 0 for what is behind the camera. Whoever is in the window has a name, even if their head is not.
		const FVector Feet = Project(Thing.Value.Place);
		const FVector Point = Project(Thing.Value.Place + FVector(0.0, 0.0, AboveFeet));
		const FBox2D Window(FVector2D::ZeroVector, FVector2D(Canvas->SizeX, Canvas->SizeY));
		const bool bIsInWindow = Feet.Z > 0.0 && Point.Z > 0.0 &&
								 (Window.IsInside(FVector2D(Feet)) || Window.IsInside(FVector2D(Point)));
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
	Texts.Reset();

	const float Width = Canvas->SizeX - (Margin + Padding) * 2;
	FVector2D Corner(Margin, Margin);
	for (const FString& Line : {Player->GetTurn(), Player->GetSupplies()})
	{
		if (!Line.IsEmpty())
		{
			Corner.Y += Write(Wrap(Line, SemiBold, Width), SemiBold, Colors::Text, Corner);
		}
	}
	TArray<FString> Happened;
	for (const FString& Line : Player->GetLines())
	{
		Happened.Append(Wrap(Line, Medium, Width));
	}
	if (!Happened.IsEmpty())
	{
		Corner.Y += Write(Happened, Medium, Colors::Text, Corner);
	}
	const double AboveButtons = WriteButtons(*Player, WriteHelp(Width) - Padding);
	WriteNews(*Player, Width, Corner.Y, AboveButtons);
	WriteLabels(*Player->BattleScene);
}

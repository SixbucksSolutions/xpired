#include "BattleController.h"

#include "Adapter.h"
#include "BattleCamera.h"
#include "BattleScene.h"
#include "Engine/GameInstance.h"
#include "HAL/PlatformMisc.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

namespace
{
/** The person plays this team. */
const TCHAR* const Team = TEXT("soldiers");
const TCHAR* const Start = TEXT("{\"start_random\":{\"players\":{\"soldiers\":\"person\",\"aliens\":\"hunter_bot\"}}}");
/** How long an event stays before the next one comes. One without a text only moves something. */
constexpr double SecondsToRead = 0.9;
constexpr double SecondsToSee = 0.15;
constexpr int32 LinesToKeep = 6;
/** More events than any battle has. The scene has everything that the old ones say, so nobody has to read them. */
constexpr int32 Beyond = 1000000000;

FString InJson(const TSharedRef<FJsonObject>& Object)
{
	FString Text;
	FJsonSerializer::Serialize(Object, TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Text));
	return Text;
}
}

ABattleController::ABattleController()
{
	bShowMouseCursor = true;
}

void ABattleController::SetupInputComponent()
{
	Super::SetupInputComponent();
	const auto Bind = [this](const FKey& Key, void (ABattleController::*Action)())
	{ InputComponent->BindKey(Key, IE_Pressed, this, Action); };
	// The camera looks after its own keys. BattleHud.cpp tells the player about all of them.
	Bind(EKeys::LeftMouseButton, &ABattleController::ClickWithMouse);
	Bind(EKeys::Tab, &ABattleController::ChooseNext);
	Bind(EKeys::Enter, &ABattleController::EndTurn);
	Bind(EKeys::SpaceBar, &ABattleController::ShowRest);
	Bind(EKeys::PageUp, &ABattleController::ShowMoreLevels);
	Bind(EKeys::PageDown, &ABattleController::ShowFewerLevels);
	Bind(EKeys::MouseScrollUp, &ABattleController::ZoomIn);
	Bind(EKeys::MouseScrollDown, &ABattleController::ZoomOut);
	Bind(EKeys::N, &ABattleController::NewBattle);
	Bind(EKeys::Escape, &ABattleController::Quit);
}

void ABattleController::EndPlay(const EEndPlayReason::Type Reason)
{
	if (!Battle.IsEmpty())
	{
		Take(FString::Printf(TEXT("{\"close\":{\"battle_id\":\"%s\"}}"), *Battle));
	}
	Super::EndPlay(Reason);
}

TSharedPtr<FJsonObject> ABattleController::Take(const FString& Request)
{
	const FAnswer Answer = GetGameInstance()->GetSubsystem<UAdapter>()->Ask(Request);
	const TSharedPtr<FJsonObject>* Problem;
	if (Answer.Json->TryGetObjectField(TEXT("problem"), Problem))
	{
		// The Adapter has written the `detail` into the log. It is not for the player.
		Say((*Problem)->GetStringField(TEXT("message")));
		return nullptr;
	}
	const TSharedPtr<FJsonObject>* Good;
	if (!Answer.Json->TryGetObjectField(TEXT("answer"), Good))
	{
		// To close a battle has worked, and there is nothing to say about it.
		return nullptr;
	}
	const TArray<TSharedPtr<FJsonValue>>* Notices;
	if ((*Good)->TryGetArrayField(TEXT("notices"), Notices))
	{
		for (const TSharedPtr<FJsonValue>& Notice : *Notices)
		{
			Say(Notice->AsString());
		}
	}
	return *Good;
}

TSharedPtr<FJsonObject> ABattleController::Ask(const TCHAR* What, const FString& Fields)
{
	return Take(FString::Printf(
		TEXT("{\"%s\":{\"battle_id\":\"%s\",\"team\":\"%s\",%s}}"), What, *Battle, Team, *Fields));
}

void ABattleController::Begin(const FString& Request)
{
	// If a battle is open, this closes it.
	const TSharedPtr<FJsonObject> Begun = Take(Request);
	if (!Begun)
	{
		return;
	}
	Battle = Begun->GetStringField(TEXT("battle_id"));
	Lines.Reset();
	const TSharedPtr<FJsonObject> Update = Ask(TEXT("update"), FString::Printf(TEXT("\"known\":%d"), Beyond));
	if (!Update)
	{
		return;
	}
	Known = Update->GetIntegerField(TEXT("known"));
	// The same number can be somebody else now.
	Choose(FString());
	ShowAt(Known);
	ChooseNext();
}

void ABattleController::ShowAt(int32 At)
{
	Changes.Reset();
	Next = 0;
	const TSharedPtr<FJsonObject> Answer = Ask(TEXT("scene"), FString::Printf(TEXT("\"known\":%d"), At));
	if (!Answer)
	{
		return;
	}
	BattleScene->Show(*Answer->GetObjectField(TEXT("scene")));
	ReadTurn(*Answer);
	Shown = At;
	OnShown();
}

void ABattleController::ShowLater()
{
	if (Shown == Known)
	{
		return;
	}
	if (const TSharedPtr<FJsonObject> Later = Ask(TEXT("changes"), FString::Printf(TEXT("\"known\":%d"), Shown)))
	{
		Changes = Later->GetArrayField(TEXT("changes"));
		Next = 0;
		SecondsToNext = 0.0;
	}
}

void ABattleController::ReadTurn(const FJsonObject& Answer)
{
	Turn.Reset();
	const TSharedPtr<FJsonObject>* Now;
	if (Answer.TryGetObjectField(TEXT("turn"), Now))
	{
		Turn = FString::Printf(TEXT("Turn %d of the %s"), (*Now)->GetIntegerField(TEXT("number")),
			*(*Now)->GetStringField(TEXT("team")));
	}
}

void ABattleController::GiveOrder(const FString& Order)
{
	if (IsBusy() || Battle.IsEmpty())
	{
		return;
	}
	const TSharedPtr<FJsonObject> Answer = Ask(TEXT("order"), TEXT("\"order\":") + Order);
	if (!Answer)
	{
		return;
	}
	Known = Answer->GetIntegerField(TEXT("known"));
	ShowLater();
}

void ABattleController::Tick(float Seconds)
{
	Super::Tick(Seconds);
	SecondsToNext -= Seconds;
	while (IsBusy() && SecondsToNext <= 0.0)
	{
		ShowNext();
	}
}

void ABattleController::ShowNext()
{
	const TSharedPtr<FJsonObject> Change = Changes[Next]->AsObject();
	Next++;
	Shown++;
	BattleScene->Change(*Change);
	ShowFloor();
	ReadTurn(*Change);
	FString Text;
	if (Change->TryGetStringField(TEXT("text"), Text))
	{
		Say(Text);
	}
	OnShown();
	SecondsToNext = Text.IsEmpty() ? SecondsToSee : SecondsToRead;
	const FThing* Unit = BattleScene->FindUnit(Chosen);
	if (!IsBusy() && (!Unit || Unit->bIsDead))
	{
		ChooseNext();
	}
}

void ABattleController::ShowRest()
{
	while (IsBusy())
	{
		ShowNext();
	}
}

void ABattleController::Say(const FString& Line)
{
	Lines.Add(Line);
	if (Lines.Num() > LinesToKeep)
	{
		Lines.RemoveAt(0);
	}
}

void ABattleController::Choose(const FString& Unit)
{
	Chosen = Unit;
	BattleScene->Choose(Unit);
	Floor = INDEX_NONE;
	ShowFloor();
}

void ABattleController::ShowFloor()
{
	const FThing* Unit = BattleScene->FindUnit(Chosen);
	if (Unit && !Unit->bIsDead && Unit->Level != Floor)
	{
		Floor = Unit->Level;
		BattleScene->SetHighestLevel(Floor);
	}
}

void ABattleController::ChooseNext()
{
	TArray<int32> Living;
	for (const TPair<FString, FThing>& Thing : BattleScene->GetThings())
	{
		FString Unit;
		if (Thing.Key.Split(TEXT("units "), nullptr, &Unit) && Thing.Value.Team == Team && !Thing.Value.bIsDead)
		{
			Living.Add(FCString::Atoi(*Unit));
		}
	}
	if (Living.IsEmpty())
	{
		return;
	}
	Living.Sort();
	const int32 Now = FCString::Atoi(*Chosen);
	const int32* After = Living.FindByPredicate([Now](int32 Unit) { return Unit > Now; });
	Choose(FString::FromInt(After ? *After : Living[0]));
	BattleCamera->LookAt(BattleScene->FindUnit(Chosen)->Place);
}

FClick ABattleController::Click(const FVector2D& Point)
{
	FClick Result;
	FHitResult Hit;
	if (!GetHitResultAtScreenPosition(Point, ECC_Visibility, /* bTraceComplex */ false, Hit))
	{
		return Result;
	}
	const UPiece* Piece = Cast<UPiece>(Hit.GetComponent());
	if (!Piece)
	{
		return Result;
	}
	// The lists have their names in the plural, and a click wants one thing.
	Result.On = FString::Printf(TEXT("{\"%s\":%s}"), *Piece->List.LeftChop(1), *Piece->Key);
	if (IsBusy())
	{
		return Result;
	}
	const FThing* Unit = Piece->List == TEXT("units") ? BattleScene->FindUnit(Piece->Key) : nullptr;
	if (Unit && Unit->Team == Team)
	{
		Choose(Piece->Key);
		return Result;
	}
	if (Chosen.IsEmpty())
	{
		// Nobody of the team lives.
		return Result;
	}
	const TSharedPtr<FJsonObject> Answer = Ask(TEXT("click"),
		FString::Printf(TEXT("\"unit\":%s,\"on\":%s,\"throwing\":false"), *Chosen, *Result.On));
	const TSharedPtr<FJsonObject>* Order;
	if (Answer && Answer->TryGetObjectField(TEXT("order"), Order))
	{
		Result.Order = InJson(Order->ToSharedRef());
		GiveOrder(Result.Order);
	}
	else if (Answer)
	{
		Say(TEXT("Nothing can be done there."));
	}
	return Result;
}

void ABattleController::ClickWithMouse()
{
	FVector2D Point;
	if (GetMousePosition(Point.X, Point.Y))
	{
		Click(Point);
	}
}

void ABattleController::EndTurn()
{
	GiveOrder(TEXT("{\"type\":\"end_turn\"}"));
}

void ABattleController::NewBattle()
{
	if (!IsBusy())
	{
		Begin(Start);
	}
}

void ABattleController::ShowMoreLevels()
{
	BattleScene->SetHighestLevel(BattleScene->GetHighestLevel() + 1);
}

void ABattleController::ShowFewerLevels()
{
	BattleScene->SetHighestLevel(BattleScene->GetHighestLevel() - 1);
}

void ABattleController::ZoomIn()
{
	BattleCamera->Zoom(0.9);
}

void ABattleController::ZoomOut()
{
	BattleCamera->Zoom(1.1);
}

void ABattleController::Quit()
{
	FPlatformMisc::RequestExit(/* Force */ false);
}

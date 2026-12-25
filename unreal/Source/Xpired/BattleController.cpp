#include "BattleController.h"

#include "Adapter.h"
#include "BattleCamera.h"
#include "BattleHud.h"
#include "BattleScene.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "HAL/PlatformMisc.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

namespace
{
/** The person plays this team. */
const TCHAR* const Team = TEXT("soldiers");
const TCHAR* const Players = TEXT("\"players\":{\"soldiers\":\"person\",\"aliens\":\"hunter_bot\"}");
/** How long an event stays before the next one comes. One without a text only moves something. */
constexpr double SecondsToRead = 0.9;
constexpr double SecondsToSee = 0.15;
constexpr int32 LinesToKeep = 6;
/** More events than any battle has. The scene has everything that the old ones say, so nobody has to read them. */
constexpr int32 Beyond = 1000000000;

/** "1 shot", but "2 shots" */
FString Count(int32 Number, const TCHAR* What)
{
	return FString::Printf(TEXT("%d %s%s"), Number, What, Number == 1 ? TEXT("") : TEXT("s"));
}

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

TConstArrayView<FButton> ABattleController::AllButtons()
{
	using ThisClass = ABattleController;
	static const FButton Buttons[] = {
		{EKeys::Y, TEXT("Go on without saving"), &ThisClass::LoseRest, &ThisClass::IsAsked},
		{EKeys::SpaceBar, TEXT("Skip to the end"), &ThisClass::ShowRest, &ThisClass::IsBusy},
		{EKeys::Enter, TEXT("End the turn"), &ThisClass::EndTurn, &ThisClass::CanCommand},
		{EKeys::Tab, TEXT("Next soldier"), &ThisClass::ChooseNext, &ThisClass::CanCommand},
		{EKeys::R, TEXT("Reload"), &ThisClass::Reload, &ThisClass::CanReload},
		{EKeys::F, TEXT("Roofs"), &ThisClass::ShowOrHideRoofs, &ThisClass::Always},
		{EKeys::J, TEXT("Show what happened last"), &ThisClass::ShowLast, &ThisClass::HasLast},
		{EKeys::N, TEXT("New battle"), &ThisClass::NewBattle, &ThisClass::IsQuiet},
		{EKeys::L, TEXT("Load the last save"), &ThisClass::LoadLast, &ThisClass::IsQuiet},
		{EKeys::Escape, TEXT("Quit"), &ThisClass::Quit, &ThisClass::Always},
	};
	return Buttons;
}

void ABattleController::SetupInputComponent()
{
	Super::SetupInputComponent();
	const auto Bind = [this](const FKey& Key, void (ABattleController::*Action)())
	{ InputComponent->BindKey(Key, IE_Pressed, this, Action); };
	for (const FButton& Button : AllButtons())
	{
		FInputKeyBinding Binding(FInputChord(Button.Key), IE_Pressed);
		// The table is always there, and so is this button of it.
		Binding.KeyDelegate.GetDelegateForManualSet().BindWeakLambda(this, [this, &Button] { Press(Button); });
		InputComponent->KeyBindings.Add(MoveTemp(Binding));
	}
	// The camera looks after its own keys. BattleHud.cpp tells the player about them and about these.
	Bind(EKeys::LeftMouseButton, &ABattleController::ClickWithMouse);
	Bind(EKeys::PageUp, &ABattleController::ShowMoreLevels);
	Bind(EKeys::PageDown, &ABattleController::ShowFewerLevels);
	Bind(EKeys::MouseScrollUp, &ABattleController::ZoomIn);
	Bind(EKeys::MouseScrollDown, &ABattleController::ZoomOut);
	// The window of a game closes at once, unless somebody objects.
	GetWorld()->GetGameViewport()->OnWindowCloseRequested().BindUObject(this, &ABattleController::Close);
}

void ABattleController::EndPlay(const EEndPlayReason::Type Reason)
{
	Close();
	Super::EndPlay(Reason);
}

bool ABattleController::Close()
{
	if (!Battle.IsEmpty() && !Take(FString::Printf(TEXT("{\"close\":{\"battle_id\":\"%s\"}}"), *Battle)) && IsAsked())
	{
		Again = [this] { Quit(); };
		return false;
	}
	Battle.Reset();
	return true;
}

TSharedPtr<FJsonValue> ABattleController::Take(const FString& Request)
{
	const FAnswer Answer = GetGameInstance()->GetSubsystem<UAdapter>()->Ask(Request);
	const TSharedPtr<FJsonObject>* Problem;
	if (Answer.Json->TryGetObjectField(TEXT("problem"), Problem))
	{
		// The Adapter has written the `detail` into the log. It is not for the player.
		const FString Message = (*Problem)->GetStringField(TEXT("message"));
		Say(Message);
		if ((*Problem)->GetStringField(TEXT("kind")) == TEXT("unsaved"))
		{
			Question = Message;
		}
		return nullptr;
	}
	const TSharedPtr<FJsonValue> Good = Answer.Json->TryGetField(TEXT("answer"));
	const TSharedPtr<FJsonObject>* Fields;
	const TArray<TSharedPtr<FJsonValue>>* Notices;
	if (Good->TryGetObject(Fields) && (*Fields)->TryGetArrayField(TEXT("notices"), Notices))
	{
		for (const TSharedPtr<FJsonValue>& Notice : *Notices)
		{
			Warning = Notice->AsString();
		}
	}
	return Good;
}

TSharedPtr<FJsonObject> ABattleController::Ask(const TCHAR* What, const FString& Fields)
{
	const TSharedPtr<FJsonValue> Answer = Take(FString::Printf(
		TEXT("{\"%s\":{\"battle_id\":\"%s\",\"team\":\"%s\",%s}}"), What, *Battle, Team, *Fields));
	return Answer ? Answer->AsObject() : nullptr;
}

void ABattleController::Start()
{
	const TSharedPtr<FJsonObject> Last = FindLastSave();
	if (Last && !Last->GetObjectField(TEXT("label"))->GetBoolField(TEXT("is_over")))
	{
		Load(*Last);
	}
	if (Battle.IsEmpty())
	{
		// Why the last one cannot go on has to stay on the screen.
		const TArray<FString> Before = Lines;
		NewBattle();
		Lines.Insert(Before, 0);
	}
}

bool ABattleController::Begin(const FString& Request)
{
	Question.Reset();
	Warning.Reset();
	// If a battle is open, this closes it.
	const TSharedPtr<FJsonValue> Begun = Take(Request);
	if (!Begun)
	{
		Again = [this, Request] { Begin(Request); };
		return false;
	}
	Battle = Begun->AsObject()->GetStringField(TEXT("battle_id"));
	Lines.Reset();
	const TSharedPtr<FJsonObject> Update = Ask(TEXT("update"), FString::Printf(TEXT("\"known\":%d"), Beyond));
	if (!Update)
	{
		return false;
	}
	BattleCamera->Forget();
	Known = Update->GetIntegerField(TEXT("known"));
	ReadChoices(*Update);
	// The same number can be somebody else now.
	Choose(FString());
	ShowAt(Known);
	ChooseNext();
	return true;
}

void ABattleController::Press(const FButton& Button)
{
	if (IsOffered(Button))
	{
		(this->*Button.Action)();
	}
}

void ABattleController::ReadChoices(const FJsonObject& Answer)
{
	Choices = Answer.GetArrayField(TEXT("choices"));
	Ending.Reset();
	if (Answer.GetBoolField(TEXT("is_over")))
	{
		// The last event says who has won.
		if (const TSharedPtr<FJsonObject> Last = Ask(TEXT("changes"), FString::Printf(TEXT("\"known\":%d"), Known - 1)))
		{
			Last->GetArrayField(TEXT("changes"))[0]->AsObject()->TryGetStringField(TEXT("text"), Ending);
		}
	}
}

TSharedPtr<FJsonObject> ABattleController::ChoicesNow() const
{
	if (!IsBusy() && Shown == Known)
	{
		for (const TSharedPtr<FJsonValue>& Unit : Choices)
		{
			if (FString::FromInt(Unit->AsObject()->GetIntegerField(TEXT("unit"))) == Chosen)
			{
				return Unit->AsObject();
			}
		}
	}
	return nullptr;
}

void ABattleController::ShowChoices()
{
	BattleScene->ShowChoices(ChoicesNow());
}

FString ABattleController::GetSupplies() const
{
	const TSharedPtr<FJsonObject> Now = ChoicesNow();
	const FThing* Unit = BattleScene->FindUnit(Chosen);
	if (!Now || !Unit)
	{
		return FString();
	}
	return FString::Printf(TEXT("%s: %s left, %s left"), *Unit->Name, *Count(Now->GetIntegerField(TEXT("actions")), TEXT("action")),
		*Count(Now->GetIntegerField(TEXT("ammo")), TEXT("shot")));
}

FString ABattleController::GetNews() const
{
	if (IsAsked())
	{
		return Question;
	}
	if (!Warning.IsEmpty())
	{
		return Warning;
	}
	return IsBusy() ? FString() : Ending;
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
	ShowChoices();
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
		ShowChoices();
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
	Question.Reset();
	Warning.Reset();
	const TSharedPtr<FJsonObject> Answer = Ask(TEXT("order"), TEXT("\"order\":") + Order);
	if (!Answer)
	{
		return;
	}
	Known = Answer->GetIntegerField(TEXT("known"));
	ReadChoices(*Answer);
	BattleCamera->FollowAgain();
	ShowLater();
}

void ABattleController::Tick(float Seconds)
{
	Super::Tick(Seconds);
	// On the way, nobody can read or see much.
	if (!BattleCamera->IsGliding())
	{
		SecondsToNext -= Seconds;
	}
	while (IsBusy() && SecondsToNext <= 0.0)
	{
		ShowNext();
	}
	if (SecondsToNext <= 0.0 && bIsShowing)
	{
		StopShowing();
	}
}

void ABattleController::ShowNext()
{
	const TSharedPtr<FJsonObject> Change = Changes[Next]->AsObject();
	Next++;
	Shown++;
	bIsShowing = true;
	const FJsonObject& Event = *Change->GetObjectField(TEXT("event"));
	// A building that comes down is gone after it.
	const TArray<FToSee> Before = ABattleCamera::WhatToSee(Event, *BattleScene);
	BattleScene->Change(*Change);
	BattleCamera->Follow(Event, Before, *BattleScene);
	BattleScene->ShowEffect(Change->GetObjectField(TEXT("event")));
	ShowFloor();
	ReadTurn(*Change);
	FString Text;
	if (Change->TryGetStringField(TEXT("text"), Text))
	{
		Say(Text);
	}
	SecondsToNext = Text.IsEmpty() ? SecondsToSee : SecondsToRead;
	const FThing* Unit = BattleScene->FindUnit(Chosen);
	if (!IsBusy() && (!Unit || Unit->bIsDead))
	{
		ChooseLiving();
	}
	ShowChoices();
	OnShown();
}

void ABattleController::StopShowing()
{
	bIsShowing = false;
	SecondsToNext = 0.0;
	BattleScene->ShowEffect(nullptr);
	BattleScene->SetHighestLevel(Level);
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
	ShowChoices();
}

void ABattleController::ShowFloor()
{
	const FThing* Unit = BattleScene->FindUnit(Chosen);
	if (Unit && !Unit->bIsDead && Unit->Level != Floor)
	{
		Floor = Unit->Level;
		ShowLevel(Floor);
	}
}

void ABattleController::ShowLevel(int32 NewLevel)
{
	BattleScene->SetHighestLevel(NewLevel);
	Level = BattleScene->GetHighestLevel();
}

void ABattleController::ShowOrHideRoofs()
{
	const int32 Before = Level;
	// There is no building with so many floors.
	ShowLevel(MAX_int32);
	if (Level == Before)
	{
		const FThing* Unit = BattleScene->FindUnit(Chosen);
		ShowLevel(Unit ? Unit->Level : 0);
	}
}

void ABattleController::ShowLast()
{
	BattleCamera->ShowLast();
}

bool ABattleController::HasLast() const
{
	return BattleCamera->HasLast();
}

void ABattleController::ChooseLiving()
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
}

void ABattleController::ChooseNext()
{
	ChooseLiving();
	if (const FThing* Unit = BattleScene->FindUnit(Chosen))
	{
		BattleCamera->LookAt(Unit->Place);
	}
}

FClick ABattleController::Click(const FVector2D& Point)
{
	FClick Result;
	if (const FButton* Button = CastChecked<ABattleHud>(GetHUD())->ButtonAt(Point))
	{
		Result.On = FString::Printf(TEXT("{\"button\":\"%s\"}"), *Button->Key.ToString());
		Press(*Button);
		return Result;
	}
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
	if (!ChoicesNow())
	{
		// Nobody is chosen, or the battle is over.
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

bool ABattleController::CanReload() const
{
	const TSharedPtr<FJsonObject> Now = ChoicesNow();
	return Now && Now->GetBoolField(TEXT("reload"));
}

void ABattleController::Reload()
{
	GiveOrder(FString::Printf(TEXT("{\"type\":\"reload\",\"unit\":%s}"), *Chosen));
}

void ABattleController::NewBattle()
{
	Begin(FString::Printf(TEXT("{\"start_random\":{%s}}"), Players));
}

TSharedPtr<FJsonObject> ABattleController::FindLastSave()
{
	if (const TSharedPtr<FJsonValue> Saves = Take(TEXT("{\"saves\":{}}")))
	{
		for (const TSharedPtr<FJsonValue>& Save : Saves->AsArray())
		{
			if (Save->AsObject()->HasTypedField<EJson::Null>(TEXT("problem")))
			{
				return Save->AsObject();
			}
		}
		Say(TEXT("There is no save that can be loaded."));
	}
	return nullptr;
}

void ABattleController::Load(const FJsonObject& Save)
{
	Begin(FString::Printf(TEXT("{\"load\":{\"battle_id\":\"%s\",%s}}"), *Save.GetStringField(TEXT("battle_id")), Players));
}

void ABattleController::LoadLast()
{
	if (const TSharedPtr<FJsonObject> Last = FindLastSave())
	{
		Load(*Last);
	}
}

void ABattleController::LoseRest()
{
	if (Take(FString::Printf(TEXT("{\"close_without_saving\":{\"battle_id\":\"%s\"}}"), *Battle)))
	{
		Battle.Reset();
		Question.Reset();
		const TFunction<void()> Then = Again;
		Then();
	}
}

void ABattleController::ShowMoreLevels()
{
	ShowLevel(BattleScene->GetHighestLevel() + 1);
}

void ABattleController::ShowFewerLevels()
{
	ShowLevel(BattleScene->GetHighestLevel() - 1);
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
	if (Close())
	{
		FPlatformMisc::RequestExit(/* Force */ false);
	}
}

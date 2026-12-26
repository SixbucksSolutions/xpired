#include "BattleChecker.h"

#include "BattleCamera.h"
#include "BattleController.h"
#include "BattleHud.h"
#include "BattleScene.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "HAL/PlatformMisc.h"
#include "InputKeyEventArgs.h"
#include "Misc/FileHelper.h"
#include "PipelineStateCache.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "TestOption.h"
#include "UnrealClient.h"

namespace
{
/** Long enough for the game to see that a key is down */
constexpr int32 FramesToHold = 10;

FVector Point(const TArray<TSharedPtr<FJsonValue>>& Numbers)
{
	return {Numbers[0]->AsNumber(), Numbers[1]->AsNumber(), Numbers[2]->AsNumber()};
}

FString InJson(const FBox2D& Plate)
{
	return FString::Printf(TEXT("[%.0f,%.0f,%.0f,%.0f]"), Plate.Min.X, Plate.Min.Y, Plate.Max.X, Plate.Max.Y);
}
} // namespace

ABattleChecker::ABattleChecker()
{
	PrimaryActorTick.bCanEverTick = true;
}

void ABattleChecker::BeginPlay()
{
	Super::BeginPlay();
	Report = TestOption(TEXT("Report="));
	TArray<FString> Lines;
	FFileHelper::LoadFileToStringArray(Lines, *TestOption(TEXT("Steps=")));
	for (const FString& Line : Lines)
	{
		TSharedPtr<FJsonObject> Step;
		if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Line), Step))
		{
			Steps.Add(Step);
		}
	}
	Player = CastChecked<ABattleController>(GetWorld()->GetFirstPlayerController());
	Player->OnShown = [this] { WriteScreen(); };
	Player->bAimsWithMouse = false;
	// Whoever types or clicks on this computer meanwhile changes nothing.
	GetWorld()->GetGameViewport()->SetIgnoreInput(true);
}

void ABattleChecker::Tick(float Seconds)
{
	Super::Tick(Seconds);
	const double Now = FPlatformTime::Seconds();
	LongestFrame = FMath::Max(LongestFrame, Now - LastTick - SecondsToWrite);
	LastTick = Now;
	SecondsToWrite = 0.0;
	SecondsToWait -= Seconds;
	if (bWaitsForFile || FramesToWait-- > 0 || SecondsToWait > 0.0)
	{
		return;
	}
	if (bIsUnderWay)
	{
		bIsUnderWay = false;
		if (!Held.IsEmpty())
		{
			Press(Held, IE_Released);
			Held.Reset();
		}
		const FView& View = Player->BattleCamera->GetView();
		const TArray<FString>& Lines = Player->GetLines();
		Write(TEXT("after"),
			FString::Printf(TEXT("{\"longest_frame_ms\":%.1f,\"longest_search_ms\":%.2f,\"view\":[%f,%f,%f,%"
								 "f,%f],\"line\":%s,\"highest_level\":%d,%s}"),
				LongestFrame * 1000.0, Player->BattleCamera->GetLongestSearch() * 1000.0, View.Middle.X,
				View.Middle.Y, View.Yaw, View.Pitch, View.Distance,
				*EscapeJsonString(Lines.IsEmpty() ? FString() : Lines.Last()),
				Player->BattleScene->GetHighestLevel(), *DescribeGoal()));
	}
	const bool bIsLast = Next == Steps.Num();
	if (Player->IsBusy() && (bIsLast || !Steps[Next]->HasField(TEXT("at_once"))))
	{
		Player->ShowRest();
		// The camera goes there with the next frame.
		FramesToWait = 2;
		return;
	}
	if (Player->IsShowing() && (bIsLast || !Steps[Next]->HasField(TEXT("at_once"))))
	{
		// In the next frame, so that this one does not count for the next step.
		Player->StopShowing();
		return;
	}
	if (bIsLast)
	{
		WriteState();
		FPlatformMisc::RequestExit(/* Force */ false);
		return;
	}
	// The graphics driver translates the shaders for its own chip when they are first needed. Unreal
	// leaves out what is not translated yet, so an early picture would lack something.
	if (Steps[Next]->HasField(TEXT("picture")) && PipelineStateCache::NumActivePrecacheRequests() > 0)
	{
		return;
	}
	if (Next > 0)
	{
		WriteState();
	}
	FramesToWait = 2;
	LongestFrame = 0.0;
	Current = Next++;
	bIsUnderWay = true;
	Take(*Steps[Current]);
}

// NOLINTNEXTLINE(readability-function-size): A list of everything that a step can be, with a few lines for each
void ABattleChecker::Take(const FJsonObject& Step)
{
	const TSharedPtr<FJsonObject>* Object = nullptr;
	const TArray<TSharedPtr<FJsonValue>>* Numbers = nullptr;
	FString Text;
	int32 At = 0;
	if (Step.TryGetObjectField(TEXT("begin"), Object))
	{
		FString Request;
		FJsonSerializer::Serialize(Object->ToSharedRef(), TJsonWriterFactory<>::Create(&Request));
		Player->Begin(Request);
	}
	else if (Step.HasField(TEXT("start")))
	{
		Player->Start();
	}
	else if (Step.TryGetNumberField(TEXT("show_at"), At))
	{
		Player->ShowAt(At);
	}
	else if (Step.HasField(TEXT("show_later")))
	{
		Player->ShowLater();
	}
	else if (Step.TryGetObjectField(TEXT("look"), Object))
	{
		FView View;
		View.Middle = Point((*Object)->GetArrayField(TEXT("middle")));
		View.Yaw = (*Object)->GetNumberField(TEXT("yaw"));
		View.Pitch = (*Object)->GetNumberField(TEXT("pitch"));
		View.Distance = (*Object)->GetNumberField(TEXT("distance"));
		Player->BattleCamera->Look(View);
	}
	else if (Step.TryGetArrayField(TEXT("click"), Numbers))
	{
		Click(Point(*Numbers));
	}
	else if (Step.TryGetArrayField(TEXT("aim"), Numbers))
	{
		FVector2D OnScreen = FVector2D::ZeroVector;
		Player->ProjectWorldLocationToScreen(Point(*Numbers), OnScreen);
		Player->Aim(OnScreen);
	}
	else if (Step.TryGetStringField(TEXT("button"), Text))
	{
		ClickButton(Text);
	}
	else if (Step.TryGetStringField(TEXT("key"), Text))
	{
		Press(Text, IE_Pressed);
		Press(Text, IE_Released);
	}
	else if (Step.TryGetStringField(TEXT("hold"), Text))
	{
		Press(Text, IE_Pressed);
		Held = Text;
		FramesToWait = FramesToHold;
		Step.TryGetNumberField(TEXT("seconds"), SecondsToWait);
	}
	else if (Step.TryGetObjectField(TEXT("order"), Object))
	{
		FString Order;
		FJsonSerializer::Serialize(Object->ToSharedRef(), TJsonWriterFactory<>::Create(&Order));
		Player->GiveOrder(Order);
	}
	else if (Step.HasField(TEXT("wait")))
	{
		SecondsToWait = Step.GetNumberField(TEXT("wait"));
	}
	else if (Step.TryGetStringField(TEXT("picture"), Text))
	{
		TakePicture(Text);
	}
}

void ABattleChecker::Press(const FString& Key, EInputEvent Event)
{
	Player->InputKey(
		FInputKeyEventArgs::CreateSimulated(FKey(*Key), Event, Event == IE_Pressed ? 1.0f : 0.0f));
}

void ABattleChecker::Click(const FVector& World)
{
	FVector2D OnScreen = FVector2D::ZeroVector;
	Player->ProjectWorldLocationToScreen(World, OnScreen);
	ClickAt(OnScreen);
}

void ABattleChecker::ClickButton(const FString& Key)
{
	for (const auto& [Button, Plate] : CastChecked<ABattleHud>(Player->GetHUD())->GetButtons())
	{
		if (Button->Key.ToString() == Key)
		{
			ClickAt(Plate.GetCenter());
			// The buttons are others now.
			return;
		}
	}
}

void ABattleChecker::ClickAt(const FVector2D& OnScreen)
{
	const FClick Result = Player->Click(OnScreen);
	Write(TEXT("click"),
		FString::Printf(TEXT("{\"on\":%s,\"order\":%s}"), Result.On.IsEmpty() ? TEXT("null") : *Result.On,
			Result.Order.IsEmpty() ? TEXT("null") : *Result.Order));
}

void ABattleChecker::TakePicture(const FString& File)
{
	const FIntPoint Size = GetWorld()->GetGameViewport()->Viewport->GetSizeXY();
	const FString Plates =
		FString::JoinBy(CastChecked<ABattleHud>(Player->GetHUD())->GetPlates(), TEXT(","), InJson);
	Write(TEXT("picture"), FString::Printf(TEXT("{\"file\":%s,\"size\":[%d,%d],\"plates\":[%s]}"),
							   *EscapeJsonString(File), Size.X, Size.Y, *Plates));
	bWaitsForFile = true;
	FScreenshotRequest::OnScreenshotRequestProcessed().Clear();
	FScreenshotRequest::OnScreenshotRequestProcessed().AddWeakLambda(this, [this] { bWaitsForFile = false; });
	FScreenshotRequest::RequestScreenshot(File, /* bInShowUI */ false, /* bAddFilenameSuffix */ false);
}

FString ABattleChecker::DescribeGoal() const
{
	const FView& Goal = Player->BattleCamera->GetGoal();
	TArray<FString> Hidden;
	for (const TPair<FString, FThing>& Thing : Player->BattleScene->GetThings())
	{
		if (!Thing.Key.StartsWith(TEXT("units ")))
		{
			continue;
		}
		FHitResult Hit;
		// The middle of somebody. For the dead, this is just above them.
		const FVector End = Thing.Value.Place + FVector(0.0, 0.0, 65.0);
		if (GetWorld()->LineTraceSingleByChannel(Hit, Goal.Eye(), End, ECC_Visibility))
		{
			const UPiece* Piece = Cast<UPiece>(Hit.GetComponent());
			const FString Name = Piece ? Piece->List + TEXT(" ") + Piece->Key : FString(TEXT("something"));
			if (Name != Thing.Key)
			{
				Hidden.Add(EscapeJsonString(Thing.Key) + TEXT(":") + EscapeJsonString(Name));
			}
		}
	}
	return FString::Printf(TEXT("\"goal\":[%f,%f,%f,%f,%f,%f],\"hidden\":{%s}"), Goal.Middle.X, Goal.Middle.Y,
		Goal.Middle.Z, Goal.Yaw, Goal.Pitch, Goal.Distance, *FString::Join(Hidden, TEXT(",")));
}

void ABattleChecker::WriteState()
{
	const double Start = FPlatformTime::Seconds();
	TArray<FString> Keys;
	for (const FButton& Button : ABattleController::AllButtons())
	{
		if (Player->IsOffered(Button))
		{
			Keys.Add(EscapeJsonString(Button.Key.ToString()));
		}
	}
	const ABattleHud* Hud = CastChecked<ABattleHud>(Player->GetHUD());
	const FIntPoint Window = GetWorld()->GetGameViewport()->Viewport->GetSizeXY();
	const FString Texts = FString::JoinBy(Hud->GetTexts(), TEXT(","), EscapeJsonString);
	Write(
		TEXT("state"), FString::Printf(TEXT("{\"texts\":[%s],\"supplies\":%s,\"news\":%s,\"news_plate\":%s,"
											"\"window\":[%d,%d],\"buttons\":[%s],\"labels\":%s,\"steps\":%s,"
											"\"blast\":%s,\"has_effect\":%s,\"highest_level\":%d,%s}"),
						   *Texts, *EscapeJsonString(Player->GetSupplies()),
						   *EscapeJsonString(Player->GetNews()), *InJson(Hud->GetNewsPlate()), Window.X,
						   Window.Y, *FString::Join(Keys, TEXT(",")), *Player->BattleScene->DescribeLabels(),
						   *Player->BattleScene->DescribeSteps(), *Player->BattleScene->DescribeBlast(),
						   Player->BattleScene->HasEffect() ? TEXT("true") : TEXT("false"),
						   Player->BattleScene->GetHighestLevel(), *DescribeGoal()));
	SecondsToWrite += FPlatformTime::Seconds() - Start;
}

void ABattleChecker::WriteScreen()
{
	const double Start = FPlatformTime::Seconds();
	const TArray<FString>& Lines = Player->GetLines();
	Write(TEXT("screen"),
		FString::Printf(TEXT("{\"shown\":%d,\"is_busy\":%s,\"supplies\":%s,\"news\":%s,\"turn\":%s,\"line\":%"
							 "s,\"highest_level\":%d,\"labels\":%s,\"pieces\":%s}"),
			Player->GetShown(), Player->IsBusy() ? TEXT("true") : TEXT("false"),
			*EscapeJsonString(Player->GetSupplies()), *EscapeJsonString(Player->GetNews()),
			*EscapeJsonString(Player->GetTurn()),
			*EscapeJsonString(Lines.IsEmpty() ? FString() : Lines.Last()),
			Player->BattleScene->GetHighestLevel(), *Player->BattleScene->DescribeLabels(),
			*Player->BattleScene->Describe()));
	SecondsToWrite += FPlatformTime::Seconds() - Start;
}

void ABattleChecker::Write(const TCHAR* What, const FString& Json)
{
	const FString Line = FString::Printf(TEXT("{\"step\":%d,\"%s\":%s}\n"), Current, What, *Json);
	FFileHelper::SaveStringToFile(Line, *Report, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,
		&IFileManager::Get(), FILEWRITE_Append);
}

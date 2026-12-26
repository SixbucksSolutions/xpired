#include "RequestSender.h"

#include "Adapter.h"
#include "HAL/PlatformMisc.h"
#include "Misc/FileHelper.h"
#include "Subsystems/SubsystemCollection.h"
#include "TestOption.h"

void URequestSender::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	const UAdapter* Adapter = Collection.InitializeDependency<UAdapter>();
	const FString From = TestOption(TEXT("Requests="));
	const FString To = TestOption(TEXT("Answers="));
	if (!Adapter->IsReady() || From.IsEmpty() || To.IsEmpty())
	{
		return;
	}
	TArray<FString> Requests;
	FFileHelper::LoadFileToStringArray(Requests, *From);
	FString Answers;
	FString Battle;
	for (const FString& Request : Requests)
	{
		const FAnswer Answer =
			Adapter->Ask(Request.Replace(TEXT("BATTLE_ID"), *Battle, ESearchCase::CaseSensitive));
		Answers += Answer.Text + TEXT("\n");
		const TSharedPtr<FJsonObject>* Inside = nullptr;
		if (Answer.Json && Answer.Json->TryGetObjectField(TEXT("answer"), Inside))
		{
			(*Inside)->TryGetStringField(TEXT("battle_id"), Battle);
		}
	}
	FFileHelper::SaveStringToFile(Answers, *To, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	FPlatformMisc::RequestExit(/* Force */ false);
}

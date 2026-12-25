#include "RequestSender.h"

#include "Adapter.h"
#include "HAL/PlatformMisc.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"

void URequestSender::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	const UAdapter* Adapter = Collection.InitializeDependency<UAdapter>();
	FString From;
	FString To;
	if (!Adapter->IsReady() || !FParse::Value(FCommandLine::Get(), TEXT("Requests="), From) ||
		!FParse::Value(FCommandLine::Get(), TEXT("Answers="), To))
	{
		return;
	}
	TArray<FString> Requests;
	FFileHelper::LoadFileToStringArray(Requests, *From);
	FString Answers;
	FString Battle;
	for (const FString& Request : Requests)
	{
		const FAnswer Answer = Adapter->Ask(Request.Replace(TEXT("BATTLE_ID"), *Battle, ESearchCase::CaseSensitive));
		Answers += Answer.Text + TEXT("\n");
		const TSharedPtr<FJsonObject>* Inside;
		if (Answer.Json && Answer.Json->TryGetObjectField(TEXT("answer"), Inside))
		{
			(*Inside)->TryGetStringField(TEXT("battle_id"), Battle);
		}
	}
	FFileHelper::SaveStringToFile(Answers, *To, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	if (!FCString::Stristr(FCommandLine::Get(), TEXT("-Picture=")))
	{
		FPlatformMisc::RequestExit(/* Force */ false);
	}
}

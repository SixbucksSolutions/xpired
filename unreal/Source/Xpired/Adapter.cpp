#include "Adapter.h"

#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "HAL/PlatformTime.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "TestOption.h"

// NOLINTNEXTLINE(misc-use-anonymous-namespace, *-avoid-non-const-global-variables): Unreal's macro is made so
DEFINE_LOG_CATEGORY_STATIC(LogAdapter, Log, All);

namespace
{
// She writes this into the log of every battle.
const char* const Build = "xpired-unreal 0.1.0";
// unreal/battles.py expects it when it leaves out a file on purpose. Unreal itself uses 0, 1, 3 and some
// above 100.
constexpr uint8 ExitWithoutLibrary = 4;

FString GivenOr(const TCHAR* Option, const FString& Usual)
{
	const FString Given = TestOption(Option);
	return Given.IsEmpty() ? Usual : Given;
}

/** Get a function from the library by its name, and return whether it is there. */
template <typename T> bool Find(void* Library, const TCHAR* Name, T& Function)
{
	// NOLINTNEXTLINE(*-pro-type-reinterpret-cast): Windows does not know what kind of function it is
	Function = reinterpret_cast<T>(FPlatformProcess::GetDllExport(Library, Name));
	return Function != nullptr;
}

/** What the player and the log are told when an answer is no JSON */
TSharedRef<FJsonObject> NoJson(const FString& Text)
{
	constexpr int32 LettersToShow = 200;
	const TSharedRef<FJsonObject> Problem = MakeShared<FJsonObject>();
	Problem->SetStringField(TEXT("kind"), TEXT("crash"));
	Problem->SetStringField(TEXT("message"),
		TEXT("The game hit a mistake of its own. If it goes on like this, load the last save."));
	Problem->SetStringField(TEXT("detail"), TEXT("The answer is no JSON: ") + Text.Left(LettersToShow));
	return Problem;
}
} // namespace

void UAdapter::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	const FString Usual = FPaths::ProjectDir() / TEXT("Binaries/Win64/xpired_adapter.dll");
	const FString Wrong = Load(FPaths::ConvertRelativePathToFull(GivenOr(TEXT("Adapter="), Usual)));
	if (!Wrong.IsEmpty())
	{
		UE_LOG(LogAdapter, Error, TEXT("%s"), *Wrong);
		// By force, because Unreal ends with 0 otherwise, whatever the code says. It writes the log to its
		// end first, and nothing else is open yet.
		FPlatformMisc::RequestExitWithStatus(/* Force */ true, ExitWithoutLibrary);
	}
}

FString UAdapter::Load(const FString& File)
{
	// Without the .pdb, everything works until something crashes, and then nobody can find out where. So
	// that is noticed here too.
	for (const FString& Needed : {File, FPaths::ChangeExtension(File, TEXT("pdb"))})
	{
		if (!FPaths::FileExists(Needed))
		{
			return FString::Printf(TEXT("A file of the game is missing: %s"), *Needed);
		}
	}
	void* Library = FPlatformProcess::GetDllHandle(*File);
	if (Library == nullptr)
	{
		return FString::Printf(TEXT("Windows cannot load %s"), *File);
	}
	if (!Find(Library, TEXT("xpired_new"), New) || !Find(Library, TEXT("xpired_ask"), AskHer) ||
		!Find(Library, TEXT("xpired_free_text"), FreeText) || !Find(Library, TEXT("xpired_free"), Free))
	{
		return FString::Printf(TEXT("A function is missing in %s"), *File);
	}
	const FString Saves = GivenOr(TEXT("Saves="), FPaths::ProjectSavedDir() / TEXT("Battles"));
	const FString Answer =
		Take(New(TCHAR_TO_UTF8(*FPaths::ConvertRelativePathToFull(Saves)), Build, &Adapter));
	return Adapter ? FString() : Answer;
}

void UAdapter::Deinitialize()
{
	if (Adapter)
	{
		Free(Adapter);
		Adapter = nullptr;
	}
	Super::Deinitialize();
}

// NOLINTNEXTLINE(readability-function-size): Most of it is in the macros `check` and `UE_LOG`
FAnswer UAdapter::Ask(const FString& Request) const
{
	check(Adapter);
	const double Start = FPlatformTime::Seconds();
	char* Reply = AskHer(Adapter, TCHAR_TO_UTF8(*Request));
	const double Asked = FPlatformTime::Seconds();
	FAnswer Answer;
	Answer.Text = Take(Reply);
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Answer.Text), Answer.Json) || !Answer.Json)
	{
		// This only happens when there is a mistake in the library or in how we ask. The player has to hear of it all the same.
		Answer.Json = MakeShared<FJsonObject>();
		Answer.Json->SetObjectField(TEXT("problem"), NoJson(Answer.Text));
	}
	const double Read = FPlatformTime::Seconds();
	// unreal/battles.py reads the times.
	UE_LOG(LogAdapter, Log, TEXT("%.2f ms, and %.2f ms to read %d letters: %s"), (Asked - Start) * 1000,
		(Read - Asked) * 1000, Answer.Text.Len(), *Request);
	const TSharedPtr<FJsonObject>* Problem = nullptr;
	if (Answer.Json->TryGetObjectField(TEXT("problem"), Problem))
	{
		FString Detail;
		(*Problem)->TryGetStringField(TEXT("detail"), Detail);
		UE_LOG(LogAdapter, Warning, TEXT("Problem of the kind %s. %s"),
			*(*Problem)->GetStringField(TEXT("kind")), *Detail);
	}
	return Answer;
}

FString UAdapter::Take(char* Text) const
{
	FString Copy = UTF8_TO_TCHAR(Text);
	FreeText(Text);
	return Copy;
}

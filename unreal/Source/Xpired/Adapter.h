#pragma once

#include "Dom/JsonObject.h"
#include "Subsystems/GameInstanceSubsystem.h"

#include "xpired_adapter.h"

#include "Adapter.generated.h"

/** What came back for one request. */
struct FAnswer
{
	/** Exactly as it came. */
	FString Text;
	/** The same, ready to be read. It is never null, and has either `answer` or `problem`. */
	TSharedPtr<FJsonObject> Json;
};

/**
 * Talks to the `SimMediator`, who plays the battles and decides everything about them. She is in a library
 * that is written in Rust. engine/adapter/include/xpired_adapter.h is its manual, and has every request.
 *
 * There is one of these from the start of the game to its end. Without the library there is no game, so when
 * something is missing, this says so in the log and ends the game.
 */
UCLASS()
class UAdapter : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	bool IsReady() const { return Adapter != nullptr; }

	/** Send a request and wait for the answer. The `detail` of a problem goes into the log here. */
	FAnswer Ask(const FString& Request) const;

private:
	/** Return what is wrong, or nothing when the library is ready. */
	FString Load(const FString& File);
	/** Copy a text from the library, and give the text back to it. */
	FString Take(char* Text) const;

	XpiredAdapter* Adapter = nullptr;
	decltype(&xpired_new) New = nullptr;
	decltype(&xpired_ask) AskHer = nullptr;
	decltype(&xpired_free_text) FreeText = nullptr;
	decltype(&xpired_free) Free = nullptr;
};

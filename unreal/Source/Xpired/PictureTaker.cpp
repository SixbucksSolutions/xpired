#include "PictureTaker.h"

#include "Engine/World.h"
#include "HAL/PlatformMisc.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "PipelineStateCache.h"
#include "UnrealClient.h"

void UPictureTaker::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	if (FParse::Value(FCommandLine::Get(), TEXT("Picture="), File))
	{
		World.GetTimerManager().SetTimer(Timer, this, &UPictureTaker::TakeWhenReady, 1.0f, true);
	}
}

void UPictureTaker::TakeWhenReady()
{
	// The graphics driver translates the shaders for its own chip when they are first needed. Unreal
	// leaves out what is not translated yet, so an early picture would have no box in it.
	if (PipelineStateCache::NumActivePrecacheRequests() > 0)
	{
		return;
	}
	GetWorld()->GetTimerManager().ClearTimer(Timer);
	FScreenshotRequest::OnScreenshotRequestProcessed().AddLambda(
		[] { FPlatformMisc::RequestExit(/* Force */ false); });
	FScreenshotRequest::RequestScreenshot(File, /* bInShowUI */ false, /* bAddFilenameSuffix */ false);
}

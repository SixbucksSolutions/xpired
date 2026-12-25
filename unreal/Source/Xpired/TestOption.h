#pragma once

#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

/**
 * Returns the value of an option on the command line, such as `Picture=`, or an empty text without one.
 *
 * All of our options are there so that a program can check the game. A player needs none of them, so they do
 * nothing in a Shipping build, which is the kind of build that players get.
 */
inline FString TestOption(const TCHAR* Name)
{
	FString Value;
#if !UE_BUILD_SHIPPING
	FParse::Value(FCommandLine::Get(), Name, Value);
#endif
	return Value;
}

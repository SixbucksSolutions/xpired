// The smallest game there can be: it has no graphics, and passes on what somebody types. `main.rs` in this
// folder builds it, starts it and plays with it.
//
//   game talk FOLDER      Every line that comes in is a request, and every line that goes out is the answer
//   game null FOLDER      Call everything with null pointers
//   game threads FOLDER   Call from several threads at the same time
//   game forget FOLDER    Do not give a text back, to see that somebody notices
//
// If you write a game, `Text` and `Adapter` show what to do so that nobody forgets to give something back.

#include <cstddef>
#include <iostream>
#include <memory>
#include <span>
#include <string>
#include <thread>
#include <vector>

#include "xpired_adapter.h"

namespace
{

// Which build of the game this is. It has to get into every log.
const char* const BUILD = "game.cpp 0.1.0";
// How often each thread sends its request
constexpr int TIMES = 5;

// A `unique_ptr` calls this by itself as soon as nobody needs the text any more.
struct FreeText
{
	void operator()(char* text) const { xpired_free_text(text); }
};
using Text = std::unique_ptr<char, FreeText>;

struct FreeAdapter
{
	void operator()(XpiredAdapter* adapter) const { xpired_free(adapter); }
};
using Adapter = std::unique_ptr<XpiredAdapter, FreeAdapter>;

// Copy an answer into a text of C++, and give the one from Rust back.
std::string take(char* answer)
{
	return Text(answer).get();
}

std::string ask(const Adapter& adapter, const std::string& request)
{
	return take(xpired_ask(adapter.get(), request.c_str()));
}

Adapter make(const char* folder)
{
	XpiredAdapter* adapter = nullptr;
	const std::string answer = take(xpired_new(folder, BUILD, &adapter));
	if (adapter == nullptr)
	{
		// The caller waits for a line, and reads there what is wrong.
		std::cout << answer << '\n' << std::flush;
	}
	return Adapter(adapter);
}

void talk(const char* folder)
{
	const Adapter adapter = make(folder);
	std::string request;
	while (adapter && std::getline(std::cin, request))
	{
		// `flush` sends the line off. Without that, both sides would wait for each other.
		std::cout << ask(adapter, request) << '\n' << std::flush;
	}
}

void call_with_null(const char* folder)
{
	XpiredAdapter* made = nullptr;
	std::cout << take(xpired_new(folder, BUILD, nullptr)) << '\n';
	// Something that is no Adapter, to see that nobody leaves it there.
	int nothing = 0;
	// NOLINTNEXTLINE(*-pro-type-reinterpret-cast): There is no other way to get a wrong pointer
	made = reinterpret_cast<XpiredAdapter*>(&nothing);
	std::cout << take(xpired_new(nullptr, BUILD, &made)) << '\n';
	std::cout << (made == nullptr ? "null" : "not null") << '\n';
	std::cout << take(xpired_new(folder, nullptr, &made)) << '\n';
	std::cout << take(xpired_ask(nullptr, "{\"saves\":{}}")) << '\n';
	const Adapter adapter = make(folder);
	std::cout << take(xpired_ask(adapter.get(), nullptr)) << '\n';
	xpired_free_text(nullptr);
	xpired_free(nullptr);
	std::cout << ask(adapter, "{\"saves\":{}}") << '\n';
}

// Three threads let bots play whole battles. A fourth one panics again and again, if the library can.
void call_from_threads(const char* folder)
{
	const Adapter adapter = make(folder);
	const std::vector<std::string> requests = {
		R"({"start_random":{"players":{"soldiers":"careful_bot","aliens":"hunter_bot"}}})",
		R"({"start_random":{"players":{"soldiers":"careful_bot","aliens":"hunter_bot"}}})",
		R"({"start_random":{"players":{"soldiers":"careful_bot","aliens":"hunter_bot"}}})",
		R"({"panic_for_tests":{}})",
	};
	std::vector<std::string> answers(requests.size());
	std::vector<std::thread> threads;
	threads.reserve(requests.size());
	for (std::size_t number = 0; number < requests.size(); ++number)
	{
		threads.emplace_back([&, number] {
			for (int time = 0; time < TIMES; ++time)
			{
				answers.at(number) += ask(adapter, requests.at(number)) + '\n';
			}
		});
	}
	for (std::thread& thread : threads)
	{
		thread.join();
	}
	for (const std::string& lines : answers)
	{
		std::cout << lines;
	}
}

void forget(const char* folder)
{
	const Adapter adapter = make(folder);
	// This is what a game MUST NOT do: the text is never given back.
	std::cout << xpired_ask(adapter.get(), "{\"saves\":{}}") << '\n';
}

} // namespace

// NOLINTNEXTLINE(bugprone-exception-escape): Whoever starts this has to see that it crashed
int main(int count, char** words)
{
	const std::span given(words, static_cast<std::size_t>(count));
	const std::vector<std::string> arguments(given.begin(), given.end());
	const std::string what = arguments.size() == 3 ? arguments.at(1) : "";
	if (what == "talk")
	{
		talk(arguments.at(2).c_str());
	}
	else if (what == "null")
	{
		call_with_null(arguments.at(2).c_str());
	}
	else if (what == "threads")
	{
		call_from_threads(arguments.at(2).c_str());
	}
	else if (what == "forget")
	{
		forget(arguments.at(2).c_str());
	}
	else
	{
		std::cerr << "The comment at the top of game.cpp says how to start this.\n";
		return 2;
	}
}

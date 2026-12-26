#pragma once
// Test firmware only. Times every variant in BenchVariants.h in one run, when the
// test book (BENCH_BOOK in BenchTest.cpp) is opened, and writes /timing-results.txt.
#include <Epub.h>
#include <Epub/ReaderRenderSpec.h>
#include <GfxRenderer.h>
#include <esp_timer.h>

#include <memory>
#include <string>

namespace bench {
// Set by the lines bench.py adds to main.cpp: when the SD card was started, and when it was ready.
extern uint32_t cardStartUs, cardReadyUs;
inline uint32_t now() { return static_cast<uint32_t>(esp_timer_get_time()); }
extern volatile bool running;
// True for the test book only, until the card has a results file. Otherwise says why not over USB.
bool wanted(const std::string& path);
void runOpening(GfxRenderer& renderer, const std::string& path);
bool pagesPending();
void runPages(GfxRenderer& renderer, const std::shared_ptr<Epub>& epub, const ReaderRenderSpec& spec, int top,
              int left);
}  // namespace bench

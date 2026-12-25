#pragma once
// Test firmware only. Times every variant in BenchVariants.h in one run, when the
// test book (BENCH_BOOK in BenchTest.cpp) is opened, and writes /timing-results.txt.
#include <Epub.h>
#include <Epub/ReaderRenderSpec.h>
#include <GfxRenderer.h>

#include <memory>
#include <string>

namespace bench {
extern volatile bool running;
// True for the test book only, until the card has a results file.
bool wanted(const std::string& path);
void runOpening(GfxRenderer& renderer, const std::string& path);
bool pagesPending();
void runPages(GfxRenderer& renderer, const std::shared_ptr<Epub>& epub, const ReaderRenderSpec& spec, int top,
              int left);
}  // namespace bench

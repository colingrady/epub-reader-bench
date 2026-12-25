#pragma once
// Is it faster to look up each letter's font details once, instead of up to four times?
#include <cstdint>

// Layout and drawing only, with ordinary text as well as the two extremes.
#define BENCH_BOOK "timing-text.epub"
#define BENCH_OPENING 0
#define BENCH_CHAPTERS 3
#define BENCH_PAGE_ROUNDS 5
#define BENCH_PROFILE 1  // also record which code is running, in the first round

namespace bench {
enum : uint8_t { New = 1, All = 1 };

struct Variant {
  const char* name;  // no spaces
  uint8_t bits;
};
// "again" is the same code as "old", so the gap between them is chance.
constexpr Variant OPENING[] = {{"old", 0}, {"new", New}};
constexpr Variant PAGES[] = {{"old", 0}, {"again", 0}, {"new", New}};
}  // namespace bench

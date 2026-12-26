#pragma once
// How much time does text layout and drawing spend on locks it does not need?
#include <cstdint>

// Layout and drawing only, with ordinary text as well as the two extremes.
#define BENCH_BOOK "timing-text.epub"
#define BENCH_OPENING 0
#define BENCH_CHAPTERS 3
#define BENCH_PAGE_ROUNDS 5
#define BENCH_PROFILE 1  // also record which code is running, in the first round

namespace bench {
enum : uint8_t { Lookup = 1, FontLocks = 2, StoreLock = 4, All = 7 };

struct Variant {
  const char* name;  // no spaces
  uint8_t bits;
};
constexpr Variant OPENING[] = {{"old", 0}};  // not used
// "again" is the same code as "old", so the gap between them is chance.
constexpr Variant PAGES[] = {
    {"old", 0}, {"again", 0}, {"font", FontLocks}, {"locks", FontLocks | StoreLock}, {"all", All}};
}  // namespace bench

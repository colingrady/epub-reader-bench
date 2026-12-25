#pragma once
// Three versions of the letter cache. See README.md.
#include <cstdint>

#define BENCH_BOOK "timing-text.epub"
#define BENCH_OPENING 0
#define BENCH_CHAPTERS 3
#define BENCH_PAGE_ROUNDS 5

namespace bench {
enum : uint8_t { Spread = 1, RegularFirst = 2, All = 3 };

struct Variant {
  const char* name;
  uint8_t bits;
};
constexpr Variant OPENING[] = {{"old", 0}};  // not used
constexpr Variant PAGES[] = {{"old", 0}, {"posted", Spread}, {"regular", All}};
}  // namespace bench

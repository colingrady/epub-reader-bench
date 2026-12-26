#pragma once
// How much sooner is a built-in font ready if the reader does not hash it?
#include <cstdint>

// Only loading the font. No books are opened, laid out or drawn against the clock.
#define BENCH_BOOK "timing-text.epub"
#define BENCH_OPENING 0
#define BENCH_CHAPTERS 0
#define BENCH_FONT_LOADS 40

namespace bench {
enum : uint8_t { New = 1, All = 1 };

struct Variant {
  const char* name;  // no spaces
  uint8_t bits;
};
constexpr Variant OPENING[] = {{"old", 0}};  // not used
// "again" is the same code as "old", so the gap between them is chance.
constexpr Variant PAGES[] = {{"old", 0}, {"again", 0}, {"new", New}};
}  // namespace bench

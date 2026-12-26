#pragma once
// Reading a setting with and without taking a lock, for an X3 or X4.
#include <cstdint>

#define BENCH_BOOK "timing-text.epub"
#define BENCH_REPEAT_COUNT 100000
#define BENCH_REPEAT \
  {                                                          \
    const auto& settings = CrossPointSettings::getInstance(); \
    asm volatile("" : : "r"(&settings) : "memory");          \
  }
#define BENCH_FIRST_PAGE 7
#define BENCH_FIRST_PAGE_BOOKS \
  { {"my-book.epub", "57"}, {"timing-size.epub", "30"} }
#define BENCH_OPENING 0

namespace bench {
enum : uint8_t { StoreLock = 1, All = 1 };

struct Variant {
  const char* name;  // no spaces
  uint8_t bits;
};
// "again" is the same code as "old", so the gap between them is chance.
constexpr Variant OPENING[] = {{"old", 0}, {"again", 0}, {"settings", StoreLock}};
constexpr Variant PAGES[] = {{"old", 0}};
}  // namespace bench

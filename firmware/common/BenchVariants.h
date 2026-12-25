#pragma once
// Which versions of the code the test compares. The first one is the baseline.
//
// Give each change its own bit and wrap it with bench::on(bit). With nothing
// wrapped, "old" and "new" are the same code: that run shows how much the
// numbers move by chance, so do it before trusting a small difference.
#include <cstdint>

namespace bench {
enum : uint8_t { New = 1, All = 1 };

struct Variant {
  const char* name;  // no spaces
  uint8_t bits;
};
constexpr Variant OPENING[] = {{"old", 0}, {"new", New}};  // first open, reopen, unpack
constexpr Variant PAGES[] = {{"old", 0}, {"new", New}};    // layout, drawing
}  // namespace bench

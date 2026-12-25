#pragma once
// The five changes timed on 25 December 2026. See README.md.
#include <cstdint>

namespace bench {
enum : uint8_t { Pairs = 1, Glyphs = 2, Reuse = 4, Sectors = 8, Buffer = 16, All = 31 };

struct Variant {
  const char* name;
  uint8_t bits;
};
constexpr Variant OPENING[] = {{"old", 0},
#if defined(CROSSINK_SCALABLE_FONTS) && CROSSINK_SCALABLE_FONTS  // Needs PSRAM, which these readers all have.
                               {"reuse", Reuse},
#endif
                               {"sectors", Sectors},
                               {"buffer", Buffer},
                               {"all", Reuse | Sectors | Buffer}};
constexpr Variant PAGES[] = {{"old", 0}, {"pairs", Pairs}, {"glyphs", Glyphs}, {"all", Pairs | Glyphs}};
}  // namespace bench

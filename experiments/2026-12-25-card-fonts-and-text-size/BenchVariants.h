#pragma once
// Three changes. Opening tests time measuring a book's own text size, the rest time TTF fonts from the card.
#include <cstdint>

// Not timed against each other: Size only affects opening, Glyphs and Load only the fonts.
#define BENCH_BOOK "timing-text.epub"
#define BENCH_OPENING_BOOK "timing-auto.epub"
#define BENCH_OPENING_CHAPTERS "400"
#define BENCH_SECOND_BOOK "timing-size.epub"
#define BENCH_SECOND_CHAPTERS "30"
#define BENCH_SKIP_CSS 0
#define BENCH_AFTER_OPEN(epub) \
  if (bench::on(bench::Size)) (epub).ensureBodyTextScale()
// 256 means the book's text has its normal size. "Timing size" gives 228 when it is measured.
#define BENCH_OPEN_RESULT(epub) (epub).bodyTextScale(EpubRenderMode::CrossInkDefault)
#define BENCH_CARD_FONTS 12
#if CROSSINK_SCALABLE_FONTS  // The X4 Pro timed opening in a run of its own. Remove these lines to repeat it.
#define BENCH_OPENING 0
#endif
#define BENCH_CHAPTERS 3
#define BENCH_PAGE_ROUNDS 3

namespace bench {
enum : uint8_t { Size = 1, Glyphs = 2, Load = 4, All = 7 };

struct Variant {
  const char* name;  // no spaces
  uint8_t bits;
};
// "again" is the same code as "old", so the gap between them is chance.
constexpr Variant OPENING[] = {{"old", 0}, {"again", 0}, {"size", Size}};
constexpr Variant PAGES[] = {{"old", 0}, {"again", 0}, {"glyphs", Glyphs}, {"load", Load}};
}  // namespace bench

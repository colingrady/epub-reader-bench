#pragma once
// From opening a new book to drawing a page of it, with the text size change and then each TTF change added.
#include <cstdint>

#define BENCH_BOOK "timing-text.epub"
#define BENCH_OPENING_BOOK "my-book.epub"
#define BENCH_OPENING_CHAPTERS "57"
#define BENCH_SECOND_BOOK "timing-size.epub"
#define BENCH_SECOND_CHAPTERS "30"
#define BENCH_SKIP_CSS 0
#define BENCH_AFTER_OPEN(epub) \
  if (bench::on(bench::Size)) (epub).ensureBodyTextScale()
#define BENCH_OPEN_RESULT(epub) (epub).bodyTextScale(EpubRenderMode::CrossInkDefault)
#define BENCH_FIRST_PAGE 7
#define BENCH_FIRST_PAGE_VARIANTS FIRST
#define BENCH_OPENING 0
#define BENCH_CHAPTERS 0

namespace bench {
enum : uint8_t { Size = 1, Glyphs = 2, Load = 4, Memory = 8, Keep = 16, All = 31 };

struct Variant {
  const char* name;  // no spaces
  uint8_t bits;
};
constexpr uint8_t NewSize = Size | Memory | Keep;
constexpr Variant OPENING[] = {{"old", 0}, {"size", NewSize}};
constexpr Variant FIRST[] = {{"old", 0},
                             {"glyphs", Glyphs},
                             {"size", NewSize},
                             {"size+glyphs", NewSize | Glyphs},
                             {"size+glyphs+load", NewSize | Glyphs | Load}};
constexpr Variant PAGES[] = {{"old", 0}};
}  // namespace bench

#pragma once
// From opening a new book to drawing a page of it, with and without measuring the book's text size. For an X3 or X4.
#include <cstdint>

#define BENCH_FIRST_PAGE 5
#define BENCH_FIRST_PAGE_BOOKS \
  { {"my-book.epub", "57"}, {"timing-size.epub", "30"}, {"timing-auto.epub", "400"} }
#define BENCH_OPENING 0
#define BENCH_AFTER_OPEN(epub) \
  if (bench::on(bench::Size)) (epub).ensureBodyTextScale()
// 256 means the book's text has its normal size.
#define BENCH_OPEN_RESULT(epub) (epub).bodyTextScale(EpubRenderMode::CrossInkDefault)

namespace bench {
enum : uint8_t { Size = 1, Glyphs = 2, Load = 4, Memory = 8, Keep = 16, All = 31 };

struct Variant {
  const char* name;  // no spaces
  uint8_t bits;
};
// "again" is the same code as "old", so the gap between them is chance. "card" keeps the text samples on the card.
constexpr Variant OPENING[] = {{"old", 0}, {"again", 0}, {"card", Size}, {"size", Size | Memory | Keep}};
constexpr Variant PAGES[] = {{"old", 0}};
}  // namespace bench

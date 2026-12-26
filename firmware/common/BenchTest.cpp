#include "BenchTest.h"

#include <BenchSwitch.h>
#include <Epub/Page.h>
#include <Epub/Section.h>
#include <FontCacheManager.h>
#include <HalPowerManager.h>
#include <HalStorage.h>
#include <Logging.h>
#include <Memory.h>
#include <Print.h>
#include <esp_timer.h>

#include <algorithm>
#include <cstdarg>
#include <string_view>

#include "BenchBuild.h"
#include "BenchHardware.h"
#include "BenchProject.h"
#include "CrossPointSettings.h"
#include "components/UITheme.h"

// An experiment may change these in its BenchVariants.h.
#ifndef BENCH_BOOK
#define BENCH_BOOK "timing-auto.epub"
#endif
#ifndef BENCH_OPENING  // 0 leaves out the opening tests
#define BENCH_OPENING 1
#endif
#ifndef BENCH_CHAPTERS  // how many chapters to lay out and draw, from the first
#define BENCH_CHAPTERS 2
#endif
#ifndef BENCH_PAGE_ROUNDS
#define BENCH_PAGE_ROUNDS 3
#endif
#ifndef BENCH_FONT_LOADS  // how many times to load the built-in reading font again. CrossInk with PSRAM only
#define BENCH_FONT_LOADS 0
#endif
#ifndef BENCH_CARD_FONTS  // how many times to load a TTF or OTF font from the card. CrossInk with PSRAM only
#define BENCH_CARD_FONTS 0
#endif
#ifndef BENCH_REPEAT_COUNT  // how many times to run BENCH_REPEAT, a small piece of code to time by itself
#define BENCH_REPEAT_COUNT 10000
#endif
#ifndef BENCH_FIRST_PAGE  // how many times to go from opening a new book to drawing a page
#define BENCH_FIRST_PAGE 0
#endif
#ifndef BENCH_FIRST_PAGE_VARIANTS  // the list of versions that test compares
#define BENCH_FIRST_PAGE_VARIANTS OPENING
#endif
#ifndef BENCH_OPENING_BOOK  // the two books for the opening tests, and how many chapters each has
#define BENCH_OPENING_BOOK BENCH_BOOK
#define BENCH_OPENING_CHAPTERS "400"
#endif
#ifndef BENCH_SECOND_BOOK
#define BENCH_SECOND_BOOK "timing-small.epub"
#define BENCH_SECOND_CHAPTERS "40"
#endif
#ifndef BENCH_FIRST_PAGE_BOOKS  // the books for the first-page test, and how many chapters each has
#define BENCH_FIRST_PAGE_BOOKS {{BENCH_OPENING_BOOK, BENCH_OPENING_CHAPTERS}, {BENCH_SECOND_BOOK, BENCH_SECOND_CHAPTERS}}
#endif
#ifndef BENCH_SKIP_CSS  // 0 also reads the book's styles when it opens, as the reader does with Embedded Style on
#define BENCH_SKIP_CSS 1
#endif
#ifndef BENCH_AFTER_OPEN  // extra work that belongs to opening a book, such as code a change adds
#define BENCH_AFTER_OPEN(epub)
#endif
#ifndef BENCH_OPEN_RESULT  // a number that shows whether that extra work succeeded
#define BENCH_OPEN_RESULT(epub) 0
#endif
#ifndef BENCH_PROFILE  // 1 also records which code is running. It slows the test slightly
#define BENCH_PROFILE 0
#endif

namespace bench {
#if CONFIG_IDF_TARGET_ESP32S3
void IRAM_ATTR hardware::Profiler::onTimer(void* self) {
  auto& profiler = *static_cast<Profiler*>(self);
  if (!profiler.active) return;
  // The interrupt has just saved the running task's registers on that task's stack, and FreeRTOS
  // keeps the address of that copy as the first word of the task's record.
  const auto* task = reinterpret_cast<const uint32_t*>(xTaskGetCurrentTaskHandle());
  if (!task) return;
  const uint32_t address = static_cast<uint32_t>(reinterpret_cast<const XtExcFrame*>(*task)->pc) & ~uint32_t(15);
  profiler.taken = profiler.taken + 1;
  uint32_t slot = (address >> 4) * 0x9E3779B1u >> 21;
  for (int tries = 0; tries < 16; ++tries, slot = (slot + 1) & (SLOTS - 1)) {
    auto& entry = profiler.entries[slot];
    if (entry.count && entry.address != address) continue;
    entry.address = address;
    ++entry.count;
    return;
  }
  profiler.missed = profiler.missed + 1;
}
#endif

volatile bool running = false;
uint32_t cardStartUs = 0, cardReadyUs = 0;

namespace {
constexpr char RESULTS[] = "/timing-results.txt";
constexpr char CACHE_DIR[] = "/.crosspoint/timing";
constexpr char BOOK[] = BENCH_BOOK;
bool pending = false;

__attribute__((format(printf, 1, 2))) void record(const char* format, ...) {
  char line[200];
  va_list args;
  va_start(args, format);
  vsnprintf(line, sizeof(line), format, args);
  va_end(args);
  LOG_INF("TEST", "%s", line);
  auto file = Storage.open(RESULTS, O_WRONLY | O_CREAT | O_APPEND);
  if (!file) {
    LOG_ERR("TEST", "Could not save a result");
    return;
  }
  file.write(line, strlen(line));
  file.write("\n", 1);
  file.close();
}

class Timer {
  int64_t begun = esp_timer_get_time();

 public:
  unsigned long us() const { return static_cast<unsigned long>(esp_timer_get_time() - begun); }
};

// How fast this reader's memory is. The flash mode decides how long code that is not cached takes to fetch.
void hardwareRounds() {
  record("machine cpu_mhz=%u flash_mode=%s flash_mhz=%u internal_free=%u internal_largest=%u",
         static_cast<unsigned>(getCpuFrequencyMhz()), hardware::flashMode(),
         static_cast<unsigned>(ESP.getFlashChipSpeed() / 1000000),
         static_cast<unsigned>(heap_caps_get_free_size(MALLOC_CAP_INTERNAL)),
         static_cast<unsigned>(heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL)));
  if (cardReadyUs) record("card_start variant=any round=0 us=%lu", static_cast<unsigned long>(cardReadyUs - cardStartUs));
  constexpr size_t BYTES = 256 * 1024;  // far more than the cache holds
  const hardware::FlashView flash(BYTES);
  for (int round = 0; flash.data && round < 5; ++round) {
    const Timer timer;
    hardware::readAll(flash.data, BYTES);
    record("memory from=flash variant=any round=%d us=%lu", round, timer.us());
  }
#if BENCH_PAGES
  const auto psram = project::allocate(BYTES);
  if (psram) memset(psram.get(), 1, BYTES);
  for (int round = 0; psram && round < 5; ++round) {
    const Timer timer;
    hardware::readAll(psram.get(), BYTES);
    record("memory from=psram variant=any round=%d us=%lu", round, timer.us());
  }
#endif
}

uint32_t crc(uint32_t value, const uint8_t* bytes, const size_t length) {
  value = ~value;
  for (size_t i = 0; i < length; ++i) {
    value ^= bytes[i];
    for (int bit = 0; bit < 8; ++bit) value = (value >> 1) ^ (0xEDB88320u & (0u - (value & 1u)));
  }
  return ~value;
}

uint32_t fileCrc(const std::string& path) {
  auto file = Storage.open(path.c_str());
  auto buffer = makeUniqueNoThrow<uint8_t[]>(2048);
  if (!file || !buffer) return 0;
  uint32_t value = 0;
  int got;
  while ((got = file.read(buffer.get(), 2048)) > 0) value = crc(value, buffer.get(), static_cast<size_t>(got));
  file.close();
  return value;
}

class CountingSink final : public Print {
 public:
  size_t bytes = 0;
  size_t write(uint8_t) override {
    ++bytes;
    return 1;
  }
  size_t write(const uint8_t*, const size_t size) override {
    bytes += size;
    return size;
  }
};

#if BENCH_PAGES
// Saves what the processor did during one timed part. Call after its time is taken.
void recordWork(const char* part, const int chapter, const Variant& variant, const int round,
                const hardware::Misses& misses) {
  if (hardware::Misses::SUPPORTED)
    record("misses part=%s chapter=%d variant=%s round=%d code=%lu flash=%lu psram=%lu", part, chapter, variant.name,
           round, static_cast<unsigned long>(misses.code), static_cast<unsigned long>(misses.flash),
           static_cast<unsigned long>(misses.psram));
}

// The places most often found running, busiest first. tools/profile.py turns them into function names.
void recordProfile(const char* part, const int chapter, const Variant& variant, hardware::Profiler& profiler) {
  const size_t used = profiler.sort();
  if (!used) return;
  record("profile part=%s chapter=%d variant=%s samples=%lu lost=%lu", part, chapter, variant.name,
         static_cast<unsigned long>(profiler.samples()), static_cast<unsigned long>(profiler.lost()));
  constexpr size_t PER_LINE = 8, LIMIT = 480;
  for (size_t first = 0; first < std::min(used, LIMIT); first += PER_LINE) {
    char list[140];
    size_t length = 0;
    for (size_t i = first; i < std::min({used, LIMIT, first + PER_LINE}); ++i)
      length += snprintf(list + length, sizeof(list) - length, "%s%lx:%lu", i == first ? "" : ",",
                         static_cast<unsigned long>(profiler.address(i)), static_cast<unsigned long>(profiler.count(i)));
    record("hot part=%s chapter=%d variant=%s at=%s", part, chapter, variant.name, list);
  }
}
#endif

#if BENCH_PAGES && (BENCH_FONT_LOADS || BENCH_CARD_FONTS)
// Sizes and pixels of the printable ASCII letters in all four styles.
uint32_t fontCrc(const GfxRenderer& renderer, const int fontId) {
  const auto found = renderer.getFontMap().find(fontId);
  if (found == renderer.getFontMap().end()) return 0;
  uint32_t value = 0;
  for (int style = 0; style < 4; ++style) {
    for (uint32_t letter = '!'; letter <= '~'; ++letter) {
      EpdGlyph decoded;
      const auto data = found->second.getGlyphData(decoded, letter, static_cast<EpdFontFamily::Style>(style));
      if (!data.glyph || !data.fontData || !data.fontData->bitmapHandler) return 0;
      const EpdGlyph glyph = *data.glyph;
      const int sizes[] = {glyph.width, glyph.height, glyph.advanceX, glyph.left, glyph.top};
      value = crc(value, reinterpret_cast<const uint8_t*>(sizes), sizeof(sizes));
      const auto* pixels = data.fontData->bitmapHandler(data.fontData->glyphMissCtx, &glyph);
      if (pixels) value = crc(value, pixels, (static_cast<size_t>(glyph.width) * glyph.height + 3) / 4);
    }
  }
  return value;
}
#endif

// Every round visits each variant once, in a different order, so drift and
// background work cannot favour one of them.
template <size_t N, typename Run>
void rounds(const Variant (&variants)[N], const int count, const Run& run) {
  for (int round = 0; round < count; ++round) {
    for (size_t i = 0; i < N; ++i) {
      const size_t step = round % 2 ? N - 1 - i : i;
      const auto& variant = variants[(step + static_cast<size_t>(round / 2) * 2) % N];
      delay(30);
      enabled = variant.bits;
      run(variant, round);
      enabled = All;
    }
  }
}

#if BENCH_PAGES && BENCH_CARD_FONTS
// What happens when a reader wakes into a saved page: the font is read from the card, then one page is drawn
// with it. After that, the first letter in each other style, and unloading the font again.
void cardFontRounds(GfxRenderer& renderer, const std::shared_ptr<Epub>& epub, const ReaderRenderSpec& spec,
                    const int top, const int left) {
  if (!epub || !project::usesCardFont()) {
    record("skipped card fonts: the reading font is not a TTF or OTF font from the card");
    return;
  }
  const size_t bytes = renderer.getBufferSize();
  auto pixels = project::allocate(bytes * 3);
  auto* fonts = renderer.getFontCacheManager();
  if (!pixels || !fonts) {
    record("skipped card fonts: no memory");
    return;
  }
  // The third page of plain text, and of ordinary text with a few italic words.
  std::unique_ptr<Page> pages[2];
  constexpr const char* TEXT[] = {"plain", "ordinary"};
  for (int i = 0; i < 2; ++i) {
    const auto section = project::makeSection(epub, i * 2, renderer);
    if (section) {
      GfxRenderer::FrameBufferLoan loan(renderer);
      section->clearCache();
      if (!section->createSectionFile(spec)) {
        record("skipped card fonts: no layout");
        return;
      }
    }
    if (section) pages[i] = section->loadPage(2);
    if (section) section->clearCache();
    if (!pages[i] || !project::hasText(*pages[i])) {
      record("skipped card fonts: no page");
      return;
    }
  }
  // With another family in use, more letters compete for the same font memory.
  for (int others = 0; others < 2; ++others) {
    if (others && !project::useAnotherFamily(renderer, fontCrc)) {
      record("skipped card fonts: no second family");
      break;
    }
    for (int text = 0; text < 2; ++text) {
      // Load once untimed, so that anything a variant remembers about the font is there from the first round.
      project::releaseCardFont(renderer);
      project::loadCardFont(renderer);
      rounds(PAGES, BENCH_CARD_FONTS, [&](const Variant& variant, const int round) {
        project::releaseCardFont(renderer);
        project::clearFontCaches(renderer);
        const Timer loadTimer;
        project::loadCardFont(renderer);
        const auto loaded = loadTimer.us();
        const bool ok = project::usesCardFont() && renderer.getFontMap().count(spec.fontId);
        const Timer pageTimer;
        if (ok) {
          auto scope = fonts->createPrewarmScope();
          project::drawText(renderer, *pages[text], spec.fontId, left, top, false);
          scope.endScanAndPrewarm();
          renderer.beginStripTarget(pixels.get(), 0, renderer.getDisplayHeight());
          renderer.clearScreen(0xFF);
          project::drawText(renderer, *pages[text], spec.fontId, left, top, true);
          renderer.endStripTarget();
          renderer.setRenderMode(GfxRenderer::GRAYSCALE_LSB);
          project::beginGray(renderer, pixels.get() + bytes, pixels.get() + bytes * 2);
          renderer.clearScreen(0x00);
          project::drawText(renderer, *pages[text], spec.fontId, left, top, false);
          renderer.endStripTarget();
          renderer.setRenderMode(GfxRenderer::BW);
        }
        const auto drawn = pageTimer.us();
        const auto digest = crc(0, pixels.get(), bytes * 3);
        const Timer styleTimer;
        if (ok) project::useEveryStyle(renderer, spec.fontId);
        const auto styles = styleTimer.us();
        const auto letters = ok ? fontCrc(renderer, spec.fontId) : 0;
        const Timer unloadTimer;
        project::releaseCardFont(renderer);
        const auto unloaded = unloadTimer.us();
        record("card_font text=%s families=%d variant=%s round=%d ok=%d load_us=%lu page_us=%lu styles_us=%lu "
               "unload_us=%lu crc=%08lx-%08lx",
               TEXT[text], others + 1, variant.name, round, ok, loaded, drawn, styles, unloaded,
               static_cast<unsigned long>(digest), static_cast<unsigned long>(letters));
      });
      project::loadCardFont(renderer);
    }
  }
}
#endif

// Finding a file means reading its folder from the start, so a card with many
// books costs more per file. Record it, or two cards cannot be compared.
void lookupRounds(const char* name, const char* folder) {
  int entries = 0;
  if (auto listing = Storage.open(folder)) {
    while (auto entry = listing.openNextFile()) {
      entry.close();
      ++entries;
    }
    listing.close();
  }
  std::string missing(folder);
  if (missing.back() != '/') missing += '/';
  missing += "timing-missing-file";
  constexpr int LOOKUPS = 20;
  for (int round = 0; round < 5; ++round) {
    delay(30);
    const Timer timer;
    for (int i = 0; i < LOOKUPS; ++i) Storage.exists(missing.c_str());
    record("lookup folder=%s entries=%d variant=any round=%d us=%lu", name, entries, round, timer.us() / LOOKUPS);
  }
}

void openingRounds(GfxRenderer& renderer, const std::string& path, const char* book, const int count) {
  if (!Storage.exists(path.c_str())) {
    record("skipped book=%s", book);
    return;
  }
  rounds(OPENING, count, [&](const Variant& variant, const int round) {
    Epub(path, CACHE_DIR).clearCache();
    {
      GfxRenderer::FrameBufferLoan loan(renderer);
      const Timer timer;
      Epub first(path, CACHE_DIR);
      hardware::LowestFree lowest;
      const bool ok = project::load(first, BENCH_SKIP_CSS);
      const auto loaded = timer.us();
      BENCH_AFTER_OPEN(first);
      const auto took = timer.us();
      const auto lowestFree = lowest.stop();
      loan.end();
      record("first_open book=%s variant=%s round=%d us=%lu ok=%d chapters=%d crc=%08lx", book, variant.name, round,
             took, ok, first.getSpineItemsCount(),
             static_cast<unsigned long>(fileCrc(first.getCachePath() + "/book.bin")));
      record("open_memory book=%s variant=%s round=%d extra_us=%lu result=%d lowest_free=%u", book, variant.name, round,
             took - loaded, static_cast<int>(BENCH_OPEN_RESULT(first)), static_cast<unsigned>(lowestFree));
      if (!ok) return;
    }
    for (int again = 0; again < 3; ++again) {
      GfxRenderer::FrameBufferLoan loan(renderer);
      const Timer timer;
      Epub epub(path, CACHE_DIR);
      const bool ok = project::load(epub, BENCH_SKIP_CSS);
      BENCH_AFTER_OPEN(epub);
      const auto opened = timer.us();
      // Unpacking a chapter that has never been read looks it up in the ZIP file.
      CountingSink sink;
      const auto href = epub.getSpineItem(epub.getSpineItemsCount() - 3).href;
      const Timer unpackTimer;
      const bool read = epub.readItemContentsToStream(href, sink, 1024);
      const auto unpacked = unpackTimer.us();
      loan.end();
      record("reopen book=%s variant=%s round=%d us=%lu ok=%d unpack_us=%lu unpacked=%u", book, variant.name, round,
             opened, ok && read, unpacked, static_cast<unsigned>(sink.bytes));
    }
  });
  Epub(path, CACHE_DIR).clearCache();
}

#ifndef BENCH_FIRST_PAGE_ANYWHERE
#define BENCH_FIRST_PAGE_ANYWHERE 0
#endif
#if BENCH_FIRST_PAGE && (BENCH_PAGES || BENCH_FIRST_PAGE_ANYWHERE)
// Everything between choosing a new book and having a page ready to show: open it, load the font if it comes from
// the card, lay out the start of a chapter in the middle, and draw its second page. A person also waits for the
// screen to refresh.
std::unique_ptr<Page> secondPage(GfxRenderer& renderer, const std::shared_ptr<Epub>& book, const int spine,
                                 const ReaderRenderSpec& spec) {
  GfxRenderer::FrameBufferLoan loan(renderer);
  const auto section = project::makeSection(book, spine, renderer);
  bool ok = section && section->startBuild(spec);
  while (ok && section->isBuilding() && section->pageCount < 2) ok = section->buildSomeMore(1);
  auto page = ok && section->pageCount > 1 ? section->loadPage(1) : nullptr;
  loan.end();
  return page;
}

void firstPageRounds(GfxRenderer& renderer, const std::string& path, const char* name, const ReaderRenderSpec& spec,
                     const int top, const int left) {
#if BENCH_PAGES
  auto pixels = project::allocate(renderer.getBufferSize());
  const bool room = pixels != nullptr;
#else
  constexpr bool room = true;  // draws where the reader draws
#endif
  auto* fonts = renderer.getFontCacheManager();
  if (!room || !fonts || !Storage.exists(path.c_str())) {
    record("skipped first page, book=%s", name);
    return;
  }
  // Books have title pages and dividers in the middle too. Find a chapter with real text first, untimed.
  Epub(path, CACHE_DIR).clearCache();
  int spine = -1;
  if (const auto book = std::make_shared<Epub>(path, CACHE_DIR); project::load(*book, BENCH_SKIP_CSS)) {
    const int count = book->getSpineItemsCount();
    for (int tried = 0; spine < 0 && tried < 5 && count / 2 + tried < count; ++tried) {
      const auto page = secondPage(renderer, book, count / 2 + tried, spec);
      if (page && project::hasText(*page)) spine = count / 2 + tried;
    }
  }
  if (spine < 0) {
    record("skipped first page, book=%s: no text in the middle", name);
    return;
  }
  const bool cardFont = project::usesCardFont();
  rounds(BENCH_FIRST_PAGE_VARIANTS, BENCH_FIRST_PAGE, [&](const Variant& variant, const int round) {
    Epub(path, CACHE_DIR).clearCache();
    if (cardFont) project::releaseCardFont(renderer);
    project::clearFontCaches(renderer);
    hardware::LowestFree lowest;
    const Timer timer;
    const auto book = std::make_shared<Epub>(path, CACHE_DIR);
    bool ok = false;
    {
      GfxRenderer::FrameBufferLoan loan(renderer);
      ok = project::load(*book, BENCH_SKIP_CSS);
      if (ok) {
        BENCH_AFTER_OPEN(*book);
      }
      loan.end();
    }
    const auto opened = timer.us();
    if (cardFont) project::loadCardFont(renderer);
    ok = ok && renderer.getFontMap().count(spec.fontId);
    const auto fontLoaded = timer.us();
    const auto page = ok ? secondPage(renderer, book, spine, spec) : nullptr;
    const auto laidOut = timer.us();
    ok = ok && page;
    if (ok) {
      auto scope = fonts->createPrewarmScope();
      project::drawText(renderer, *page, spec.fontId, left, top, false);
      scope.endScanAndPrewarm();
#if BENCH_PAGES
      renderer.beginStripTarget(pixels.get(), 0, renderer.getDisplayHeight());
#endif
      renderer.clearScreen(0xFF);
      project::drawText(renderer, *page, spec.fontId, left, top, true);
#if BENCH_PAGES
      renderer.endStripTarget();
#endif
    }
    const auto took = timer.us();
    const auto lowestFree = lowest.stop();
#if BENCH_PAGES
    const uint8_t* drawn = pixels.get();
#else
    const uint8_t* drawn = renderer.getFrameBuffer();
#endif
    record("first_page book=%s variant=%s round=%d ok=%d open_us=%lu font_us=%lu layout_us=%lu draw_us=%lu crc=%08lx",
           name, variant.name, round, ok, opened, fontLoaded - opened, laidOut - fontLoaded, took - laidOut,
           ok ? static_cast<unsigned long>(crc(0, drawn, renderer.getBufferSize())) : 0ul);
    record("first_page_memory book=%s variant=%s round=%d result=%d lowest_free=%u", name, variant.name, round,
           static_cast<int>(BENCH_OPEN_RESULT(*book)), static_cast<unsigned>(lowestFree));
    // Unload it while this version is still on: a change to font memory may arrange it differently.
    if (cardFont) project::releaseCardFont(renderer);
  });
  Epub(path, CACHE_DIR).clearCache();
  if (cardFont) project::loadCardFont(renderer);
}

void firstPages(GfxRenderer& renderer, const std::string& startedFrom, const ReaderRenderSpec& spec, const int top,
                const int left) {
  constexpr const char* BOOKS[][2] = BENCH_FIRST_PAGE_BOOKS;
  const auto folder = startedFrom.substr(0, startedFrom.size() - strlen(BOOK));
  for (const auto& book : BOOKS) firstPageRounds(renderer, folder + book[0], book[1], spec, top, left);
}
#endif
}  // namespace

bool wanted(const std::string& path) {
  const std::string_view name(BOOK);
  const bool ours = path.size() >= name.size() && path.compare(path.size() - name.size(), name.size(), BOOK) == 0;
  if (ours && !Storage.exists(RESULTS)) return true;
  // For device.py, over USB only. It must never say which book was opened.
  LOG_INF("TEST", "not_started reason=%s", ours ? "results_on_card" : "other_book");
  return false;
}

bool pagesPending() { return pending; }

void runOpening(GfxRenderer& renderer, const std::string& path) {
  if (BENCH_CARD_FONTS && BENCH_PAGES && !project::choseCardFont()) {
    GUI.drawPopup(renderer, "Choose a TTF font for books, then open this again.");
    LOG_INF("TEST", "wrong_font");
    delay(4000);
    return;
  }
  HalPowerManager::Lock power;
  running = true;
  GUI.drawPopup(renderer, BENCH_PAGES ? "Timing test 1 of 2. Please wait." : "Timing test. Please wait.");
  record("start project=" BENCH_PROJECT " commit=" BENCH_COMMIT
         " device=%s uptime_ms=%lu font=%d indexing=%d "
         "psram_free=%u heap_free=%u",
         project::device(), millis(), SETTINGS.getReaderFontId(), project::indexing(), ESP.getFreePsram(),
         ESP.getFreeHeap());
  // Let work that follows a restart finish first.
  while (millis() < 45000) delay(100);
  Storage.mkdir(CACHE_DIR);
  hardwareRounds();
#ifdef BENCH_REPEAT
  rounds(OPENING, 7, [&](const Variant& variant, const int round) {
    const Timer timer;
    for (int i = 0; i < BENCH_REPEAT_COUNT; ++i) {
      BENCH_REPEAT;
    }
    record("repeat count=%d variant=%s round=%d us=%lu ok=1", BENCH_REPEAT_COUNT, variant.name, round, timer.us());
  });
#endif
  if constexpr (BENCH_OPENING) {
    lookupRounds("root", "/");
    lookupRounds("books", "/.crosspoint");
    const auto folder = path.substr(0, path.size() - strlen(BOOK));
    openingRounds(renderer, folder + BENCH_OPENING_BOOK, BENCH_OPENING_CHAPTERS, 5);
    openingRounds(renderer, folder + BENCH_SECOND_BOOK, BENCH_SECOND_CHAPTERS, 5);
  }
#if BENCH_FIRST_PAGE && !BENCH_PAGES && BENCH_FIRST_PAGE_ANYWHERE
  {
    constexpr int MARGIN = 20;
    const auto spec = project::readingSpec(renderer, MARGIN);
    record("pages font=%d viewport=%ux%u styles=%d", spec.fontId, spec.viewportWidth, spec.viewportHeight,
           spec.embeddedStyle);
    firstPages(renderer, path, spec, MARGIN, MARGIN);
    renderer.clearScreen();
  }
#elif BENCH_FIRST_PAGE && !BENCH_PAGES
  record("skipped first page: without PSRAM, only CrossInk can time it");
#endif
  Storage.removeDir(CACHE_DIR);
  record("opening_done uptime_ms=%lu", millis());
#if !BENCH_PAGES
  record("finished uptime_ms=%lu", millis());
#endif
  pending = true;
  running = false;
}

#if !BENCH_PAGES
// Readers without PSRAM have no room for the extra page buffers.
void runPages(GfxRenderer& renderer, const std::shared_ptr<Epub>&, const ReaderRenderSpec&, int, int) {
  pending = false;
  GUI.drawPopup(renderer, "Timing test finished.");
}
#else

void runPages(GfxRenderer& renderer, const std::shared_ptr<Epub>& reading, const ReaderRenderSpec& spec, const int top,
              const int left) {
  pending = false;
  HalPowerManager::Lock power;
  running = true;
  GUI.drawPopup(renderer, "Timing test 2 of 2. Please wait.");
  record("pages font=%d sd_font=%d card_ttf=%d viewport=%ux%u", spec.fontId, renderer.isSdCardFont(spec.fontId),
         project::usesCardFont(), spec.viewportWidth, spec.viewportHeight);
  if (const auto us = project::fontLoadUs())
    record("font_load variant=any round=0 us=%lu", static_cast<unsigned long>(us));
#if BENCH_FONT_LOADS
  rounds(PAGES, BENCH_FONT_LOADS, [&](const Variant& variant, const int round) {
    const hardware::Misses before = hardware::Misses::now();
    const bool ok = project::reloadFont(renderer);
    const auto misses = hardware::Misses::now() - before;
    record("font_reload variant=%s round=%d us=%lu ok=%d crc=%08lx", variant.name, round,
           static_cast<unsigned long>(project::fontLoadUs()), ok,
           static_cast<unsigned long>(fontCrc(renderer, spec.fontId)));
    recordWork("font", 0, variant, round, misses);
  });
#endif
#if BENCH_FIRST_PAGE
  firstPages(renderer, reading->getPath(), spec, top, left);
#endif
#if BENCH_CARD_FONTS
  cardFontRounds(renderer, project::pageBook(reading, CACHE_DIR), spec, top, left);
#endif
  const size_t bytes = renderer.getBufferSize();
  auto bw = project::allocate(bytes);
  auto lsb = project::allocate(bytes);
  auto msb = project::allocate(bytes);
  auto* fonts = renderer.getFontCacheManager();
  const auto epub = project::pageBook(reading, CACHE_DIR);
  for (int spine = 0; epub && spine < BENCH_CHAPTERS; ++spine) {
    const auto section = project::makeSection(epub, spine, renderer);
    if (!section) {
      record("skipped chapter=%d", spine + 1);
      continue;
    }
    {
      // Unpack the chapter once, untimed, so that every timed layout starts from the same file.
      GfxRenderer::FrameBufferLoan loan(renderer);
      section->createSectionFile(spec);
    }
    rounds(PAGES, BENCH_PAGE_ROUNDS, [&](const Variant& variant, const int round) {
      project::clearFontCaches(renderer);
      section->clearCache();
      GfxRenderer::FrameBufferLoan loan(renderer);
      hardware::Profiler profiler(BENCH_PROFILE && round == 0);
      const hardware::Misses before = hardware::Misses::now();
      const Timer timer;
      const bool ok = section->createSectionFile(spec);
      const auto took = timer.us();
      const auto misses = hardware::Misses::now() - before;
      profiler.stop();
      loan.end();
      record("layout chapter=%d variant=%s round=%d us=%lu ok=%d pages=%u crc=%08lx", spine + 1, variant.name, round,
             took, ok, section->pageCount, static_cast<unsigned long>(fileCrc(section->benchPath())));
      recordWork("layout", spine + 1, variant, round, misses);
      recordProfile("layout", spine + 1, variant, profiler);
    });
    if (!bw || !lsb || !msb || !fonts) {
      record("skipped drawing");
      continue;
    }
    rounds(PAGES, BENCH_PAGE_ROUNDS, [&](const Variant& variant, const int round) {
      project::clearFontCaches(renderer);
      unsigned long prepare = 0, black = 0, gray = 0;
      uint32_t digest = 0;
      int drawn = 0;
      hardware::Misses misses;
      hardware::Profiler profiler(BENCH_PROFILE && round == 0, false);
      const int last = std::min<int>(section->pageCount, 22);
      for (int number = 0; number < last; ++number) {
        const auto page = section->loadPage(number);
        if (!page || page->hasImages() || !project::hasText(*page)) continue;
        const Timer prepareTimer;
        auto scope = fonts->createPrewarmScope();
        project::drawText(renderer, *page, spec.fontId, left, top, false);
        if (!scope.endScanAndPrewarm()) continue;
        const auto prepared = prepareTimer.us();
        const hardware::Misses before = hardware::Misses::now();
        profiler.resume();
        const Timer blackTimer;
        renderer.beginStripTarget(bw.get(), 0, renderer.getDisplayHeight());
        renderer.clearScreen(0xFF);
        project::drawText(renderer, *page, spec.fontId, left, top, true);
        renderer.endStripTarget();
        const auto blackTook = blackTimer.us();
        const Timer grayTimer;
        renderer.setRenderMode(GfxRenderer::GRAYSCALE_LSB);
        project::beginGray(renderer, lsb.get(), msb.get());
        renderer.clearScreen(0x00);
        project::drawText(renderer, *page, spec.fontId, left, top, false);
        renderer.endStripTarget();
        renderer.setRenderMode(GfxRenderer::BW);
        const auto grayTook = grayTimer.us();
        profiler.pause();
        const auto pageMisses = hardware::Misses::now() - before;
        digest = crc(crc(crc(digest, bw.get(), bytes), lsb.get(), bytes), msb.get(), bytes);
        if (number < 2) continue;  // fills the caches
        prepare += prepared;
        black += blackTook;
        gray += grayTook;
        misses += pageMisses;
        ++drawn;
      }
      record("draw chapter=%d variant=%s round=%d pages=%d prepare_us=%lu bw_us=%lu gray_us=%lu crc=%08lx", spine + 1,
             variant.name, round, drawn, prepare, black, gray, static_cast<unsigned long>(digest));
      profiler.stop();
      recordWork("draw", spine + 1, variant, round, misses);
      recordProfile("draw", spine + 1, variant, profiler);
    });
    section->clearCache();
  }
  if (!epub) record("skipped pages");
  project::clearFontCaches(renderer);
  Storage.removeDir(CACHE_DIR);
  record("finished uptime_ms=%lu", millis());
  renderer.clearScreen();
  GUI.drawPopup(renderer, "Timing test finished.");
  running = false;
}
#endif
}  // namespace bench

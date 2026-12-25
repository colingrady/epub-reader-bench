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

namespace bench {
volatile bool running = false;

namespace {
constexpr char RESULTS[] = "/timing-results.txt";
constexpr char CACHE_DIR[] = "/.crosspoint/timing";
constexpr char BOOK[] = BENCH_BOOK;
constexpr char SMALL_BOOK[] = "timing-small.epub";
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

class Timer {
  int64_t begun = esp_timer_get_time();

 public:
  unsigned long us() const { return static_cast<unsigned long>(esp_timer_get_time() - begun); }
};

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
      const bool ok = project::load(first);
      const auto took = timer.us();
      loan.end();
      record("first_open book=%s variant=%s round=%d us=%lu ok=%d chapters=%d crc=%08lx", book, variant.name, round,
             took, ok, first.getSpineItemsCount(),
             static_cast<unsigned long>(fileCrc(first.getCachePath() + "/book.bin")));
      if (!ok) return;
    }
    for (int again = 0; again < 3; ++again) {
      GfxRenderer::FrameBufferLoan loan(renderer);
      const Timer timer;
      Epub epub(path, CACHE_DIR);
      const bool ok = project::load(epub);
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
}  // namespace

bool wanted(const std::string& path) {
  const std::string_view name(BOOK);
  return path.size() >= name.size() && path.compare(path.size() - name.size(), name.size(), BOOK) == 0 &&
         !Storage.exists(RESULTS);
}

bool pagesPending() { return pending; }

void runOpening(GfxRenderer& renderer, const std::string& path) {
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
  if constexpr (BENCH_OPENING) {
    lookupRounds("root", "/");
    lookupRounds("books", "/.crosspoint");
    openingRounds(renderer, path, "400", 5);
    openingRounds(renderer, path.substr(0, path.size() - strlen(BOOK)) + SMALL_BOOK, "40", 5);
  }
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
  record("pages font=%d sd_font=%d viewport=%ux%u", spec.fontId, renderer.isSdCardFont(spec.fontId), spec.viewportWidth,
         spec.viewportHeight);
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
      const Timer timer;
      const bool ok = section->createSectionFile(spec);
      const auto took = timer.us();
      loan.end();
      record("layout chapter=%d variant=%s round=%d us=%lu ok=%d pages=%u crc=%08lx", spine + 1, variant.name, round,
             took, ok, section->pageCount, static_cast<unsigned long>(fileCrc(section->benchPath())));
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
      const int last = std::min<int>(section->pageCount, 22);
      for (int number = 0; number < last; ++number) {
        const auto page = section->loadPage(number);
        if (!page || page->hasImages() || !project::hasText(*page)) continue;
        const Timer prepareTimer;
        auto scope = fonts->createPrewarmScope();
        project::drawText(renderer, *page, spec.fontId, left, top, false);
        if (!scope.endScanAndPrewarm()) continue;
        const auto prepared = prepareTimer.us();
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
        digest = crc(crc(crc(digest, bw.get(), bytes), lsb.get(), bytes), msb.get(), bytes);
        if (number < 2) continue;  // fills the caches
        prepare += prepared;
        black += blackTook;
        gray += grayTook;
        ++drawn;
      }
      record("draw chapter=%d variant=%s round=%d pages=%d prepare_us=%lu bw_us=%lu gray_us=%lu crc=%08lx", spine + 1,
             variant.name, round, drawn, prepare, black, gray, static_cast<unsigned long>(digest));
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

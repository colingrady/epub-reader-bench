#pragma once
// The parts of the test that differ in CrossPoint.
#include <Epub/Page.h>
#include <Epub/Section.h>
#include <FontCacheManager.h>
#include <HalMemory.h>
#include <Memory.h>

#include <algorithm>

#include "CrossPointSettings.h"

#ifdef BOARD_HAS_PSRAM
#define BENCH_PAGES 1
#else
#define BENCH_PAGES 0
#endif

namespace bench::project {
inline const char* device() {
#if defined(FREEINK_DEVICE_X4PRO)
  return "x4-pro";
#elif defined(FREEINK_DEVICE_STICKY)
  return "sticky";
#elif defined(FREEINK_DEVICE_X4CLASSIC)
  return "x4-classic";
#elif defined(FREEINK_DEVICE_X4) || defined(FREEINK_DEVICE_X3)
  return "x3-x4";
#else
  return "other";
#endif
}
inline int indexing() { return -1; }  // CrossPoint has no such setting.
inline bool load(Epub& epub, const bool skipCss) { return epub.load(true, skipCss); }

inline bool choseCardFont() { return false; }

#if BENCH_PAGES
inline bool usesCardFont() { return false; }  // not timed in CrossPoint
inline void loadCardFont(GfxRenderer&) {}
inline void releaseCardFont(GfxRenderer&) {}
// Opens the book again under the test's own cache folder, so the layout being read stays untouched.
inline std::shared_ptr<Epub> pageBook(const std::shared_ptr<Epub>& reading, const char* cacheDir) {
  auto epub = std::make_shared<Epub>(reading->getPath(), cacheDir);
  if (!epub->load(true, SETTINGS.embeddedStyle == 0)) return nullptr;
  epub->setupCacheDir();
  return epub;
}
inline std::unique_ptr<Section> makeSection(const std::shared_ptr<Epub>& epub, const int spine, GfxRenderer& renderer) {
  return makeUniqueNoThrow<Section>(epub, spine, renderer);
}
inline uint32_t fontLoadUs() { return 0; }  // not measured in CrossPoint
inline auto allocate(const size_t bytes) { return HalMemory::allocatePsram(bytes); }
inline void clearFontCaches(GfxRenderer& renderer) {
  if (auto* fonts = renderer.getFontCacheManager()) fonts->releaseSdFontCaches();
}
inline bool hasText(const Page& page) {
  return std::any_of(page.elements.begin(), page.elements.end(),
                     [](const auto& element) { return element->getTag() == TAG_PageLine; });
}
inline void drawText(GfxRenderer& renderer, const Page& page, const int font, const int x, const int y, bool) {
  page.render(renderer, font, x, y);
}
inline void beginGray(GfxRenderer& renderer, uint8_t* lsb, uint8_t* msb) {
  renderer.beginGrayPairTarget(lsb, msb, renderer.getDisplayHeight());
}
#endif
}  // namespace bench::project

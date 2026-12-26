#pragma once
// The parts of the test that differ in CrossInk.
#include <Epub/Page.h>
#include <Epub/Section.h>
#include <Memory.h>

#include "CrossPointSettings.h"

#ifndef CROSSINK_SCALABLE_FONTS
#define CROSSINK_SCALABLE_FONTS 0
#endif
#define BENCH_PAGES CROSSINK_SCALABLE_FONTS  // set for the readers with PSRAM

#if CROSSINK_SCALABLE_FONTS
void benchClearFontCaches();       // added to HalScalableFont.cpp
extern uint32_t benchFontLoadUs;  // these two are added to ScalableBuiltins.cpp
bool benchReloadFont(GfxRenderer& renderer, unsigned family);
#endif

namespace bench::project {
inline const char* device() { return CROSSINK_FIRMWARE_DEVICE_TYPE; }
inline int indexing() { return SETTINGS.indexingMethod; }
inline bool load(Epub& epub) { return epub.load(true, true, Epub::XLocationLoadMode::Reader); }

#if BENCH_PAGES
inline std::shared_ptr<Epub> pageBook(const std::shared_ptr<Epub>& reading, const char*) { return reading; }
// The suffix keeps the test's layout apart from the one being read.
inline std::unique_ptr<Section> makeSection(const std::shared_ptr<Epub>& epub, const int spine, GfxRenderer& renderer) {
  return makeUniqueNoThrow<Section>(epub, spine, renderer, "-timing");
}
inline uint32_t fontLoadUs() { return benchFontLoadUs; }
// Unloads the built-in reading font and loads it again. fontLoadUs() then has the new time.
inline bool reloadFont(GfxRenderer& renderer) {
  return benchReloadFont(renderer, SETTINGS.fontFamily == CrossPointSettings::BITTER ? 1 : 0);
}
inline auto allocate(const size_t bytes) { return makePsramByteBufferNoThrow(bytes); }
// .cpfont text does not use these caches.
inline void clearFontCaches(GfxRenderer&) { benchClearFontCaches(); }
inline bool hasText(const Page& page) { return page.hasText(); }
inline void drawText(GfxRenderer& renderer, const Page& page, const int font, const int x, const int y,
                     const bool antialias) {
  if (antialias) {
    const GfxRenderer::ScaledGlyphAntialiasScope scope(renderer, true);
    page.renderText(renderer, font, x, y);
  } else {
    page.renderText(renderer, font, x, y);
  }
}
inline void beginGray(GfxRenderer& renderer, uint8_t* lsb, uint8_t* msb) { renderer.beginGrayPairTarget(lsb, msb); }
#endif
}  // namespace bench::project

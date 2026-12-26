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
#include <ScalableBuiltins.h>

#include "SdCardFontSystem.h"
void benchClearFontCaches();       // added to HalScalableFont.cpp
extern uint32_t benchFontLoadUs;  // these two are added to ScalableBuiltins.cpp
bool benchReloadFont(GfxRenderer& renderer, unsigned family);
#endif

namespace bench::project {
inline const char* device() { return CROSSINK_FIRMWARE_DEVICE_TYPE; }
inline int indexing() { return SETTINGS.indexingMethod; }
inline bool load(Epub& epub, const bool skipCss) { return epub.load(true, skipCss, Epub::XLocationLoadMode::Reader); }

// Whether a font from the card is selected, and whether a TTF or OTF one is loaded.
inline bool choseCardFont() { return SETTINGS.sdFontFamilyName[0] != '\0'; }

// The suffix keeps the test's layout apart from the one being read.
inline std::unique_ptr<Section> makeSection(const std::shared_ptr<Epub>& epub, const int spine, GfxRenderer& renderer) {
  return makeUniqueNoThrow<Section>(epub, spine, renderer, "-timing");
}
inline bool hasText(const Page& page) { return page.hasText(); }

#if !BENCH_PAGES
#define BENCH_FIRST_PAGE_ANYWHERE 1  // this project can also time a first page without PSRAM
inline bool usesCardFont() { return false; }
inline void loadCardFont(GfxRenderer&) {}
inline void releaseCardFont(GfxRenderer&) {}
inline void clearFontCaches(GfxRenderer&) {}
inline void drawText(GfxRenderer& renderer, const Page& page, const int font, const int x, const int y, bool) {
  page.renderText(renderer, font, x, y);
}
// The reader's own settings with a built-in font, and margins close to its usual ones.
inline ReaderRenderSpec readingSpec(const GfxRenderer& renderer, const int margin) {
  auto spec = SETTINGS.readerRenderSpec(renderer.getScreenWidth() - 2 * margin,
                                        renderer.getScreenHeight() - 2 * margin, EpubRenderMode::CrossInkDefault);
  spec.fontId = SETTINGS.getBuiltInReaderFontId();
  return spec;
}
#else
inline bool usesCardFont() { return sdFontSystem.hasResidentScalableFamily(SETTINGS.sdFontFamilyName); }
inline std::shared_ptr<Epub> pageBook(const std::shared_ptr<Epub>& reading, const char*) { return reading; }
inline uint32_t fontLoadUs() { return benchFontLoadUs; }
// Unloads the built-in reading font and loads it again. fontLoadUs() then has the new time.
inline bool reloadFont(GfxRenderer& renderer) {
  return benchReloadFont(renderer, SETTINGS.fontFamily == CrossPointSettings::BITTER ? 1 : 0);
}
inline void loadCardFont(GfxRenderer& renderer) { sdFontSystem.ensureLoaded(renderer); }
inline void releaseCardFont(GfxRenderer& renderer) { sdFontSystem.releaseLoadedFont(renderer); }
// Prepares one letter in bold, italic and both. A font that is still partly on the card has to be read now.
inline void useEveryStyle(const GfxRenderer& renderer, const int fontId) {
  const auto found = renderer.getFontMap().find(fontId);
  if (found == renderer.getFontMap().end()) return;
  for (const auto style : {EpdFontFamily::BOLD, EpdFontFamily::ITALIC, EpdFontFamily::BOLD_ITALIC}) {
    EpdGlyph decoded;
    found->second.getGlyphData(decoded, 'n', style);
  }
}
// Loads built-in Bitter and prepares its letters with `use`, which returns 0 if they are missing.
inline bool useAnotherFamily(GfxRenderer& renderer, uint32_t (*use)(const GfxRenderer&, int)) {
  constexpr unsigned BITTER = 1;
  ensureScalableBuiltinFamily(renderer, BITTER);
  return use(renderer, scalableBuiltinReaderFontId(BITTER, 10)) != 0;
}
inline auto allocate(const size_t bytes) { return makePsramByteBufferNoThrow(bytes); }
// .cpfont text does not use these caches.
inline void clearFontCaches(GfxRenderer&) { benchClearFontCaches(); }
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

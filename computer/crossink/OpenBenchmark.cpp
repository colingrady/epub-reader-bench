// Counts the SD work done to open a book and load its first page, with the real
// Epub, ZIP, metadata, protection and section code over in-memory storage.
//
// Opens the book three times: with no cache, with the chapter cache missing,
// and with everything cached. The digest covers what the reader would receive.
#include <Epub.h>
#include <Epub/Page.h>
#include <Epub/Section.h>
#include <Epub/converters/ImageDecoderFactory.h>
#include <GfxRenderer.h>
#include <HalDisplay.h>
#include <HalStorage.h>
#include <ScalableBuiltins.h>

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

#include "../StorageStep.h"
#include "src/activities/reader/BookReadingStats.h"
#include "src/activities/reader/EpubLinkReturnState.h"
#include "src/activities/reader/EpubReaderUtils.h"
#include "src/fontIds.h"

bool ImageDecoderFactory::isFormatSupported(const std::string&) { return false; }
bool ImageDecoderFactory::supportsMemorySource(const std::string&) { return false; }
ImageToFramebufferDecoder* ImageDecoderFactory::getDecoder(const std::string&) { return nullptr; }

int main(int argc, char** argv) {
  if (argc < 2) {
    std::fprintf(stderr, "usage: open_benchmark book.epub [psram|internal] [trace]\n");
    return 2;
  }
  // Readers without PSRAM (X3/X4) cannot keep the ZIP directory in memory.
  const bool psram = argc < 3 || std::strcmp(argv[2], "internal") != 0;
  constexpr int spine = 1;
  storageTrace = argc > 3;
  std::ifstream in(argv[1], std::ios::binary);
  std::vector<uint8_t> book{std::istreambuf_iterator<char>(in), {}};
  if (book.empty()) return 2;
  const std::string path = "/book.epub";
  Storage.put(path, std::move(book));

  HalDisplay display(800, 480);
  GfxRenderer renderer(display);
  renderer.begin();
  renderer.setOrientation(GfxRenderer::Portrait);
  ensureScalableBuiltinFamily(renderer, 1);
  ReaderRenderSpec spec;
  spec.fontId = scalableBuiltinReaderFontId(1, 14);
  spec.viewportWidth = 440;
  spec.viewportHeight = 740;

  if (!psram) fakeheap::external = {0, 0, 0};
  Digest digest;
  int sessions = 0;
  const auto open = [&](const char* name) {
    const auto before = storageStats;
    std::printf("%s\n", name);
    auto epub = std::make_shared<Epub>(path, "/.crosspoint");
    {
      Step step("load book");
      if (!epub->load(true, true, Epub::XLocationLoadMode::Reader)) std::abort();
    }
    {
      // Subset of EpubReaderActivity::onEnter() that builds without the app.
      Step step("position and history");
      EpubReaderUtils::Progress progress;
      if (EpubReaderUtils::loadProgressForReader(*epub, progress)) digest.add(progress.pageNumber);
      EpubLinkReturnState::Position links[EpubLinkReturnState::MAX_DEPTH];
      int depth = 0;
      EpubLinkReturnState::load(epub->getCachePath(), links, depth, epub->getSpineItemsCount());
      digest.add(BookReadingStats::load(epub->getCachePath()).totalReadingSeconds);
    }
    Section section(epub, spine, renderer);
    bool cached = false;
    {
      Step step("find chapter");
      digest.add(epub->getSpineItem(spine).href);
      cached = section.loadSectionFile(spec);
    }
    if (!cached) {
      Step step("prepare first page");
      SectionBuildOptions options;
      options.deferAdvancePrewarm = true;
      if (!section.startBuild(spec, options) || !section.buildSomeMore(1)) std::abort();
    }
    {
      Step step("load first page");
      const auto page = section.loadPage(0);
      if (!page) std::abort();
      digest.add(page->elements.size());
    }
    std::printf("  %-22s %5zu lookups %6zu calls %6zu commands\n", "before first page",
                storageStats.lookups - before.lookups, storageStats.calls - before.calls,
                storageStats.commands - before.commands);
    // Work after the first page: not part of the counts above.
    while (section.isBuilding())
      if (!section.buildSomeMore(8)) std::abort();
    epub->finishReaderOpen(nullptr);
    digest.add(epub->getTitle());
    for (int i = 0; i < epub->getSpineItemsCount(); ++i) {
      const auto item = epub->getSpineItem(i);
      digest.add(item.href);
      digest.add(item.tocIndex);
      digest.add(epub->getCumulativeSpineItemSize(i));
    }
    for (int i = 0; i < epub->getTocItemsCount(); ++i) {
      const auto item = epub->getTocItem(i);
      digest.add(item.title + item.href + item.anchor);
      digest.add(item.spineIndex);
    }
    digest.add(section.pageCount);
    // Leave what a finished session leaves, in both alternating slots.
    for (int i = 0; i < 2; ++i) {
      auto stats = BookReadingStats::load(epub->getCachePath());
      stats.totalReadingSeconds += 60;
      if (!stats.save(epub->getCachePath()) || !EpubReaderUtils::saveProgress(*epub, spine, sessions++, 99))
        std::abort();
    }
  };
  open("first open");
  Storage.removeDir((Epub::cachePathForFilePath(path, "/.crosspoint") + "/layout").c_str());
  open("reopen, new chapter");
  open("reopen, cached chapter");
  for (const auto& [name, file] : Storage.files)
    if (name.ends_with("/book.bin") || name.find("/layout/") != std::string::npos)
      digest.add(file->bytes.data(), file->bytes.size());
  std::printf("digest %016llx\n", (unsigned long long)digest.value);
}

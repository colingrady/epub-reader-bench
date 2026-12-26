// Opens one book for the first time and lays out three chapters from its middle, with the real code over
// in-memory storage. tools/library.py runs it on a whole folder of books.
//
// It prints counts and checksums only. Never print a title, a file name or any text: people run this on their own books.
#include <Epub.h>
#include <Epub/Page.h>
#include <Epub/Section.h>
#include <Epub/converters/ImageDecoderFactory.h>
#include <GfxRenderer.h>
#include <HalDisplay.h>
#include <HalStorage.h>
#include <ScalableBuiltins.h>

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <map>
#include <set>
#include <string>
#include <vector>

#include "../StorageStep.h"

bool ImageDecoderFactory::isFormatSupported(const std::string&) { return false; }
bool ImageDecoderFactory::supportsMemorySource(const std::string&) { return false; }
ImageToFramebufferDecoder* ImageDecoderFactory::getDecoder(const std::string&) { return nullptr; }

int main(int argc, char** argv) {
  if (argc < 2) {
    std::fprintf(stderr, "usage: layout_check book.epub [font size] [psram|internal]\n");
    return 2;
  }
  const int points = argc > 2 ? std::atoi(argv[2]) : 10;
  std::ifstream in(argv[1], std::ios::binary);
  std::vector<uint8_t> bytes{std::istreambuf_iterator<char>(in), {}};
  if (bytes.empty()) return 2;
  const std::string path = "/book.epub";
  Storage.put(path, std::move(bytes));

  HalDisplay display(800, 480);
  GfxRenderer renderer(display);
  renderer.begin();
  renderer.setOrientation(GfxRenderer::Portrait);
  ensureScalableBuiltinFamily(renderer, 1);
  ReaderRenderSpec spec;
  spec.fontId = scalableBuiltinReaderFontId(1, points);
  spec.viewportWidth = 440;
  spec.viewportHeight = 740;
  spec.embeddedStyle = true;
  // Readers without PSRAM (X3/X4) take other paths, such as leaving the ZIP directory on the card.
  if (argc > 3 && std::strcmp(argv[3], "internal") == 0) fakeheap::external = {0, 0, 0};

  const auto before = storageStats;
  const auto epub = std::make_shared<Epub>(path, "/.crosspoint");
  if (!epub->load(true, false, Epub::XLocationLoadMode::Reader)) {
    std::printf("unreadable\n");
    return 0;
  }
  epub->setupCacheDir();
#ifdef AFTER_OPEN  // what the app does next, if a change adds a call there
  AFTER_OPEN;
#endif

  const int count = epub->getSpineItemsCount();
  std::map<int, size_t> words;  // how many words are drawn at each size
  Digest digest;
  int pages = 0;
  bool first = true;
  for (const int spine : std::set<int>{count / 2, count / 3, count * 2 / 3}) {
    Section section(epub, spine, renderer);
    if (!section.startBuild(spec)) continue;
    while (section.isBuilding())
      if (!section.buildSomeMore(8)) break;
    if (first)
      std::printf("work lookups=%zu calls=%zu commands=%zu written=%zu\n", storageStats.lookups - before.lookups,
                  storageStats.calls - before.calls, storageStats.commands - before.commands,
                  storageStats.bytesWritten - before.bytesWritten);
    first = false;
    pages += section.pageCount;
    for (int number = 0; number < section.pageCount; ++number) {
      const auto page = section.loadPage(number);
      if (!page) continue;
      for (const auto& element : page->elements) {
        if (element->getTag() != TAG_PageLine) continue;
        const auto& line = *static_cast<const PageLine&>(*element).getBlock();
        for (uint16_t word = 0; word < line.wordCount(); ++word) {
          const int size = line.wordFontSize(word);
          ++words[size ? size : renderer.getFontPointSize(line.resolvedFontId(renderer, spec.fontId))];
        }
      }
    }
  }
  for (const auto& [name, file] : Storage.files)
    if (name.find("/layout/") != std::string::npos) digest.add(file->bytes.data(), file->bytes.size());
  std::printf("sizes");
  for (const auto& [size, number] : words) std::printf(" %d:%zu", size, number);
  std::printf("\nlayout pages=%d digest=%016llx\n", pages, static_cast<unsigned long long>(digest.value));
}

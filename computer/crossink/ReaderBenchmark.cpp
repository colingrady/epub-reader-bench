// Host benchmark for the CPU side of EPUB reading: chapter layout, cached page
// loading, and glyph drawing with the real parser, renderer and outline fonts.
//
// Absolute times are for this computer, not for a reader. Compare two builds of
// the same benchmark, and read the digest first: equal digests mean both builds
// produced the same page bytes and the same pixels.
#include <Epub.h>
#include <Epub/Page.h>
#include <Epub/converters/ImageDecoderFactory.h>
#include <Epub/css/CssParser.h>
#include <Epub/parsers/ChapterHtmlSlimParser.h>
#include <GfxRenderer.h>
#include <HalDisplay.h>
#include <HalStorage.h>
#include <PrintSerialization.h>
#include <ScalableBuiltins.h>

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

#include "src/fontIds.h"

bool ImageDecoderFactory::isFormatSupported(const std::string&) { return false; }
bool ImageDecoderFactory::supportsMemorySource(const std::string&) { return false; }
ImageToFramebufferDecoder* ImageDecoderFactory::getDecoder(const std::string&) { return nullptr; }

namespace {
using Clock = std::chrono::steady_clock;

// Shuffled English prose, so letter pairs and word lengths stay realistic while
// the text never repeats exactly.
std::string chapter(const int paragraphs) {
  static const char* const words[] = {"the",
                                      "and",
                                      "of",
                                      "to",
                                      "a",
                                      "in",
                                      "that",
                                      "he",
                                      "was",
                                      "it",
                                      "his",
                                      "her",
                                      "with",
                                      "as",
                                      "had",
                                      "for",
                                      "she",
                                      "not",
                                      "at",
                                      "but",
                                      "be",
                                      "on",
                                      "they",
                                      "have",
                                      "him",
                                      "which",
                                      "said",
                                      "from",
                                      "this",
                                      "all",
                                      "were",
                                      "by",
                                      "when",
                                      "we",
                                      "there",
                                      "been",
                                      "their",
                                      "one",
                                      "so",
                                      "an",
                                      "would",
                                      "or",
                                      "if",
                                      "no",
                                      "what",
                                      "little",
                                      "time",
                                      "upon",
                                      "before",
                                      "though",
                                      "through",
                                      "again",
                                      "morning",
                                      "evening",
                                      "thought",
                                      "suddenly",
                                      "remember",
                                      "quietly",
                                      "window",
                                      "garden",
                                      "question",
                                      "Alice",
                                      "Mr.",
                                      "London",
                                      "Water",
                                      "Yesterday",
                                      "Very",
                                      "affection",
                                      "official",
                                      "flight",
                                      "difficulty",
                                      "wouldn’t",
                                      "I’ll",
                                      "it’s",
                                      "“Well”",
                                      "—",
                                      "waffle",
                                      "journey",
                                      "extraordinary",
                                      "correspondence"};
  uint32_t state = 0x2545F491;
  const auto next = [&state](uint32_t limit) {
    state ^= state << 13;
    state ^= state >> 17;
    state ^= state << 5;
    return state % limit;
  };
  std::string out =
      "<?xml version=\"1.0\" encoding=\"UTF-8\"?><html><head><title>t</title></head><body><h1>Chapter</h1>";
  for (int p = 0; p < paragraphs; ++p) {
    out += "<p class=\"body\">";
    const int count = 25 + int(next(90));
    for (int w = 0; w < count; ++w) {
      // Squaring the draw favours the short, common words at the front.
      const uint32_t draw = next(1000);
      const auto* word = words[draw * draw / 1000 * std::size(words) / 1000];
      const uint32_t style = next(60);
      if (style == 0)
        out += std::string("<i>") + word + "</i>";
      else if (style == 1)
        out += std::string("<b>") + word + "</b>";
      else
        out += word;
      out += w + 1 == count ? "." : next(12) == 0 ? ", " : " ";
    }
    out += "</p>\n";
  }
  return out + "</body></html>";
}

struct Digest {
  uint64_t value = 1469598103934665603ull;
  void add(const uint8_t* bytes, size_t count) {
    for (size_t i = 0; i < count; ++i) value = (value ^ bytes[i]) * 1099511628211ull;
  }
};

template <typename Run>
double medianMs(const int rounds, Run&& run) {
  std::vector<double> samples;
  for (int i = 0; i < rounds; ++i) {
    const auto start = Clock::now();
    run();
    samples.push_back(std::chrono::duration<double, std::milli>(Clock::now() - start).count());
  }
  std::sort(samples.begin(), samples.end());
  return samples[samples.size() / 2];
}
}  // namespace

int main(int argc, char** argv) {
  const int rounds = argc > 1 ? std::max(1, std::atoi(argv[1])) : 15;
  HalDisplay display(800, 480);
  GfxRenderer renderer(display);
  renderer.begin();
  renderer.setOrientation(GfxRenderer::Portrait);
  const auto fontStart = Clock::now();
  ensureScalableBuiltinFamily(renderer, 1);
  const double fontMs = std::chrono::duration<double, std::milli>(Clock::now() - fontStart).count();
  const int fontId = scalableBuiltinReaderFontId(1, 14);

  const std::string path = "/chapter.html";
  const std::string html = chapter(400);
  Storage.put(path, html);
  Epub epub;
  CssParser css("/cache");

  Digest digest;
  std::vector<uint32_t> offsets;
  const auto layout = [&] {
    HalFile file;
    Storage.openFileForWrite("BENCH", "/pages.bin", file);
    offsets.clear();
    std::vector<uint8_t> stage(4096);
    ChapterHtmlSlimParser parser(
        epub, path, renderer, fontId, 1.0f, false, false, 0, 440, 740, false, false, false, 0,
        [&](std::unique_ptr<Page> page, uint16_t, uint16_t, uint32_t, uint32_t) {
          offsets.push_back(file.position());
          serialization::BufferedFilePrint out(file, stage.data(), stage.size());
          if (!page->serialize(out) || !out.commit()) std::abort();
        },
        true, "", "", 0, {}, nullptr, &css);
    if (!parser.parseAndBuildPages()) std::abort();
  };
  layout();
  const double layoutMs = medianMs(rounds, layout);
  const auto& bytes = *Storage.files.at("/pages.bin");
  digest.add(bytes.data(), bytes.size());
  const uint64_t pagesDigest = digest.value;

  const auto load = [&](size_t index) {
    HalFile file;
    Storage.openFileForRead("BENCH", "/pages.bin", file);
    file.seek(offsets[index]);
    auto page = Page::deserialize(file);
    if (!page) std::abort();
    return page;
  };
  storageReadCalls = 0;
  for (size_t i = 0; i < offsets.size(); ++i) load(i);
  const double callsPerPage = double(storageReadCalls) / offsets.size();
  const double loadMs = medianMs(rounds, [&] {
    for (size_t i = 0; i < offsets.size(); ++i) load(i);
  });

  std::vector<std::unique_ptr<Page>> pages;
  for (size_t i = 0; i < std::min<size_t>(offsets.size(), 40); ++i) pages.push_back(load(i));
  std::vector<uint8_t> lsb(display.getBufferSize()), msb(display.getBufferSize());
  Digest pixels;
  const auto drawBw = [&](bool record) {
    for (const auto& page : pages) {
      renderer.clearScreen();
      page->renderText(renderer, fontId, 20, 20);
      if (record) pixels.add(display.getFrameBuffer(), display.getBufferSize());
    }
  };
  const auto drawGray = [&](bool record) {
    renderer.setRenderMode(GfxRenderer::GRAYSCALE_LSB);
    for (const auto& page : pages) {
      renderer.beginGrayPairTarget(lsb.data(), msb.data());
      renderer.clearScreen(0x00);
      page->renderText(renderer, fontId, 20, 20);
      renderer.endStripTarget();
      if (record) {
        pixels.add(lsb.data(), lsb.size());
        pixels.add(msb.data(), msb.size());
      }
    }
    renderer.setRenderMode(GfxRenderer::BW);
  };
  drawBw(true);
  drawGray(true);
  const double bwMs = medianMs(rounds, [&] { drawBw(false); });
  const double grayMs = medianMs(rounds, [&] { drawGray(false); });

  std::printf("pages=%zu html=%zu bytes/page=%zu\n", offsets.size(), html.size(), bytes.size() / offsets.size());
  std::printf("fonts    %8.1f us, once\n", fontMs * 1000);
  std::printf("layout   %8.1f us/page\n", layoutMs * 1000 / offsets.size());
  std::printf("load     %8.1f us/page  %.0f storage calls/page\n", loadMs * 1000 / offsets.size(), callsPerPage);
  std::printf("draw bw  %8.1f us/page\n", bwMs * 1000 / pages.size());
  std::printf("draw gray%8.1f us/page\n", grayMs * 1000 / pages.size());
  std::printf("digest pages=%016llx pixels=%016llx\n", (unsigned long long)pagesDigest,
              (unsigned long long)pixels.value);
}

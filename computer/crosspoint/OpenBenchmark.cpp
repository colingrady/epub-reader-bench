// Counts the SD work done to open a book, with CrossPoint's real Epub, ZIP,
// metadata and protection-check code over in-memory storage.
//
// Layout is not included. The digest covers what the reader would receive.
#include <Epub.h>
#include <HalStorage.h>
#include <esp_heap_caps.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

#include "../StorageStep.h"

namespace {
class DigestSink final : public Print {
 public:
  explicit DigestSink(Digest& digest) : digest_(digest) {}
  size_t write(uint8_t value) override { return write(&value, 1); }
  size_t write(const uint8_t* bytes, size_t count) override {
    digest_.add(bytes, count);
    return count;
  }

 private:
  Digest& digest_;
};
}  // namespace

int main(int argc, char** argv) {
  if (argc < 2) {
    std::fprintf(stderr, "usage: open_benchmark book.epub [psram|internal] [trace]\n");
    return 2;
  }
  if (argc > 2 && std::strcmp(argv[2], "internal") == 0) fakeheap::external = {0, 0, 0};
  storageTrace = argc > 3;
  std::ifstream in(argv[1], std::ios::binary);
  std::vector<uint8_t> book{std::istreambuf_iterator<char>(in), {}};
  if (book.empty()) return 2;
  const std::string path = "/book.epub";
  Storage.put(path, std::move(book));

  Digest digest;
  for (const char* name : {"first open", "reopen"}) {
    std::printf("%s\n", name);
    Epub epub(path, "/.crosspoint");
    {
      Step step("load book");
      if (!epub.load(true, true)) std::abort();
    }
    {
      Step step("unpack new chapter");
      DigestSink sink(digest);
      if (!epub.readItemContentsToStream(epub.getSpineItem(epub.getSpineItemsCount() - 3).href, sink, 1024))
        std::abort();
    }
    digest.add(epub.getTitle());
    for (int i = 0; i < epub.getSpineItemsCount(); ++i) {
      const auto item = epub.getSpineItem(i);
      digest.add(item.href);
      digest.add(uint64_t(item.tocIndex));
      digest.add(uint64_t(epub.getCumulativeSpineItemSize(i)));
    }
    for (int i = 0; i < epub.getTocItemsCount(); ++i) {
      const auto item = epub.getTocItem(i);
      digest.add(item.title + item.href + item.anchor);
      digest.add(uint64_t(item.spineIndex));
    }
  }
  for (const auto& [name, file] : Storage.files)
    if (name.ends_with("/book.bin")) digest.add(file->bytes.data(), file->bytes.size());
  std::printf("digest %016llx\n", (unsigned long long)digest.value);
}

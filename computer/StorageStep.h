#pragma once
// Prints the storage work done while it is in scope. Shared by both projects.
#include <HalStorage.h>

#include <cstdio>

class Step {
 public:
  explicit Step(const char* name) : name_(name), before_(storageStats) {
    if (storageTrace) std::printf("%s\n", name);
    storageByPath.clear();
  }
  ~Step() {
    const auto& now = storageStats;
    std::printf("  %-22s %5zu lookups %6zu calls %6zu commands %9zu read %9zu written\n", name_,
                now.lookups - before_.lookups, now.calls - before_.calls, now.commands - before_.commands,
                now.bytesRead - before_.bytesRead, now.bytesWritten - before_.bytesWritten);
    if (storageTrace)
      for (const auto& [path, use] : storageByPath)
        std::printf("    %4zu lookups %6zu calls %5zu commands %8zu read %8zu written  %s\n", use.lookups, use.calls,
                    use.commands, use.bytesRead, use.bytesWritten, path.c_str());
  }

 private:
  const char* name_;
  StorageStats before_;
};

struct Digest {
  uint64_t value = 1469598103934665603ull;
  void add(const void* data, size_t count) {
    const auto* bytes = static_cast<const uint8_t*>(data);
    for (size_t i = 0; i < count; ++i) value = (value ^ bytes[i]) * 1099511628211ull;
  }
  void add(const std::string& text) { add(text.data(), text.size()); }
  void add(uint64_t number) { add(&number, sizeof(number)); }
};

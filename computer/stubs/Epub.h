#pragma once
// The benchmark chapter has no images, so the parser never reads from the book.
#include <cstddef>
#include <cstdint>
#include <string>

class Epub {
 public:
  enum class StreamEarlyStop { Disabled, Probe, Immediate };
  template <typename Output>
  bool readItemContentsToStream(const std::string&, Output&, size_t,
                                StreamEarlyStop = StreamEarlyStop::Disabled) const {
    return false;
  }
  bool extractItemToFile(const std::string&, const std::string&) const { return false; }
  bool getOptimizerImageDimensions(const std::string&, uint16_t&, uint16_t&) const { return false; }
};

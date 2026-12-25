#pragma once
// Memory never runs low here, so there is nothing to clear.
namespace freeink {
class MemoryManager {
 public:
  static MemoryManager& instance() {
    static MemoryManager manager;
    return manager;
  }
  void clearCaches() {}
};
}  // namespace freeink

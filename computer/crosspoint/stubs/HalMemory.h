#pragma once
#include <esp_heap_caps.h>
class HalMemory {
 public:
  struct HeapStats {
    size_t freeBytes, totalBytes, minFreeBytes, largestBlockBytes;
  };
  static HeapStats getDefaultHeap() { return stats(fakeheap::internal); }
  static HeapStats getInternalHeap() { return stats(fakeheap::internal); }
  static HeapStats getPsramHeap() { return stats(fakeheap::external); }

 private:
  static HeapStats stats(const fakeheap::Heap& heap) { return {heap.free, heap.total, heap.free, heap.largest}; }
};

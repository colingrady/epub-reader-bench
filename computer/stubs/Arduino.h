#pragma once
#include <esp_heap_caps.h>

#include <chrono>
#include <cstdint>
#include <cstdlib>
struct EspHostStub {
  void restart() const { std::abort(); }
  uint32_t getFreeHeap() const { return fakeheap::internal.free; }
  uint32_t getMaxAllocHeap() const { return fakeheap::internal.largest; }
};
inline EspHostStub ESP;
inline uint32_t micros() {
  using namespace std::chrono;
  return uint32_t(duration_cast<microseconds>(steady_clock::now().time_since_epoch()).count());
}
inline uint32_t millis() { return micros() / 1000; }
inline void delay(uint32_t) {}

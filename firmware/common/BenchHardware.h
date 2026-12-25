#pragma once
// What the processor and its memory were doing during a timed part.
#include <Arduino.h>
#include <esp_heap_caps.h>
#include <esp_ota_ops.h>
#include <esp_partition.h>

#include <algorithm>
#include <cstdint>
#include <utility>

#if CONFIG_IDF_TARGET_ESP32S3
#include <freertos/xtensa_context.h>
#include <soc/extmem_reg.h>
#endif

namespace bench::hardware {
inline const char* flashMode() {
  switch (ESP.getFlashChipMode()) {
    case FM_QIO:
      return "qio";
    case FM_QOUT:
      return "qout";
    case FM_DIO:
      return "dio";
    case FM_DOUT:
      return "dout";
    default:
      return "slow";
  }
}

// Part of the running firmware, read the way constant data is.
class FlashView {
  esp_partition_mmap_handle_t handle = 0;

 public:
  const uint8_t* data = nullptr;
  explicit FlashView(const size_t bytes) {
    const void* mapped = nullptr;
    const auto* partition = esp_ota_get_running_partition();
    if (partition && esp_partition_mmap(partition, 0, bytes, ESP_PARTITION_MMAP_DATA, &mapped, &handle) == ESP_OK)
      data = static_cast<const uint8_t*>(mapped);
  }
  ~FlashView() {
    if (data) esp_partition_munmap(handle);
  }
  FlashView(const FlashView&) = delete;
  FlashView& operator=(const FlashView&) = delete;
};

// One word from every 32-byte cache line, so nearly all the time goes on fetching lines.
inline void readAll(const uint8_t* data, const size_t bytes) {
  const auto* words = reinterpret_cast<const volatile uint32_t*>(data);
  for (size_t i = 0; i < bytes / sizeof(uint32_t); i += 8) (void)words[i];
}

// How often the processor waited for code or data that was not in its cache. Counted by the ESP32-S3
// itself, for both cores, so work in the background is included.
struct Misses {
  uint32_t code = 0, flash = 0, psram = 0;
#if CONFIG_IDF_TARGET_ESP32S3
  static constexpr bool SUPPORTED = true;
  static Misses now() {
    Misses result;
    result.code = REG_READ(EXTMEM_IBUS_ACS_MISS_CNT_REG);
    result.flash = REG_READ(EXTMEM_DBUS_ACS_FLASH_MISS_CNT_REG);
    result.psram = REG_READ(EXTMEM_DBUS_ACS_SPIRAM_MISS_CNT_REG);
    return result;
  }
#else
  static constexpr bool SUPPORTED = false;
  static Misses now() { return {}; }
#endif
  Misses operator-(const Misses& other) const {
    Misses result;
    result.code = code - other.code;
    result.flash = flash - other.flash;
    result.psram = psram - other.psram;
    return result;
  }
  void operator+=(const Misses& other) {
    code += other.code;
    flash += other.flash;
    psram += other.psram;
  }
};

// Looks about 1,000 times a second at which instruction this core was running, and counts each place.
// Counts go to internal RAM, so that looking does not disturb the cache more than it must.
class Profiler {
#if CONFIG_IDF_TARGET_ESP32S3
  static constexpr size_t SLOTS = 2048;  // a power of two; 16 KB while a part is being profiled
  struct Entry {
    uint32_t address, count;
  };
  Entry* entries = nullptr;
  hw_timer_t* timer = nullptr;
  volatile bool active = false;
  volatile uint32_t taken = 0, missed = 0;

  void IRAM_ATTR look() {
    if (!active) return;
    // The interrupt has just saved the running task's registers on that task's stack, and FreeRTOS
    // keeps the address of that copy as the first word of the task's record.
    const auto* task = reinterpret_cast<const uint32_t*>(xTaskGetCurrentTaskHandle());
    if (!task) return;
    const uint32_t address = static_cast<uint32_t>(reinterpret_cast<const XtExcFrame*>(*task)->pc) & ~uint32_t(15);
    taken = taken + 1;
    uint32_t slot = (address >> 4) * 0x9E3779B1u >> 21;
    for (int tries = 0; tries < 16; ++tries, slot = (slot + 1) & (SLOTS - 1)) {
      if (entries[slot].count && entries[slot].address != address) continue;
      entries[slot].address = address;
      ++entries[slot].count;
      return;
    }
    missed = missed + 1;
  }
  static void IRAM_ATTR onTimer(void* self) { static_cast<Profiler*>(self)->look(); }

 public:
  explicit Profiler(const bool wanted, const bool startNow = true) {
    if (!wanted) return;
    // On the heap because 16 KB is too much for a task's stack, and only while profiling.
    entries = static_cast<Entry*>(heap_caps_calloc(SLOTS, sizeof(Entry), MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT));
    if (!entries) return;
    timer = timerBegin(1000000);
    if (!timer) return;
    timerAttachInterruptArg(timer, onTimer, this);
    active = startNow;
    timerAlarm(timer, 997, true, 0);  // not 1,000, so it cannot keep step with the system's own clock
  }
  ~Profiler() {
    stop();
    heap_caps_free(entries);
  }
  void resume() { active = true; }
  void pause() { active = false; }
  void stop() {
    active = false;
    if (timer) timerEnd(timer);
    timer = nullptr;
  }
  // Puts the busiest first and returns how many places were seen.
  size_t sort() {
    if (!entries) return 0;
    std::sort(entries, entries + SLOTS, [](const Entry& a, const Entry& b) { return a.count > b.count; });
    size_t used = 0;
    while (used < SLOTS && entries[used].count) ++used;
    return used;
  }
  uint32_t address(const size_t i) const { return entries[i].address; }
  uint32_t count(const size_t i) const { return entries[i].count; }
  uint32_t samples() const { return taken; }
  uint32_t lost() const { return missed; }
#else
 public:
  explicit Profiler(bool, bool = true) {}
  void resume() {}
  void pause() {}
  void stop() {}
  size_t sort() { return 0; }
  uint32_t address(size_t) const { return 0; }
  uint32_t count(size_t) const { return 0; }
  uint32_t samples() const { return 0; }
  uint32_t lost() const { return 0; }
#endif
  Profiler(const Profiler&) = delete;
  Profiler& operator=(const Profiler&) = delete;
};
}  // namespace bench::hardware

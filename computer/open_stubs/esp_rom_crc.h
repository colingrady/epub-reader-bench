#pragma once
#include <cstdint>
inline uint32_t esp_rom_crc32_le(uint32_t crc, const uint8_t* bytes, uint32_t count) {
  crc = ~crc;
  while (count--) {
    crc ^= *bytes++;
    for (int bit = 0; bit < 8; ++bit) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1)));
  }
  return ~crc;
}

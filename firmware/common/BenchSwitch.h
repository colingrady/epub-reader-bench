#pragma once
// Test firmware only: chooses between the code before and after a change.
//
//   if (bench::on(bench::New)) { new code } else { old code }
//
// Copied to lib/Memory so that every library can include it.
#include <BenchVariants.h>

#include <cstdint>
#include <cstdlib>

namespace bench {
#if defined(__APPLE__) || defined(__linux__)  // Computer builds choose with the BENCH environment variable.
inline uint8_t enabled = std::getenv("BENCH") ? uint8_t(std::atoi(std::getenv("BENCH"))) : uint8_t(All);
#else
inline uint8_t enabled = All;
#endif
inline bool on(const uint8_t bit) { return (enabled & bit) != 0; }
}  // namespace bench

// Link-only stand-ins: the benchmark book has no cover and no key.
#include <BookKey.h>
#include <CoverToBmpConverter.h>
#include <TrustedTime.h>

bool CoverToBmpConverter::coverFileToBmpFile(const std::string&, const std::string&, int, bool, bool) { return false; }
size_t bookkey::read(const std::string&, uint8_t (&)[MAX_KEY_LEN], int64_t*) { return 0; }
int64_t trustedtime::trustedNow() { return 0; }

// Link-only stand-ins: the benchmark book has no cover, key or loan date.
#include <BookKey.h>
#include <GifToBmpConverter.h>
#include <JpegToBmpConverter.h>
#include <KOReaderSyncClient.h>
#include <PngToBmpConverter.h>
#include <TrustedTime.h>

#include <cstdio>

#include "src/activities/reader/ReadingStatsUtils.h"
#include "src/activities/reader/StatsCounterId.h"
#include "src/sync/ProgressBookIterator.h"

bool KOReaderSyncClient::readerId(char* out, size_t capacity) {
  std::snprintf(out, capacity, "crossink-0123456789ab");
  return true;
}
StatsCounterId StatsCounterId::create() { return {}; }
void ProgressBookIterator::rememberPath(const std::string&, const std::string&) {}
bool ReadingStatsDate::isValid() const { return year != 0; }
void ReadingStatsDate::clear() { year = month = day = 0; }
void recordReadingSpanIntoBuckets(std::array<uint32_t, READING_TIME_BUCKET_COUNT>&,
                                  std::array<uint32_t, READING_DAY_OF_WEEK_COUNT>&, const ReadingStatsDateTime&,
                                  uint32_t) {}
bool getCurrentLocalReadingStatsDateTime(ReadingStatsDateTime&) { return false; }
bool getCurrentLocalDailyReadingDateTime(ReadingStatsDateTime&) { return false; }

size_t bookkey::read(const std::string&, uint8_t (&)[MAX_KEY_LEN], int64_t*) { return 0; }
int64_t trustedtime::trustedNow() { return 0; }
bool GifToBmpConverter::gifFileTo1BitBmpStreamWithSize(FsFile&, Print&, int, int, bool, MonoDither) { return false; }
bool GifToBmpConverter::gifFileToBmpStream(FsFile&, Print&, bool, ImageToneProfile) { return false; }
bool PngToBmpConverter::pngFileTo1BitBmpStreamWithSize(FsFile&, Print&, int, int, bool, MonoDither) { return false; }
bool PngToBmpConverter::pngFileToBmpStream(FsFile&, Print&, bool, ImageToneProfile) { return false; }
bool JpegToBmpConverter::jpegFileTo1BitBmpStreamWithSize(FsFile&, Print&, int, int, bool, MonoDither, bool (*)(void*),
                                                         void*) {
  return false;
}
bool JpegToBmpConverter::jpegFileToBmpStream(FsFile&, Print&, bool, ImageToneProfile) { return false; }
bool JpegToBmpConverter::jpegFileToThumbnailPair(FsFile&, const JpegThumbnailTarget&, const JpegThumbnailTarget&) {
  return false;
}

# See ../README.md.
cmake_minimum_required(VERSION 3.16)
project(ReaderBenchmark C CXX)
set(CMAKE_CXX_STANDARD 20)
if(NOT CMAKE_BUILD_TYPE)
  # The firmware is built with -Os.
  set(CMAKE_BUILD_TYPE MinSizeRel)
endif()

set(REPO_ROOT "" CACHE PATH "CrossInk checkout to measure")
if(NOT EXISTS "${REPO_ROOT}/lib/ScalableFont/HalScalableFont.cpp")
  message(FATAL_ERROR "Set -DREPO_ROOT to a CrossInk checkout with its freeink-sdk submodule")
endif()
if(NOT EXISTS "${REPO_ROOT}/lib/ScalableFont/ScalableAssets.generated.h")
  message(FATAL_ERROR "Build the firmware in that checkout once first (pio run -e x4-pro): it generates the built-in fonts")
endif()
set(SDK ${REPO_ROOT}/freeink-sdk/libs/font/FreeInkFont)
set(LIB ${REPO_ROOT}/lib)

file(GLOB FONT_SOURCES ${SDK}/src/*.c ${SDK}/src/*.cpp ${SDK}/src/freetype/*.c)
file(GLOB SHAPER_SOURCES ${LIB}/OtShaper/*.cpp)
file(GLOB HYPHENATION_SOURCES ${LIB}/Epub/Epub/hyphenation/*.cpp)
add_executable(reader_benchmark ReaderBenchmark.cpp
  ${FONT_SOURCES} ${SHAPER_SOURCES} ${HYPHENATION_SOURCES}
  ${LIB}/ScalableFont/HalScalableFont.cpp ${LIB}/ScalableFont/ScalableBuiltins.cpp
  ${LIB}/GfxRenderer/GfxRenderer.cpp ${LIB}/GfxRenderer/Bitmap.cpp ${LIB}/GfxRenderer/BitmapHelpers.cpp
  ${LIB}/GfxRenderer/FontCacheManager.cpp
  ${LIB}/EpdFont/EpdFont.cpp ${LIB}/EpdFont/EpdFontFamily.cpp ${LIB}/EpdFont/FontDecompressor.cpp
  ${LIB}/EpdFont/SdCardFont.cpp ${LIB}/EpdFont/ComplexShaper.cpp ${LIB}/EpdFont/FlashBlobCache.cpp
  ${LIB}/Epub/Epub/ParsedText.cpp ${LIB}/Epub/Epub/Page.cpp ${LIB}/Epub/Epub/RuledLineLayout.cpp
  ${LIB}/Epub/Epub/htmlEntities.cpp ${LIB}/Epub/Epub/blocks/TextBlock.cpp ${LIB}/Epub/Epub/blocks/ImageBlock.cpp
  ${LIB}/Epub/Epub/css/CssParser.cpp ${LIB}/Epub/Epub/converters/ImageDimsProbe.cpp
  ${LIB}/Epub/Epub/parsers/ChapterHtmlSlimParser.cpp ${LIB}/Epub/Epub/parsers/PreviewBlockLocator.cpp
  ${LIB}/Epub/Epub/tables/CompactTableLayout.cpp
  ${LIB}/Memory/BuildScratch.cpp ${LIB}/InflateReader/InflateReader.cpp
  ${LIB}/Utf8/Utf8.cpp ${LIB}/Utf8/IndicReorder.cpp ${LIB}/MiniBidi/BidiUtils.cpp ${LIB}/MiniBidi/minibidi.c
  ${LIB}/uzlib/src/tinflate.c ${LIB}/uzlib/src/uzlib_checksums.c
  ${LIB}/expat/xmlparse.c ${LIB}/expat/xmlrole.c ${LIB}/expat/xmltok.c)
target_include_directories(reader_benchmark PRIVATE ../stubs
  ${REPO_ROOT}/test/epub_grayscale/raster_stubs
  ${REPO_ROOT}/include ${REPO_ROOT} ${LIB} ${REPO_ROOT}/freeink-sdk/libs/display/FreeInkDisplay/include
  ${LIB}/ScalableFont ${LIB}/GfxRenderer ${LIB}/ScreenCalibration ${LIB}/EpdFont ${LIB}/OtShaper
  ${LIB}/MemoryBudget ${LIB}/HalFlashPartition ${LIB}/HyphenationPack
  ${LIB}/Epub ${LIB}/Epub/Epub ${LIB}/Epub/Epub/parsers ${LIB}/Epub/Epub/css ${LIB}/Epub/Epub/tables
  ${LIB}/Memory ${LIB}/Serialization ${LIB}/Utf8 ${LIB}/MiniBidi ${LIB}/XmlParserUtils
  ${LIB}/miniz/src ${LIB}/InflateReader ${LIB}/uzlib/src ${LIB}/expat
  ${SDK}/include ${SDK}/third_party/freetype/include ${SDK}/third_party/stb)
target_compile_definitions(reader_benchmark PRIVATE FREEINK_FB_PSRAM=1 LOG_LEVEL=0 XML_GE=0 XML_CONTEXT_BYTES=0
  CROSSINK_APP_CAP_TOUCH=1 CROSSINK_APP_CAP_USB_DRIVE=1 CROSSINK_SCALABLE_FONTS=1
  FREEINK_FONT_ENABLE_AUTOHINT=1 FREEINK_FONT_ENABLE_NATIVE_HINTING=1 FREEINK_FONT_ENABLE_MONOCHROME=1
  FREEINK_FONT_ENABLE_CFF=1)
target_compile_options(reader_benchmark PRIVATE -g -w)
# Heap-backed font arenas instead of ESP32 PSRAM.
set_source_files_properties(${LIB}/ScalableFont/HalScalableFont.cpp PROPERTIES COMPILE_DEFINITIONS SIMULATOR=1)

# Counts the SD work before a book's first page. Needs ArduinoJson, which
# PlatformIO downloads with the firmware's libraries.
file(GLOB ARDUINO_JSON_FOUND ${REPO_ROOT}/.pio/libdeps/*/ArduinoJson/src)
if(ARDUINO_JSON_FOUND)
  list(GET ARDUINO_JSON_FOUND 0 ARDUINO_JSON_FOUND)
endif()
set(ARDUINO_JSON "${ARDUINO_JSON_FOUND}" CACHE PATH "ArduinoJson headers")
if(EXISTS ${ARDUINO_JSON}/ArduinoJson.h)
  set(PROTECTION ${REPO_ROOT}/freeink-sdk/libs/book/ContentProtection)
  get_target_property(READER_SOURCES reader_benchmark SOURCES)
  list(REMOVE_ITEM READER_SOURCES ReaderBenchmark.cpp)
  file(GLOB OPEN_PARSERS ${LIB}/Epub/Epub/parsers/*.cpp)
  list(APPEND READER_SOURCES ${OPEN_PARSERS} OpenBenchmark.cpp OpenLinkStubs.cpp
    ${LIB}/Epub/Epub.cpp ${LIB}/Epub/ContentProtection.cpp ${LIB}/Epub/EpubFontContents.cpp
    ${LIB}/Epub/Epub/BookMetadataCache.cpp ${LIB}/Epub/Epub/Section.cpp ${LIB}/Epub/Epub/PreparedEpubLayout.cpp
    ${LIB}/Epub/Epub/image/PxcV2.cpp ${LIB}/ZipFile/ZipFile.cpp ${LIB}/FsHelpers/FsHelpers.cpp ${LIB}/FsHelpers/NaturalSort.cpp
    ${REPO_ROOT}/src/activities/reader/BookReadingStats.cpp
    ${REPO_ROOT}/src/activities/reader/EpubLinkReturnState.cpp ${REPO_ROOT}/src/util/StatsStorage.cpp
    ${REPO_ROOT}/src/sync/SyncFiles.cpp
    ${LIB}/miniz/src/InflateStream.cpp ${LIB}/miniz/src/miniz_impl.c
    ${PROTECTION}/src/ProtectedBook.cpp ${PROTECTION}/src/Zip.cpp ${PROTECTION}/src/vendor/miniz_impl.c)
  list(REMOVE_DUPLICATES READER_SOURCES)
  add_executable(open_benchmark ${READER_SOURCES})
  get_target_property(READER_INCLUDES reader_benchmark INCLUDE_DIRECTORIES)
  list(REMOVE_ITEM READER_INCLUDES ../stubs ${CMAKE_CURRENT_SOURCE_DIR}/../stubs)
  target_include_directories(open_benchmark PRIVATE ../open_stubs ${LIB}/FsHelpers ${LIB}/ZipFile ${ARDUINO_JSON}
    ${PROTECTION}/include ${LIB}/TrustedTime ${LIB}/miniz ${LIB}/miniz/third_party ${LIB}/GifSupport
    ${LIB}/KOReaderSync ${REPO_ROOT}/src ${REPO_ROOT}/src/activities/reader ${LIB}/GifToBmpConverter ${LIB}/JpegToBmpConverter ${LIB}/PngToBmpConverter ${READER_INCLUDES})
  get_target_property(READER_DEFINES reader_benchmark COMPILE_DEFINITIONS)
  # ARDUINO_ARCH_ESP32 enables the real PSRAM checks, answered by esp_heap_caps.h.
  target_compile_definitions(open_benchmark PRIVATE ${READER_DEFINES} ARDUINO_ARCH_ESP32=1)
  target_compile_options(open_benchmark PRIVATE -g -w)

  # Lays out chapters of any book. tools/library.py runs it on a folder of them.
  set(CHECK_SOURCES ${READER_SOURCES})
  list(REMOVE_ITEM CHECK_SOURCES OpenBenchmark.cpp)
  add_executable(layout_check EXCLUDE_FROM_ALL ${CHECK_SOURCES} LayoutCheck.cpp)
  get_target_property(CHECK_INCLUDES open_benchmark INCLUDE_DIRECTORIES)
  target_include_directories(layout_check PRIVATE ${CHECK_INCLUDES})
  target_compile_definitions(layout_check PRIVATE ${READER_DEFINES} ARDUINO_ARCH_ESP32=1)
  set(AFTER_OPEN "" CACHE STRING "A call on `epub` that the app makes after opening a book, if a change adds one")
  if(AFTER_OPEN)
    target_compile_definitions(layout_check PRIVATE "AFTER_OPEN=${AFTER_OPEN}")
  endif()
  target_compile_options(layout_check PRIVATE -O2 -w)
endif()

# See ../README.md.
cmake_minimum_required(VERSION 3.16)
project(OpenBenchmark C CXX)
set(CMAKE_CXX_STANDARD 20)
if(NOT CMAKE_BUILD_TYPE)
  # The firmware is built with -Os.
  set(CMAKE_BUILD_TYPE MinSizeRel)
endif()

set(REPO_ROOT "" CACHE PATH "CrossPoint checkout to measure")
set(LIB ${REPO_ROOT}/lib)
set(SDK ${REPO_ROOT}/freeink-sdk/libs)
set(PROTECTION ${SDK}/book/ContentProtection)
if(NOT EXISTS "${LIB}/Epub/Epub.cpp" OR NOT EXISTS "${PROTECTION}/src/Zip.cpp")
  message(FATAL_ERROR "Set -DREPO_ROOT to a CrossPoint checkout with its freeink-sdk submodule")
endif()

add_executable(open_benchmark OpenBenchmark.cpp OpenLinkStubs.cpp
  ${LIB}/Epub/Epub.cpp ${LIB}/Epub/ContentProtection.cpp ${LIB}/Epub/Epub/BookMetadataCache.cpp
  ${LIB}/Epub/Epub/css/CssParser.cpp ${LIB}/Epub/Epub/htmlEntities.cpp
  ${LIB}/Epub/Epub/parsers/ContainerParser.cpp ${LIB}/Epub/Epub/parsers/ContentOpfParser.cpp
  ${LIB}/Epub/Epub/parsers/TocNavParser.cpp ${LIB}/Epub/Epub/parsers/TocNcxParser.cpp
  ${LIB}/ZipFile/ZipFile.cpp ${LIB}/FsHelpers/FsHelpers.cpp ${LIB}/Utf8/Utf8.cpp
  ${LIB}/Memory/BuildScratch.cpp ${LIB}/Txt/Txt.cpp ${LIB}/Txt/TxtToHtml.cpp
  ${LIB}/miniz/src/InflateStream.cpp ${LIB}/miniz/src/miniz_impl.c
  ${LIB}/expat/xmlparse.c ${LIB}/expat/xmlrole.c ${LIB}/expat/xmltok.c
  ${PROTECTION}/src/ProtectedBook.cpp ${PROTECTION}/src/Zip.cpp ${PROTECTION}/src/vendor/miniz_impl.c)
target_include_directories(open_benchmark PRIVATE stubs ../open_stubs
  ${LIB}/Epub ${LIB}/Epub/Epub ${LIB}/Epub/Epub/parsers ${LIB}/Epub/Epub/css ${LIB}/Memory ${LIB}/Serialization
  ${LIB}/FsHelpers ${LIB}/ZipFile ${LIB}/Utf8 ${LIB}/Txt ${LIB}/Fnv1a ${LIB}/AsciiText ${LIB}/GifSupport
  ${LIB}/CoverToBmpConverter ${LIB}/GfxRenderer ${LIB}/ImageOps ${LIB}/XmlParserUtils ${LIB}/TrustedTime
  ${LIB}/miniz/src ${LIB}/miniz ${LIB}/miniz/third_party ${LIB}/expat
  ${PROTECTION}/include)
target_compile_definitions(open_benchmark PRIVATE LOG_LEVEL=0 XML_GE=0 XML_CONTEXT_BYTES=0 ARDUINO_ARCH_ESP32=1)
target_compile_options(open_benchmark PRIVATE -g -w)

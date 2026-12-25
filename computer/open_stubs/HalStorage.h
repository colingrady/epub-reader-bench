#pragma once
// In-memory storage that records what a reader's SD card would have to do.
// lookups: a path resolved through its directories (open, exists, remove...).
// calls:   file operations; each takes the storage lock on a device.
// blocks:  512-byte reads that miss the driver's single-sector cache, with a
//          run of whole sectors counted as one command.
#include <Print.h>
#include <fcntl.h>

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <vector>

using oflag_t = int;

struct StorageStats {
  size_t lookups = 0, calls = 0, commands = 0, bytesRead = 0, bytesWritten = 0;
};
inline StorageStats storageStats;
inline std::map<std::string, StorageStats> storageByPath;
inline bool storageTrace = false;

class HalFile : public Print {
 public:
  struct Data {
    std::string path;
    std::vector<uint8_t> bytes;
    std::vector<std::string> names = {};  // of a directory's entries
    bool directory = false;
  };
  using Ref = std::shared_ptr<Data>;
  HalFile() = default;
  explicit HalFile(Ref data) : data_(std::move(data)) {}
  bool allocationFailed() const { return false; }
  bool iterationFailed() const { return false; }
  size_t size() const { return data_ ? data_->bytes.size() : 0; }
  size_t fileSize() const { return size(); }
  uint64_t fileSize64() const { return size(); }
  uint32_t modificationTime() const { return note(), 0x5a5a0001; }
  uint32_t creationTime() const { return modificationTime(); }
  bool isDirectory() const { return data_ && data_->directory; }
  int available() const { return note(), data_ ? int(size() - cursor_) : 0; }
  size_t position() const { return note(), cursor_; }
  bool seek(size_t at) {
    note();
    if (!data_ || at > size()) return false;
    cursor_ = at;
    return true;
  }
  bool seek64(uint64_t at) { return seek(at); }
  bool seekSet(size_t at) { return seek(at); }
  bool seekCur(int64_t by) { return seek(cursor_ + by); }
  struct DirectoryPosition {
    size_t offset = 0;
  };
  DirectoryPosition directoryPosition() const { return {}; }
  bool seekDirectoryPosition(const DirectoryPosition&) { return true; }
  HalFile openNextFile() {
    note();
    if (!isDirectory() || cursor_ >= data_->names.size()) return {};
    return HalFile(std::make_shared<Data>(Data{data_->names[cursor_++], {}}));
  }
  size_t getName(char* out, size_t size) const {
    return note(), std::snprintf(out, size, "%s", data_ ? data_->path.c_str() : "");
  }
  void seekEnd() { cursor_ = size(); }
  int read() {
    uint8_t value;
    return read(&value, 1) == 1 ? value : -1;
  }
  int read(void* out, size_t count) {
    note();
    if (!data_) return -1;
    count = std::min(count, size() - cursor_);
    std::memcpy(out, data_->bytes.data() + cursor_, count);
    touch(cursor_, count);
    cursor_ += count;
    storageStats.bytesRead += count;
    storageByPath[data_->path].bytesRead += count;
    return int(count);
  }
  size_t write(uint8_t value) override { return write(&value, 1); }
  size_t write(const uint8_t* in, size_t count) override {
    note();
    if (!data_) return 0;
    if (cursor_ + count > size()) data_->bytes.resize(cursor_ + count);
    if (count) std::memcpy(data_->bytes.data() + cursor_, in, count);
    cursor_ += count;
    storageStats.bytesWritten += count;
    storageByPath[data_->path].bytesWritten += count;
    return count;
  }
  size_t write(const void* in, size_t count) { return write(static_cast<const uint8_t*>(in), count); }
  bool sync() { return note(), true; }
  void flush() { note(); }
  bool close() {
    if (data_) note();
    data_.reset();
    cursor_ = 0;
    return true;
  }
  bool isOpen() const { return bool(data_); }
  explicit operator bool() const { return isOpen(); }

 private:
  void note() const {
    ++storageStats.calls;
    if (data_) ++storageByPath[data_->path].calls;
  }
  void touch(size_t at, size_t count) const {
    const auto command = [&] { ++storageStats.commands, ++storageByPath[data_->path].commands; };
    static const Data* cachedFile = nullptr;
    static size_t cachedSector = 0;
    while (count) {
      const size_t offset = at % 512;
      if (!offset && count >= 512) {
        const size_t whole = count / 512 * 512;
        command();
        at += whole;
        count -= whole;
        continue;
      }
      if (cachedFile != data_.get() || cachedSector != at / 512) command();
      cachedFile = data_.get();
      cachedSector = at / 512;
      const size_t part = std::min(count, 512 - offset);
      at += part;
      count -= part;
    }
  }
  Ref data_;
  size_t cursor_ = 0;
};
using FsFile = HalFile;

class HalStorage {
 public:
  static HalStorage& getInstance() {
    static HalStorage storage;
    return storage;
  }
  std::map<std::string, HalFile::Ref> files;
  std::set<std::string> dirs;
  void put(const std::string& path, std::vector<uint8_t> bytes) {
    files[path] = std::make_shared<HalFile::Data>(HalFile::Data{path, std::move(bytes)});
  }
  HalFile open(const char* path, oflag_t flags = O_RDONLY) {
    lookup("open", path);
    if (dirs.count(path)) return listing(path);
    if (!files.count(path)) {
      if (!(flags & O_CREAT)) return {};
      put(path, {});
    }
    HalFile file(files[path]);
    if (flags & O_APPEND) file.seekEnd();
    return file;
  }
  bool openFileForRead(const char*, const std::string& path, HalFile& file) { return bool(file = open(path.c_str())); }
  bool openFileForWrite(const char*, const std::string& path, HalFile& file) {
    lookup("create", path);
    put(path, {});
    file = HalFile(files[path]);
    return true;
  }
  bool exists(const char* path) {
    lookup("exists", path);
    return files.count(path) || dirs.count(path);
  }
  bool remove(const char* path) {
    lookup("remove", path);
    return files.erase(path) > 0;
  }
  bool rename(const char* from, const char* to) {
    lookup("rename", from);
    const auto it = files.find(from);
    if (it == files.end() || files.count(to)) return false;
    it->second->path = to;
    files[to] = it->second;
    files.erase(from);
    return true;
  }
  bool mkdir(const char* path, bool = true) {
    lookup("mkdir", path);
    dirs.insert(path);
    return true;
  }
  bool ensureDirectoryExists(const char* path) { return exists(path) || mkdir(path); }
  bool removeDir(const char* path) {
    lookup("removeDir", path);
    const std::string prefix = std::string(path) + "/";
    std::erase_if(files, [&](const auto& item) { return item.first.starts_with(prefix); });
    dirs.erase(path);
    return true;
  }
  bool rmdir(const char* path) { return removeDir(path); }
  bool syncFilesystem() { return true; }

 private:
  HalFile listing(const std::string& path) const {
    std::set<std::string> names;
    const auto add = [&](const std::string& entry) {
      if (entry.starts_with(path + "/"))
        names.insert(entry.substr(path.size() + 1).substr(0, entry.find('/', path.size() + 1) - path.size() - 1));
    };
    for (const auto& [name, file] : files) add(name);
    for (const auto& name : dirs) add(name);
    return HalFile(std::make_shared<HalFile::Data>(HalFile::Data{path, {}, {names.begin(), names.end()}, true}));
  }
  static void lookup(const char* what, const std::string& path) {
    ++storageStats.lookups;
    ++storageByPath[path].lookups;
    if (storageTrace) std::printf("  %-9s %s\n", what, path.c_str());
  }
};
#define Storage HalStorage::getInstance()

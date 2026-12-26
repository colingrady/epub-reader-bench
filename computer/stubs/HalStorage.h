#pragma once
// In-memory storage that counts file calls. On a device every call takes the
// storage lock, so the count is a portable measure of read-path overhead.
#include <Print.h>

#include <algorithm>
#include <cstdint>
#include <cstring>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

using oflag_t = int;
#ifndef O_RDONLY
#define O_RDONLY 0
#define O_RDWR 2
#endif

inline size_t storageReadCalls = 0;

class HalFile : public Print {
 public:
  using Bytes = std::shared_ptr<std::vector<uint8_t>>;
  HalFile() = default;
  explicit HalFile(Bytes data) : data_(std::move(data)) {}
  bool allocationFailed() const { return false; }
  size_t size() const { return data_ ? data_->size() : 0; }
  size_t fileSize() const { return size(); }
  uint32_t modificationTime() const { return 0x5a5a0001; }
  int available() const {
    ++storageReadCalls;
    return data_ ? int(data_->size() - cursor_) : 0;
  }
  size_t position() const { return cursor_; }
  bool seek(size_t at) {
    if (!data_ || at > data_->size()) return false;
    cursor_ = at;
    return true;
  }
  bool seekSet(size_t at) { return seek(at); }
  bool seekCur(int64_t by) { return seek(cursor_ + by); }
  int read() {
    uint8_t value;
    return read(&value, 1) == 1 ? value : -1;
  }
  int read(void* out, size_t count) {
    ++storageReadCalls;
    if (!data_) return -1;
    count = std::min(count, data_->size() - cursor_);
    std::memcpy(out, data_->data() + cursor_, count);
    cursor_ += count;
    return int(count);
  }
  size_t write(uint8_t value) override { return write(&value, 1); }
  size_t write(const uint8_t* in, size_t count) override {
    if (!data_) return 0;
    if (cursor_ + count > data_->size()) data_->resize(cursor_ + count);
    std::memcpy(data_->data() + cursor_, in, count);
    cursor_ += count;
    return count;
  }
  size_t write(const void* in, size_t count) { return write(static_cast<const uint8_t*>(in), count); }
  bool sync() { return true; }
  void flush() {}
  bool close() {
    data_.reset();
    cursor_ = 0;
    return true;
  }
  bool isOpen() const { return bool(data_); }
  explicit operator bool() const { return isOpen(); }

 private:
  Bytes data_;
  size_t cursor_ = 0;
};
using FsFile = HalFile;

class HalStorage {
 public:
  static HalStorage& getInstance() {
    static HalStorage storage;
    return storage;
  }
  std::unordered_map<std::string, HalFile::Bytes> files;
  void put(const std::string& path, const std::string& text) {
    files[path] = std::make_shared<std::vector<uint8_t>>(text.begin(), text.end());
  }
  HalFile open(const char* path, oflag_t = O_RDONLY) {
    const auto it = files.find(path);
    return it == files.end() ? HalFile{} : HalFile(it->second);
  }
  bool openFileForRead(const char*, const std::string& path, HalFile& file) {
    file = open(path.c_str());
    return bool(file);
  }
  bool openFileForWrite(const char*, const std::string& path, HalFile& file) {
    file = HalFile(files[path] = std::make_shared<std::vector<uint8_t>>());
    return true;
  }
  bool exists(const char* path) const { return files.contains(path); }
  bool remove(const char* path) { return files.erase(path) > 0; }
  bool rename(const char* from, const char* to) {
    const auto it = files.find(from);
    if (it == files.end()) return false;
    files[to] = it->second;
    files.erase(from);
    return true;
  }
  bool mkdir(const char*, bool = true) { return true; }
};
#define Storage HalStorage::getInstance()

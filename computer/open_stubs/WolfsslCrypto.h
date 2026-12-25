#pragma once
// The benchmark book is not protected, so no key is ever used.
#include <Crypto.h>
namespace freeink::content {
class WolfsslCrypto : public Crypto {
 public:
  int32_t rsaPrivateRaw(const uint8_t*, size_t, const uint8_t*, size_t, uint8_t*, size_t) override { return -1; }
  bool aes128CbcDecrypt(const uint8_t[16], const uint8_t[16], const uint8_t*, size_t, uint8_t*) override {
    return false;
  }
  void sha1(const uint8_t*, size_t, uint8_t[20]) override {}
  void sha256(const uint8_t*, size_t, uint8_t[32]) override {}
  bool rsaGenerate(RsaKeyPairDer*) override { return false; }
  bool rsaPublicEncrypt(const uint8_t*, size_t, const uint8_t*, size_t, uint8_t*, size_t, size_t*) override {
    return false;
  }
  bool rsaPrivateSignRaw(const uint8_t*, size_t, const uint8_t[20], uint8_t[128]) override { return false; }
  bool aes128CbcEncrypt(const uint8_t[16], const uint8_t[16], const uint8_t*, size_t, uint8_t*) override {
    return false;
  }
  bool pkcs12Extract(const uint8_t*, size_t, const std::string&, std::vector<uint8_t>*,
                     std::vector<uint8_t>*) override {
    return false;
  }
  void randomBytes(uint8_t*, size_t) override {}
};
}  // namespace freeink::content

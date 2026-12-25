#pragma once
#include <string>
class String : public std::string {
 public:
  using std::string::string;
  String() = default;
};

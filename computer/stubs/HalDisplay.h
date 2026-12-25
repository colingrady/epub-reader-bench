#pragma once
// The raster-test display plus the one method device builds also need.
#define HalDisplay RasterTestDisplay
#include "../../epub_grayscale/raster_stubs/HalDisplay.h"
#undef HalDisplay
class HalDisplay : public RasterTestDisplay {
 public:
  using RasterTestDisplay::RasterTestDisplay;
  bool bootLogoPending() const { return false; }
};

#pragma once

#include "../config/Types.h"

namespace ulcs {

class MovingAverageFilter {
public:
  void update(const PressureReading input[4]);
  void output(PressureReading filtered[4]) const;

private:
  float windows[4][8] = {{0}};
  uint8_t cursor = 0;
  bool filled = false;
  PressureReading latest[4];
};

}

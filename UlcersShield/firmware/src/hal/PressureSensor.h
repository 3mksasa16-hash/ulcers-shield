#pragma once

#include "../config/Types.h"

namespace ulcs {

class PressureSensorArray {
public:
  void begin();
  void readAll(PressureReading readings[4]);

private:
  float normalize(uint8_t index, uint16_t raw) const;
  bool isValid(uint16_t raw) const;
};

}

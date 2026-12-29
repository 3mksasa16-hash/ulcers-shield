#pragma once

#include "../config/Types.h"

namespace ulcs {

class TemperatureSensor {
public:
  void begin();
  EnvironmentReading read();
};

}

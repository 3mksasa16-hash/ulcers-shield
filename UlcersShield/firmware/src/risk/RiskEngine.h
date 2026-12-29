#pragma once

#include "../config/Types.h"

namespace ulcs {

class RiskEngine {
public:
  RiskScores evaluate(const PressureReading readings[4], const EnvironmentReading& environment, bool sensorFault);

private:
  uint32_t highPressureSinceMs = 0;
  float clamp(float value) const;
  RiskLevel levelFor(float overall, float peak, bool fault) const;
};

const char* riskLevelToString(RiskLevel level);

}

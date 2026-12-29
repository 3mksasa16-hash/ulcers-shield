#pragma once

#include "../config/Types.h"
#include "../risk/RiskEngine.h"

namespace ulcs {

class TelemetryClient {
public:
  void begin(const char* baseUrl);
  bool sendTelemetry(const PressureReading readings[4], const EnvironmentReading& environment, const RiskScores& risk, const SystemStatus& status, uint32_t sequence);
  bool sendHeartbeat(const SystemStatus& status);

private:
  const char* apiBaseUrl = nullptr;
};

}

#pragma once

#include "risk.h"
#include "sensors.h"

class TelemetryClient {
public:
  bool sendTelemetry(const SensorReading readings[4], const EnvironmentReading& environment, const LocalRiskState& risk, const DeviceStatus& status, uint32_t sequence);
  bool sendHeartbeat(const DeviceStatus& status);
};

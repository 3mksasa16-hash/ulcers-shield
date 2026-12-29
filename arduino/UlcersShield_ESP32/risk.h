#pragma once

#include "sensors.h"

enum class LocalRiskLevel { Low, Medium, High, Emergency };

struct LocalRiskState {
  float pressureScore;
  float durationScore;
  float temperatureScore;
  float movementScore;
  float trendScore;
  float distributionScore;
  float overallScore;
  LocalRiskLevel level;
};

struct DeviceStatus {
  const char* deviceState;
  int wifiRssi;
  uint32_t uptimeSeconds;
  bool sensorFault;
  bool communicationFault;
};

const char* riskLevelName(LocalRiskLevel level);
LocalRiskState evaluateLocalRisk(const SensorReading readings[4], const EnvironmentReading& environment, bool sensorFault);

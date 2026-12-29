#pragma once

#include <stdint.h>

namespace ulcs {

enum class RiskLevel { Low, Medium, High, Emergency };
enum class DeviceState { BOOTING, CALIBRATING, MONITORING, ELEVATED_RISK, OFFLINE_MODE, FAULT, SAFE_MODE };

struct PressureReading {
  const char* sensorId;
  const char* zone;
  uint16_t raw;
  float normalized;
  bool valid;
};

struct EnvironmentReading {
  bool available;
  float temperatureC;
  float humidityPercent;
};

struct RiskScores {
  float pressureScore;
  float durationScore;
  float temperatureScore;
  float movementScore;
  float trendScore;
  float distributionScore;
  float overallScore;
  RiskLevel level;
};

struct SystemStatus {
  DeviceState deviceState;
  int wifiRssi;
  uint32_t uptimeSeconds;
  bool simulationMode;
  bool sensorFault;
  bool communicationFault;
};

}

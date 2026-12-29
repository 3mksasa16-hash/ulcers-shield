#include "RiskEngine.h"
#include "../config/SystemConfig.h"
#include <Arduino.h>

namespace ulcs {

float RiskEngine::clamp(float value) const {
  if (value < 0.0f) return 0.0f;
  if (value > 1.0f) return 1.0f;
  return value;
}

RiskLevel RiskEngine::levelFor(float overall, float peak, bool fault) const {
  if (fault) return RiskLevel::Emergency;
  if (overall >= 0.85f || peak >= PRESSURE_CRITICAL_THRESHOLD) return RiskLevel::Emergency;
  if (overall >= 0.65f || peak >= PRESSURE_HIGH_THRESHOLD) return RiskLevel::High;
  if (overall >= 0.40f || peak >= PRESSURE_WARNING_THRESHOLD) return RiskLevel::Medium;
  return RiskLevel::Low;
}

RiskScores RiskEngine::evaluate(const PressureReading readings[4], const EnvironmentReading& environment, bool sensorFault) {
  float peak = 0.0f;
  float minValue = 1.0f;
  float mean = 0.0f;
  for (uint8_t index = 0; index < PRESSURE_SENSOR_COUNT; ++index) {
    peak = max(peak, readings[index].normalized);
    minValue = min(minValue, readings[index].normalized);
    mean += readings[index].normalized;
    sensorFault = sensorFault || !readings[index].valid;
  }
  mean /= PRESSURE_SENSOR_COUNT;
  bool sustained = peak >= PRESSURE_HIGH_THRESHOLD;
  if (sustained && highPressureSinceMs == 0) highPressureSinceMs = millis();
  if (!sustained) highPressureSinceMs = 0;
  float pressureScore = peak >= PRESSURE_WARNING_THRESHOLD ? clamp((peak - PRESSURE_WARNING_THRESHOLD) / (1.0f - PRESSURE_WARNING_THRESHOLD)) : clamp(peak / PRESSURE_WARNING_THRESHOLD * 0.45f);
  float durationScore = highPressureSinceMs == 0 ? 0.0f : clamp(static_cast<float>(millis() - highPressureSinceMs) / static_cast<float>(SUSTAINED_PRESSURE_SECONDS * 1000UL));
  float temperatureScore = 0.0f;
  if (environment.available) {
    if (environment.temperatureC >= TEMPERATURE_CRITICAL_C) temperatureScore = 1.0f;
    else if (environment.temperatureC >= TEMPERATURE_WARNING_C) temperatureScore = clamp((environment.temperatureC - TEMPERATURE_WARNING_C) / (TEMPERATURE_CRITICAL_C - TEMPERATURE_WARNING_C));
  }
  float movementScore = clamp(1.0f - (peak - minValue));
  float distributionScore = clamp((peak - minValue) * 1.2f);
  float trendScore = clamp(mean * 0.35f + pressureScore * 0.65f);
  float overall = sensorFault ? 1.0f : clamp(pressureScore * 0.38f + durationScore * 0.22f + temperatureScore * 0.12f + movementScore * 0.10f + trendScore * 0.10f + distributionScore * 0.08f);
  return {pressureScore, durationScore, temperatureScore, movementScore, trendScore, distributionScore, overall, levelFor(overall, peak, sensorFault)};
}

const char* riskLevelToString(RiskLevel level) {
  switch (level) {
    case RiskLevel::Low: return "LOW";
    case RiskLevel::Medium: return "MEDIUM";
    case RiskLevel::High: return "HIGH";
    case RiskLevel::Emergency: return "EMERGENCY";
  }
  return "LOW";
}

}

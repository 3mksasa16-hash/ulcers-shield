#include "risk.h"
#include "config.h"
#include "sensors.h"

#include <Arduino.h>

static float clamp01(float value) { return constrain(value, 0.0f, 1.0f); }
static uint32_t highPressureSinceMs = 0;

const char* riskLevelName(LocalRiskLevel level) {
  switch (level) {
    case LocalRiskLevel::Low: return "LOW";
    case LocalRiskLevel::Medium: return "MEDIUM";
    case LocalRiskLevel::High: return "HIGH";
    case LocalRiskLevel::Emergency: return "EMERGENCY";
  }
  return "LOW";
}

LocalRiskState evaluateLocalRisk(const SensorReading readings[4], const EnvironmentReading& environment, bool sensorFault) {
  float peak = 0.0f;
  float minimum = 1.0f;
  float mean = 0.0f;
  for (uint8_t index = 0; index < PRESSURE_SENSOR_COUNT; ++index) {
    peak = max(peak, readings[index].normalized);
    minimum = min(minimum, readings[index].normalized);
    mean += readings[index].normalized;
    sensorFault = sensorFault || !readings[index].valid;
  }
  mean /= PRESSURE_SENSOR_COUNT;
  const bool sustained = peak >= PRESSURE_HIGH_THRESHOLD;
  if (sustained && highPressureSinceMs == 0) highPressureSinceMs = millis();
  if (!sustained) highPressureSinceMs = 0;
  const float pressureScore = peak >= PRESSURE_WARNING_THRESHOLD ? clamp01((peak - PRESSURE_WARNING_THRESHOLD) / (1.0f - PRESSURE_WARNING_THRESHOLD)) : clamp01(peak / PRESSURE_WARNING_THRESHOLD * 0.45f);
  const float durationScore = highPressureSinceMs == 0 ? 0.0f : clamp01(static_cast<float>(millis() - highPressureSinceMs) / static_cast<float>(SUSTAINED_PRESSURE_SECONDS * 1000UL));
  float temperatureScore = 0.0f;
  if (environment.available) {
    if (environment.temperatureC >= TEMPERATURE_CRITICAL_C) temperatureScore = 1.0f;
    else if (environment.temperatureC >= TEMPERATURE_WARNING_C) temperatureScore = clamp01((environment.temperatureC - TEMPERATURE_WARNING_C) / (TEMPERATURE_CRITICAL_C - TEMPERATURE_WARNING_C));
  }
  const float movementScore = clamp01(1.0f - (peak - minimum));
  const float distributionScore = clamp01((peak - minimum) * 1.2f);
  const float trendScore = clamp01(mean * 0.35f + pressureScore * 0.65f);
  const float overall = sensorFault ? 1.0f : clamp01(pressureScore * 0.38f + durationScore * 0.22f + temperatureScore * 0.12f + movementScore * 0.10f + trendScore * 0.10f + distributionScore * 0.08f);
  LocalRiskLevel level = LocalRiskLevel::Low;
  if (sensorFault || overall >= 0.85f || peak >= PRESSURE_CRITICAL_THRESHOLD) level = LocalRiskLevel::Emergency;
  else if (overall >= 0.65f || peak >= PRESSURE_HIGH_THRESHOLD) level = LocalRiskLevel::High;
  else if (overall >= 0.40f || peak >= PRESSURE_WARNING_THRESHOLD) level = LocalRiskLevel::Medium;
  return {pressureScore, durationScore, temperatureScore, movementScore, trendScore, distributionScore, overall, level};
}


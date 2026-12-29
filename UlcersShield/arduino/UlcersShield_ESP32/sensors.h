#pragma once

#include <Arduino.h>

struct SensorReading {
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

void beginSensors();
void readPressureSensors(SensorReading readings[4]);
void filterPressureSensors(const SensorReading raw[4], SensorReading filtered[4]);
EnvironmentReading readEnvironment();

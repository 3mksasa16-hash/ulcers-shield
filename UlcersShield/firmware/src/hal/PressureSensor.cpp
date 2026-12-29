#include "PressureSensor.h"
#include "../config/SystemConfig.h"
#include <Arduino.h>

namespace ulcs {

void PressureSensorArray::begin() {
  analogReadResolution(12);
  for (uint8_t index = 0; index < PRESSURE_SENSOR_COUNT; ++index) {
    pinMode(PRESSURE_PINS[index], INPUT);
  }
}

void PressureSensorArray::readAll(PressureReading readings[4]) {
  for (uint8_t index = 0; index < PRESSURE_SENSOR_COUNT; ++index) {
    uint16_t raw = analogRead(PRESSURE_PINS[index]);
    readings[index] = {PRESSURE_IDS[index], PRESSURE_ZONES[index], raw, normalize(index, raw), isValid(raw)};
  }
}

float PressureSensorArray::normalize(uint8_t index, uint16_t raw) const {
  if (index >= PRESSURE_SENSOR_COUNT || raw <= PRESSURE_BASELINE_ADC[index]) return 0.0f;
  uint16_t minAdc = PRESSURE_MIN_ADC[index] > PRESSURE_BASELINE_ADC[index] ? PRESSURE_MIN_ADC[index] : PRESSURE_BASELINE_ADC[index];
  uint16_t maxAdc = PRESSURE_MAX_ADC[index] > minAdc ? PRESSURE_MAX_ADC[index] : minAdc + 1;
  if (raw <= minAdc) return 0.0f;
  if (raw >= maxAdc) return 1.0f;
  float normalized = static_cast<float>(raw - minAdc) / static_cast<float>(maxAdc - minAdc);
  normalized = normalized * PRESSURE_GAIN[index] + PRESSURE_OFFSET[index];
  return constrain(normalized, 0.0f, 1.0f);
}

bool PressureSensorArray::isValid(uint16_t raw) const {
  return raw >= ADC_MIN_VALID && raw <= ADC_MAX_VALID;
}

}

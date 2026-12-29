#include "sensors.h"
#include "config.h"

#include <Arduino.h>

#if ULCS_ENABLE_DHT11
#include <DHT.h>
static DHT dht(DHT_PIN, DHT11);
#endif

static float filterWindows[PRESSURE_SENSOR_COUNT][FILTER_WINDOW] = {{0.0f}};
static uint8_t filterCursor = 0;
static bool filterFilled = false;

static float normalizePressure(uint8_t index, uint16_t raw) {
  if (index >= PRESSURE_SENSOR_COUNT || raw <= PRESSURE_BASELINE_ADC[index]) return 0.0f;
  const uint16_t minimum = PRESSURE_MIN_ADC[index] > PRESSURE_BASELINE_ADC[index] ? PRESSURE_MIN_ADC[index] : PRESSURE_BASELINE_ADC[index];
  const uint16_t maximum = PRESSURE_MAX_ADC[index] > minimum ? PRESSURE_MAX_ADC[index] : minimum + 1;
  if (raw <= minimum) return 0.0f;
  if (raw >= maximum) return 1.0f;
  float value = static_cast<float>(raw - minimum) / static_cast<float>(maximum - minimum);
  value = value * PRESSURE_GAIN[index] + PRESSURE_OFFSET[index];
  return constrain(value, 0.0f, 1.0f);
}

void beginSensors() {
  analogReadResolution(12);
  for (uint8_t index = 0; index < PRESSURE_SENSOR_COUNT; ++index) pinMode(PRESSURE_PINS[index], INPUT);
#if ULCS_ENABLE_DHT11
  dht.begin();
#endif
}

void readPressureSensors(SensorReading readings[4]) {
  for (uint8_t index = 0; index < PRESSURE_SENSOR_COUNT; ++index) {
    const uint16_t raw = analogRead(PRESSURE_PINS[index]);
    readings[index] = {PRESSURE_IDS[index], PRESSURE_ZONES[index], raw, normalizePressure(index, raw), raw >= ADC_MIN_VALID && raw <= ADC_MAX_VALID};
  }
}

void filterPressureSensors(const SensorReading raw[4], SensorReading filtered[4]) {
  for (uint8_t index = 0; index < PRESSURE_SENSOR_COUNT; ++index) filterWindows[index][filterCursor] = raw[index].normalized;
  filterCursor = (filterCursor + 1) % FILTER_WINDOW;
  if (filterCursor == 0) filterFilled = true;
  const uint8_t count = filterFilled ? FILTER_WINDOW : (filterCursor == 0 ? 1 : filterCursor);
  for (uint8_t sensor = 0; sensor < PRESSURE_SENSOR_COUNT; ++sensor) {
    filtered[sensor] = raw[sensor];
    float sum = 0.0f;
    for (uint8_t index = 0; index < count; ++index) sum += filterWindows[sensor][index];
    filtered[sensor].normalized = sum / count;
  }
}

EnvironmentReading readEnvironment() {
#if ULCS_ENABLE_DHT11
  const float temperature = dht.readTemperature();
  const float humidity = dht.readHumidity();
  if (isnan(temperature) || isnan(humidity)) return {false, 0.0f, 0.0f};
  return {true, temperature, humidity};
#else
  return {false, 0.0f, 0.0f};
#endif
}

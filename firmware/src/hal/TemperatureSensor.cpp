#include "TemperatureSensor.h"
#include "../config/SystemConfig.h"
#include <Arduino.h>

#if ULCS_ENABLE_DHT11
#include <DHT.h>
static DHT dht(ulcs::DHT_PIN, DHT11);
#endif

namespace ulcs {

void TemperatureSensor::begin() {
#if ULCS_ENABLE_DHT11
  dht.begin();
#endif
}

EnvironmentReading TemperatureSensor::read() {
#if ULCS_ENABLE_DHT11
  float temperature = dht.readTemperature();
  float humidity = dht.readHumidity();
  if (isnan(temperature) || isnan(humidity)) {
    return {false, 0.0f, 0.0f};
  }
  return {true, temperature, humidity};
#else
  return {false, 0.0f, 0.0f};
#endif
}

}

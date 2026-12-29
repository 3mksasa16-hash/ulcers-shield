#pragma once

#include <stdint.h>

// Historical record: ESP32 reference settings. These GPIOs do not apply to Pico W.

#ifndef ULCS_API_BASE_URL
#define ULCS_API_BASE_URL "http://192.168.1.10:8000/api/v1"
#endif
#ifndef ULCS_WIFI_SSID
#define ULCS_WIFI_SSID "CHANGE_ME_WIFI_SSID"
#endif
#ifndef ULCS_WIFI_PASSWORD
#define ULCS_WIFI_PASSWORD "CHANGE_ME_WIFI_PASSWORD"
#endif

namespace ulcs {

constexpr const char* FIRMWARE_VERSION = "0.1.0";
constexpr const char* DEVICE_ID = "esp32-ulcersshield-001";
constexpr const char* API_BASE_URL = ULCS_API_BASE_URL;

constexpr uint8_t PRESSURE_SENSOR_COUNT = 4;
constexpr uint8_t PRESSURE_PINS[PRESSURE_SENSOR_COUNT] = {34, 35, 32, 33};
constexpr const char* PRESSURE_IDS[PRESSURE_SENSOR_COUNT] = {"P1", "P2", "P3", "P4"};
constexpr const char* PRESSURE_ZONES[PRESSURE_SENSOR_COUNT] = {"upper_left", "upper_right", "lower_left", "lower_right"};

constexpr uint8_t DHT_PIN = 25;

constexpr uint16_t ADC_MIN_VALID = 10;
constexpr uint16_t ADC_MAX_VALID = 4085;
constexpr uint16_t ADC_MAX = 4095;
constexpr uint8_t FILTER_WINDOW = 8;

constexpr uint16_t PRESSURE_BASELINE_ADC[PRESSURE_SENSOR_COUNT] = {120, 120, 120, 120};
constexpr uint16_t PRESSURE_MIN_ADC[PRESSURE_SENSOR_COUNT] = {120, 120, 120, 120};
constexpr uint16_t PRESSURE_MAX_ADC[PRESSURE_SENSOR_COUNT] = {3900, 3900, 3900, 3900};
constexpr float PRESSURE_GAIN[PRESSURE_SENSOR_COUNT] = {1.0f, 1.0f, 1.0f, 1.0f};
constexpr float PRESSURE_OFFSET[PRESSURE_SENSOR_COUNT] = {0.0f, 0.0f, 0.0f, 0.0f};

constexpr uint32_t SENSOR_TASK_PERIOD_MS = 500;
constexpr uint32_t FILTER_TASK_PERIOD_MS = 500;
constexpr uint32_t RISK_TASK_PERIOD_MS = 1000;
constexpr uint32_t COMMUNICATION_TASK_PERIOD_MS = 5000;
constexpr uint32_t DIAGNOSTICS_TASK_PERIOD_MS = 10000;
constexpr uint32_t HEARTBEAT_PERIOD_MS = 15000;

constexpr float PRESSURE_WARNING_THRESHOLD = 0.65f;
constexpr float PRESSURE_HIGH_THRESHOLD = 0.80f;
constexpr float PRESSURE_CRITICAL_THRESHOLD = 0.90f;
constexpr float TEMPERATURE_WARNING_C = 30.0f;
constexpr float TEMPERATURE_CRITICAL_C = 34.0f;
constexpr uint32_t SUSTAINED_PRESSURE_SECONDS = 120;

}

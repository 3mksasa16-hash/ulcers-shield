#pragma once

#include <Arduino.h>

// Historical record: ESP32 reference settings. These GPIOs do not apply to Pico W.

// Edit these local development values before uploading. Never commit real credentials.
static const char WIFI_SSID[] = "CHANGE_ME_WIFI_SSID";
static const char WIFI_PASSWORD[] = "CHANGE_ME_WIFI_PASSWORD";
static const char BRIDGE_SERVER_HOST[] = "192.168.1.10";
static constexpr uint16_t BRIDGE_SERVER_PORT = 8765;
static const char DEVICE_ID[] = "esp32-ulcersshield-001";

// Existing Ulcers Shield ESP32-WROOM-32 pin mapping.
static constexpr uint8_t PRESSURE_SENSOR_COUNT = 4;
static constexpr uint8_t PRESSURE_PINS[PRESSURE_SENSOR_COUNT] = {34, 35, 32, 33};
static const char* const PRESSURE_IDS[PRESSURE_SENSOR_COUNT] = {"P1", "P2", "P3", "P4"};
static const char* const PRESSURE_ZONES[PRESSURE_SENSOR_COUNT] = {"upper_left", "upper_right", "lower_left", "lower_right"};

static constexpr uint8_t DHT_PIN = 25;

// Set to 1 only when the optional DHT11 is physically installed.
#define ULCS_ENABLE_DHT11 0

static constexpr uint16_t ADC_MIN_VALID = 10;
static constexpr uint16_t ADC_MAX_VALID = 4085;
static constexpr uint16_t ADC_MAX = 4095;
static constexpr uint8_t FILTER_WINDOW = 8;

static constexpr uint16_t PRESSURE_BASELINE_ADC[PRESSURE_SENSOR_COUNT] = {120, 120, 120, 120};
static constexpr uint16_t PRESSURE_MIN_ADC[PRESSURE_SENSOR_COUNT] = {120, 120, 120, 120};
static constexpr uint16_t PRESSURE_MAX_ADC[PRESSURE_SENSOR_COUNT] = {3900, 3900, 3900, 3900};
static constexpr float PRESSURE_GAIN[PRESSURE_SENSOR_COUNT] = {1.0f, 1.0f, 1.0f, 1.0f};
static constexpr float PRESSURE_OFFSET[PRESSURE_SENSOR_COUNT] = {0.0f, 0.0f, 0.0f, 0.0f};

static constexpr float PRESSURE_WARNING_THRESHOLD = 0.65f;
static constexpr float PRESSURE_HIGH_THRESHOLD = 0.80f;
static constexpr float PRESSURE_CRITICAL_THRESHOLD = 0.90f;
static constexpr float TEMPERATURE_WARNING_C = 30.0f;
static constexpr float TEMPERATURE_CRITICAL_C = 34.0f;
static constexpr uint32_t SUSTAINED_PRESSURE_SECONDS = 120;

static constexpr uint32_t SENSOR_INTERVAL_MS = 500;
static constexpr uint32_t TELEMETRY_INTERVAL_MS = 5000;
static constexpr uint32_t HEARTBEAT_INTERVAL_MS = 15000;

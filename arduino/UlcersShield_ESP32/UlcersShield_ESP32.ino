#include <Arduino.h>
#include <WiFi.h>

#include "config.h"
#include "risk.h"
#include "sensors.h"
#include "telemetry.h"

static SensorReading rawReadings[PRESSURE_SENSOR_COUNT];
static SensorReading filteredReadings[PRESSURE_SENSOR_COUNT];
static EnvironmentReading environmentReading{false, 0.0f, 0.0f};
static DeviceStatus deviceStatus{"BOOTING", -127, 0, false, true};
static LocalRiskState riskState{0, 0, 0, 0, 0, 0, 0, LocalRiskLevel::Low};
static TelemetryClient telemetry;
static uint32_t sequenceNumber = 0;
static uint32_t lastSensorMs = 0;
static uint32_t lastTelemetryMs = 0;
static uint32_t lastHeartbeatMs = 0;

static void connectWiFi() {
  Serial.println("WiFi connecting...");
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  const uint32_t started = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - started < 20000) {
    delay(500);
    Serial.print('.');
  }
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("WiFi connected");
    Serial.print("IP address: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("WiFi unavailable; monitoring will retry");
  }
}

static void maintainWiFi() {
  static uint32_t lastAttempt = 0;
  if (WiFi.status() == WL_CONNECTED) return;
  if (millis() - lastAttempt >= 10000) {
    Serial.println("WiFi reconnecting...");
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    lastAttempt = millis();
  }
}

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("Ulcers Shield ESP32");
  Serial.println("Pressure runtime unit: normalized; kPa calibration: unverified");
  Serial.print("Bridge server: http://");
  Serial.print(BRIDGE_SERVER_HOST);
  Serial.print(':');
  Serial.println(BRIDGE_SERVER_PORT);
  Serial.print("Device ID: ");
  Serial.println(DEVICE_ID);
  beginSensors();
  connectWiFi();
  deviceStatus.deviceState = "MONITORING";
  deviceStatus.communicationFault = WiFi.status() != WL_CONNECTED;
}

void loop() {
  const uint32_t now = millis();
  maintainWiFi();
  deviceStatus.wifiRssi = WiFi.status() == WL_CONNECTED ? WiFi.RSSI() : -127;
  deviceStatus.uptimeSeconds = now / 1000UL;
  deviceStatus.communicationFault = WiFi.status() != WL_CONNECTED;

  if (now - lastSensorMs >= SENSOR_INTERVAL_MS || lastSensorMs == 0) {
    readPressureSensors(rawReadings);
    filterPressureSensors(rawReadings, filteredReadings);
    environmentReading = readEnvironment();
    deviceStatus.sensorFault = false;
    for (uint8_t index = 0; index < PRESSURE_SENSOR_COUNT; ++index) deviceStatus.sensorFault = deviceStatus.sensorFault || !filteredReadings[index].valid;
    riskState = evaluateLocalRisk(filteredReadings, environmentReading, deviceStatus.sensorFault);
    deviceStatus.deviceState = riskState.level == LocalRiskLevel::Low ? "MONITORING" : "ELEVATED_RISK";
    lastSensorMs = now;
  }

  if (now - lastTelemetryMs >= TELEMETRY_INTERVAL_MS || lastTelemetryMs == 0) {
    if (!telemetry.sendTelemetry(filteredReadings, environmentReading, riskState, deviceStatus, sequenceNumber++)) Serial.println("Telemetry unavailable; monitoring will retry");
    lastTelemetryMs = now;
  }
  if (now - lastHeartbeatMs >= HEARTBEAT_INTERVAL_MS || lastHeartbeatMs == 0) {
    telemetry.sendHeartbeat(deviceStatus);
    lastHeartbeatMs = now;
  }
  delay(25);
}

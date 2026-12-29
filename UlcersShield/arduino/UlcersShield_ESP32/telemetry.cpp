#include "telemetry.h"
#include "calibration.h"
#include "config.h"

#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>

static String bridgeUrl(const String& path) {
  return String("http://") + BRIDGE_SERVER_HOST + ":" + String(BRIDGE_SERVER_PORT) + path;
}

static bool postJson(const String& url, const String& payload) {
  HTTPClient http;
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  const int code = http.POST(payload);
  http.end();
  Serial.printf("Backend response: %d\n", code);
  return code >= 200 && code < 300;
}

bool TelemetryClient::sendTelemetry(const SensorReading readings[4], const EnvironmentReading& environment, const LocalRiskState& risk, const DeviceStatus& status, uint32_t sequence) {
  if (WiFi.status() != WL_CONNECTED) return false;
  StaticJsonDocument<2048> doc;
  doc["schemaVersion"] = "1.0";
  doc["packetType"] = "telemetry";
  doc["deviceId"] = DEVICE_ID;
  doc["sequenceNumber"] = sequence;
  JsonArray sensors = doc.createNestedArray("pressureSensors");
  for (uint8_t index = 0; index < PRESSURE_SENSOR_COUNT; ++index) {
    JsonObject sensor = sensors.createNestedObject();
    sensor["sensorId"] = readings[index].sensorId;
    sensor["zone"] = readings[index].zone;
    sensor["raw"] = readings[index].raw;
    sensor["filtered"] = readings[index].normalized;
    sensor["status"] = readings[index].valid ? "normal" : "fault";
  }
  JsonObject riskJson = doc.createNestedObject("risk");
  riskJson["pressureScore"] = risk.pressureScore;
  riskJson["pressureDurationScore"] = risk.durationScore;
  riskJson["temperatureScore"] = risk.temperatureScore;
  riskJson["movementScore"] = risk.movementScore;
  riskJson["pressureTrendScore"] = risk.trendScore;
  riskJson["pressureDistributionScore"] = risk.distributionScore;
  riskJson["overallRiskScore"] = risk.overallScore;
  riskJson["riskLevel"] = riskLevelName(risk.level);
  JsonObject temperature = doc.createNestedObject("temperature");
  temperature["available"] = environment.available;
  if (environment.available) {
    temperature["celsius"] = environment.temperatureC;
    temperature["humidityPercent"] = environment.humidityPercent;
  }
  JsonObject system = doc.createNestedObject("system");
  system["deviceState"] = status.deviceState;
  system["wifiRssi"] = status.wifiRssi;
  system["uptimeSeconds"] = status.uptimeSeconds;
  system["mode"] = "hardware";
  JsonArray faults = system.createNestedArray("faults");
  if (status.sensorFault) faults.add("sensor_fault");
  if (status.communicationFault) faults.add("communication_fault");
  String payload;
  serializeJson(doc, payload);
  const bool sent = postJson(bridgeUrl("/esp32/telemetry"), payload);
  if (sent) Serial.println("Telemetry sent");
  return sent;
}

bool TelemetryClient::sendHeartbeat(const DeviceStatus& status) {
  if (WiFi.status() != WL_CONNECTED) return false;
  StaticJsonDocument<512> doc;
  doc["schemaVersion"] = "1.0";
  doc["packetType"] = "heartbeat";
  doc["deviceId"] = DEVICE_ID;
  doc["deviceState"] = status.deviceState;
  doc["wifiRssi"] = status.wifiRssi;
  doc["uptimeSeconds"] = status.uptimeSeconds;
  String payload;
  serializeJson(doc, payload);
  return postJson(bridgeUrl("/esp32/heartbeat"), payload);
}

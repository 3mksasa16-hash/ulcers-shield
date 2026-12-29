#include "TelemetryClient.h"
#include "../config/SystemConfig.h"
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>

namespace ulcs {

void TelemetryClient::begin(const char* baseUrl) {
  apiBaseUrl = baseUrl;
}

bool TelemetryClient::sendTelemetry(const PressureReading readings[4], const EnvironmentReading& environment, const RiskScores& risk, const SystemStatus& status, uint32_t sequence) {
  if (WiFi.status() != WL_CONNECTED || apiBaseUrl == nullptr) return false;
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
  riskJson["riskLevel"] = riskLevelToString(risk.level);
  JsonObject temperature = doc.createNestedObject("temperature");
  temperature["available"] = environment.available;
  if (environment.available) {
    temperature["celsius"] = environment.temperatureC;
    temperature["humidityPercent"] = environment.humidityPercent;
  }
  JsonObject system = doc.createNestedObject("system");
  system["deviceState"] = status.sensorFault ? "fault" : "monitoring";
  system["wifiRssi"] = status.wifiRssi;
  system["uptimeSeconds"] = status.uptimeSeconds;
  system["mode"] = status.simulationMode ? "SIMULATION" : "hardware";
  JsonArray faults = system.createNestedArray("faults");
  if (status.sensorFault) faults.add("sensor_fault");
  if (status.communicationFault) faults.add("communication_fault");
  String payload;
  serializeJson(doc, payload);
  HTTPClient http;
  String url = String(apiBaseUrl) + "/devices/" + DEVICE_ID + "/telemetry";
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(payload);
  http.end();
  return code >= 200 && code < 300;
}

bool TelemetryClient::sendHeartbeat(const SystemStatus& status) {
  if (WiFi.status() != WL_CONNECTED || apiBaseUrl == nullptr) return false;
  StaticJsonDocument<512> doc;
  doc["schemaVersion"] = "1.0";
  doc["packetType"] = "heartbeat";
  doc["deviceId"] = DEVICE_ID;
  doc["deviceState"] = status.sensorFault ? "fault" : "monitoring";
  doc["wifiRssi"] = status.wifiRssi;
  doc["uptimeSeconds"] = status.uptimeSeconds;
  String payload;
  serializeJson(doc, payload);
  HTTPClient http;
  String url = String(apiBaseUrl) + "/devices/" + DEVICE_ID + "/heartbeat";
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(payload);
  http.end();
  return code >= 200 && code < 300;
}

}

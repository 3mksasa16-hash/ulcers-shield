#include "FirmwareTasks.h"
#include "../communication/TelemetryClient.h"
#include "../config/SystemConfig.h"
#include "../diagnostics/DiagnosticsLogger.h"
#include "../filters/MovingAverageFilter.h"
#include "../hal/PressureSensor.h"
#include "../hal/TemperatureSensor.h"
#include "../hal/WiFiManager.h"
#include "../risk/RiskEngine.h"

namespace ulcs {

static PressureSensorArray pressureSensors;
static TemperatureSensor temperatureSensor;
static WiFiManager wifiManager;
static MovingAverageFilter filter;
static RiskEngine riskEngine;
static TelemetryClient telemetryClient;
static DiagnosticsLogger logger;

static PressureReading rawReadings[PRESSURE_SENSOR_COUNT];
static PressureReading filteredReadings[PRESSURE_SENSOR_COUNT];
static EnvironmentReading environmentReading{false, 0.0f, 0.0f};
static RiskScores riskScores{0, 0, 0, 0, 0, 0, 0, RiskLevel::Low};
static SystemStatus systemStatus{DeviceState::BOOTING, -127, 0, false, false, false};
static uint32_t telemetrySequence = 0;
static uint32_t lastHeartbeatMs = 0;

static void sensorTask(void*) {
  for (;;) {
    pressureSensors.readAll(rawReadings);
    environmentReading = temperatureSensor.read();
    bool fault = false;
    for (uint8_t index = 0; index < PRESSURE_SENSOR_COUNT; ++index) fault = fault || !rawReadings[index].valid;
    systemStatus.sensorFault = fault;
    vTaskDelay(pdMS_TO_TICKS(SENSOR_TASK_PERIOD_MS));
  }
}

static void filteringTask(void*) {
  for (;;) {
    filter.update(rawReadings);
    filter.output(filteredReadings);
    vTaskDelay(pdMS_TO_TICKS(FILTER_TASK_PERIOD_MS));
  }
}

static void riskTask(void*) {
  for (;;) {
    riskScores = riskEngine.evaluate(filteredReadings, environmentReading, systemStatus.sensorFault);
    systemStatus.deviceState = riskScores.level == RiskLevel::Low ? DeviceState::MONITORING : DeviceState::ELEVATED_RISK;
    vTaskDelay(pdMS_TO_TICKS(RISK_TASK_PERIOD_MS));
  }
}

static void communicationTask(void*) {
  for (;;) {
    wifiManager.maintain();
    systemStatus.wifiRssi = wifiManager.rssi();
    systemStatus.communicationFault = !wifiManager.connected();
    bool sent = telemetryClient.sendTelemetry(filteredReadings, environmentReading, riskScores, systemStatus, telemetrySequence++);
    if (!sent) logger.warning("Telemetry send failed or Wi-Fi unavailable");
    if (millis() - lastHeartbeatMs >= HEARTBEAT_PERIOD_MS) {
      telemetryClient.sendHeartbeat(systemStatus);
      lastHeartbeatMs = millis();
    }
    vTaskDelay(pdMS_TO_TICKS(COMMUNICATION_TASK_PERIOD_MS));
  }
}

static void diagnosticsTask(void*) {
  for (;;) {
    systemStatus.uptimeSeconds = millis() / 1000UL;
    if (systemStatus.sensorFault) logger.error("Sensor fault detected");
    vTaskDelay(pdMS_TO_TICKS(DIAGNOSTICS_TASK_PERIOD_MS));
  }
}

void startFirmwareTasks() {
  logger.begin();
  logger.info("Ulcers Shield firmware starting");
  pressureSensors.begin();
  temperatureSensor.begin();
  telemetryClient.begin(API_BASE_URL);
  wifiManager.begin(ULCS_WIFI_SSID, ULCS_WIFI_PASSWORD);
  systemStatus.deviceState = DeviceState::MONITORING;
  xTaskCreatePinnedToCore(sensorTask, "SensorTask", 4096, nullptr, 3, nullptr, 1);
  xTaskCreatePinnedToCore(filteringTask, "FilteringTask", 4096, nullptr, 3, nullptr, 1);
  xTaskCreatePinnedToCore(riskTask, "RiskTask", 4096, nullptr, 3, nullptr, 1);
  xTaskCreatePinnedToCore(communicationTask, "CommunicationTask", 8192, nullptr, 2, nullptr, 0);
  xTaskCreatePinnedToCore(diagnosticsTask, "DiagnosticsTask", 4096, nullptr, 1, nullptr, 0);
}

}


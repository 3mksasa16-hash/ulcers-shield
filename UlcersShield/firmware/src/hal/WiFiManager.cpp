#include "WiFiManager.h"
#include <WiFi.h>

namespace ulcs {

void WiFiManager::begin(const char* ssid, const char* password) {
  networkSsid = ssid;
  networkPassword = password;
  WiFi.mode(WIFI_STA);
  WiFi.begin(networkSsid, networkPassword);
  lastAttemptMs = millis();
}

void WiFiManager::maintain() {
  if (connected() || networkSsid == nullptr) return;
  if (millis() - lastAttemptMs > 10000) {
    WiFi.disconnect();
    WiFi.begin(networkSsid, networkPassword);
    lastAttemptMs = millis();
  }
}

bool WiFiManager::connected() const {
  return WiFi.status() == WL_CONNECTED;
}

int WiFiManager::rssi() const {
  return connected() ? WiFi.RSSI() : -127;
}

}

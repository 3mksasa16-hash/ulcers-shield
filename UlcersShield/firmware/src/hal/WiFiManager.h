#pragma once

#include <Arduino.h>

namespace ulcs {

class WiFiManager {
public:
  void begin(const char* ssid, const char* password);
  void maintain();
  bool connected() const;
  int rssi() const;

private:
  const char* networkSsid = nullptr;
  const char* networkPassword = nullptr;
  uint32_t lastAttemptMs = 0;
};

}

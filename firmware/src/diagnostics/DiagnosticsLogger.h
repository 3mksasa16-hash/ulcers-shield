#pragma once

#include <Arduino.h>

namespace ulcs {

class DiagnosticsLogger {
public:
  void begin();
  void debug(const char* message);
  void info(const char* message);
  void warning(const char* message);
  void error(const char* message);
  void critical(const char* message);

private:
  void log(const char* level, const char* message);
};

}

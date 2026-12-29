#include "DiagnosticsLogger.h"

namespace ulcs {

void DiagnosticsLogger::begin() { Serial.begin(115200); }
void DiagnosticsLogger::debug(const char* message) { log("DEBUG", message); }
void DiagnosticsLogger::info(const char* message) { log("INFO", message); }
void DiagnosticsLogger::warning(const char* message) { log("WARNING", message); }
void DiagnosticsLogger::error(const char* message) { log("ERROR", message); }
void DiagnosticsLogger::critical(const char* message) { log("CRITICAL", message); }

void DiagnosticsLogger::log(const char* level, const char* message) {
  Serial.print("[firmware][");
  Serial.print(level);
  Serial.print("] ");
  Serial.println(message);
}

}

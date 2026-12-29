#include <Arduino.h>
#include "tasks/FirmwareTasks.h"

void setup() {
  ulcs::startFirmwareTasks();
}

void loop() {
  vTaskDelay(pdMS_TO_TICKS(1000));
}

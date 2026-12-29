#include "MovingAverageFilter.h"
#include "../config/SystemConfig.h"

namespace ulcs {

void MovingAverageFilter::update(const PressureReading input[4]) {
  for (uint8_t sensor = 0; sensor < PRESSURE_SENSOR_COUNT; ++sensor) {
    latest[sensor] = input[sensor];
    windows[sensor][cursor] = input[sensor].normalized;
  }
  cursor = (cursor + 1) % FILTER_WINDOW;
  if (cursor == 0) filled = true;
}

void MovingAverageFilter::output(PressureReading filtered[4]) const {
  uint8_t count = filled ? FILTER_WINDOW : cursor;
  if (count == 0) count = 1;
  for (uint8_t sensor = 0; sensor < PRESSURE_SENSOR_COUNT; ++sensor) {
    float sum = 0.0f;
    for (uint8_t index = 0; index < count; ++index) sum += windows[sensor][index];
    filtered[sensor] = latest[sensor];
    filtered[sensor].normalized = sum / count;
  }
}

}

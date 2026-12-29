#pragma once

#include <stdint.h>

// The live firmware remains normalized. These are preserved reference data only.
static constexpr const char PRESSURE_UNIT[] = "normalized";
static constexpr bool PRESSURE_CALIBRATED = false;
static constexpr const char CALIBRATION_STATUS[] = "unverified";

struct ExperimentalCalibrationPoint {
  const char* condition;
  float massKg;
  float referencePressureKpa;
  uint16_t trialAdc[3];
  float suppliedMeanAdc;
};

static constexpr ExperimentalCalibrationPoint EXPERIMENTAL_CALIBRATION_POINTS[3] = {
  {"light", 0.1f, 0.4f, {908, 943, 938}, 929.7f},
  {"medium", 0.2f, 0.8f, {1059, 1094, 1089}, 1080.7f},
  {"high", 0.3f, 0.12f, {1709, 1744, 1739}, 1730.7f},
};

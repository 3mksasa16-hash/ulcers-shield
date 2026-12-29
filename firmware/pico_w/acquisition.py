"""Four-channel ADS1115 and optional DHT11 acquisition interfaces."""
LOCATIONS = (("P1", "upper_left"), ("P2", "upper_right"), ("P3", "lower_left"), ("P4", "lower_right"))


class PressureAcquisition:
    """Implement read() only after ADC, channel mapping and normalization review.

    Return {'adc': declared native converter profile, 'sensors': four ordered
    sensor dictionaries}. Acquisition/filtering must preserve native codes and
    describe the normalization used in the collection session. Never substitute
    fixture values for missing physical readings.
    """
    def read(self):
        raise NotImplementedError("Four-channel hardware acquisition is unavailable")


class UnavailablePressureAcquisition(PressureAcquisition):
    def read(self):
        return {
            "adc": {"model": "unconfigured", "resolutionBits": None, "encoding": None, "rawMin": None, "rawMax": None},
            "sensors": [{"sensorId": sensor_id, "zone": zone, "raw": None, "normalized": None,
                         "status": "fault"} for sensor_id, zone in LOCATIONS],
        }


class EnvironmentAcquisition:
    def read(self):
        return {"available": False}


class ADS1115Driver:
    """Small single-shot ADS1115 reader using MicroPython machine.I2C."""

    CONVERSION_REGISTER = 0x00
    CONFIG_REGISTER = 0x01

    def __init__(self, i2c, address=0x48, conversion_delay_ms=9):
        self.i2c = i2c
        self.address = address
        self.conversion_delay_ms = conversion_delay_ms

    def read(self, channel):
        if channel < 0 or channel > 3:
            raise ValueError("ADS1115 channel must be 0..3")
        import time
        # AINx relative to GND, single-shot, +/-4.096 V, 128 samples/s,
        # comparator disabled. Channel order is configured as P1..P4.
        config = (0x8000 | ((4 + channel) << 12) | (1 << 9)
                  | (1 << 8) | (4 << 5) | 0x0003)
        self.i2c.writeto(self.address, bytes((self.CONFIG_REGISTER,
            (config >> 8) & 0xFF, config & 0xFF)))
        time.sleep_ms(self.conversion_delay_ms)
        raw = self.i2c.readfrom_mem(self.address, self.CONVERSION_REGISTER, 2)
        value = (raw[0] << 8) | raw[1]
        return value - 65536 if value & 0x8000 else value


class ADS1115PressureAcquisition(PressureAcquisition):
    """Acquire P1..P4 and apply per-channel calibration to model units.

    Calibration endpoints must map unloaded pressure to raw_zero and the
    Groningen 99th-percentile ceiling to raw_ceiling. Output `normalized` is
    clipped for the collection contract; `model_values` retain the unclipped
    normalized values used by the training feature extractor.
    """

    def __init__(self, adc, channels, raw_zero, raw_ceiling, high_threshold=0.8,
                 disabled_channels=()):
        if len(channels) != 4 or len(raw_zero) != 4 or len(raw_ceiling) != 4:
            raise ValueError("Configure four ADS channels and four calibration pairs")
        if any(float(raw_ceiling[i]) == float(raw_zero[i]) for i in range(4)):
            raise ValueError("Each channel needs distinct calibration endpoints")
        self.adc = adc
        self.channels = tuple(channels)
        self.raw_zero = tuple(float(value) for value in raw_zero)
        self.raw_ceiling = tuple(float(value) for value in raw_ceiling)
        self.high_threshold = float(high_threshold)
        self.disabled_channels = tuple(int(index) for index in disabled_channels)
        if any(index < 0 or index >= 4 for index in self.disabled_channels):
            raise ValueError("Disabled ADS channels must be indices 0..3")

    def read(self):
        readings = []
        model_values = []
        for index, (sensor_id, zone) in enumerate(LOCATIONS):
            if index in self.disabled_channels:
                readings.append({"sensorId": sensor_id, "zone": zone, "raw": 0,
                    "normalized": 0.0, "status": "normal"})
                model_values.append(0.0)
                continue
            try:
                raw = int(self.adc.read(self.channels[index]))
                model_value = max(0.0, (raw - self.raw_zero[index]) / (
                    self.raw_ceiling[index] - self.raw_zero[index]
                ))
                normalized = min(1.0, max(0.0, model_value))
                readings.append({"sensorId": sensor_id, "zone": zone, "raw": raw,
                    "normalized": normalized,
                    "status": "high" if normalized >= self.high_threshold else "normal"})
                model_values.append(model_value)
            except Exception:
                readings.append({"sensorId": sensor_id, "zone": zone, "raw": None,
                    "normalized": None, "status": "fault"})
                model_values.append(None)
        return {
            "adc": {"model": "ADS1115", "resolutionBits": 16,
                "encoding": "twos_complement", "rawMin": -32768, "rawMax": 32767},
            "sensors": readings,
            "model_values": model_values,
        }


class SingleSensorPressureAcquisition(PressureAcquisition):
    """GP26 bench mode; one ADC0 reading is mirrored across the v2 P1..P4 schema.

    This mode is useful for a one-sensor bench check only. The four packet entries
    are repeated values from one physical sensor and are not four independent readings.
    """

    def __init__(self, adc, raw_zero=10.0, raw_ceiling=1400.0,
                 high_threshold=0.8, sample_count=8):
        if raw_zero is None or raw_ceiling is None or float(raw_zero) == float(raw_ceiling):
            raise ValueError("Configure measured ADC0 zero and training-ceiling calibration")
        self.adc = adc
        self.raw_zero = float(raw_zero)
        self.raw_ceiling = float(raw_ceiling)
        self.high_threshold = float(high_threshold)
        self.sample_count = max(1, int(sample_count))

    def _read_average(self):
        total = 0
        for _ in range(self.sample_count):
            # RP2040 read_u16() scales its native ADC code; shift back to 12-bit.
            total += int(self.adc.read_u16()) >> 4
        return int((total + self.sample_count // 2) // self.sample_count)

    def read(self):
        try:
            raw = self._read_average()
            model_value = max(0.0, (raw - self.raw_zero) / (self.raw_ceiling - self.raw_zero))
            normalized = min(1.0, max(0.0, model_value))
            sensor_rows = [{
                "sensorId": sensor_id,
                "zone": zone,
                "raw": raw,
                "normalized": normalized,
                "status": "high" if normalized >= self.high_threshold else "normal",
            } for sensor_id, zone in LOCATIONS]
            model_values = [model_value, model_value, model_value, model_value]
        except Exception:
            sensor_rows = [{"sensorId": sensor_id, "zone": zone, "raw": None,
                            "normalized": None, "status": "fault"}
                           for sensor_id, zone in LOCATIONS]
            model_values = [None, None, None, None]
        return {
            "adc": {"model": "RP2040", "resolutionBits": 12,
                    "encoding": "unsigned", "rawMin": 0, "rawMax": 4095},
            "sensors": sensor_rows,
            "model_values": model_values,
        }


class DHT11EnvironmentAcquisition(EnvironmentAcquisition):
    """Optional DHT11 reader; `measure()` is limited to one call per 2 seconds."""

    def __init__(self, pin_number, minimum_interval_ms=2000):
        from machine import Pin
        import dht
        import time
        self.sensor = dht.DHT11(Pin(pin_number))
        self.minimum_interval_ms = max(2000, int(minimum_interval_ms))
        self._time = time
        self._last_read_ms = None
        self._last_result = {"available": False}

    def read(self):
        now = _ticks_ms(self._time)
        if (self._last_read_ms is None
                or _ticks_diff(self._time, now, self._last_read_ms) >= self.minimum_interval_ms):
            self._last_read_ms = now
            try:
                self.sensor.measure()
                self._last_result = {
                    "available": True,
                    "celsius": float(self.sensor.temperature()),
                    "humidityPercent": float(self.sensor.humidity()),
                }
            except OSError:
                # Keep the last valid sample during a transient DHT11 read error.
                pass
            except Exception:
                pass
        return dict(self._last_result)


def create_pressure_acquisition(use_ads1115, adc0, ads1115,
                                 adc0_raw_baseline=10.0,
                                 adc0_raw_max=1400.0,
                                 ads_channels=(0, 1, 2, 3),
                                 ads_raw_baseline=None,
                                 ads_raw_max=None,
                                 high_threshold=0.8,
                                 disabled_channels=()):
    """Build the configured physical driver; machine objects are passed in by main."""
    if use_ads1115:
        if ads_raw_baseline is None or ads_raw_max is None:
            raise ValueError("Configure four ADS1115 calibration endpoint arrays")
        return ADS1115PressureAcquisition(
            ads1115, ads_channels, ads_raw_baseline, ads_raw_max, high_threshold,
            disabled_channels=disabled_channels)
    if adc0 is None:
        raise ValueError("GP26 ADC0 hardware object is required")
    return SingleSensorPressureAcquisition(
        adc0, adc0_raw_baseline, adc0_raw_max, high_threshold, sample_count=8)


def _ticks_ms(clock):
    if hasattr(clock, "ticks_ms"):
        return clock.ticks_ms()
    return int(clock.monotonic() * 1000)


def _ticks_diff(clock, later, earlier):
    if hasattr(clock, "ticks_diff"):
        return clock.ticks_diff(later, earlier)
    return later - earlier

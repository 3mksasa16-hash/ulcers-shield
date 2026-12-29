"""Pico 2 W 1 Hz acquisition, on-device inference, alerts and telemetry."""
import gc
gc.collect()
import math
import os

try:
    # Package imports let host tests exercise the alert policy directly.
    from .acquisition import (ADS1115Driver, DHT11EnvironmentAcquisition,
                              EnvironmentAcquisition, create_pressure_acquisition,
                              UnavailablePressureAcquisition)
    from .edge_features import CausalFeatureBuffer
    from .edge_model import TRAIN_ONLY_THRESHOLDS, predict_detail
    gc.collect()
    from .latency import elapsed_ms, sleep_ms, ticks_add, ticks_diff, ticks_us
    from .telemetry import CollectionSender, build_packet
    from .transport import HTTPTransport, WiFiLink
except ImportError:
    # When main.py is executed from the Pico filesystem root, modules are
    # top-level files and MicroPython uses these imports instead.
    from acquisition import (ADS1115Driver, DHT11EnvironmentAcquisition,
                             EnvironmentAcquisition, create_pressure_acquisition,
                             UnavailablePressureAcquisition)
    from edge_features import CausalFeatureBuffer
    from edge_model import TRAIN_ONLY_THRESHOLDS, predict_detail
    gc.collect()
    from latency import elapsed_ms, sleep_ms, ticks_add, ticks_diff, ticks_us
    from telemetry import CollectionSender, build_packet
    from transport import HTTPTransport, WiFiLink


PERIOD_US = 1_000_000
SUMMARY_CYCLES = 50


class LocalAlerts:
    def __init__(self, led, buzzer):
        self.led = led
        self.buzzer = buzzer

    def drive(self, risk_class):
        active = risk_class in ("HIGH", "EMERGENCY")
        level = 1 if active else 0
        if self.led is not None:
            self.led.value(level)
        if self.buzzer is not None:
            self.buzzer.value(level)


def resolve_alert_class(prediction, last_prediction, sensors):
    """Combine model risk with an immediate single-sensor high-pressure alert."""
    alert_class = (prediction["risk_class"] if prediction is not None
                   else last_prediction["risk_class"] if last_prediction is not None
                   else "LOW")
    if (alert_class != "EMERGENCY"
            and any(sensor.get("status") == "high" for sensor in sensors)):
        return "HIGH"
    return alert_class


class LatencySummary:
    def __init__(self):
        self.values = {"sensor_ms": [], "ai_ms": [], "hw_edge_ms": [],
                       "wifi_api_ms": [], "total_hw_to_sw_ms": []}

    def add(self, name, value):
        if value is not None:
            self.values[name].append(float(value))

    def print_and_reset(self, cycle):
        fields = []
        for name, values in self.values.items():
            if not values:
                fields.append("%s n=0" % name)
                continue
            ordered = sorted(values)
            p95_index = max(0, int(math.ceil(0.95 * len(ordered))) - 1)
            fields.append("%s n=%d Mean=%.3f ms p95=%.3f ms Max=%.3f ms" % (
                name, len(ordered), sum(ordered) / len(ordered),
                ordered[p95_index], ordered[-1]))
        print("[LATENCY SUMMARY] cycle=%d | %s" % (cycle, " | ".join(fields)), flush=True)
        for values in self.values.values():
            del values[:]


def _hardware(config):
    from machine import ADC, I2C, Pin

    if config.ALERT_LED_PIN is None or config.ALERT_BUZZER_PIN is None:
        raise ValueError("Configure the local LED and active-buzzer GPIOs")
    led = Pin(config.ALERT_LED_PIN, Pin.OUT)
    buzzer = Pin(config.ALERT_BUZZER_PIN, Pin.OUT)
    led.value(0)
    buzzer.value(0)
    alerts = LocalAlerts(led, buzzer)

    if config.USE_ADS1115:
        i2c_id = getattr(config, "I2C_ID", 0)
        sda_pin = getattr(config, "I2C_SDA_PIN", 4)
        scl_pin = getattr(config, "I2C_SCL_PIN", 5)
        if sda_pin is None or scl_pin is None:
            raise ValueError("Set ADS1115 I2C pins")
        i2c = I2C(i2c_id, sda=Pin(sda_pin), scl=Pin(scl_pin), freq=400000)
        ads = ADS1115Driver(i2c, getattr(config, "ADS1115_ADDRESS", 0x48))
        acquisition = create_pressure_acquisition(
            True, None, ads,
            ads_channels=getattr(config, "ADS1115_CHANNELS", (0, 1, 2, 3)),
            ads_raw_baseline=getattr(config, "ADS1115_RAW_BASELINE", None),
            ads_raw_max=getattr(config, "ADS1115_RAW_MAX", None),
            disabled_channels=getattr(config, "ADS1115_DISABLED_CHANNELS", ()),
            high_threshold=config.HIGH_PRESSURE_THRESHOLD)
    else:
        acquisition = create_pressure_acquisition(
            False, ADC(26), None, config.RAW_BASELINE, config.RAW_MAX,
            high_threshold=config.HIGH_PRESSURE_THRESHOLD)

    environment = (DHT11EnvironmentAcquisition(config.DHT11_PIN)
                   if config.DHT11_PIN is not None else EnvironmentAcquisition())
    return acquisition, environment, alerts


def _format_ms(value):
    return "n/a" if value is None else "%.3f" % value


def run():
    import config_local as config

    if (not config.SESSION_ID or not config.WIFI_SSID or not config.WIFI_PASS
            or not config.SERVER_HOST or not config.SERVER_PORT):
        raise ValueError("Set SESSION_ID, WIFI_SSID, WIFI_PASS, SERVER_HOST and SERVER_PORT in config_local.py")
    if config.TELEMETRY_INTERVAL_MS != 1000:
        raise ValueError("The edge feature buffer requires a 1000 ms sample period")

    host, port = config.SERVER_HOST, int(config.SERVER_PORT)
    if host in ("localhost", "127.0.0.1") or not 1 <= port <= 65535:
        raise ValueError("Set the laptop LAN IPv4 address and a valid SERVER_PORT")
    acquisition, environment, alerts = _hardware(config)
    link = WiFiLink(config.WIFI_SSID, config.WIFI_PASS)
    transport = HTTPTransport(host, port, config.DEVICE_ID, config.SESSION_ID,
                              timeout_seconds=0.75)
    sender = CollectionSender(transport)
    feature_buffer = CausalFeatureBuffer(
        TRAIN_ONLY_THRESHOLDS["asymmetry_median"],
        TRAIN_ONLY_THRESHOLDS["concentration_median"])
    gc.collect()

    boot_id = "".join("%02x" % byte for byte in os.urandom(16))
    boot_started = ticks_us()
    sequence = 0
    cycle = 0
    previous_cycle_started = None
    last_prediction = None
    pending_hardware_started = None
    latency_stats = LatencySummary()

    while True:
        cycle_started = ticks_us()
        if previous_cycle_started is not None:
            late = ticks_diff(cycle_started, previous_cycle_started) > PERIOD_US + 500_000
            elapsed_seconds = max(1, int(ticks_diff(cycle_started, previous_cycle_started) // PERIOD_US))
        else:
            late = False
            elapsed_seconds = 1

        try:
            frame = acquisition.read()
        except Exception:
            frame = UnavailablePressureAcquisition().read()
        # DHT11 returns a cached sample between polls and refreshes no faster
        # than every two seconds. Include this acquisition work in sensor_ms.
        try:
            environment_frame = environment.read()
        except Exception:
            environment_frame = {"available": False}
        sensor_finished = ticks_us()
        sensor_ms = elapsed_ms(cycle_started, sensor_finished)

        model_values = frame.get("model_values", [None, None, None, None])
        sensors_ok = (all(sensor["status"] != "fault" for sensor in frame["sensors"])
                      and len(model_values) == 4
                      and all(value is not None for value in model_values))
        prediction = None
        ai_started = sensor_finished
        if sensors_ok:
            vector = feature_buffer.update(model_values, gap=late,
                                           elapsed_seconds=elapsed_seconds)
            prediction = predict_detail(vector)
            last_prediction = prediction
        ai_finished = ticks_us()
        ai_ms = elapsed_ms(ai_started, ai_finished)

        # Local output changes happen before Wi-Fi work or HTTP I/O.
        alert_class = resolve_alert_class(prediction, last_prediction,
                                          frame["sensors"])
        alerts.drive(alert_class)
        edge_finished = ticks_us()
        hw_edge_ms = elapsed_ms(cycle_started, edge_finished)

        wifi_connected = link.connect()
        connection_status = ("connected" if wifi_connected else
                             "retrying" if link.connecting else "offline")
        packet = build_packet(
            config.DEVICE_ID, boot_id, sequence, acquisition,
            max(0, int(ticks_diff(ticks_us(), boot_started) // 1_000_000)),
            environment, link.rssi() if wifi_connected else None,
            frame=frame, ai_prediction=prediction,
            environment_frame=environment_frame,
            connection_status=connection_status)

        if sender.pending is None:
            sender.queue(packet)
            pending_hardware_started = cycle_started
        else:
            sender.dropped_packets += 1

        wifi_api_ms = None
        total_hw_to_sw_ms = None
        result = "retrying"
        if wifi_connected and sender.pending is not None:
            post_started = ticks_us()
            result = sender.step()
            response_received = ticks_us()
            wifi_api_ms = elapsed_ms(post_started, response_received)
            if result == "accepted" and pending_hardware_started is not None:
                total_hw_to_sw_ms = elapsed_ms(pending_hardware_started,
                                               response_received)
                pending_hardware_started = None
            elif result == "dropped":
                pending_hardware_started = None
            elif result == "blocked":
                print("[TELEMETRY BLOCKED]", sender.last_error, flush=True)

        cycle += 1
        for metric, value in (("sensor_ms", sensor_ms), ("ai_ms", ai_ms),
                              ("hw_edge_ms", hw_edge_ms),
                              ("wifi_api_ms", wifi_api_ms),
                              ("total_hw_to_sw_ms", total_hw_to_sw_ms)):
            latency_stats.add(metric, value)
        print("[LATENCY] cycle=%d sensor_ms=%s ai_ms=%s hw_edge_ms=%s "
              "wifi_api_ms=%s total_hw_to_sw_ms=%s post=%s dropped=%d" % (
                  cycle, _format_ms(sensor_ms), _format_ms(ai_ms),
                  _format_ms(hw_edge_ms), _format_ms(wifi_api_ms),
                  _format_ms(total_hw_to_sw_ms), result, sender.dropped_packets),
              flush=True)
        if cycle % SUMMARY_CYCLES == 0:
            latency_stats.print_and_reset(cycle)
        if result == "blocked":
            raise RuntimeError("FastAPI rejected telemetry; correct session or packet configuration")

        sequence += 1
        previous_cycle_started = cycle_started
        deadline = ticks_add(cycle_started, PERIOD_US)
        remaining = ticks_diff(deadline, ticks_us())
        while remaining > 1000:
            sleep_ms(max(1, int(remaining // 1000)))
            remaining = ticks_diff(deadline, ticks_us())


if __name__ == "__main__":
    run()

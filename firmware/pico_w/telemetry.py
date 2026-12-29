"""MicroPython-compatible packet creation and bounded single-packet retries."""
try:
    from acquisition import UnavailablePressureAcquisition
except ImportError:
    from firmware.pico_w.acquisition import UnavailablePressureAcquisition


def build_packet(device_id, boot_id, sequence, acquisition, uptime_seconds,
                 environment=None, wifi_rssi=None, frame=None,
                 ai_prediction=None, environment_frame=None,
                 connection_status="connected"):
    if frame is None:
        try:
            frame = acquisition.read()
        except Exception:
            # Failure of an unimplemented/failed driver is explicit, not four zeros.
            frame = UnavailablePressureAcquisition().read()
    sensors = frame["sensors"]
    faulted = any(sensor["status"] == "fault" for sensor in sensors)
    faults = ["clock_unsynced"]
    if faulted:
        faults.append("sensor_fault")
    if frame["adc"]["model"] == "unconfigured":
        faults.append("adc_fault")
    if connection_status != "connected":
        faults.append("communication_degraded")
    elevated = ai_prediction is not None and ai_prediction.get("risk_class") in ("HIGH", "EMERGENCY")
    system = {"deviceState": "fault" if faulted else "elevated_risk" if elevated else "monitoring", "mode": "hardware", "faults": faults,
              "uptimeSeconds": uptime_seconds, "connectionStatus": connection_status}
    if wifi_rssi is not None:
        system["wifiRssi"] = wifi_rssi
    packet = {"schemaVersion": "2.0", "packetType": "telemetry", "deviceId": device_id, "bootId": boot_id,
              "sequenceNumber": sequence, "timestamp": None, "timestampSource": "backend_receipt",
              "source": "hardware", "pressureUnit": "normalized", "adc": frame["adc"],
              "pressureSensors": sensors, "system": system}
    if ai_prediction is not None:
        packet["onDeviceAi"] = {
            "modelVersion": ai_prediction["model_version"],
            "featureVersion": ai_prediction["feature_version"],
            "riskClass": ai_prediction["risk_class"],
            "confidence": float(ai_prediction["confidence"]),
            "probabilities": ai_prediction["probabilities"],
        }
    if environment is not None:
        try:
            packet["temperature"] = environment_frame if environment_frame is not None else environment.read()
        except Exception:
            packet["temperature"] = {"available": False}
        if not packet["temperature"]["available"]:
            faults.append("environment_unavailable")
    return packet


class CollectionSender:
    def __init__(self, transport, max_attempts=3):
        self.transport = transport
        self.max_attempts = max_attempts
        self.pending = None
        self.attempts = 0
        self.dropped_packets = 0
        self.last_error = None

    def queue(self, packet):
        if self.pending is not None:
            raise ValueError("Retry the pending packet before queuing another")
        self.pending = packet
        self.attempts = 0

    def step(self):
        if self.pending is None:
            return "idle"
        self.attempts += 1
        try:
            status, response = self.transport.post(self.pending)
            if 200 <= status < 300 or (status == 409 and "Duplicate sequenceNumber" in response):
                self.pending = None
                self.last_error = None
                return "accepted"
            if 400 <= status < 500:
                # Session stop, reboot mismatch or validation failure requires
                # operator correction, not retries with new invented readings.
                self.last_error = response
                return "blocked"
            self.last_error = "HTTP " + str(status)
        except OSError as exc:
            self.last_error = str(exc)
        if self.attempts >= self.max_attempts:
            self.pending = None
            self.dropped_packets += 1
            return "dropped"
        return "retrying"

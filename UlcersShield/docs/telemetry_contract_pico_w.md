# Pico 2 W v2 telemetry and on-device AI contract

The backend validates and stores v2 session samples. The [JSON Schema](contracts/pico_w_telemetry.schema.json) defines the boundary. The Pico firmware reads configured ADS1115 channels, computes its 73 causal pressure features, and attaches an optional on-device Random Forest result. Example/raw normalized values are not physical measurements or fitted calibration. See [firmware setup and limitations](../firmware/pico_w/README.md) and [export metrics](groningen_results/pico_edge_metrics.json).

V1 (`1.0`) remains detection-only with raw counts 0-4095 and `filtered`/`normalized`. V2 (`2.0`) stores native raw codes in separate session tables. Its `onDeviceAi` field transports an inference already made on the Pico; the backend does not rescale counts, invoke that model, or substitute the deterministic RiskEngine. The dashboard shows the current attached Pico result separately. Saved datasets and calibration records are not converted.

## Boundary

Send v2 to `POST /api/v1/devices/{deviceId}/telemetry?session_id={session_id}` or `POST /api/v1/sessions/{session_id}/samples` after starting a matching session. V1 uses the existing device endpoint without `session_id`. V1 with a session ID and v2 without one are rejected. Device URL mismatch is HTTP 400; invalid packets/session provenance 422; unknown session 404; duplicate/stopped/reboot conflicts 409. Validation errors contain field locations and messages, including malformed non-finite input.

| Field | Required | Validation/meaning |
| --- | --- | --- |
| `schemaVersion`, `packetType` | Yes | Exactly `2.0`, `telemetry`. |
| `deviceId`, `bootId` | Yes | Nonempty ASCII letters/digits/dot/underscore/hyphen, at most 128 characters. New boot identity per restart; bound on first accepted packet. Identity is not proof of hardware operation. |
| `timestamp` | Yes, nullable | RFC3339 UTC string with Z or +00:00, or null when unsynchronized. Acquisition (nullable), receipt and effective sample times are stored separately. |
| `timestampSource` | Yes | `device_utc` with UTC time; `backend_receipt` with null and `clock_unsynced`. Receipt is not exact acquisition time. |
| `sequenceNumber` | Yes | Integer, not boolean, 0 through 2^63-1; unique within session. Retries preserve it. |
| `source` | Yes | `hardware` or `simulation`, exactly matching system mode and session source. Never inferred from device name/profile. |
| `pressureUnit` | Yes | Exactly `normalized`. |
| `adc` | Yes | Supported model, native resolution, encoding and full representable bounds; session declaration must match. |
| `pressureSensors` | Yes | Exactly four ordered sensor/zone pairs below, without duplicates or virtual sensors. |
| sensor `raw` | Yes, nullable | Native integer within ADC bounds; null only when faulted/unavailable. No boolean/string coercion, clipping or 12-bit relabeling. |
| sensor `normalized` | Yes, nullable | Finite numeric 0-1 when valid. Null required for a fault; no automatic raw/maximum fallback. |
| sensor `status` | Yes | `normal`, `high`, `fault`. Fault requires system fault state and `sensor_fault` or `adc_fault`. |
| sensor `isInterpolated` | Yes | Exactly false. |
| `temperature` | No | May be omitted/null. When supplied, availability is required; finite Celsius (-40..125 software bounds), humidity (0..100) optional. Available needs a reading; unavailable carries none. Broad software bounds do not certify DHT performance. |
| `onDeviceAi` | No | Pico-produced result: model/feature versions, one of four proxy classes, confidence and all four probabilities. Requires hardware source, normalized probabilities summing to one, and a matching `deviceState`. No backend inference is run. |
| `system` | Yes | State, mode, unique fault names, nonnegative integer uptime and connection status required; optional integer RSSI -127..0 dBm. |

| Identifier | Zone |
| --- | --- |
| P1 | `upper_left` |
| P2 | `upper_right` |
| P3 | `lower_left` |
| P4 | `lower_right` |

System states: `booting`, `monitoring`, `elevated_risk`, `fault`, `offline`. Connection status: `connected`, `retrying`, `offline`. Faults: `sensor_fault`, `adc_fault`, `environment_unavailable`, `communication_degraded`, `clock_unsynced`. Unknown and retired action fields are rejected.

## ADC declarations and unavailable acquisition

| Profile | Encoding | Resolution | Native bounds |
| --- | --- | --- | --- |
| `ADS1115` | `twos_complement` | 16 | -32768..32767 |
| `RP2040` | `unsigned` | 12 | 0..4095 |
| `SIMULATED_ADC` | declared signed/unsigned | 1..32 | Full representable range for the bits/encoding; simulation only |
| `unconfigured` | null | null | Bounds null; four null fault readings and `adc_fault` required |

ADS1115 source support does **not confirm purchase or wiring**. The firmware's I2C pins, channel mapping, local alert pins and per-channel calibration must be configured from the actual assembly. MicroPython `read_u16()` is scaled, not native 16-bit RP2040 ADC data. Another ADC requires a reviewed profile. Runtime Pydantic enforces converter metadata, native code bounds and cross-field fault/provenance rules beyond the JSON Schema's structural checks.

Unavailable hardware must not invent raw/normalized values. Faulted sensors may retain real native diagnostic raw codes, but normalized stays null. With `unconfigured`, all four raw/normalized values are null. Accepted fault packets are unusable diagnostic samples, not complete physical measurements.

The backend validates sender-declared provenance; it cannot prove physical sensing or scientific validity of normalization. Packet/configuration metadata are retained and mixed-source exports refused.

## Sessions, transport and compatibility

See the [procedure](session_collection.md) for nominal rates, start/stop, conditions, notes, quality and CSV. Device/source/ADC are fixed at start; boot is fixed on first packet. Changed boot/configuration/condition requires a new session. Duplicates never overwrite. Late packets are flagged and retained; gaps shrink when filled and missing rows are never synthesized.

Transport is direct local LAN HTTP. Existing `/esp32/*` bridge routes remain historical. Firmware retries the same packet three times, reports drops and stops for configuration/session errors. It has one pending RAM packet, not durable offline storage. The model loop requires exactly a 1,000 ms interval; pressure acquisition, causal feature update, inference and local alerts occur before network delivery.

The edge model uses `features.v3.1.edge-immobility` and a Groningen posture/load proxy rubric. It is separate from the historical backend model API and deterministic RiskEngine. LOW/MEDIUM/HIGH/EMERGENCY are proxy classes, not medical diagnoses, confirmed tissue injury or physical sensor ground truth.

Pico 2 W sensing, calibration and wireless transmission are **not physically verified**.


## Current evidence (software review 2026-11-23)

The backend/firmware regression suite, dashboard tests/build, model parity and MicroPython bytecode compilation are software checks. They do not flash or exercise a board or establish physical calibration. The model's fixed subject split and scores are in [edge metrics](groningen_results/pico_edge_metrics.json). See [hardware status](hardware_status.md) and [database protection](database.md) for presentation and storage limits.

# Copy to config_local.py on the board and replace private/network/calibration values.
# GPIO is 3.3 V only. Use an adult-reviewed, current-limited sensor/buzzer interface.
WIFI_SSID = ""
WIFI_PASS = ""
SERVER_HOST = "192.168.137.1"  # Laptop LAN IPv4; never localhost.
SERVER_PORT = 8000
DEVICE_ID = "pico2w-01"
SESSION_ID = ""  # Create an open hardware collection session in FastAPI first.

TELEMETRY_INTERVAL_MS = 1000
USE_ADS1115 = False  # False: GP26/ADC0 single-sensor bench mode; True: four ADS channels.

# GP26 bench-mode calibration, in native 12-bit codes (0..4095). Tune these
# against your sensor and mat; the requested bench defaults are 10 and 1400.
RAW_BASELINE = 10.0
RAW_MAX = 1400.0

# ADS1115 mode: I2C0, SDA GP4, SCL GP5, address 0x48, AIN0..AIN3 => P1..P4.
I2C_ID = 0
I2C_SDA_PIN = 4
I2C_SCL_PIN = 5
ADS1115_ADDRESS = 0x48
ADS1115_CHANNELS = (0, 1, 2, 3)
ADS1115_DISABLED_CHANNELS = ()  # Optional physical channel indices to skip, e.g. (2,).
# Per-channel native signed ADS1115 codes at unloaded and chosen ceiling pressure.
ADS1115_RAW_BASELINE = None
ADS1115_RAW_MAX = None

DHT11_PIN = 15
ALERT_LED_PIN = 16
ALERT_BUZZER_PIN = 17
HIGH_PRESSURE_THRESHOLD = 0.8

$ErrorActionPreference = "Stop"
# Archived firmware build reference only; Pico 2 W deployment uses firmware/pico_w.
cd firmware
platformio run

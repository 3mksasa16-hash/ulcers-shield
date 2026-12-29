"""Canonical identity metadata for the project's default physical device."""

DEFAULT_DEVICE_ID = "pico2w-01"
PICO_2W_BOARD = "Raspberry Pi Pico 2 W"
PICO_2W_SOURCE = "raspberry_pi_pico_2w"


def device_source(device_id: str, hardware_board: str | None = None,
                  *, is_simulation: bool = False,
                  packet_source: str | None = None) -> str:
    """Return board/source metadata without changing packet provenance."""
    if packet_source == "simulation" or (packet_source is None and is_simulation):
        return "simulation"
    board = (hardware_board or "").strip().lower().replace("_", " ").replace("-", " ")
    if device_id == DEFAULT_DEVICE_ID or "raspberry pi pico 2 w" in board or board == "pico 2 w":
        return PICO_2W_SOURCE
    return "unknown"

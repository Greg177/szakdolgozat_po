import logging

import sounddevice as sd

logger = logging.getLogger(__name__)

PREFERRED_HOST_API = "MME"

def refresh_device_list() -> None:
    sd.stop(ignore_errors = True)
    sd._terminate()
    sd._initialize()

def find_input_device(device_name: str | None = None) -> tuple[int | None, bool]:
    if not device_name:
        return None, False

    needle = device_name.lower()
    matches = [
        (index, device)
        for index, device in enumerate(sd.query_devices())
        if needle in device["name"].lower() and device["max_input_channels"] > 0
    ]

    if not matches:
        return None, False

    for index, device in matches:
        if sd.query_hostapis(device["hostapi"])["name"] == PREFERRED_HOST_API:
            return index, True

    return matches[0][0], True

def describe_device(device_index: int | None) -> str:
    try:
        resolved = device_index if device_index is not None else sd.default.device[0]
        return f"[{resolved}] {sd.query_devices(resolved)['name']}"
    except Exception:
        return "Ismeretlen eszkoz"

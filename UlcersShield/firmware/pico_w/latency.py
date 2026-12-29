"""MicroPython ticks_us helpers with a CPython perf_counter fallback."""
import time


def ticks_us():
    if hasattr(time, "ticks_us"):
        return time.ticks_us()
    return int(time.perf_counter() * 1_000_000)


def ticks_diff(later, earlier):
    if hasattr(time, "ticks_diff"):
        return time.ticks_diff(later, earlier)
    return later - earlier


def ticks_add(started, delta_us):
    if hasattr(time, "ticks_add"):
        return time.ticks_add(started, delta_us)
    return started + delta_us


def elapsed_ms(started, finished=None):
    if finished is None:
        finished = ticks_us()
    return ticks_diff(finished, started) / 1000.0


def sleep_ms(milliseconds):
    if hasattr(time, "sleep_ms"):
        time.sleep_ms(milliseconds)
    else:
        time.sleep(max(0, milliseconds) / 1000.0)

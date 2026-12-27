import time


def precise_pause(seconds):
    end = time.perf_counter() + seconds
    rest = seconds - 0.002
    if rest > 0:
        time.sleep(rest)
    while time.perf_counter() < end:
        pass

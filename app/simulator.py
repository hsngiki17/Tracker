"""Five simulated trucks for the public demo, so no real location is ever shown.

Every hour, four of them fail, each in its own way and at its own time. The fifth never fails.
They follow the app's rules: a message waits until the server accepts it, and the oldest goes first.
"""

import math
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

TRUCKS = ["truck-1", "truck-2", "truck-3", "truck-4", "truck-5"]
FAULTS = {                                           # Truck: what fails, from and until which minute of the hour
    "truck-1": ("no connection", 5, 15),
    "truck-2": ("phone off", 20, 30),
    "truck-3": ("battery empty", 35, 45),
    "truck-4": ("wrong ID", 50, 60),
}


def fault_now(truck: str, now: datetime) -> str | None:
    name, start, end = FAULTS.get(truck, (None, 0, 0))
    return name if start <= now.minute < end else None


def write(truck: str, now: datetime) -> dict:
    """One message, with the names that the app uses."""
    angle = now.minute / 60 * 2 * math.pi            # A made-up round trip in London, once an hour
    battery = 80
    if truck == "truck-3":
        battery = 100 - 2 * ((now.minute - 45) % 60)   # Full at minute 45, down to 2% at minute 34
    return {
        "timestamp": int(now.timestamp()),
        "lat": round(51.5 + 0.05 * math.sin(angle), 6),
        "lon": round(-0.12 + 0.08 * math.cos(angle), 6),
        "speed": 20,
        "batt": battery,
    }


def one_minute(now: datetime, waiting: dict, send):
    """Every truck writes a message, then sends all that are waiting, oldest first."""
    for truck in TRUCKS:
        fault = fault_now(truck, now)
        if fault in ("phone off", "battery empty"):
            continue                                 # Nothing is written at all
        waiting[truck].append(write(truck, now))
        if fault == "no connection":
            continue                                 # Written, but it can't be sent yet
        device = f"{truck}-typo-{now:%d%H}" if fault == "wrong ID" else truck
        while waiting[truck] and send({"id": device, **waiting[truck][0]}):
            waiting[truck].pop(0)


def send(message: dict) -> bool:
    """True if the server accepted it."""
    try:
        data = urllib.parse.urlencode(message).encode()
        with urllib.request.urlopen(os.environ["SERVER_URL"], data, timeout=10):
            return True
    except OSError:                                  # Refused (such as 403) or not reachable: try again later
        return False


if __name__ == "__main__":
    waiting = {truck: [] for truck in TRUCKS}
    while True:
        one_minute(datetime.now(timezone.utc), waiting, send)
        time.sleep(60 - time.time() % 60)            # Until the next full minute

"""Receives the messages that the Traccar Client app sends from a phone."""

import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field, ValidationError

log = logging.getLogger("uvicorn.error")
KNOTS_TO_KMH = 1.852

DEVICE_IDS = os.environ["DEVICE_IDS"].split(",")              # The devices we know
pool = ConnectionPool(os.environ["DATABASE_URL"], open=False)   # Open connections, ready to reuse


@asynccontextmanager
async def lifespan(app: FastAPI):
    """At the start: connect to the database, then create the tables and the view."""
    pool.open(wait=True)
    with pool.connection() as db:
        for name in ("schema.sql", "silences.sql"):
            db.execute(Path(__file__).with_name(name).read_text())
    yield
    pool.close()


app = FastAPI(title="Tracker", lifespan=lifespan)


class Message(BaseModel):
    """One message, with the names that the app uses."""
    timestamp: int                                   # Seconds since 1970
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)
    accuracy: float | None = None                    # Metres
    speed: float | None = None                       # Knots
    batt: int | None = Field(None, ge=0, le=100)     # Percent
    charge: bool | None = None


async def read_form(request: Request) -> dict:
    return dict(await request.form())


@app.post("/")
def receive(form: dict = Depends(read_form)):
    """Save one message.

    The phone deletes a message only after we answer 200. Until then it sends the same one again,
    and the newer ones wait behind it. So the answer matters:
      saved            -> 200, the phone goes on to the next one
      can't be read    -> 200 too, or this one would block all the others for ever
      unknown device   -> 403, the phone keeps its messages until the ID is fixed
    """
    device = str(form.get("id", ""))
    if device not in DEVICE_IDS:
        note_unknown(device)
        raise HTTPException(403, "Unknown device")
    try:
        message = Message(**form)
        recorded_at = datetime.fromtimestamp(message.timestamp, timezone.utc)
    except (ValidationError, ValueError, OverflowError, OSError):
        log.warning("Skipped a message from %s that can't be read", device)
        return {"saved": False}
    save(device, recorded_at, message)
    return {"saved": True}


def save(device: str, recorded_at: datetime, message: Message):
    speed_kmh = None if message.speed is None else message.speed * KNOTS_TO_KMH
    with pool.connection() as db:
        db.execute(
            """
            INSERT INTO messages (device, recorded_at, lat, lon, accuracy_m, speed_kmh, battery, charging)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT DO NOTHING
            """,
            (device, recorded_at, message.lat, message.lon,
             message.accuracy, speed_kmh, message.batt, message.charge),
        )


def note_unknown(device: str):
    """Remember who tried, so a wrong ID can be told apart from a phone that is off."""
    with pool.connection() as db:
        db.execute(
            """
            INSERT INTO unknown_devices (device) VALUES (%s)
            ON CONFLICT (device) DO UPDATE
            SET last_seen = now(), tries = unknown_devices.tries + 1
            """,
            (device[:50].replace("\0", ""),),
        )


@app.get("/health")
def health():
    """Answers only if the database answers too."""
    with pool.connection() as db:
        db.execute("SELECT 1")
    return {"status": "ok"}

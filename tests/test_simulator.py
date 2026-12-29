"""Two simulated hours, from the trucks to the named causes."""

from datetime import datetime, timedelta, timezone

from app.simulator import TRUCKS, one_minute
from test_causes import causes


def test_every_fault_gets_its_name(db):
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(hours=3)
    waiting = {truck: [] for truck in TRUCKS}

    def send(message):
        """Stands in for the API, because these messages arrive in the past."""
        if message["id"] not in TRUCKS:
            db.execute(
                "INSERT INTO unknown_devices (device, first_seen) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (message["id"], now),
            )
            return False
        db.execute(
            "INSERT INTO messages (device, recorded_at, received_at, battery) VALUES (%s, to_timestamp(%s), %s, %s)",
            (message["id"], message["timestamp"], now, message["batt"]),
        )
        return True

    for minute in range(125):                        # Then everything stops, as when our server is down
        now = start + timedelta(minutes=minute)
        one_minute(now, waiting, send)

    down = "Our server was down"
    assert causes(db, "truck-1") == ["No connection", "No connection", down]
    assert causes(db, "truck-2") == ["Phone off or app stopped", "Phone off or app stopped", down]
    assert causes(db, "truck-3") == ["Battery empty", "Battery empty", down]
    assert causes(db, "truck-4") == ["Wrong device ID", "Wrong device ID", down]
    assert causes(db, "truck-5") == [down]

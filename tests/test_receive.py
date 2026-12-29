"""What happens to each kind of message a phone can send."""

import time

NOW = int(time.time())
GOOD = {"id": "phone-1", "timestamp": NOW, "lat": 33.7, "lon": 73.1, "speed": 10, "batt": 80, "charge": "true"}


def test_saves_a_message(client, db):
    assert client.post("/", data=GOOD).json() == {"saved": True}
    row = db.execute("SELECT device, lat, round(speed_kmh), battery, charging FROM messages").fetchone()
    assert row == ("phone-1", 33.7, 19, 80, True)     # 10 knots = 18.52 km/h


def test_late_message_keeps_both_times(client, db):
    client.post("/", data=GOOD | {"timestamp": NOW - 600})
    minutes = db.execute("SELECT extract(epoch FROM received_at - recorded_at) / 60 FROM messages").fetchone()[0]
    assert 10 <= minutes < 11


def test_same_message_twice_is_saved_once(client, db):
    assert client.post("/", data=GOOD).status_code == 200
    assert client.post("/", data=GOOD).status_code == 200
    assert db.execute("SELECT count(*) FROM messages").fetchone() == (1,)


def test_message_without_location(client, db):
    message = {"id": "phone-1", "timestamp": NOW, "batt": 80}
    client.post("/", data=message)
    client.post("/", data=message)
    assert db.execute("SELECT lat, battery FROM messages").fetchall() == [(None, 80)]


def test_broken_message_does_not_block_the_phone(client, db):
    for broken in ({"timestamp": "oops"}, {"lat": 999}, {"batt": 5000}, {"timestamp": 10**18}):
        response = client.post("/", data=GOOD | broken)
        assert (response.status_code, response.json()) == (200, {"saved": False})
    assert db.execute("SELECT count(*) FROM messages").fetchone() == (0,)


def test_unknown_device_is_refused_and_noted(client, db):
    for _ in range(2):
        assert client.post("/", data=GOOD | {"id": "phnoe-1"}).status_code == 403
    assert db.execute("SELECT device, tries FROM unknown_devices").fetchall() == [("phnoe-1", 2)]
    assert db.execute("SELECT count(*) FROM messages").fetchone() == (0,)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}

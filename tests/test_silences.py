"""The silences view: which gaps it finds, and whether the phone was working during them."""


def add(db, written, arrived=None, device="phone-1"):
    """Add a message; times are in minutes before now. Delivery itself takes 3 seconds, as on the real phone."""
    arrived = written if arrived is None else arrived
    db.execute(
        """
        INSERT INTO messages (device, recorded_at, received_at)
        VALUES (%s, now() - make_interval(mins => %s), now() - make_interval(mins => %s) + INTERVAL '3 seconds')
        """,
        (device, written, arrived),
    )


def silences(db):
    """(device, minutes, still silent?, messages that arrived late), oldest first."""
    return db.execute(
        """
        SELECT device, round(extract(epoch FROM lasted) / 60)::int, ended IS NULL, arrived_late
        FROM silences ORDER BY started
        """
    ).fetchall()


def test_regular_messages_are_not_a_silence(db):
    for minute in (8, 6, 4, 2, 0):
        add(db, minute)
    assert silences(db) == []


def test_no_connection_messages_arrive_late(db):
    add(db, 30)
    for minute in (28, 26, 24, 22):                  # Written on time, delivered 20 minutes ago
        add(db, minute, arrived=20)
    for minute in range(18, -1, -2):
        add(db, minute)
    assert silences(db) == [("phone-1", 10, False, 4)]


def test_phone_off_leaves_a_gap(db):
    add(db, 30)
    for minute in range(20, -1, -2):
        add(db, minute)
    assert silences(db) == [("phone-1", 10, False, 0)]


def test_still_silent_now(db):
    add(db, 12)
    assert silences(db) == [("phone-1", 12, True, 0)]


def test_devices_are_kept_apart(db):
    for minute in range(20, -1, -2):
        add(db, minute, device="phone-2")            # Busy, but must not hide the other one
    add(db, 20)
    add(db, 0)
    assert silences(db) == [("phone-1", 20, False, 0)]

"""The causes view: one test for each cause it can name."""

from test_silences import add


def causes(db, device="phone-1"):
    return [row[0] for row in db.execute("SELECT cause FROM causes WHERE device = %s ORDER BY started", (device,))]


def regular(db, first, last, device="phone-1"):
    """A message every 2 minutes, from `first` to `last` minutes ago."""
    for minute in range(first, last - 1, -2):
        add(db, minute, device=device)


def test_no_connection(db):
    regular(db, 40, 30)
    for minute in (28, 26, 24, 22):                  # Written on time, delivered 20 minutes ago
        add(db, minute, arrived=20)
    regular(db, 18, 0)
    assert causes(db) == ["No connection"]


def test_phone_off(db):
    regular(db, 40, 30)
    regular(db, 20, 0)
    assert causes(db) == ["Phone off or app stopped"]


def test_battery_empty(db):
    regular(db, 40, 30)
    db.execute("UPDATE messages SET battery = 3")
    regular(db, 20, 0)
    assert causes(db) == ["Battery empty"]


def test_still_silent(db):
    regular(db, 40, 30)
    assert causes(db) == ["Not known yet"]


def test_wrong_device_id(db):
    regular(db, 40, 30)
    db.execute("INSERT INTO unknown_devices (device, first_seen) VALUES ('phone-l', now() - INTERVAL '25 minutes')")
    assert causes(db) == ["Wrong device ID"]


def test_internet_bot_is_not_a_wrong_id(db):
    regular(db, 40, 30)
    db.execute("INSERT INTO unknown_devices (device, first_seen) VALUES ('', now() - INTERVAL '25 minutes')")
    assert causes(db) == ["Not known yet"]


def test_server_down_silences_everyone(db):
    regular(db, 40, 30)
    regular(db, 41, 31, device="phone-2")
    regular(db, 20, 0)
    regular(db, 21, 1, device="phone-2")
    assert causes(db) == causes(db, "phone-2") == ["Our server was down"]


def test_one_working_device_means_the_server_was_up(db):
    regular(db, 40, 30)
    regular(db, 20, 0)
    regular(db, 40, 30, device="phone-2")
    regular(db, 20, 0, device="phone-2")
    regular(db, 41, 1, device="phone-3")             # Never stopped sending
    assert causes(db) == ["Phone off or app stopped"]


def test_a_device_that_left_long_ago_does_not_count(db):
    regular(db, 200, 190, device="phone-3")
    regular(db, 40, 30)
    regular(db, 41, 31, device="phone-2")
    regular(db, 20, 0)
    regular(db, 21, 1, device="phone-2")
    assert causes(db) == ["Our server was down"]

-- One row for each message from a device.
CREATE TABLE IF NOT EXISTS messages (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    device      TEXT        NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,                 -- when the phone wrote the message
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),   -- when it reached us; the difference is the delay
    lat         DOUBLE PRECISION,                     -- empty = the phone is on, but has no location
    lon         DOUBLE PRECISION,
    accuracy_m  DOUBLE PRECISION,
    speed_kmh   DOUBLE PRECISION,
    battery     INTEGER,                              -- percent
    charging    BOOLEAN,

    -- If our answer gets lost, the phone sends the same message again: keep it once.
    UNIQUE NULLS NOT DISTINCT (device, recorded_at, lat, lon)
);

-- Devices that tried to send with an ID we don't know, such as a typing mistake.
CREATE TABLE IF NOT EXISTS unknown_devices (
    device     TEXT PRIMARY KEY,
    first_seen TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen  TIMESTAMPTZ NOT NULL DEFAULT now(),
    tries      INTEGER     NOT NULL DEFAULT 1
);

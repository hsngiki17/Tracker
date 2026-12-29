-- Every time we heard nothing from a device for more than 5 minutes.
DROP VIEW IF EXISTS silences;
CREATE VIEW silences AS
WITH contacts AS (
    -- Each message, next to the one that arrived after it
    SELECT device,
           received_at AS started,
           LEAD(received_at) OVER (PARTITION BY device ORDER BY received_at) AS ended
    FROM messages
)
SELECT device,
       started,
       ended,                                        -- empty = still silent now
       COALESCE(ended, now()) - started AS lasted,
       (
           -- Written during the silence, but delivered after it: the phone was working all along
           SELECT count(*)
           FROM messages m
           WHERE m.device = contacts.device
             AND m.recorded_at > contacts.started
             AND m.recorded_at < contacts.ended
             AND m.received_at - m.recorded_at > INTERVAL '1 minute'
       ) AS arrived_late
FROM contacts
WHERE COALESCE(ended, now()) - started > INTERVAL '5 minutes';

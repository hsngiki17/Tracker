-- Every time we heard nothing from a device for more than 5 minutes.
DROP VIEW IF EXISTS causes, silences;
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


-- The most likely cause of each silence, and what to ask the customer. The first rule that fits wins.
CREATE VIEW causes AS
WITH clues AS (
    SELECT s.*,
           (
               -- Did every other device that was sending go silent at the same moment?
               SELECT bool_and(EXISTS (
                   SELECT 1 FROM silences o
                   WHERE o.device = others.device
                     AND o.started BETWEEN s.started - INTERVAL '3 minutes' AND s.started + INTERVAL '3 minutes'
               ))
               FROM (
                   SELECT DISTINCT device FROM messages
                   WHERE device <> s.device
                     AND received_at BETWEEN s.started - INTERVAL '10 minutes' AND s.started + INTERVAL '3 minutes'
               ) others
           ) AS all_silent,
           EXISTS (
               -- Did an ID we don't know show up during the silence? (Empty IDs are internet bots)
               SELECT 1 FROM unknown_devices u
               WHERE u.device <> ''
                 AND u.first_seen BETWEEN s.started AND COALESCE(s.ended, now())
           ) AS unknown_id,
           (
               SELECT battery FROM messages m
               WHERE m.device = s.device AND m.received_at <= s.started
               ORDER BY m.received_at DESC LIMIT 1
           ) AS last_battery
    FROM silences s
)
SELECT device, started, ended, lasted, arrived_late, last_battery, cause,
       CASE cause
           WHEN 'Our server was down'       THEN 'Nothing, the fault is on our side'
           WHEN 'Wrong device ID'           THEN 'Was the ID in the app changed?'
           WHEN 'No connection'             THEN 'Was it somewhere without signal, or was mobile data off?'
           WHEN 'Battery empty'             THEN 'Are the charger and its cable working?'
           WHEN 'Not known yet'             THEN 'Is the phone on, and does it have internet?'
           WHEN 'Phone off or app stopped'  THEN 'Was the phone off or standing still? May the app run in the background?'
       END AS ask
FROM clues
CROSS JOIN LATERAL (
    SELECT CASE
        WHEN all_silent         THEN 'Our server was down'
        WHEN unknown_id         THEN 'Wrong device ID'
        WHEN arrived_late > 0   THEN 'No connection'
        WHEN last_battery <= 5  THEN 'Battery empty'
        WHEN ended IS NULL      THEN 'Not known yet'
        ELSE                         'Phone off or app stopped'
    END AS cause
) named;

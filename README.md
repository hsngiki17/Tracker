# Tracker

*A tracker went silent. Why?*

**Live demo:** [dashboard](https://tracker-hassaan.duckdns.org) with five simulated trucks, running on AWS with Docker and HTTPS. No sign-in needed. [Test runs](https://github.com/hsngiki17/Tracker/actions/workflows/tests.yml)

A phone sends its location and battery level to this backend, the way a truck's tracker does.\
When the messages stop, SQL finds the silence and names the likely cause.\
Grafana shows it, with the question to ask the customer.

> *Scope: a small version of a fleet-tracking backend, built to practise finding out why a device stopped sending.*
> - *The public demo uses simulated trucks. My own phone tested the system, and its data stays private.*
> - *The phone runs a ready-made app, [Traccar Client](https://github.com/traccar/traccar-client). Everything that receives and explains its messages is in this repository.*

## How it works

```mermaid
flowchart LR
    P["Phone (Traccar Client)"] -->|HTTPS| API["API: app/main.py"] --> DB[("PostgreSQL")]
    S["Five simulated trucks: app/simulator.py"] --> API2["Same API"] --> DB2[("Demo database")]
    DB2 --> V["SQL, silences and causes: app/silences.sql"] --> G["Grafana dashboard and alert: grafana/"]
```

**The main idea:** every message has two times, when the phone **wrote** it and when it **reached us**.

- Messages that were written during the silence but arrived after it: the phone was working, and only the **connection** was missing.
- No such messages: the **phone or the app** had stopped.

## Causes

*Checked in this order. The first one that fits wins.*

| What the server sees | Likely cause |
|---|---|
| Every device went silent at the same moment | Our server was down |
| An unknown ID appeared during the silence | Wrong device ID |
| Messages from the silence arrived late | No connection |
| The last battery level was 5% or less | Battery empty |
| Still silent | Not known yet |
| Anything else | Phone off or app stopped |

*From the server, a phone that is off and an app that was stopped look the same. So the dashboard shows a question to ask instead of guessing.*

## Results

| Check | Result |
|---|---|
| Real phone, internet turned off for 12 minutes | One 13-minute silence, 11 messages arrived late: "No connection" |
| Two simulated hours, 8 faults of 4 kinds | All 8 named correctly |
| All trucks stop at once | "Our server was down" for every truck |

**A real problem it helped to solve:** my phone kept going silent about 2 minutes after each start.
1. Every request had been saved, so the database wasn't losing messages.
2. It also happened with a charged battery and without battery limits.
3. The app's source code showed that it stops its normal messages when the phone stands still.
4. After I changed two settings, messages came every minute without a gap.

The fix became a [help article](help/tracker-stops-when-parked.md).

## Help articles

- [My tracker has stopped sending](help/tracker-went-silent.md)
- [My tracker stops when the vehicle is parked](help/tracker-stops-when-parked.md)
- [Example reply to a customer](help/example-reply.md)

## Run

**Start everything** (Docker), then open http://localhost:3000. The first silences appear within the hour.
```bash
docker compose -f compose.yaml -f compose.demo.yaml up --build
```

**Run the tests** (Python 3.14; they use a database of their own):
```bash
docker run --rm --detach -p 5432:5432 -e POSTGRES_PASSWORD=localdev -e POSTGRES_DB=tracker_test postgres:17
pip install -r requirements-dev.txt
python -m pytest
```

## Design decisions

- **Two databases:** the dashboard can only reach the simulated one, and only to read. My real location can't leak through it.
- **GitHub login (OAuth 2.0):** everyone can look, and only my account can change things. Grafana stores no passwords.
- **200, even for a message that can't be read:** the app sends the oldest message first and repeats it until it is accepted, so one bad message would block all the others.
- **5 minutes counts as silence**, because messages normally come every 1 to 2 minutes.
- **Known limits:** the rules were checked on simulated faults and one real one, not on a real fleet. The alert shows in Grafana but isn't sent by email.

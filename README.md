<img width="1000" alt="Prodos Logo" src="https://github.com/user-attachments/assets/117348fd-e69d-4518-9f48-74eee184203b" />

# Prodos
Prodos is an AI-centered wireless security system built with ESP32 sensors, automated attack detection, and a real-time dashboard. It personalizes AI workflows to turn network events into clear, actionable insights, to help business managers monitor their security, reduce reliance on day-to-day cybersecurity analysts, and make informed decisions.

ESP32 sensors sniff 802.11 traffic and publish over MQTT; a backend stores frames, a detection engine
flags attacks, and detected events become plain-language alerts on a live
dashboard — "Someone is trying to knock customers off your WiFi", not "deauth
flood, 63 frames/sec".

- `AGENTS.md` — full project context: architecture, data contracts, task backlog.
  Read this before changing anything.
- `docs/API.md` — the REST/WebSocket guide for frontend work.

## Pilot deployment

Single host: a Raspberry Pi 4 (4GB) or a small cloud VM. Everything the repo
owns runs in Docker Compose. By Feb this is what the 2-week pilot runs on.

### Bring-up

On a clean machine, from the repo root:

```bash
cp .env.example .env      # compose/pilot only - the host-local backend reads backend/.env, not this file (see docs/plans/demo.md)
# set POSTGRES_PASSWORD and the three MQTT_*_PASSWORD values (all required),
# plus LLM_API_KEY if you want live LLM text
docker compose -f docker-compose.prod.yml --env-file .env up -d
```

Then verify, in this order — each step is a real dependency of the next:

```bash
docker compose -f docker-compose.prod.yml ps               # db, mosquitto, detection, backend
curl -fsS http://localhost:8000/health                    # {"status":"ok"}
docker compose -f docker-compose.prod.yml exec db \
  psql -U prodos -d prodos -c '\dt'                        # frames/events/alerts/...
```

`POSTGRES_PASSWORD` and the three `MQTT_*_PASSWORD` values are required by the compose file itself
(`${VAR:?...}`), so a missing one aborts `up` with a clear message rather than deploying the dev
`prodos:prodos` credential or an empty broker password. The broker hashes those passwords into
`/mosquitto/data/passwd` on every start; `docs/plans/pilot.md` covers the mechanism, the topic ACLs
and the three acceptance checks.

### Point sensors at the host

The broker refuses anonymous clients, so every publisher needs its role credential. The ESP32
firmware has nowhere to store one yet (FW-1), which is why the simulator stands in until it does:

```bash
# detection and backend read their credentials from .env inside compose
set -a; . ./.env; set +a

# ESP32 firmware: broker host/port = the pilot host's LAN address, port 1883
# (no credential support yet -- see Known gaps)
python scripts/fake_sensor.py --host <PILOT_HOST_LAN_IP> \
  --username sensor --password "$MQTT_SENSOR_PASSWORD"              # benign beacons
python scripts/fake_sensor.py --host <PILOT_HOST_LAN_IP> --deauth \
  --username sensor --password "$MQTT_SENSOR_PASSWORD"              # attack sim
```

Then confirm frames are arriving at all:

```bash
curl -fsS "http://localhost:8000/frames/recent?limit=5"
```

Empty means the sensor is not reaching the broker. Check in this order:
`docker compose ... logs mosquitto` (did it accept the connection? is the username in
`infra/mosquitto/acl`?), then the sensor's own serial/log output for its configured host.

Only MQTT (1883) and the backend (8000) are published to the LAN. Postgres is
deliberately not — reach it with `docker compose ... exec db psql`.

### Sizing a Raspberry Pi 4

Idle is comfortable. Under attack simulation, `--deauth` generates ~60 frames/sec
per sensor and the backend writes every one, so expect the Postgres volume — not
RAM — to be the binding constraint. Two controls, both already in place:
`RETENTION_DAYS=7` (default) and Mosquitto's `max_queued_messages` in
`infra/mosquitto/mosquitto.prod.conf`. Lower `RETENTION_DAYS` first if the SD
card fills; the frame table is by far the largest.

### Known gaps before a real pilot

- **The detection engine is in the compose file now, but it is a single shared account.** It
  subscribes frames and publishes `prodos/events` under the `detection` role
  (`docker-compose.prod.yml`, `infra/mosquitto/acl`).
- **Broker authentication is on, per-sensor identity is not.** `allow_anonymous false`, one password
  per role from `.env`, topic ACLs in `infra/mosquitto/acl`, password file rebuilt at every broker
  start (`infra/mosquitto/auth-entrypoint.sh`). The ESP32 firmware still cannot hold a credential,
  so the sensors share the `sensor` account and can impersonate each other. **No TLS:** the
  passwords cross the LAN in clear text, so do not expose port 1883 to the internet.
- **QoS 1 is implemented end-to-end (PRO-16 closed).** The backend subscribes `prodos/events` at
  QoS 1 with a persistent session (`clean_session=False`, fixed client id), and
  `detection/main.py` publishes at QoS 1. An event queued while the backend is down survives a
  broker restart and is delivered on reconnect — acceptance (c) in `docs/plans/pilot.md`, which is
  still pending a Docker host.
- **No authentication or TLS on the API.** Port 8000 is plain HTTP; owner endpoints use
  `X-Admin-Key` (F-19).
- **No automated backup.** `pgdata` is a named volume and nothing snapshots it.
  Alerts and the `explanation_logs` fine-tuning dataset are the irreplaceable
  part; a nightly `pg_dump` is the obvious next step.

## Local development

See `AGENTS.md` §6 (or take the Docker-free route: the one-command demo harness in `docs/plans/demo.md` - its prerequisites also install the dev deps the test suite needs, while the `docker compose up` below additionally requires Docker Desktop, which is not installed by default). Short version on Windows:

```powershell
docker compose up -d db mosquitto
cd backend
.\.venv\Scripts\python.exe run.py --reload     # NOT `uvicorn app.main:app`
```

Tests need no broker and no database:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

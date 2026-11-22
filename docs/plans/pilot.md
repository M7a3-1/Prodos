Prodos pilot deployment — broker auth and detection service (PRO-17)

Status: written, not yet run against Docker. The integrator runs the three acceptance blocks at the
end on a Docker host and pastes the output; until that happens this task stays `[static]`.

This is F-7's remaining scope. F-7 (`841b42f`) landed persistence. This one lands:

- `allow_anonymous false` on the pilot broker, one password per role, per-role topic ACLs.
- The detection engine as a compose service. Without it the container's `localhost` is itself, so
  it could never reach the broker (that was PRO-27's missing piece).
- A persistent MQTT session for the backend's event subscriber. The broker's `persistence true`
  cannot redeliver a queued QoS 1 event to a subscriber that asked for a clean session, which is
  paho's default; without this, acceptance (c) below would pass on paper and fail for real.

TLS is still out of scope, and so is per-sensor identity: the ESP32 firmware has nowhere to store a
credential (FW-1). API auth is unrelated and already exists (`X-Admin-Key`, F-19).

## Services

| Service | Broker account | Reads | Writes |
| --- | --- | --- | --- |
| `mosquitto` | — | — | — |
| `db` | not an MQTT client | — | — |
| `detection` | `detection` (shared) | `prodos/sensors/+/frames` | `prodos/events` |
| `backend` | `backend` (shared) | frames + events | nothing |
| ESP32 sensors | `sensor` (shared) | nothing | `prodos/sensors/{id}/frames` |

Four services, `docker compose -f docker-compose.prod.yml --env-file .env ps`.

## Secrets

All four live in `.env` (gitignored) and nowhere else. `docker-compose.prod.yml` interpolates them,
and `${MQTT_*_PASSWORD:?...}` aborts `up` if one is missing, so a half-filled file fails loudly
instead of deploying an account with an empty password.

| Variable | Used by |
| --- | --- |
| `POSTGRES_PASSWORD` | `db` |
| `MQTT_SENSOR_PASSWORD` | broker password file; `scripts/fake_sensor.py --password` |
| `MQTT_DETECTION_PASSWORD` | broker password file; `detection` service |
| `MQTT_BACKEND_PASSWORD` | broker password file; `backend` service |

The backend reads `MQTT_USERNAME` / `MQTT_PASSWORD`; compose maps `MQTT_BACKEND_*` onto them so the
same `.env` still works for a host-local run against the anonymous dev broker.

Generate each with:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(24))"
```

## How the password file is made

`infra/mosquitto/auth-entrypoint.sh` is the compose entrypoint for the broker. On every container
start it:

1. refuses to start if any of the three passwords is empty;
2. deletes `/mosquitto/data/passwd` and rebuilds it with `mosquitto_passwd -b`, one user per role;
3. `chown`s it to `mosquitto` and `exec`s the image's own entrypoint, which drops privileges.

The broker config mount stays read-only and `infra/` never holds a hash: `.env` is the only source
of truth. Rotation is therefore:

```bash
# edit the password in .env, then
docker compose -f docker-compose.prod.yml --env-file .env up -d --force-recreate mosquitto detection backend
```

The broker restarts under the new file, and the two clients reconnect with the new credentials. Skip
the recreate and every service keeps authenticating with the old password until it next reconnects.
That is MQTT behaving normally, not a bug — it is why the recreate is in the command.

`shortcut:` `mosquitto_passwd -b` takes the password as an argument, so the plaintext is briefly
visible in the broker container's process list. The pilot host is single-tenant. Switch to the
interactive form if the broker is ever shared.

## ACL

`infra/mosquitto/acl`, mounted read-only at `/mosquitto/acl`. Usernames there are the defaults from
`.env.example` (`sensor`, `detection`, `backend`). If you change `MQTT_*_USERNAME`, edit that file in
the same commit: otherwise the client authenticates and then has every publish and subscribe denied.
The broker stays up, the client stays connected, and only the broker log says `Denied` — a silent
failure from the client's side.

A subscription is granted only when the requested filter is covered by an allowed one, which is why
`topic read prodos/sensors/+/frames` authorises the wildcard subscribe both consumers use.

## Acceptance

Run on the pilot host, from the repo root, with a filled-in `.env`. The sensor commands need
`paho-mqtt`, which arrives with `aiomqtt`: use the backend venv if the checkout has one
(`backend\.venv\Scripts\python.exe scripts\fake_sensor.py` on Windows).

### (a) Anonymous clients are refused

Run the probe from the backend container: it already has the MQTT client stack the stack uses, so
there is no second tool to trust or install.

```bash
docker compose -f docker-compose.prod.yml --env-file .env exec -T backend python - <<'PY'
import asyncio
import aiomqtt

async def main():
    try:
        async with aiomqtt.Client("mosquitto", 1883):
            print("CONNECTED ANONYMOUSLY - allow_anonymous is still on")
    except aiomqtt.MqttError as error:
        print(f"refused: {error}")

asyncio.run(main())
PY
```

Expected (the `[code:5]` prefix is aiomqtt echoing the CONNACK return code):

```
refused: [code:5] Connection Refused: not authorised.
```

The part that matters is `Connection Refused: not authorised`. Any other outcome means the running
container did not load the intended config. Check
`docker compose -f docker-compose.prod.yml --env-file .env logs mosquitto`; a missing
`password_file` or a stale `mosquitto.conf` shows up there first.

### (b) Credentialed, end to end

```bash
# 1. stack up; the broker logs the usernames it authenticated
docker compose -f docker-compose.prod.yml --env-file .env up -d
docker compose -f docker-compose.prod.yml --env-file .env ps          # four services
docker compose -f docker-compose.prod.yml --env-file .env logs --tail=200 mosquitto \
  | grep "New client connected"

# 2. drive the real pipeline: sensor -> broker -> detection -> prodos/events -> backend
set -a; . ./.env; set +a
python scripts/fake_sensor.py --host <PILOT_HOST_LAN_IP> --sensor sensor-01 \
  --deauth --username sensor --password "$MQTT_SENSOR_PASSWORD"        # ~15 s, then Ctrl+C

# 3. what crossed
curl -fsS "http://localhost:8000/frames/recent?limit=2"
curl -fsS "http://localhost:8000/alerts?limit=3"
docker compose -f docker-compose.prod.yml --env-file .env logs --tail=20 detection
```

Pass:

- step 1 shows a connection line carrying `u'detection'` and one carrying `u'backend'`; after step 2,
  also `u'sensor'`.
- step 3 returns frames, and an alert whose `title` is the deauth template
  (`Someone is trying to knock customers off your WiFi`), while the detection log ends with
  `Event sent: deauth_flood (severity ...)`.

`scripts/fake_sensor.py` is the stand-in for the ESP32: the firmware cannot authenticate yet, so the
`--username` / `--password` flags exist on the simulator only.

### (c) QoS 1 survives a broker restart while the subscriber is offline

This is the real-broker half of PRO-16 and F-7's pending persistence check.

```bash
# 1. take the only persistent subscriber offline
docker compose -f docker-compose.prod.yml --env-file .env stop backend

# 2. publish one real QoS 1 event while it is down (flood starts at +10 s)
set -a; . ./.env; set +a
python scripts/fake_sensor.py --host <PILOT_HOST_LAN_IP> --deauth \
  --username sensor --password "$MQTT_SENSOR_PASSWORD"                 # ~15 s, then Ctrl+C

# 3. restart the broker itself, gracefully
docker compose -f docker-compose.prod.yml --env-file .env restart mosquitto
docker compose -f docker-compose.prod.yml --env-file .env ps           # mosquitto healthy again

# 4. bring the subscriber back
docker compose -f docker-compose.prod.yml --env-file .env start backend

# 5. the queued event was delivered and became an alert now, not at step 2
docker compose -f docker-compose.prod.yml --env-file .env exec db \
  psql -U ${POSTGRES_USER:-prodos} -d ${POSTGRES_DB:-prodos} -c \
  "select alert_id, title, created_at from alerts order by created_at desc limit 3;"
```

Pass: the newest alert was created *after* step 4, and its `created_at` is minutes later than the
flood. Nothing could have written it at step 2 — the only consumer was down.

Negative control, worth running once because it is the whole point: delete only
`clean_session=False` from `events_ingest_loop` in `backend/app/mqtt.py` (leave `identifier=` — paho
requires an id when the session is clean, and removing both would just fail the connect), rebuild the
backend image, and repeat. Step 5 then shows no such alert. The broker dropped the
session, and the queued event died with it. That behaviour is pinned by
`backend/tests/test_mqtt_auth.py::test_events_client_uses_a_persistent_session`.

`restart` is graceful, so the broker flushes. A hard `kill` or a power cut can lose up to
`autosave_interval` (300 s) of queued state — F-7's documented bound, unchanged here.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `Connection Refused: not authorised` from a pilot service | Wrong password, or an empty one. Check the `u'...'` in the broker log, then `.env`. |
| Client connects, then nothing is delivered | Username not present in `infra/mosquitto/acl`, or the topic is not listed for that role. The broker log says `Denied`; the client looks healthy. |
| Broker container exits with `mosquitto_passwd: not found` | The image tag lost the tool. Pin a tag that ships it, or install `mosquitto` in a derived image. |
| Broker exits with `: not found` / `\r` errors | `auth-entrypoint.sh` was copied from a Windows working tree with CRLF. Clone the repo on the host instead (`.gitattributes` forces LF on checkout). |
| Backend logs `events subscribed` in a loop, or the other backend loses its connection | Two backends share the fixed client id `prodos-backend-events`. One backend is the supported topology (same reasoning as the F-9 startup migration). |

## Still not covered

- **TLS.** Credentials cross the LAN in clear text. Do not expose port 1883 to the internet.
- **Per-sensor identity.** One shared sensor account, so a sensor can impersonate another. Needs
  FW-1 and a per-device credential.
- **API auth** is `X-Admin-Key` only, and port 8000 is plain HTTP (F-19).
- **Backup.** `pgdata` is an un-snapshotted named volume; alerts and `explanation_logs` are the
  irreplaceable part.

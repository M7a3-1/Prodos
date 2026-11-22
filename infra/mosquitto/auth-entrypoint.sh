#!/bin/sh
# PRO-17: turn the role passwords from the environment into a broker password
# file, then hand over to the image's own entrypoint (which sets ownership and
# drops privileges to `mosquitto`).
#
# Nothing secret is committed: the hashes are regenerated on every container
# start from the variables docker-compose.prod.yml interpolates out of .env.
# Rotating a password is `edit .env` + `up -d --force-recreate mosquitto`, and
# the file on the data volume is never the source of truth.
set -eu

: "${MQTT_SENSOR_PASSWORD:?set MQTT_SENSOR_PASSWORD in .env}"
: "${MQTT_DETECTION_PASSWORD:?set MQTT_DETECTION_PASSWORD in .env}"
: "${MQTT_BACKEND_PASSWORD:?set MQTT_BACKEND_PASSWORD in .env}"

passwd_file=/mosquitto/data/passwd
rm -f "$passwd_file"

add_user() {
    # shortcut: -b leaves the plaintext briefly in this container's argv. The
    # pilot host is single-tenant and the stdin form is not reliably scriptable;
    # switch to it if the broker is ever shared.
    mosquitto_passwd -b "$passwd_file" "$1" "$2"
}

add_user "$MQTT_SENSOR_USERNAME" "$MQTT_SENSOR_PASSWORD"
add_user "$MQTT_DETECTION_USERNAME" "$MQTT_DETECTION_PASSWORD"
add_user "$MQTT_BACKEND_USERNAME" "$MQTT_BACKEND_PASSWORD"

chown mosquitto:mosquitto "$passwd_file"
chmod 0600 "$passwd_file"

exec /docker-entrypoint.sh "$@"

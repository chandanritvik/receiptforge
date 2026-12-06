#!/bin/sh
set -eu

# Named volumes are created as root on first use. Drop to the unprivileged
# application user after making the data directory writable.
if [ "$(id -u)" = "0" ]; then
    mkdir -p "${UPLOAD_DIR:-/data/uploads}"
    chown appuser:appuser /data
    chown appuser:appuser "${UPLOAD_DIR:-/data/uploads}"
    exec gosu appuser "$@"
fi

exec "$@"

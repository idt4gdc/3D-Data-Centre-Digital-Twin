#!/bin/sh
# Runs once, when the postgres container starts on an empty volume.
set -e
echo "Restoring netbox.dump into database $POSTGRES_DB"
pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --exit-on-error /restore/netbox.dump
echo "Restore finished"

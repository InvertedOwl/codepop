#!/bin/sh
# Prepares one node of the multi-node setup, then runs the container's command.
#
# NODE_NAME   which node this is: "store:<store name>" or "hub:<region letter>"
# NODE_SEEDS  "true" on exactly one node: it seeds its database and shares a copy with the others,
#             so every node starts with the same rows and ids
# WAIT_ONLY   "true" for a node's worker: wait until the web container has set the node up
#
# State shared between containers lives in two volumes:
#   STATE_DIR  (/state)   this node's id file, private key and "ready" marker (web and worker of one node)
#   SHARED_DIR (/shared)  the seed copy and every node's public key (all nodes)
set -eu

STATE_DIR="${STATE_DIR:-/state}"
SHARED_DIR="${SHARED_DIR:-/shared}"
READY="$STATE_DIR/ready"

if [ "${WAIT_ONLY:-false}" = "true" ]; then
    echo "Waiting for ${NODE_NAME} to be set up..."
    while [ ! -f "$READY" ]; do sleep 2; done
    exec "$@"
fi

echo "Waiting for the database..."
until pg_isready -q -d "$DATABASE_URL"; do sleep 1; done

if [ ! -f "$READY" ]; then
    if [ "${NODE_SEEDS:-false}" = "true" ]; then
        echo "Seeding the first node (about a minute)..."
        python manage.py reset_db --seed --yes
        pg_dump -Fc -d "$DATABASE_URL" -f "$SHARED_DIR/seed.dump.tmp"
        mv "$SHARED_DIR/seed.dump.tmp" "$SHARED_DIR/seed.dump"
    else
        echo "Waiting for the seeded copy from the first node..."
        while [ ! -f "$SHARED_DIR/seed.dump" ]; do sleep 2; done
        psql -q -d "$DATABASE_URL" -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
        pg_restore --no-owner -d "$DATABASE_URL" "$SHARED_DIR/seed.dump"
    fi
    python manage.py sync_dev become "$NODE_NAME"
fi

# Trade public keys with the other nodes (stands in for a super_admin registering each node's key).
python manage.py sync_dev trust --dir "$SHARED_DIR/keys" --wait 300
touch "$READY"
exec "$@"

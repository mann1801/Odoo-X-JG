#!/bin/bash
# Starts Odoo. The first run also creates the "hackathon" database.
set -e
cd "$(dirname "$0")"
docker compose up -d --wait db
ready=$(docker compose exec -T db psql -U odoo -d postgres -Atc "SELECT 1 FROM pg_database WHERE datname = 'hackathon'")
if [ "$ready" != "1" ]; then
  echo "First run: creating the database. This takes a minute or two."
  docker compose run --rm -T odoo odoo -d hackathon -i base,web --with-demo --stop-after-init --no-http
fi
docker compose up -d odoo
echo "Odoo is starting at http://localhost:${ODOO_PORT:-8069}"

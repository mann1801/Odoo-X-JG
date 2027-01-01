#!/bin/bash
# Installs your module, or updates it if it is already installed.
# Usage: ./update.sh module_name
set -e
cd "$(dirname "$0")"
module="$1"
if [ -z "$module" ] || [ ! -f "addons/$module/__manifest__.py" ]; then
  echo "Usage: ./update.sh module_name   (a folder inside backend/addons)"
  exit 1
fi
docker compose stop odoo
docker compose run --rm -T odoo odoo -d hackathon -i "$module" -u "$module" --with-demo --stop-after-init --no-http
docker compose up -d odoo
echo "Updated $module. Refresh http://localhost:${ODOO_PORT:-8069}"

#!/bin/bash
# Runs a module's tests in a temporary database, so your data is not touched.
# Usage: ./test.sh module_name
cd "$(dirname "$0")"
export MSYS_NO_PATHCONV=1   # stops Git Bash on Windows from changing "/module_name"
module="$1"
if [ -z "$module" ] || [ ! -f "addons/$module/__manifest__.py" ]; then
  echo "Usage: ./test.sh module_name   (a folder inside backend/addons)"
  exit 1
fi
docker compose up -d --wait db
db="tests_$$"
docker compose run --rm -T odoo odoo -d "$db" --db-filter "^$db\$" -i "$module" --test-tags "/$module" --stop-after-init --no-http
result=$?
docker compose exec -T db dropdb -U odoo --if-exists "$db"
[ $result -eq 0 ] && echo "TESTS PASSED" || echo "TESTS FAILED: read the ERROR lines above"
exit $result

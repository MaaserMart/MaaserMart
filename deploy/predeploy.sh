#!/usr/bin/env bash
# Railway runs this once per deploy, before the new container takes traffic.
# Deploy only from main: this migrates the shared RDS database (D-YOSEF-railway).
set -euo pipefail

if [ -n "${RDS_INSTANCE_ID:-}" ]; then
  python manage.py wake_db --wait
fi
# D-084: fail the deploy rather than run on a database that sorts text by bytes.
python manage.py check_db_locale
python manage.py migrate --noinput
python manage.py createcachetable
# D-108: the listing-order audit line is written per deploy (and after seed).
python manage.py log_listing_order

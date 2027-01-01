#!/usr/bin/env bash
# Run Gunicorn and a Celery worker behind Caddy. If any of them exits, exit too,
# so Railway restarts the container (D-YOSEF-railway, D-120).
set -euo pipefail

gunicorn config.wsgi \
  --bind 127.0.0.1:8000 \
  --workers "${WEB_CONCURRENCY:-3}" \
  --access-logfile - \
  --error-logfile - &

# The worker is not optional: emails and chatbot answers are queued to SQS and
# only run here, never inside a web request (D-120).
celery -A config worker --loglevel=info --concurrency=1 &

caddy run --config /app/deploy/Caddyfile --adapter caddyfile &

wait -n
exit 1

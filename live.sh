#!/usr/bin/env bash
# Run MaaserMart locally against the live AWS services: RDS for the database and
# SES for email, both configured in .env. ./dev.sh is the offline version
# (local Postgres, emails printed to the terminal).
#
# What it does:
#   1. checks that .env has what RDS and SES need
#   2. starts the RDS instance if it is stopped and waits for it (a few minutes)
#   3. reports migrations RDS has not applied yet (it applies them only with --migrate)
#   4. runs the dev server with real email
#   5. on Ctrl-C, stops the RDS instance again so it does not cost money
#
# Usage:
#   ./live.sh                        serve on the first free port from 8000
#   ./live.sh --port 9000            serve on a specific port
#   ./live.sh --test-email a@b.com   send one SES test email before starting
#   ./live.sh --migrate              apply pending migrations to RDS (shared DB: main only)
#   ./live.sh --keep-db              leave RDS running on exit

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [ -t 1 ]; then
  BOLD=$'\033[1m'; DIM=$'\033[2m'; RED=$'\033[31m'; GREEN=$'\033[32m'; YELLOW=$'\033[33m'; OFF=$'\033[0m'
else
  BOLD=''; DIM=''; RED=''; GREEN=''; YELLOW=''; OFF=''
fi
say()  { printf '%s==>%s %s\n' "$GREEN" "$OFF" "$*"; }
warn() { printf '%slive:%s %s\n' "$YELLOW" "$OFF" "$*"; }
die()  { printf '%serror:%s %s\n' "$RED" "$OFF" "$*" >&2; exit 1; }

PORT="${PORT:-}"
TEST_EMAIL=""
DO_MIGRATE=0
KEEP_DB=0
while [ $# -gt 0 ]; do
  case "$1" in
    --port)       PORT="${2:?--port needs a number}"; shift 2 ;;
    --port=*)     PORT="${1#*=}"; shift ;;
    --test-email) TEST_EMAIL="${2:?--test-email needs an address}"; shift 2 ;;
    --migrate)    DO_MIGRATE=1; shift ;;
    --keep-db)    KEEP_DB=1; shift ;;
    -h|--help)    sed -n '2,18p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *)            die "unknown option: $1 (try --help)" ;;
  esac
done

command -v uv >/dev/null 2>&1 || die "uv is not installed (see https://docs.astral.sh/uv/)"
[ -f .env ] || die "no .env file; copy .env.example to .env and fill in the RDS and SES values"

# --- check .env ------------------------------------------------------------
# Django reads .env itself (config/settings/base.py). These checks only make a
# missing value fail here, with a clear message, instead of later on a page.
env_val() { sed -n "s/^$1=//p" .env | tail -1; }
missing=()
for key in DATABASE_URL RDS_INSTANCE_ID AWS_REGION AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY \
           EMAIL_HOST EMAIL_HOST_USER EMAIL_HOST_PASSWORD DEFAULT_FROM_EMAIL; do
  [ -n "${!key:-}" ] || [ -n "$(env_val "$key")" ] || missing+=("$key")
done
[ ${#missing[@]} -eq 0 ] || die "these are empty in .env: ${missing[*]}"
case "$(env_val DATABASE_URL)" in
  *rds.amazonaws.com*) ;;
  *) warn "DATABASE_URL in .env does not look like RDS; running against it anyway" ;;
esac
case "$(env_val DATABASE_URL)" in
  *REPLACE_ME*) die "DATABASE_URL in .env still has REPLACE_ME instead of the password" ;;
esac

export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.local}"
export LOCAL_SEND_REAL_EMAIL=true   # SES, not the console

manage() { uv run python manage.py "$@"; }

# --- stop RDS on the way out -------------------------------------------------
stop_rds() {
  [ -n "${WORKER_PID:-}" ] && kill "$WORKER_PID" 2>/dev/null || true
  [ "$KEEP_DB" = 1 ] && { warn "leaving RDS running (--keep-db)"; return; }
  trap '' INT   # a second Ctrl-C must not cut the stop short
  say "stopping the RDS instance (Ctrl-C is ignored until it is done)"
  # RDS refuses to stop an instance that is still starting, so wait for it to
  # come up first rather than leave it running (Ctrl-C during the wake, say).
  manage shell -v 0 -c '
import time
import boto3
from botocore.exceptions import ClientError
from django.conf import settings
rds = boto3.client("rds", region_name=settings.AWS_REGION)
name = settings.RDS_INSTANCE_ID
def status():
    return rds.describe_db_instances(DBInstanceIdentifier=name)["DBInstances"][0]["DBInstanceStatus"]
try:
    s = status()
    deadline = time.time() + 900
    while s not in ("available", "stopped", "stopping") and time.time() < deadline:
        print(f"RDS is {s}; waiting for it to finish before stopping it...", flush=True)
        time.sleep(15)
        s = status()
    if s in ("stopped", "stopping"):
        print(f"RDS is already {s}.")
    elif s == "available":
        rds.stop_db_instance(DBInstanceIdentifier=name)
        print(f"RDS is now {status()}.")
    else:
        print(f"RDS is still {s} after 15 minutes. Stop {name} in the AWS console.")
except ClientError as e:
    print("Could not stop RDS:", e.response["Error"]["Code"], f"- stop {name} in the AWS console.")
' || warn "could not stop RDS; stop it in the AWS console"
}

# --- wake RDS --------------------------------------------------------------
trap stop_rds EXIT   # set before the wake, so Ctrl-C while waiting still stops it
say "waking RDS (takes a few minutes if it was stopped)"
manage wake_db --wait || die "RDS did not come up; check the AWS keys and RDS_INSTANCE_ID in .env"

# --- migrations ------------------------------------------------------------
# RDS is shared by the whole team, and Railway migrates it from main. Applying a
# feature branch's migration here could break everyone else, so the default is
# to report only.
if ! manage migrate --check >/dev/null 2>&1; then
  if [ "$DO_MIGRATE" = 1 ]; then
    say "applying migrations to RDS"
    manage migrate --noinput
    manage createcachetable
  else
    warn "RDS is missing migrations from this branch:"
    manage showmigrations --plan 2>/dev/null | grep '\[ \]' | sed 's/^/    /' || true
    warn "pages that use those tables will fail. Rerun with --migrate on main to apply them."
  fi
else
  say "RDS schema matches this branch"
fi

# --- email -----------------------------------------------------------------
if [ -n "$TEST_EMAIL" ]; then
  say "sending a test email to $TEST_EMAIL through SES"
  manage sendtestemail "$TEST_EMAIL" || die "SES refused the email; check EMAIL_HOST_USER/PASSWORD and that the address is verified (SES sandbox)"
fi

# --- port ------------------------------------------------------------------
port_free() { ! (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
if [ -z "$PORT" ]; then
  PORT=8000
  while ! port_free "$PORT"; do
    PORT=$((PORT + 1))
    [ "$PORT" -gt 8010 ] && die "no free port between 8000 and 8010 (try --port)"
  done
else
  port_free "$PORT" || die "port $PORT is already in use (try --port with another)"
fi

# The worker runs queued tasks (chatbot answers, emails) off the request (D-120).
CELERY_LOG=/tmp/maasermart-celery.log
uv run celery -A config worker --loglevel=info --concurrency=1 >"$CELERY_LOG" 2>&1 &
WORKER_PID=$!

printf '\n%s  MaaserMart is running on live AWS%s\n' "$BOLD" "$OFF"
printf '  %sopen:%s      http://127.0.0.1:%s/charity/\n' "$DIM" "$OFF" "$PORT"
printf '  %sdatabase:%s  RDS %s\n' "$DIM" "$OFF" "$(env_val RDS_INSTANCE_ID)"
printf '  %semail:%s     SES, real messages go out\n' "$DIM" "$OFF"
printf '  %sworker:%s    Celery (log: %s)\n' "$DIM" "$OFF" "$CELERY_LOG"
printf '  %sstop:%s      Ctrl-C (also stops RDS unless --keep-db)\n\n' "$DIM" "$OFF"

manage runserver "127.0.0.1:$PORT" || true
kill "$WORKER_PID" 2>/dev/null || true

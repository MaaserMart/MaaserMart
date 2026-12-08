# MaaserMart

Charity discovery for maaser giving. See MaaserMart.com.

A Django app with PostgreSQL, HTMX and Alpine.

## Setup

You need [uv](https://docs.astral.sh/uv/) and PostgreSQL 16. uv installs the right Python (3.13) for you.

**1. Start Postgres 16**, either with Homebrew or with Docker.

Homebrew:
```bash
brew install postgresql@16
brew services start postgresql@16
createdb maasermart
```
On macOS, Postgres may refuse to start, with "postmaster became multithreaded" in `$(brew --prefix)/var/log/postgresql@16.log`. In that case, start it with a locale set (this lasts until you reboot):
```bash
LC_ALL=en_US.UTF-8 "$(brew --prefix postgresql@16)/bin/pg_ctl" -D "$(brew --prefix)/var/postgresql@16" -l "$(brew --prefix)/var/log/postgresql@16.log" start
```

Docker:
```bash
docker run -d --name maasermart-db -p 5432:5432 -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=maasermart postgres:16
```

**2. Get the code and configure it:**
```bash
git clone https://github.com/MaaserMart/MaaserMart.git
cd MaaserMart
cp .env.example .env
```
If you use Docker, change `DATABASE_URL` in `.env` to `postgres://postgres:postgres@localhost:5432/maasermart`.

**3. Install, create the tables, and add fake data:**
```bash
uv sync
uv run python manage.py migrate
uv run python manage.py createcachetable
uv run python manage.py seed
```
`seed` adds about 200 fake charities, with users, reviews, haskamas and events. It only runs on an empty database and refuses otherwise. To start over with Homebrew Postgres:
```bash
dropdb maasermart && createdb maasermart
uv run python manage.py migrate
uv run python manage.py createcachetable
uv run python manage.py seed
```
With Docker, use `docker exec maasermart-db dropdb -U postgres maasermart` and `docker exec maasermart-db createdb -U postgres maasermart` for the first line.

**4. Run it:**
```bash
uv run python manage.py runserver
```
Open http://localhost:8000. `/` redirects to the charity listing at `/charity/` (D-028), and a card opens the charity's own page at `/charity/<id>/` (D-057). The admin is at http://localhost:8000/django-admin/: log in as `admin` with the random password `seed` printed when it ran (D-062), or set `ADMIN_SEED_PASSWORD` before seeding. Every other seeded user (`member1`, `owner1`, `rabbi1`, ...) has the password `password`.

## Pointing at the RDS database

The deployed database is AWS RDS, and it is stopped when nobody is using it: a
running instance is most of the yearly budget (§4.9), and the design already puts
the *host* on a developer's laptop, so the app is the only thing left that can
start the database (D-070). Three env vars in `.env`:

```bash
DATABASE_URL=postgres://USER:PASSWORD@INSTANCE.xxxxx.REGION.rds.amazonaws.com:5432/DBNAME?sslmode=require
RDS_INSTANCE_ID=maasermart-db
AWS_REGION=us-east-2
```

- `sslmode=require` is not optional: RDS refuses unencrypted connections.
- The instance's security group has to allow your address, and the instance has
to be publicly accessible for a laptop to reach it. That is the trade-off the
laptop-as-host shape makes; the alternative is a bastion or a VPN.
- AWS credentials come from the usual variables (`AWS_ACCESS_KEY_ID`,
`AWS_SECRET_ACCESS_KEY`) or a `~/.aws` profile. The identity needs
`rds:DescribeDBInstances` and `rds:StartDBInstance` on that instance only.
- Leave `RDS_INSTANCE_ID` unset and the app never calls AWS: local Postgres
keeps working exactly as before.

What happens then: each request asks the AWS API for the instance's state (cached
for a minute while it is up), and a stopped instance is started while the
visitor gets a page that reloads itself. A query that fails because the instance
went away starts it the same way — but an `OperationalError` against an instance
that is *up* stays an error, because starting it again fixes nothing.

`migrate`, `seed` and a deploy are not requests, so run the command first:

```bash
uv run python manage.py wake_db --wait
uv run python manage.py migrate
```

## The charity listing

The listing lives in `apps/charities/` and is split into layers, each with its own tests:

- `contracts.py` — plain read models (`CharityCard`, `CharityPage`, `DomainTag`, `LocationTag`). No ORM behaviour, so the template cannot depend on how rows were fetched.
- `repositories.py` — the `CharityRepository` and `FilterOptionsRepository` protocols and their Django implementations, the only code that queries Postgres. Also where the sidebar's domain and location lists are cached for a minute (D-061).
- `filters.py` — §6.2.4's groups: reading them from the query string, clamping numbers into range, producing the sidebar's form, and rebuilding the query string a page link carries.
- `sorting.py` — §6.2.5's mechanisms and directions, and the same three query-string helpers.
- `search.py` — §6.2.6's term and advanced options, and the same three helpers again.
- `state.py` — the whole address as one `PageState`: search, filters, order and the page window, with the order they are read and written in stated once (D-068).
- `services.py` — the listing rules (page clamping, page size, page+count as one snapshot) plus `publish_charity` / `hide_charity` (D-038).
- `views.py` / `urls.py` — `GET /charity/` takes `page` and `page_size`, clamping both, plus `q`, the filter parameters and `sort`. `GET /charity/<id>/` is the charity page and `GET /charity/<id>/link/<id>/` records a link click and redirects.

The listing currently shows every charity, including unpublished ones. Nothing publishes a charity yet, so reading `is_visible` would render an empty page; see D-042 for why, D-059 for where the flag is enforced, and what flips it back.

## Tests and lint

CI runs these on every pull request; run them before you push:
```bash
uv run ruff check .
uv run ruff format --check .
uv run python manage.py makemigrations --check --dry-run
uv run pytest
```
`uv run ruff format .` fixes formatting. `pytest` also measures coverage of `apps/` and `config/` and fails under 85% (see `[tool.coverage.report]` in `pyproject.toml`).

The suite needs a **local** database. If `.env` points `DATABASE_URL` at RDS (the setup `./live.sh` wants), `pytest` stops at import and tells you so: the same tests took 9.9 s locally and 132 s against RDS, and a run there creates a `test_maasermart` database on the deployed instance. Run `./dev.sh` once to start the bundled cluster, then:
```bash
DATABASE_URL=postgres://maasermart@127.0.0.1:5433/maasermart_dev uv run pytest
```
Add `-n 0` to run in one process. The test database is **reused** between runs
(`--reuse-db`): it is rebuilt automatically whenever a migration or a model file
changes, and the two cache tables are emptied at the start of every run, because the
rate limiter's counters outlive a test transaction (D-096, D-103). To force a rebuild,
pass `--create-db`.

`uv run python scripts/walkthrough.py --base http://127.0.0.1:8123 --admin-password "$ADMIN_PASSWORD" --log /tmp/maasermart-dev.log`
walks the **running** app over HTTP with a real session: it signs in as the seeded
accounts, signs one new account up for three roles, approves it from the queue, and
fails if anything a visitor would notice is wrong. Run it against a dev server
(`./dev.sh`) after `./dev.sh --fresh` seeded the database (D-102).

`./dev.sh` starts each run with the login locks and rate-limit buckets emptied, so a
dev server never greets you with "Too many tries from your connection" after a few
test signups — those counters are rows in the database and outlive the process. Pass
`--keep-limits` to keep them, for reproducing a lockout across a restart (D-104).

## Working on the code

Read [CLAUDE.md](CLAUDE.md) for the project rules, and [docs/DECISIONS.md](docs/DECISIONS.md) for the decisions that override or fill gaps in the design doc.

# MaaserMart demo script (~20 min, three speakers)

Your teacher likes: design doc matches the code, a visible process, architecture with
reasons and rejected alternatives. So every section below says **"the doc says X, here
is X in the code."** Open the code in the editor, the doc beside it.

Before you start: `uv run python manage.py wake_db --wait`, then start the server
(or `./dev.sh --seed` on local Postgres). Log in as seeded users for each role.
Stop RDS afterwards.

---

## Part 1: Why and what (2 min, speaker A)

- MaaserMart: a directory of Jewish charities, personalised by a member's history, plus
  maaser (10%) tools. Four roles: member, charity owner, rabbi (gives haskamos), admin.
- Constraints from §3.2: three students, four months, about $200/year, must use RDS
  plus one more AWS service. Every architecture choice below follows from those.
- Method: **tracer bullets** (§1.1). Thin end-to-end slices first, in full detail
  (login, signup, list/filter/sort/search, charity page, reviews, haskama, history,
  recommendations, owner stats, admin, charity addition). Chatbot, tools, tickets
  are the "vague" modules built after.

## Part 2: Architecture (4 min, speaker A)

Show §4.1's decision table, then say each row with its rejected alternative:

| Area | Chosen | Rejected, and why (from §4) |
|---|---|---|
| Deployment | Monolith, always on | Microservices (ops cost for 3 people), serverless (cold start, Django fit), event-driven (new mental model) |
| Internal | **Modular monolith**: one module per feature; inside, views / logic / data | Unstructured; layered (groups by layer, not feature); hexagonal (ceremony; the team found it unreadable) |
| Stack | Python + Django, DTL | Next.js, Spring Boot; Jinja/Mako (logic leaks into templates) |
| UI | HTMX + Alpine, served from `static/vendor/` (D-029) | SPA frameworks (build step) |
| DB | PostgreSQL on RDS (stopped when idle, D-070) | |
| Web/app | Caddy -> Gunicorn (WSGI) | |
| Async | Celery over SQS, email through SES | SNS (SRS said SNS; the doc explains the deviation: point-to-point, not pub/sub) |
| Errors | Friendly 403/404/500, inline form errors, 5 s retry indicator | Leaking details; no retry |

**The one rule to say out loud (D-006):** apps talk only through each other's
`services.py`. No app imports another app's models. Prove it live:

```bash
grep -rn "from apps\.[a-z]*\.models" apps --include='*.py' | grep -v migrations
```

Only `seed.py` shows up, and D-022 allows that (dev tooling). Then show the real import
graph (what each app calls):

```
events          -> nothing
tools           -> nothing
accounts        -> approvals, charities
approvals       -> accounts, charities
charities       -> accounts, events
recommendations -> charities, events
support         -> charities
chatbot         -> charities, tools
dashboards      -> accounts, approvals, charities, events, recommendations, tools
```

Say: "dashboards depends on almost everything, events on nothing" is literally §6.1.

Inside one app (charities is the model case): `views.py` (HTTP only) -> `services.py`
(public interface and rules) -> `repositories.py` (a `Protocol` plus one Django
implementation, so the store can be swapped) -> `models.py`. `contracts.py` holds frozen
dataclasses, so templates never touch the ORM. Say why: §4.4 wants other front ends
(a mobile app) possible later.

## Part 3: Live demo (5 min, speaker B)

1. **Charity listing** (`/charity/`). Search, tick filters, change sort. Point at the
   URL: all state is in the query string, so a link shares the exact view (UC-03).
   HTMX swaps the results without a reload.
2. **Charity page**: links, reviews, haskamos. Opening it records a VIEW event.
3. **Member dashboard**: history and recommendations come from those events. Hide a
   history item.
4. **Signup**: member signup emails a 6-digit code (SES in prod, console locally).
   Rate limit and lockout exist (token bucket in the shared cache).
5. **Rabbi/owner application -> admin approval queue**: log in as admin, approve, show
   the decision email.
6. **Maaser tools** (`/tools/maaser/`) and the **chatbot** corner panel.

## Part 4: Code tour, file by file (6 min, speaker C; the rest is your reference)

Reading order: config -> accounts -> charities -> events -> the rest.

### config/
- `settings/base.py`: shared settings; secrets only from env vars (D-004).
  `local.py` DEBUG, console email, filesystem broker with a local worker. `test.py`: fast hashing.
  `prod.py`: RDS, SQS broker, SES, CSP/HSTS, rotating file logs (§4.15).
- `urls.py`: mounts each app under its own prefix (D-009). `celery.py`: Celery app.
- `wsgi.py`: Gunicorn entry. `deploy/Caddyfile`, `start.sh`: Caddy serves static and
  proxies to Gunicorn; one container on Railway (D-YOSEF-railway).

### apps/accounts (users, roles, auth)
- `models.py`: custom User (D-003), role assignments, charity owner, rabbi profile.
- `services.py`: the public interface (grant_role, search_rabbis, ...).
- `signup.py`: two steps. `start_signup` checks everything cheaply first, stores the
  pending signup (hashed password) in the session and emails a code; `verify_signup`
  creates the user and logs in.
- `login.py`: 5-tries lockout, counted per account. `backends.py`: case-insensitive
  username. `ratelimit.py`: token bucket in the shared Postgres-backed cache.
- `tasks.py`: emails via Celery. `views.py`/`urls.py`/`forms.py`: pages.

### apps/charities (the biggest app: show most of this)
- `models.py`: Charity, Location, Domain, Link, Review, Haskama (§5.2.9-16). Hidden
  charities are rows too (§5.3), visibility is a switch (D-038).
- `contracts.py`: read models (`CharityCard`, `CharityPage`), no ORM inside.
- `state.py`: `PageState`, the whole URL state as one value (D-068).
- `filters.py` (six filter groups, D-045), `search.py` (term over name/tagline,
  D-054), `sorting.py` (seven orders, D-048): each parses its slice of the query string.
- `repositories.py`: `CharityRepository` Protocol + `DjangoCharityRepository`: one
  query returns the page and the total, so rows can't repeat across pages.
- `services.py`: `list_charities`, `get_charity_page`, `save_review`, `save_haskama`,
  `publish/hide/update_charity`. Every write records an event (D-052).
- `views.py`: `listing`, `detail`, `review`, `link_redirect`. `templatetags/`,
  `templates/`: HTMX partials.

### apps/events (depends on no other app; charities, dashboards and recommendations depend on it)
- One EVENT table: view, link click, charity_updated. `record_event` writes; the module
  also owns **trending** (D-050: 3 points for this week, 2 for days 8-30),
  history queries, and the signals recommendations consume.

### apps/recommendations
- No models. `recommend_for(user_id)` ranks charities from the member's events
  (§6.4.1). Pure function of events + charities.

### apps/approvals
- Approval requests: new charity, owner claim, edit, rabbi application. `submit_*`
  and `decide_request`, which calls accounts/charities write services on approval.
  Admin-only queue view (non-admins get 404).

### apps/dashboards
- Four role landing pages and the `/dashboard/` router (D-078). No models. `seed.py`
  loads real charities (D-071); allowed to write any app's rows (D-022).

### apps/tools
- Income and donation entries, maaser owed (§6.4.2). Takes only a user id; touches only
  that member's rows. Depends on nothing.

### apps/support
- Help/report tickets; a guest verifies their email first (`verification.py`).
  Admin ticket queue. `rds.py`: the RDS wake gate (D-070). `middleware.py`: CSP.
  `context_processors.py`: the nav only links to pages that exist.

### apps/chatbot
- Corner panel (HTMX polling). `services.enqueue_question` -> Celery task ->
  `loop.py`: model calls read-only tools (`lookups.py`) that wrap other apps' services,
  never SQL. `providers/` is swappable (OpenAI-compatible, fake for tests). Job state
  lives in the cache (no models, no result backend with SQS).

### Front end
- `templates/base.html` (nav, every page extends it), `templates/403/404/500/503.html`,
  `static/js/auth.js` (password eye, 6-box code), `retry.js` (the 5 s retry/"connecting"
  indicator, D-035), `static/vendor/` (HTMX, Alpine).

## Part 5: Process (3 min, any speaker)

- **`docs/DECISIONS.md`**: ~80 numbered decisions, each with context, decision, where in
  code. The doc is the customer's, so changes go here, never into the .docx.
- **Rules**: only the Platform Lead writes migrations (D-007); feature branches, PRs,
  single-purpose commits (D-011/012).
- **CI** (`.github/workflows/ci.yml`): Postgres 16, `ruff check`, `ruff format --check`,
  `makemigrations --check`, `pytest`. Tests in `tests/unit` and `tests/integration`,
  shared factories in `tests/factories`.
- **Audits**: `docs/AUDIT-2026-11-17.md` produced fixes (D-046, D-055, D-056, D-060...).

## Be ready: where the code differs from the design doc

Say these first, before he finds them. Verify each against DECISIONS.md tonight.

1. **§6.1 dependency lists vs. reality.** Doc: charities depends on events only;
   accounts on nothing; chatbot structurally on nothing. Code: charities -> accounts
   (rabbi lookup, D-058), accounts -> approvals + charities (owner/rabbi signup),
   chatbot -> charities + tools (D-076). All go through `services.py`, so D-006 holds,
   but the doc's *lists* are out of date. Confirm each has a D-entry.
2. **django-auditlog** is in §4.15 but removed (D-063): nothing registered with it.
   The EVENT trail records who/when, not which fields (D-039).
3. **Host**: Build/Buy says the developers' laptop; there is also a Railway container
   deploy (D-YOSEF-railway).
4. **Celery** runs on a local worker over the filesystem broker in dev; SQS plus a worker in prod (never eager).
5. **Open questions** in §9 (currency, chatbot scope, owner identity checks) are
   still open.
6. **Unverified**: the Firefox signup double-submit fix (issue #51) and the help form
   after the migration were not retested by you. Test both before the demo.

## Likely questions

- *Why not microservices?* Not mission critical; three people; ops cost (§4.3.2).
- *How do you stop one app reaching into another?* D-006 plus the grep above. Honest:
  it's convention plus review, no import-linter or test enforcing it. If asked, say an
  automated check is the obvious next step.
- *Why a repository layer on top of the Django ORM?* Swappable store, and templates and
  services never see ORM objects (contracts).
- *Why is RDS off?* Cost (§4.9); the app wakes it through the AWS API (D-070).
- *Where is security?* Parameterised queries (D-YOSEF-sql-params), CSP/HSTS in prod
  (D-062), lockout and rate limits, email-verified signup.

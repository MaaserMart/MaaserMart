# MaaserMart codebase map

**Last refreshed:** branch `shaul`, after commit `32fcb1f` (D-079, the shared
verification code). Everything below was checked against the tree, not remembered.

**How to tell if this map is stale:** if `git ls-files` lists a file you cannot
find here, or a file here no longer exists, the map is behind. The quickest
check is the appendix in §6 against `git ls-files`.

This file is written for a person who has just opened the repo and needs to know
what is where and *why*. The diagrams at the end (§5) are the fast path if you
already know Django.

---

## 1. Read this first (two minutes)

### What the product is

MaaserMart helps a person give *maaser* (a tenth of income, a Jewish charitable
obligation) to charities they trust, and helps charities be found by those
people. There is no money movement: it is a directory, a set of small tools, and
a queue of admin decisions.

Four kinds of people use it, and each gets their own dashboard:

| Role | Wants to | Lands on |
|---|---|---|
| **Member** | find charities, track giving, get recommendations | `/dashboard/member/` |
| **Charity owner** | claim their charity, keep its page right | `/dashboard/owner/` |
| **Rabbi** | vouch for charities (write *haskamos*), collect his own | `/dashboard/rabbi/` |
| **Admin** | approve requests, answer tickets | `/dashboard/admin/` |

Everyone starts at `/charity/`, the public directory.

### The one architectural rule that explains everything else

**An app never reaches into another app's database tables.** It calls that app's
`services.py` and gets plain values back. (D-006)

That is why you will see, in almost every app folder, both a `models.py` and a
`services.py`, and why some apps have a `contracts.py`: a model is the app's
private business, a service function is its public face, and a contract is the
plain value it hands out.

```
       what an app owns              what an app publishes
       ─────────────────             ──────────────────────
       models.py  (tables)           services.py (functions)
       repositories.py (queries)     contracts.py (plain read-only values)
```

So if you are looking for "how do I get a charity's name from over here", the
answer is never `SELECT` — it is a function in `apps/charities/services/`.

### Seven words you need, if you are new

| Word | In this repo it means |
|---|---|
| **App** | One folder under `apps/`. Nine of them. Each owns some tables and some pages, and keeps its insides private. |
| **Service** | A function in `apps/<app>/services.py` — or, in charities, in one of the modules of `apps/charities/services/`, which `__init__.py` re-exports. The only way another app is allowed to touch this one. |
| **Repository** | `apps/charities/repositories.py`. The one place that writes actual SQL/ORM queries for charities, kept behind an interface so tests can swap in a dictionary. |
| **View** | A function in `views.py` that receives a request and returns a page. Named after the URL, one per page. |
| **Template** | An HTML file. The site-wide ones are in `templates/`; the ones only one app uses live in `apps/<app>/templates/<app>/`. All of them extend `templates/base.html`. |
| **Migration** | A Python file under `apps/<app>/migrations/` that changes the database schema. Only the Platform Lead writes these (D-007), and a merged one is never edited. |
| **Contract** | A plain dataclass (no database object) handed to a template, so templates cannot accidentally trigger a query or reach into a table. |

Also worth knowing up front:

- **HTMX** and **Alpine.js** are vendored into `static/vendor/`, never a CDN
  (D-029). HTMX swaps small HTML fragments in place; Alpine does the little
  bits of state (a dropdown, a password eye).
- **Celery** runs anything slow (email, the chatbot's model call) in the
  background, through SQS in production and inline in development.
- Times are UTC (D-010).

### Where to look for what

| You want | Go to |
|---|---|
| A page's URL | `config/urls.py`, then that app's `urls.py` |
| Why a rule exists | `docs/DECISIONS.md` — search the `D-0xx` quoted in the code comment |
| What the customer asked for | `docs/design.docx` (§ numbers quoted everywhere come from here). Read-only, never edit. |
| How to run it | `README.md` |
| The rules you must follow | `CLAUDE.md` |
| Known bugs and audit findings | `docs/AUDIT-2026-11-17.md` |

---

## 2. The shape of the repository

```
maasermart/
├── apps/          the nine apps — nearly all the code lives here
├── common/        the little that two apps both need and neither may own
├── config/        settings, root URLs, Celery, WSGI — no features here
├── templates/     layouts and the pages more than one app uses
├── static/        css, js, images, vendored htmx/alpine
├── tests/         pytest: unit/, integration/, factories/, support/
├── deploy/        what runs inside the container: Caddy, Gunicorn, predeploy
├── docs/          decisions, audit, the customer's documents, this map
└── dilbert/       plain-English walkthroughs of past pull requests
```

`apps/` is ~85% of the repo. `config/` knows about the apps; the apps know about
each other only through services.

---

## 3. The five journeys, in plain words

Reading these before the file list will make the file list make sense.

### 3.1 A visitor looks for a charity

They land on `/charity/`, which is a plain server-rendered page: search box,
filter sidebar, sort dropdown, a grid of cards, paging. Every one of those
choices lives in the URL (`?q=soup&domain=food&sort=rating&direction=desc`), so
a link can carry a whole search and the Back button works. That idea has a file
of its own — `apps/charities/state.py`, one `PageState` value parsed from the
query string and rendered back into it (D-068).

### 3.2 A visitor signs up

Member signup is two steps: the form, then a six-digit code the site emails.
The half-finished signup waits in the session; only the right code creates the
account. The code itself, its email and the "five tries" counter are shared with
the support forms, so they live in `common/verification.py` (D-079).

### 3.3 A rabbi or charity owner asks to be recognised

Neither becomes real on their own. The rabbi fills in an application, the owner
claims a specific charity, and both become an `ApprovalRequest` in the approvals
queue. An admin approves or rejects at `/admin/approvals/`, and *that* decision
is what actually grants the role or links the ownership. A charity is visible to
the public only with an approved new-charity request (D-038).

### 3.4 A member uses the tools and the dashboard

`/tools/` is a small ledger: income in, donations out, and a maaser calculation
over them. The member dashboard sits on top of it plus recommendations (ranked
from what the member has looked at and reviewed) plus a private activity
history. Every service in `apps/tools/` takes the member's id first and touches
only that member's rows, so a caller cannot read someone else's ledger.

### 3.5 Anyone asks the chatbot

A corner panel on every page. A question becomes a Celery job; the worker asks
the model, the model may ask for lookups (search charities, read one charity,
read *your* maaser summary), and the browser polls until an answer lands. The
lookups go through other apps' services and are read-only (D-075/D-076).

---

## 4. The nine apps, one card each

Each card answers the same five questions, so you can compare them at a glance.

### `apps/accounts` — who people are and how they get in

| | |
|---|---|
| **What it is for** | The user record and the roles on top of it (member, rabbi, owner), plus every way of getting in or asking for a role. |
| **Who uses it** | everybody, on the way in |
| **Tables it owns** | `User` (custom user, email is the login), `RoleAssignment` (one row per role a person holds), `RabbiProfile` (a rabbi's display name and title), `CharityOwner` (which charity belongs to whom) |
| **Pages it serves** | `/accounts/login/` · `/accounts/logout/` · `/accounts/signup/` · `/accounts/signup/verify/` · `/accounts/rabbi-signup/` · `/accounts/rabbi-application/` · `/accounts/owner-signup/` · `/accounts/owner-application/` · `/accounts/pending/` · `/accounts/choose-dashboard/` |
| **Calls** | `charities` (look up the charity someone is claiming), `approvals` (submit an application, read its latest status) |
| **Called by** | `charities` (rabbi names on cards), `approvals` (grant a role, link ownership), `dashboards` (`find_role`, `dashboard_for`) |

The two halves of this app worth knowing:

- `login.py` + `backends.py` + `ratelimit.py` — the login path. Email case does
  not matter (D-032); five wrong tries locks that account for an hour
  (§6.2.1.8); the rate limiter counts per visitor network, not per IP, and
  believes the forwarded address only from `TRUSTED_PROXY_IPS`.
- `signup.py` — the two-step signup. The pending signup lives in the session
  (sessions are rows in the database, so the code never reaches the browser),
  and it is only turned into a user by the right code within 15 minutes.

If you are adding a role, you touch `RoleAssignment` and `services.grant_role`,
and then `services.dashboard_for` / `find_role` so the router knows where to send
the person. Do not add a boolean field for a role.

### `apps/charities` — the directory, and the biggest app

| | |
|---|---|
| **What it is for** | The public product: the listing, search, filters, sorting, and one charity's own page with its links, reviews and haskamos. |
| **Who uses it** | visitors and members; everyone else reads from it |
| **Tables it owns** | `Charity`, `Location`, `Domain`, `CharityDomain` + `CharityLocation` (the many-to-many joins), `Link` (a charity's outbound links), `Review` (one per member per charity), `Haskama` (a rabbi's endorsement) |
| **Pages it serves** | `/charity/` · `/charity/<id>/` · `/charity/<id>/review/` (POST) · `/charity/<id>/link/<link>/` (a redirect that counts the click) |
| **Calls** | `accounts` (rabbi names and identities), `events` (record a view or a click, read the activity counts) |
| **Called by** | `accounts`, `approvals`, `support`, `recommendations`, `chatbot`, `dashboards` — the most depended-on app |

This app is deliberately split into small single-purpose modules, and that is
the main thing to understand about it:

| File | Holds |
|---|---|
| `state.py` | `PageState`: search + filters + sort + page as **one** immutable value, parsed from the URL and rendered back to it (D-068) |
| `search.py` | the `q` term and the two advanced options, and what a term matches (D-054) |
| `filters.py` | the filter groups and their URL parameter names (D-045) |
| `sorting.py` | the seven sort orders and the direction toggle (D-048) |
| `repositories.py` | `CharityRepository` interface + `DjangoCharityRepository`: the only place that touches Postgres for charities |
| `services.py` | everything the outside world may call, including the visibility rules (D-038) and the write paths (`publish_charity`, `update_charity`) |
| `contracts.py` | `CharityCard`, `CharityPage`… plain values, so templates have no models to poke at |

The split exists so the rules can be tested without a database: the service
takes *a repository*, so tests hand it a stand-in dictionary.

### `apps/events` — the activity log

| | |
|---|---|
| **What it is for** | One append-only table of things that happened, and the queries people build on it: a member's own history, and the popularity numbers on a card. |
| **Who uses it** | nobody directly — it is infrastructure |
| **Tables it owns** | `Event` (a view, a link click, a charity change; foreign keys are string labels, so events can point at other apps without importing them) |
| **Pages it serves** | none (`urls.py` is empty on purpose) |
| **Calls** | nobody |
| **Called by** | `charities` (writes views and clicks), `recommendations` (reads signals), `dashboards` (reads history) |

This is the only app with no inbound dependencies, which makes it the easiest
place in the repo to start reading. `trending_score` and `event_count` return
ORM expressions rather than rows — they are meant to be used inside another
app's query, which is why charities can show "popular this week" without joining
tables itself.

### `apps/approvals` — the admin decision queue

| | |
|---|---|
| **What it is for** | Everything that must be decided by a human before it becomes real: a new charity, a claim on an existing one, a proposed edit, a rabbi application. |
| **Who uses it** | rabbis, charity owners (submitting), admins (deciding) |
| **Tables it owns** | `ApprovalRequest` (kind, status, payload, decided_by) plus one detail table per kind: `NewCharityRequest`, `OwnerClaimRequest`, `EditRequest` |
| **Pages it serves** | `/admin/approvals/` · `/admin/approvals/<id>/decide/` — admins only, 404 for anyone else |
| **Calls** | `accounts` (grant the role), `charities` (publish the charity) |
| **Called by** | `accounts` (submit and read status), `dashboards` (counts and the admin page) |

The interesting part is that a *decision* is where the side effect happens:
`decide_request()` approves the row **and** calls the owning app's service to
grant the role or publish the charity, in one transaction. Nothing else flips a
charity to visible.

### `apps/support` — help and report, and two things that are not tickets at all

| | |
|---|---|
| **What it is for** | The two contact forms (need help / report a charity) and the admin queue that answers them. |
| **Who uses it** | guests and members (filing), admins (answering) |
| **Tables it owns** | `Ticket` (kind, guest email, body, status, admin response) |
| **Pages it serves** | `/support/help/` · `/support/report/` (+ the "we got it" page) · `/admin/tickets/` · `/admin/tickets/<id>/` |
| **Calls** | `charities` (the report form's charity lookup) |
| **Called by** | nobody — but every page uses it (see below) |

Three things in this app are used site-wide, which surprises people:

- `context_processors.py` builds the nav bar from URL names, so the nav can never
  advertise a page that does not exist (D-060).
- `middleware.py` sets the Content-Security-Policy header and turns a sleeping
  database into a friendly 503 page.
- `rds.py` + `management/commands/wake_db.py` — the AWS wake gate. The database
  is a stopped RDS instance that is started on demand; a request never waits for
  it (D-070).

A guest must prove their email before filing: that is
`verification.py`, which is this app's *policy* over the shared code in `common/`.

### `apps/tools` — income, donations, the maaser calculator

| | |
|---|---|
| **What it is for** | A member's own ledger: what came in, what was given, and what a tenth of it comes to. |
| **Who uses it** | members (signed in is the check) |
| **Tables it owns** | `Transaction` (income or donation, amount, date, note) |
| **Pages it serves** | `/tools/` (hub) · `/tools/income/` · `/tools/donations/` · `/tools/maaser/` · `/tools/<type>/<id>/delete/` |
| **Calls** | nobody |
| **Called by** | `chatbot` (the model may read *your* summary), `dashboards` (the member dashboard) |

Every public function takes `user_id` as its first argument and filters by it,
and deletion takes the user id too — so a wrong or guessed row id cannot remove
someone else's entry. Amounts are `Decimal`, never floats, and an overpayment is
shown but not carried into next year (D-074).

### `apps/recommendations` — ranking, no storage

| | |
|---|---|
| **What it is for** | Picking which charities to suggest to a member, from their own activity. |
| **Who uses it** | members, through the dashboard |
| **Tables it owns** | none — this app has an empty `models.py` on purpose |
| **Pages it serves** | none (the member dashboard renders it) |
| **Calls** | `charities` (candidate charities), `events` (the member's signals) |
| **Called by** | `dashboards` |

Written as a pure function of its inputs: no table, no cache, no writes. That is
why the privacy test can be exact — the ranking may *read* a member's history but
must never put it in a log line.

### `apps/chatbot` — the panel in the corner

| | |
|---|---|
| **What it is for** | Answering questions about charities and about the asker's own maaser, with an LLM that is allowed to read the site but never to change it. |
| **Who uses it** | anybody, on any page |
| **Tables it owns** | none |
| **Pages it serves** | `/chatbot/` (panel), `/chatbot/ask/`, `/chatbot/status/<job>/`, `/chatbot/clear/` — HTMX endpoints, not pages |
| **Calls** | `charities`, `tools` — read-only, through their services |
| **Called by** | `templates/base.html`, which includes the panel on every page |

Four layers, in the order a question travels through them:

1. `views.py` + `services.py` — take the question, refuse it politely if the
   daily limit is reached (`LimitReached`), hand back a job id.
2. `tasks.py` + `jobs.py` — the Celery task that does the slow work, and the
   cache-based place the answer waits. SQS has no result backend, so the status
   is a cache entry keyed by job id (D-076).
3. `loop.py` — the tool-calling loop: ask the model, it may request a lookup, we
   run it, we ask again.
4. `providers/` — the model itself, behind an interface, so the repo runs offline
   with `fake.py` and in production with `openai_compat.py`.

Adding a lookup means adding a `ToolFunction` in `lookups.py`; it must call
another app's service and it must not write.

### `apps/dashboards` — the four landing pages, and the only app allowed everywhere

| | |
|---|---|
| **What it is for** | The page each role lands on after login, and the small actions on it (hide a history row, reject a recommendation, write a haskama). |
| **Who uses it** | members, owners, rabbis, admins |
| **Tables it owns** | none |
| **Pages it serves** | `/dashboard/` (router) · `/dashboard/member/` · `/dashboard/owner/` · `/dashboard/rabbi/` (+ `/dashboard/rabbi/haskama/<charity>/`) · `/dashboard/admin/` · `/dashboard/history/<id>/hide/` · `/dashboard/history/clear/` · `/dashboard/recommendations/<id>/reject/` |
| **Calls** | `accounts`, `approvals`, `charities`, `events`, `recommendations`, `tools` — six apps, the widest reach in the repo |
| **Called by** | nobody |

`/dashboard/` is a router (D-078): it looks at the reader's roles and forwards to
the right page, or to `/accounts/choose-dashboard/` if they hold more than one.

This app is also where the dev seed command lives
(`management/commands/seed.py`). It may create any app's rows directly — that is
the one written exception to the service rule, and it applies to dev tooling
only (D-022).

### `common/` — the exception, not a tenth app

A plain Python package (no tables, no models, no pages). It holds the only code
two apps need and neither may own under D-006.

| File | Why it is shared |
|---|---|
| `common/clients.py` | `client_ip` / `client_network` — the visitor's real address behind Caddy, believed only from `TRUSTED_PROXY_IPS`, IPv6 keyed by /64. Both `accounts` (rate limits) and `support` need the same answer. |
| `common/verification.py` | The six-digit code: `new_code`, the Celery task that emails it, the per-code try counter, `CODE_LENGTH` / `CODE_LIFETIME_SECONDS` / `MAX_CODE_TRIES`. `accounts` and `support` each keep their own *policy* (where the pending code lives, what a match does) and share only the mechanism (D-079). |

The rule for adding to `common/`: if one app could own it, one app should. It is
shared infra, not a dumping ground.

---

## 5. Diagrams: how the parts move

### 5.1 One request, end to end

```
  Browser
     │  GET /charity/?q=soup&domain=food&sort=rating&direction=desc
     ▼
  Caddy ────── /static/* ──────────► served from disk, Django never runs
     │  everything else → 127.0.0.1:8000
     ▼
  Gunicorn ──► Django
                 │
                 ├─ support.middleware
                 │    ├─ sets the Content-Security-Policy header
                 │    └─ RDS still asleep? → 503 "the database is waking up" (D-070)
                 │
                 ├─ config/urls.py:  "charity/" → apps.charities.urls
                 │
                 ├─ charities.views.listing(request)
                 │    ├─ state.py    PageState.from_query(request.GET)   ← the whole search
                 │    ├─ search.py / filters.py / sorting.py             ← the vocabulary
                 │    └─ charities.services.list_charities(repository, state)
                 │           └─ repositories.py → Postgres (SELECT only)
                 │
                 └─ render charities/listing.html   (extends templates/base.html)
                        ├─ base.html pulls the nav from support.context_processors
                        └─ base.html includes the chatbot panel
     ◄── HTML, then htmx re-requests small fragments as you click
```

The point of the picture: **nothing in the web path is smart**. The view parses
the URL into one value, the service applies the rules, the repository is the only
code that queries, the template receives plain values. Everything else in this
map is a variation on this one line.

### 5.2 Which app may call which

`A ──► B` means "A calls functions in B's `services.py`". Nothing else is allowed.

```
  LAYER 0 — depend on nobody
      accounts        events        tools

  LAYER 1 — the directory, and the things that read it
      charities   ──► accounts, events
      support     ──► charities
      recommendations ──► charities, events
      chatbot     ──► charities, tools

  LAYER 2 — decisions about the directory
      approvals   ──► accounts, charities

  LAYER 3 — the pages that read all of it
      dashboards  ──► accounts, approvals, charities, events,
                      recommendations, tools
```

Every app only ever calls into a row **below** it (support sits beside charities
because it genuinely reads the directory; it calls nothing sideways). So the
services graph has no cycles.

It can *look* like it has one: `accounts/views.py` calls `approvals.services`
while `approvals/services.py` calls `accounts.services`. But a view is the top of
its own app, not that app's public surface, so the edge sits outside the graph.
A back-edge inside a `services.py` is a design smell worth raising.

### 5.3 Signing up (member; a rabbi takes the same path with a different form)

```
  /accounts/signup/
      │  username, email, password
      ▼
  accounts.signup.start_signup(request, form)
      ├─ cheap checks first: form valid? email free? rate limit OK?  (per network + per email)
      ├─ now hash the password    ← only after every check passes
      ├─ session["member_signup"] = {username, email, hash, code}    (a row in the DB)
      └─ accounts.services.enqueue_signup_code(email, code) ──► Celery ──► SES
                                                                         │
                                              "your code is 123456"  ◄───┘
                                               (valid 15 minutes, 5 tries)

  /accounts/signup/verify/
      │  the six digits
      ▼
  accounts.signup.verify_signup(request, code)
      ├─ spend one of the 5 tries   (common.verification.spend_try)
      ├─ wrong? keep the session, show tries left
      └─ right?
            ├─ accounts.services.submit_member_signup(...)  → User + RoleAssignment(member)
            ├─ drop the session key
            └─ log in → /dashboard/  → routed to /dashboard/member/
```

The half-finished signup never becomes a `User`. Only a correct code creates one,
which is why an abandoned signup leaves no account behind to clean up.

### 5.4 The listing's state lives in the URL

```
   ?q=soup&domain=food,health&location=jerusalem&sort=rating&direction=desc&page=2
        │                                                                      │
        │                    PageState  (apps/charities/state.py)              │
        └──────────────────────────►  from_query()  ◄──────────────────────────┘
                                          │
                     ┌────────────────────┼────────────────────┐
                     ▼                    ▼                    ▼
              search.py             filters.py            sorting.py
            "what does q match"   "which groups"        "the 7 orders"
                     │                    │                    │
                     └────────────────────┼────────────────────┘
                                          ▼
                            charities.services.list_charities()
                                          │
                                    repositories.py
                                          │
                                          ▼
                                    Page (a plain value)
                                          │
                                          ▼
                      listing.html + %state% hidden inputs in every form
```

Because the state is one value with a `to_query()`, a changed filter or sort can
be re-rendered as a link and the whole search travels with it. That is why there
are six small templates under `apps/charities/templates/charities/` instead of
one big one: each renders one input, and `state.html` carries the rest.

### 5.5 Approval: nothing becomes real without a decision

```
  a rabbi                an owner                    a charity, added by an admin
     │                      │                                  │
  /accounts/rabbi-      /accounts/owner-                       │
  application           application                           │
     │                      │                                  │
     └──────────┬───────────┴──────────────────────────────────┘
                ▼
        approvals.services.submit_*_request(...)
                │
                ▼
        APPROVAL_REQUEST  status = pending
        + its detail row: NewCharityRequest / OwnerClaimRequest / EditRequest
                │
                ▼
        /admin/approvals/          (admins only; 404 for anyone else)
        approvals.services.get_requests()
                │
        ┌───────┴────────┐
        ▼                ▼
     approve           reject
        │                │
        └─── approvals.services.decide_request(id, approve, admin) ───┐
                │                                                     │
                │ one transaction                                     │
                ▼                                                     ▼
     accounts.services.grant_role / add_charity_owner      charities.services.publish_charity
                │                                                     │
                └────────────► the change is now public ◄─────────────┘
                                        │
                                        ▼
                              Celery → SES: the decision email
```

The important sentence: **the side effect lives in the decision, not in the
submission.** A pending request changes nothing that anyone can see (D-038).

### 5.6 The chatbot: a panel that polls

```
  base.html (every page)
      │  └─ chatbot panel, htmx
      ▼
  POST /chatbot/ask/
      ▼
  chatbot.views.ask → services.enqueue_question(user_id, question)
      ├─ daily limit reached?  → LimitReached → a plain notice, no job
      ├─ jobs.create(...)      → a cache entry, state = pending
      └─ Celery task queued (SQS) ─────────────────────────────► worker
                                                                     │
                                                    chatbot.tasks.run │
                                                                     ▼
                                                        loop.converse(provider, …)
                                                             │
                                     ┌───────────────────────┴────────────────┐
                                     ▼                                        ▼
                            model asks for a lookup                  model answers
                                     │                                        │
                            lookups.functions_for(user_id)                    │
                             ├─ search_charities ──► charities.services       │
                             ├─ get_charity      ──► charities.services       │
                             └─ maaser summary   ──► tools.services           │
                                     │  (read-only)                            │
                                     └──────────► ask the model again          │
                                                                              ▼
                                                        jobs.answer(job_id, text)

  GET /chatbot/status/<job>/   ← the browser polls this every second
      └─ jobs.get() → pending | done(text) | failed
```

SQS has no result backend, so the answer waits in the Django cache and the panel
asks for it. That is the whole reason `jobs.py` exists (D-076).

### 5.7 A support ticket, and the sleeping database

```
  guest ──► /support/help/ or /support/report/
              │
              ├─ step 1: type an email, press Verify
              │     └─ verification.py → common.verification.new_code → Celery → SES
              │     └─ the pending code waits in the session
              │
              ├─ step 2: the six digits
              │     └─ match → the session marks that address verified (D-072)
              │
              └─ step 3: the message
                    └─ support.services.submit_help / submit_report
                          ├─ a TICKET row
                          ├─ charities.services.get_charity_choices (report only)
                          └─ Celery → SES: confirmation + admin notice

  admin ──► /admin/tickets/ ──► services.get_tickets() ──► reply / close
                                        └─ Celery → SES to the address on the ticket
```

And the reason a request can come back 503:

```
  request ──► support.rds.wake_status()
                 │
                 ├─ stopped? ──► ask the AWS API to start it
                 │                 └─ answer the visitor with 503 + "waking up"
                 │                    (never wait inside the request, D-070)
                 └─ up? ──► continue to the view

  CLI: manage.py wake_db   ← the same call, for scripts and deploys
```

### 5.8 Deploy: two files, one container

```
  Dockerfile
     └─ image: uv-built Python + Caddy + deploy/start.sh
            │
            ├─ railway.json → predeploy.sh ──► migrate + wake_db (main only)
            │
            └─ start.sh
                  ├─ Caddy        :$PORT   → /static from disk, rest proxied
                  ├─ Gunicorn     127.0.0.1:8000
                  └─ Celery worker            (when configured)
                        │
                        └─ any of them exits → the container exits → Railway restarts it
```

Locally the same two shapes exist as `dev.sh` (bundled Postgres in `.pgdata/`,
console email, Celery inline) and `live.sh` (real RDS, real SES, stops RDS on
Ctrl-C).

---

## 6. Reference: every file

The friendly part is over. This is the lookup table — one line per file, grouped
by folder. Files marked *(generated)* are not in git and are safe to delete.

### 6.1 Root

| File | What it is |
|---|---|
| `README.md` | Install and run: uv, Postgres 16, `createdb`, `dev.sh`. Start here if nothing works. |
| `CLAUDE.md` | The rules: stack, layout, app boundaries, URL paths, git and migration policy. |
| `pyproject.toml` | Dependencies (Django 5.2, psycopg 3, celery[sqs], boto3, gunicorn, django-environ, concurrent-log-handler) plus ruff and pytest config. |
| `uv.lock` | Pinned dependency graph. CI runs `uv sync --locked`. |
| `manage.py` | Django CLI entry point; defaults to `config.settings.local`. |
| `dev.sh` | Local runner: starts the bundled Postgres in `.pgdata/`, makes the secret key, migrates, optionally seeds, serves. Moves off port 8000 if busy. |
| `live.sh` | Same, against real AWS: wakes RDS, optional `--migrate`, SES mail, stops RDS on Ctrl-C. |
| `index.html` | Standalone marketing page, not served by Django. |
| `CNAME` | `maasermart.com`, for the static host. |
| `Dockerfile` | One image: Caddy in front of Gunicorn on 127.0.0.1:8000, built with uv. |
| `railway.json` | Railway build/deploy config: Dockerfile, `deploy/predeploy.sh`, restart on failure. |
| `global-bundle.pem` | AWS RDS CA bundle, needed for `sslmode=require`. |
| `.env.example` | Template for `.env`: secret key, `DATABASE_URL`, RDS instance id, AWS/SES, chatbot keys. |
| `.env` *(generated)* | Your local values. Git-ignored, never commit. |
| `.env.local-key` *(generated)* | Random Django secret key for `dev.sh`, mode 600, git-ignored. |
| `.python-version` | Pins Python 3.13 for uv. |
| `.gitignore` / `.dockerignore` | Ignore lists for git and the image build. |
| `skills-lock.json` | Pins the dilbert skill to its source repo and a content hash. |

### 6.2 `config/` — the Django project

| File | What it does |
|---|---|
| `__init__.py` | Package marker. |
| `celery.py` | The Celery app ("maasermart"): reads `CELERY_*` from settings and autodiscovers each app's `tasks.py`. |
| `wsgi.py` | What Gunicorn loads (`config.wsgi:application`). |
| `urls.py` | The root URLconf: each app mounted under its prefix, `/` redirects to `/charity/`, Django admin at `/django-admin/`. |
| `settings/__init__.py` | Package marker. |
| `settings/base.py` | Shared settings: secrets from env only, the nine apps, middleware, templates, DB from `DATABASE_URL`, logging, static files. |
| `settings/local.py` | Dev: DEBUG on, mail to the console, Celery inline, local Postgres. |
| `settings/test.py` | Tests: fast hashing, in-memory mail, inline Celery, real Postgres. |
| `settings/prod.py` | Production: RDS, SQS broker, SES mail, Caddy/Gunicorn host settings, CSP, secure cookies. |

### 6.3 `apps/accounts/`

| File | What it does |
|---|---|
| `models.py` | `User` (email is the login), `RoleAssignment`, `RabbiProfile`, `CharityOwner`. `is_admin` is `is_superuser`. |
| `routing.py` | The role-to-dashboard table and which dashboard a stack of roles lands on. Takes the roles it is given and imports nothing from the app, which is what keeps `login` and `services` out of an import cycle (issue #84). |
| `services.py` | The public surface: `find_role`, `dashboard_for`, `grant_role`, `add_charity_owner`, `search_rabbis`, `rabbi_identities`, `emails`, `usernames`, `submit_*_signup`, `enqueue_signup_code`, `save_rabbi_profile`, `notify_user`, plus the `SignupOutcome` enum. |
| `login.py` | `attempt_login` and the five-tries-then-an-hour lockout (§6.2.1.8). |
| `backends.py` | `CaseInsensitiveModelBackend` — login ignores username case (D-032). |
| `ratelimit.py` | Token bucket per visitor network, in the shared cache. |
| `signup.py` | The two-step signup: `start_signup`, `verify_signup`, `resend_code`, `tries_left`. The pending signup waits in the session. |
| `forms.py` | Rabbi application, owner claim, and the signup fields. |
| `views.py` | Login, logout, the three signup pages, verify, the two application pages, pending, choose-dashboard. |
| `urls.py` | `/accounts/login/`, `/logout/`, `/signup/`, `/signup/verify/`, `/rabbi-signup/`, `/rabbi-application/`, `/owner-signup/`, `/owner-application/`, `/pending/`, `/choose-dashboard/`. |
| `tasks.py` | Celery tasks that send this app's email (the code, the decision). |
| `admin.py` | Django-admin registration for users. |
| `migrations/0001_initial.py` | First half of the schema. |
| `migrations/0002_initial.py` | Second half, split out to resolve cross-app foreign-key cycles. |

### 6.4 `apps/charities/`

| File | What it does |
|---|---|
| `models.py` | `Charity`, `Location`, `Domain`, `CharityDomain`, `CharityLocation`, `Link`, `Review`, `Haskama` (§5.2.9–5.2.16) plus indexes. |
| `state.py` | `PageState`: the listing's whole state as one immutable value, from the URL and back to it (D-068). |
| `search.py` | The `q` term, its advanced options, and how a term is matched (§6.2.6, D-054). |
| `filters.py` | The filter groups and their URL parameter names (§6.2.4, D-045). |
| `sorting.py` | The seven sort orders, the directions, and their dropdown order (§6.2.5, D-048). |
| `services/` | The public API, one module per concern (issue #77): `writes` (publish, hide, update, field values), `listing`, `page` (the charity page and reviews), `lookups` (the small reads other apps need), `sidebar` (filter groups and their options), `haskama`, `addition` (creating a charity), `edits` (one approved field at a time). `__init__.py` re-exports every public name, so callers still write `charities.list_charities`. |
| `repositories.py` | `CharityRepository` interface + `DjangoCharityRepository` — the only code that queries Postgres for charities. |
| `contracts.py` | `CharityCard`, `CharityPage`, review summaries: plain values, no ORM objects, no lazy queries in templates. |
| `forms.py` | `ReviewForm` — rating required, text optional (D-020). |
| `views.py` | The listing, the charity page, posting a review, and the link redirect that counts a click. |
| `urls.py` | `/charity/`, `/charity/<id>/`, `/charity/<id>/review/`, `/charity/<id>/link/<link>/`. |
| `templatetags/__init__.py` | Package marker. |
| `templatetags/charity_images.py` | Turns a stored image value into a safe `src` (audit B8). |
| `admin.py` | Admin for charities — changes visibility only through the services. |
| `templates/charities/listing.html` | The listing: results grid, sidebar, map, pagination. |
| `templates/charities/detail.html` | One charity in full: links, reviews, haskamos, the report link. |
| `templates/charities/search.html` | The search bar (a plain GET form, so the search is in the URL). |
| `templates/charities/filters.html` | The filter sidebar: groups, tick boxes, counts. |
| `templates/charities/sort.html` | The sort dropdown and direction toggle. |
| `templates/charities/state.html` | Hidden inputs carrying the whole state into any form that changes one field. |
| `migrations/0001_initial.py` | Charity schema. |
| `migrations/0002_…idx…` | Adds the name/created/… indexes. |

### 6.5 `apps/events/`

| File | What it does |
|---|---|
| `models.py` | `Event` (§5.2.17): a view, a link click, a charity change. Cross-app foreign keys are string labels only. |
| `services.py` | `record_event`, `get_history`, `hide_history`, `hide_all_history`, `recommendation_signals`, and the ORM expressions `event_count` / `trending_score` / `last_changed` that other apps sort by. |
| `views.py` | Empty on purpose — this app has no pages. |
| `urls.py` | Empty `urlpatterns`, reserved. |
| `admin.py` | Read-only-ish admin for events. |
| `migrations/0001_initial.py` | Event schema. |

### 6.6 `apps/approvals/`

| File | What it does |
|---|---|
| `models.py` | `ApprovalRequest` (kind, status, payload, decided_by) + `NewCharityRequest`, `OwnerClaimRequest`, `EditRequest` (§5.2.5–5.2.8). |
| `services.py` | `submit_rabbi_request`, `submit_owner_claim`, `latest_application`, `get_requests`, `decide_request` — the decision that applies the side effect. |
| `views.py` | The queue page and the decide action, admins only, 404 for anyone else. |
| `urls.py` | `/admin/approvals/` and `/admin/approvals/<id>/decide/`. |
| `admin.py` | Admin registration for the request table. |
| `migrations/0001_initial.py` | Approval schema. |
| `migrations/0002_approvalrequest_approval_batch_status.py` | Adds the batch status field. |

### 6.7 `apps/support/`

| File | What it does |
|---|---|
| `models.py` | `Ticket` (§5.2.19): kind (help/report), guest email, body, status, admin response. |
| `services.py` | `submit_help`, `submit_report`, `get_tickets`, `resolve_ticket`. |
| `views.py` | The two forms, their sent page, the guest verification steps, and the admin queue. |
| `urls.py` | `/support/help/`, `/support/report/` (D-026). |
| `admin_urls.py` | `/admin/tickets/` — the queue lives under the admin prefix, not under `/support/` (D-027). |
| `contracts.py` | `TicketCard`: plain values for the queue template (D-073). |
| `verification.py` | This app's *policy* over the shared code: the pending guest code lives in the session, a match marks the address verified (D-072). |
| `rds.py` | The wake gate: ask the AWS API whether the stopped instance is up, and start it (D-070). |
| `middleware.py` | The Content-Security-Policy header and the "database is waking" 503. |
| `context_processors.py` | The nav-bar links, built from URL names so the nav cannot advertise a 404 (D-060). |
| `tasks.py` | Celery tasks: the confirmation email, the admin notice, the reply. |
| `admin.py` | Admin registration for tickets. |
| `management/commands/wake_db.py` | `manage.py wake_db`: start RDS from the CLI and wait. |
| `templates/support/help.html` | The help form. |
| `templates/support/report.html` | The report-a-charity form. |
| `templates/support/sent.html` | "We got your ticket". |
| `templates/support/_guest_email.html` | Email + Verify-code block for guests. |
| `templates/support/_messages.html` | Success/error notice partial. |
| `templates/support/ticket_queue.html` | The admin queue page. |
| `migrations/0001_initial.py` | Ticket schema. |
| `migrations/0002_ticket_email_response.py` | Adds the admin email/response fields. |

### 6.8 `apps/tools/`

| File | What it does |
|---|---|
| `models.py` | `Transaction` (§5.2.18): income or donation, amount, date, note. |
| `services.py` | `add_transaction`, `list_transactions`, `delete_transaction`, `maaser_summary`, `maaser_owed` — each takes the member's id and touches only their rows. |
| `views.py` | The hub, the two ledgers, the calculator, and delete. |
| `urls.py` | `/tools/`, `/tools/income/`, `/tools/donations/`, `/tools/maaser/`, `/tools/<type>/<id>/delete/`. |
| `admin.py` | Admin registration for transactions. |
| `templates/tools/index.html` | The tools hub. |
| `templates/tools/ledger.html` | One ledger table, reused for income and donations. |
| `templates/tools/maaser.html` | The calculator. |
| `templates/tools/_nav.html` | The tab bar shared by the four pages. |
| `migrations/0001_initial.py` | Transaction schema. |
| `migrations/0002_alter_transaction_date_and_more.py` | Date and field adjustments. |

### 6.9 `apps/recommendations/`

| File | What it does |
|---|---|
| `models.py` | Empty on purpose — this app owns no tables. |
| `services.py` | `recommend_for(user_id)`: the ranking, written as a pure function of charities + events. |
| `views.py` | Empty — the member dashboard renders the result. |
| `urls.py` | Empty `urlpatterns`. |
| `admin.py` | Empty stub. |
| `migrations/__init__.py` | Package marker; there are no migrations because there are no models. |

### 6.10 `apps/chatbot/`

| File | What it does |
|---|---|
| `models.py` | Empty — no tables. |
| `services.py` | `enqueue_question`, `poll_status`, `clean_question`, and the `LimitReached` / `SubmitFailed` errors (§6.1). |
| `jobs.py` | The cache-backed job store (pending / done / failed) and the per-user daily usage count (D-076). |
| `loop.py` | The tool-calling loop: ask the model, run the lookup it asks for, ask again. |
| `lookups.py` | The read-only tools the model may call — each one goes through another app's `services.py`. |
| `prompt.py` | The system prompt: scope, tone, what it may claim (§6.3.2, D-076). |
| `tasks.py` | The Celery task that runs the loop and stores the answer. |
| `views.py` | The HTMX endpoints: panel, ask, status, clear. |
| `urls.py` | `/chatbot/`, `/ask/`, `/status/<job>/`, `/clear/` — a panel, not a page (§7). |
| `providers/__init__.py` | Chooses the provider from settings. |
| `providers/base.py` | Provider-neutral message and response shapes, and the interface. |
| `providers/openai_compat.py` | OpenAI and DeepSeek (both speak Chat Completions). |
| `providers/fake.py` | Keyless fake provider: tests and offline work. |
| `templatetags/chat_text.py` | Renders an answer safely: line breaks and links, no raw HTML. |
| `admin.py` | Empty stub. |
| `templates/chatbot/panel.html` | The panel body. |
| `templates/chatbot/_exchange.html` | A sent question plus its pending bubble. |
| `templates/chatbot/_pending.html` | The "thinking" bubble that re-polls itself. |
| `templates/chatbot/_reply.html` | Answered / failed / still-pending. |
| `templates/chatbot/_notice.html` | A question plus a plain notice (e.g. the daily limit). |

### 6.11 `apps/dashboards/`

| File | What it does |
|---|---|
| `models.py` | Empty — no tables. |
| `views.py` | The router, the four dashboards, writing a haskama, hiding history, rejecting a recommendation. The app has no `services.py`: nothing imports it (D-022 lets it call everyone else). |
| `urls.py` | `/dashboard/` and one path per role (D-078). |
| `forms.py` | The haskama box on the rabbi dashboard (§6.2.9). |
| `admin.py` | Empty stub. |
| `management/commands/seed.py` | `manage.py seed`: a demo admin, rabbi, owner, member and a small real charity directory. Dev tooling only (D-022). |
| `templates/dashboards/*.html` | All six dashboard templates: the member dashboard, the router, the owner, rabbi and admin pages, the haskama box and the dashboard's charity search results. They live beside the views that render them (issue #86). |

### 6.12 `templates/` — the templates no app owns

Page templates live in their app (`apps/<app>/templates/<app>/`, issue #86). Only
three things stay at the top level:

| File | What it is |
|---|---|
| `base.html` | The one layout: head, nav bar, the chatbot panel, `{% block content %}`. Every page extends it. |
| `403.html` / `404.html` / `500.html` | The error pages (D-060). |
| `503.html` | "The database is waking up" (the RDS wake gate). |
| `admin/index.html` | Django admin front page, extended to link the custom queues (D-073). |

The rest are beside the app that renders them:

| App | Templates |
|---|---|
| `apps/accounts/templates/accounts/` | login, signup, signup_verify, rabbi_signup, rabbi_application, owner_signup, owner_application, `_owner_charity_results`, choose_dashboard, choose_application, pending, `_password_input` |
| `apps/approvals/templates/approvals/` | `queue.html` — the `/admin/approvals/` queue, styled like the admin |
| `apps/charities/templates/charities/` | listing, detail, search, filters, sort, state, add, add_done, edit, edit_sent, `_request_field` |
| `apps/dashboards/templates/dashboards/` | admin, owner, rabbi, dashboard, haskama_form, `_charity_results` |
| `apps/support/templates/support/` | help, report, ticket queue and its partials |
| `apps/tools/templates/tools/` | index, income, donations, maaser |
| `apps/chatbot/templates/chatbot/` | the panel and its partials |

### 6.13 `static/`

| Path | What it is |
|---|---|
| `css/site.css` | The site stylesheet: listing, sidebar, cards, panel, forms. |
| `css/auth.css` | Styles for the account pages only. |
| `js/auth.js` | The password eye and the signup code boxes (CSP-safe, no inline JS). |
| `js/chat.js` | Chat panel behaviour: clear the box, scroll to the newest bubble. |
| `js/sort.js` | The sort dropdown's direction toggle. |
| `js/retry.js` | The htmx "can't reach the server, retrying" indicator (D-035). |
| `vendor/htmx-2.0.4.min.js` | htmx, pinned and local (D-029). |
| `vendor/alpinejs-3.14.8.min.js` | Alpine.js, same rule. |
| `charities/img/charity-01.svg` … `-12.svg` | Placeholder logos for the seed data; no real images are stored. |

### 6.14 `tests/`

| Path | What it is |
|---|---|
| `conftest.py` | Fixtures shared by the whole suite. |
| `factories/*.py` | `accounts`, `charities`, `approvals`, `events`, `tools` — factory_boy factories. These may create another app's rows directly; they are dev tooling (D-022). |
| `support/css.py` | Reads `site.css` the way a browser resolves it, for the CSS contract tests. |
| `support/rds.py` | A fake AWS client and clock for the wake gate. |
| `integration/test_account_pages.py` | A member signs in and reaches their dashboard. |
| `integration/test_base_template.py` | Nav bar, links, layout contracts. |
| `integration/test_charity_admin.py` | Admin edits visibility only through the services. |
| `integration/test_dashboard_router.py` | The Dashboard link and the owner dashboard. |
| `integration/test_login_pages.py` | Login, logout, the chooser. |
| `integration/test_member_dashboard.py` | Private activity, recommendations, navigation. |
| `integration/test_owner_signup.py` | Owner signup → claim → admin decision. |
| `integration/test_rabbi_haskama.py` | The rabbi dashboard and writing a haskama. |
| `integration/test_rabbi_request.py` | Rabbi signup, application, status page, admin queue. |
| `integration/test_seed.py` | The `seed` command on an empty database. |
| `integration/test_signup.py` | Member signup with the emailed code. |
| `unit/test_auth_backend.py` | Case-insensitive login. |
| `unit/test_cache.py` | The rate-limit cache is shared through Postgres. |
| `unit/test_charity_page.py` | The charity page and the events it writes. |
| `unit/test_charity_services.py` | Visibility rules through the services. |
| `unit/test_chatbot_panel.py` | Job store, services, task, lookups, views. |
| `unit/test_chatbot_providers.py` | The provider layer and the tool loop, with no network. |
| `unit/test_css_helper.py` | The CSS helper itself. |
| `unit/test_database_settings.py` | The connection settings a stoppable database needs. |
| `unit/test_database_wake.py` | The wake gate at the request level. |
| `unit/test_event_services.py` | The events public API. |
| `unit/test_filter_repository.py` / `test_filter_service.py` | Filters, against real rows and against a stand-in. |
| `unit/test_find_role.py` | `find_role` and `is_admin`. |
| `unit/test_login_lockout.py` / `test_login_redirect.py` | Five tries then an hour; where each role lands. |
| `unit/test_maaser_tools.py` | Income, donations, the calculator. |
| `unit/test_member_history.py` | History and recommendation inputs stay private. |
| `unit/test_models.py` | The database constraints the schema relies on. |
| `unit/test_page_state.py` | The whole listing state as one value. |
| `unit/test_prod_settings.py` | Production settings and the Celery wiring. |
| `unit/test_ratelimit.py` | The token bucket and the real client address behind Caddy. |
| `unit/test_rds_wake.py` | The wake gate's conversation with AWS, against a fake client. |
| `unit/test_recommendation_audit_logging.py` | Personal signals stay out of application logs. |
| `unit/test_recommendations.py` | Ranking, privacy, the meaning of an activity. |
| `unit/test_repositories.py` | The Postgres-backed repository. |
| `unit/test_reviews.py` | One review per member, and it is editable. |
| `unit/test_search.py` / `test_search_repository.py` / `test_search_rabbis.py` | The search vocabulary, search against real rows, and that only approved rabbis are listed. |
| `unit/test_services.py` | Listing rules against a stand-in repository. |
| `unit/test_sorting.py` / `test_sort_repository.py` | The sort vocabulary, and every order against real rows. |
| `unit/test_support_tickets.py` / `test_ticket_queue.py` | Help and report tickets, and the admin queue. |
| `unit/test_template_contract.py` | The listing template against the values it is given. |
| `unit/test_verification_helper.py` | The shared code in `common/verification.py` and the try counter (D-079). |
| `unit/test_views*.py` | The listing page itself: base contract, pagination, clamping, filters, search, sort. |
| `unit/test_wake_db_command.py` | `manage.py wake_db`. |
| `unit/urlconfs/dashboards_stub.py` | A tiny URLconf that includes the dashboards, for the redirect tests. |
| `integration/__init__.py`, `unit/__init__.py`, `support/__init__.py`, `urlconfs/__init__.py` | Package markers. pytest does not need them, but they are harmless. |

### 6.15 `deploy/` and `docs/`

| File | What it does |
|---|---|
| `deploy/start.sh` | Container entry point: Gunicorn (plus a Celery worker when configured) behind Caddy. If any of them exits, the container exits so Railway restarts it. |
| `deploy/predeploy.sh` | Once per deploy, before traffic switches: wake RDS, apply migrations. Main only. |
| `deploy/Caddyfile` | Serve `/static/`, proxy the rest to 127.0.0.1:8000, listen on `$PORT`. |
| `docs/DECISIONS.md` | The decision log, D-001 onward. **Check this before following the design doc** — it overrides or fills gaps. |
| `docs/design.docx` | The customer's design document. Read-only, never edit. |
| `docs/requirements.docx` | The customer's requirements (SRS). Read-only. |
| `docs/AUDIT-2026-11-17.md` | The full code audit, with the finding IDs (A/B/M/S/T/SEC) quoted in code comments. |
| `docs/NOTES.md` | Observations that are not decisions and carry no obligation. |
| `docs/DEMO-SCRIPT.md` | The ~20-minute demo run-through with three speakers. |
| `docs/member-dashboard-plan.md` | The plan behind the member dashboard, history, recommendations and reviews (§6.2.7–6.2.11). |
| `docs/CODEBASE-MAP.md` | This file. |
| `docs/dilbert/PR-28…32.md` | Plain-English walkthroughs of help/report, the ticket queue, the maaser tools, the chatbot providers, and the chatbot panel. |
| `dilbert/*.md` | Earlier walkthroughs: the listing port, filters (PR #5), sort (PR #13), search (PR #17), the schema PR, the charity page, the audit defects, URL state. |

### 6.16 `common/` — the shared corner

A plain package, not a tenth Django app: no tables, no pages, no `apps.py`.

| File | What it does |
|---|---|
| `__init__.py` | Package marker, with the docstring that says why the package exists (§6.1, D-006). |
| `clients.py` | `client_ip` / `client_network`: the visitor's real address behind Caddy, believed only from `TRUSTED_PROXY_IPS`, IPv6 keyed by /64. Used for rate limits. |
| `verification.py` | The six-digit code: `new_code`, the Celery task that emails it, `spend_try` / `exhaust_tries`, and `CODE_LENGTH` / `CODE_LIFETIME_SECONDS` / `MAX_CODE_TRIES` (D-079). |

### 6.17 Tooling and dot folders

| Path | What it is |
|---|---|
| `.github/workflows/ci.yml` | CI: Postgres 16 service, `uv sync --locked`, ruff check, ruff format check, `makemigrations --check`, pytest. |
| `.agents/skills/dilbert/SKILL.md` | The "explain a PR to a non-technical reader" skill. |
| `.claude/skills/dilbert` | Symlink to `../../.agents/skills/dilbert`. |
| `apps/__init__.py` | Package marker, so `apps.<name>` imports work. |
| `.comtai/tasks.json` / `.comtai/log.jsonl` | The branch-scoped task list and its history. Use the `comtai` CLI, don't hand-edit. |
| `artifacts/index.html` | The browsable index of local HTML pages the agent has made. |
| `artifacts/reference/codebase-map.html` | The same map as this file, as a searchable page with the diagrams drawn. |

### 6.18 Generated / ignored — safe to delete, never commit

| Path | What it is |
|---|---|
| `.venv/` | uv's virtualenv. |
| `.pgdata/` | The local Postgres cluster `dev.sh` starts. |
| `logs/` | Dev server and Celery logs. |
| `.pytest_cache/`, `.ruff_cache/`, `.coverage` | Tool caches and the last coverage run. |
| `**/__pycache__/` | Bytecode. |

---

## 7. What changed in this refresh

So you can trust the rest of it, here is what was wrong before and is now fixed.

| Was | Now |
|---|---|
| A long warning that `common/` was empty on this branch and that its code was duplicated in `accounts` and `support`. | `common/` is real, is used by both apps, and both are described as policy *over* it (D-079). |
| `apps/charities/urls.py` described as serving `/charity/add/`. | It does not, on this branch. That route lives on the unmerged `origin/charities/add-edit` (see §8). The four routes here are listed in §6.4. |
| `apps/charities/forms.py` described as "forms for reviews and links". | It holds `ReviewForm` only; the link click is a view, not a form. |
| `templates/dashboards/dashboard.html` listed under the project-wide templates. | The member dashboard template lives inside `apps/dashboards/templates/dashboards/`. |
| A "finding to resolve" saying two decisions both claimed D-078. | Resolved. There is one D-078 (`/dashboard/` is the router) and the shared code is D-079. |
| `tests/unit/test_verification_helper.py` missing. | Listed. |
| `pyproject.toml` dependency list incomplete. | Includes `concurrent-log-handler`. |
| `artifacts/` not mentioned at all. | Listed, along with this map's HTML twin. |

---

## 8. Things seen while refreshing this (D-031)

All six findings below were filed as issues and are now fixed on `shaul-merges`
(December 2026). The reasons are kept so a reader can see what the map was
reporting and what changed.

1. **The design doc's charity add and edit pages were not on this branch or on
   `main`.** → **#59**, fixed: `origin/charities/add-edit` is merged, so
   `/charity/add/`, `/charity/<id>/edit/`, their sent pages, `create_charity`,
   `submit_edit`, `apply_charity_edit` and the `EDIT_REQUEST` writers are all here.
2. **The doc and the code disagree about that page's URL** (§6.2.14 says
   `/charity-add/`). → **#60**, answered in `D-YOSEF-charity-addition`: `/charity/add/`,
   because D-009's hyphen rule and one prefix per app win over the docx spelling.
3. **`templates/home.html` was dead.** → **#61**, deleted; `/` still redirects to
   the listing (D-028) and the URL name stays `home` for `reverse("home")`.
4. **Dashboard templates were split across two folders.** → **#62/#86**, all page
   templates now live in `apps/<app>/templates/<app>/`; the project `templates/`
   folder keeps only `base.html`, the error pages and the Django admin override.
   `CLAUDE.md` states the rule.
5. **`apps/dashboards/services.py` was a docstring.** → **#62/#87**, deleted, along
   with the other placeholders (`events/urls.py`, `events/views.py`,
   `recommendations/urls.py`, `recommendations/views.py`).
6. **This map was not in git.** → **#63**, fixed: `docs/CODEBASE-MAP.md` is
   tracked, and `CLAUDE.md` carries the same "same commit" rule as DECISIONS.md.

The map was written when `shaul` was one pull request behind `main`; `main` has
since been merged in, and `shaul-merges` holds every branch's content, so the
differences quoted in the previous version of this section are gone.

---

## 9. Keeping it true

- The map describes the tree, so a change to the tree belongs in the same commit
  as the change to the map — the same rule `CLAUDE.md` already applies to
  `docs/DECISIONS.md`.
- When a decision changes a rule described here, name the D-ID in the sentence,
  so `grep D-068 docs/` finds both the decision and the explanation.
- The HTML page at `artifacts/reference/codebase-map.html` is generated from the
  same reading of the tree. If you only update one, update this file.

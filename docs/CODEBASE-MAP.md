# MaaserMart — the codebase map

One page for the whole tree: what every file is, what kind of thing every object and
function is, and how the data moves between them. Read the first two minutes, then
jump to the diagram or the file you need.

Written for someone opening this repository for the first time and for someone who
has been here a while and needs to know where a change belongs. Every claim names a
file, and the tables in §5 are generated from the tree, not typed by hand.

**The map is part of the commit.** A change to the tree updates this file in the same
commit (CLAUDE.md, issue #63). `tests/unit/test_codebase_map.py` fails when a tracked
file is not in the tree below, so the map cannot silently rot.

---

## 1. Read this first

MaaserMart is a directory of charities with a maaser (tithe) calculator, member
accounts, approvals for rabbis and charity owners, support tickets and a chatbot.
It is a **Django modular monolith**: one deployable, nine apps, each app private behind
its `services.py`.

The stack is fixed by the customer's design document: Django 5.2 templates (DTL),
HTMX + Alpine served from `static/vendor/` (never a CDN), PostgreSQL, Celery over SQS,
SES for email, Caddy + Gunicorn in one container. Python 3.13, pinned by `uv`.

### The vocabulary this map uses

| Word | What it means here |
| --- | --- |
| **App** | A folder under `apps/`. Nine of them. Each owns tables and pages; its insides are private. |
| **Service** | A public function in `apps/<app>/services.py` — or, in charities, in one of the modules of `apps/charities/services/`, re-exported by its `__init__.py`. The only way another app may touch this one (D-006). |
| **Repository** | `apps/charities/repositories.py`: the only code that writes queries for charities, behind a `Protocol` so a test can hand in a fake. |
| **Contract** | `apps/<app>/contracts.py` or a dataclass beside a service: a plain value that crosses a boundary — no model, no lazy query. |
| **Template** | An HTML file in `apps/<app>/templates/<app>/`; only `base.html`, the error pages and the Django admin override live in `templates/`. |
| **Migration** | A file under `apps/<app>/migrations/`. Only the Platform Lead writes them (D-007), and a merged one is never edited. |

### The kind of every object, in the tables below

Each name in §3 and §5 is followed by what it **is**, so nothing has to be guessed
from its name:

| Kind | What it is | Example |
| --- | --- | --- |
| `model` | A Django model: one table, saved through the ORM. | `Charity` |
| `frozen dataclass` | An immutable value object: fields only, no behaviour beyond small properties. Safe to pass between layers and to cache. | `CharityCard`, `PageState` |
| `dataclass` | A mutable record built once and read. | `Job` (chatbot) |
| `enum` | A closed set of values; the outcome of a service call. | `DecideOutcome` |
| `protocol` | An interface: the shape a collaborator must have, so a fake can stand in. | `CharityLister` |
| `dict` | A plain mapping, used as a lookup table or a bucket of values. | `CLAMPS`, `DASHBOARD_URL_NAMES` |
| `tuple` | A fixed sequence of module-level definitions, read by iterating. | `GROUPS`, `MECHANISMS` |
| `set` | A membership test over a small closed list. | `DECIDABLE_KINDS` |
| `Callable`, `Expression`, `QuerySet` | What a function returns: a function, a database expression, a lazily evaluated query. | `event_count()` returns `Expression` |
| `form` | A Django form: validation and cleaned data. | `ReviewForm` |
| `template` | An HTML file rendered by a view. | `charities/listing.html` |
| `context processor` | A function Django calls per request to add template variables. | `support.nav` |
| `middleware` | A callable Django runs around every request. | `DatabaseWakeMiddleware` |
| `management command` | `manage.py <name>`. | `seed`, `give_member_role`, `wake_db` |

---

## 2. The nine apps, one card each

Each card says what the app is for, the **models** it owns, the **objects** its
services hand out, the **functions** other apps may call, the **tables/dicts** that
drive it, and the **pages** it renders.

### accounts — who people are, and how they get in
- **Purpose**: one signup for everyone; roles stack on top of `member` (D-YOSEF-stacked-roles). Login with a per-network rate limit and a five-try lockout (§6.2.1.8).
- **Models**: `User` (email and username unique ignoring case), `RoleAssignment`, `RabbiProfile`, `CharityOwner`.
- **Objects**: `LoginResult` (enum), `SignupResult` (enum), `SignupOutcome` (enum), `AccountTab` (frozen dataclass).
- **Functions**: `find_role`, `dashboard_for`, `regular_dashboard_for`, `applicable_roles`, `is_member`/`is_rabbi`/`is_charity_owner`, `grant_role`, `add_charity_owner`, `save_rabbi_profile`, `search_rabbis`, `usernames`, `emails`, `notify_user`, `submit_member_signup`, `submit_applicant_signup`, `enqueue_signup_code`.
- **Tables/dicts**: `DASHBOARD_URL_NAMES` (dict: role → URL name), `ROLE_WORDS`, `APPLIED_ROLES`.
- **Pages**: `/accounts/login/`, `/accounts/signup/`, `/accounts/signup/verify/`, the rabbi and owner signup/application pages, `/accounts/pending/`, `/accounts/choose-dashboard/`.
- **Reads**: `User`, `RoleAssignment`; calls `approvals.services` for applications.

### charities — the directory, and the biggest app
- **Purpose**: the listing (search, seven filter groups, seven orders, paging), one charity's page with reviews, haskamos, links and the click counter, adding a charity and editing it through approval.
- **Models**: `Charity`, `Location`, `Domain`, `CharityDomain`, `CharityLocation`, `Link`, `Review`, `Haskama`.
- **Objects**: `CharityCard`, `CharityPage`, `ReviewSummary`, `ActivitySummary`, `DomainTag`, `LocationTag`, `Page`, `CharityFilters`, `FilterForm`/`FilterGroup`/`FilterOption`, `Search`/`SearchForm`/`SearchOption`, `CharitySort`/`Mechanism`/`SortForm`/`SortOption`, `PageState`, `CharityChoice`, `RecommendationCharity`, `HistoryLink`, `OwnHaskama`, `HaskamaOutcome` (enum), `DomainOption`/`LocationOption`/`RabbiOption` — all frozen dataclasses unless marked.
- **Functions**: `list_charities`, `get_charity_page`, `save_review`, `save_haskama`, `get_haskama`, `list_own_haskamas`, `publish_charity`, `hide_charity`, `update_charity`, `create_charity`, `find_similar_charities`, `can_edit`, `edit_values`, `apply_charity_edit`, `search_charities`, `get_charity`, `domain_names`, `find_charities_by_name`, `get_charity_choice(s)`, `charity_names`, `history_links`, `recommendation_charities`, `get_charity_name`, `get_published_charity_name`.
- **Tables/dicts**: `GROUPS` (tuple of `Group`: parameter, attribute, repeatable), `LEGENDS`, `NUMBER_LABELS`, `CLAMPS` (dict: parameter → (low, high)), `OPTION_SOURCES`, `MECHANISMS` (tuple of `Mechanism`), `ORDER_KEYS` (dict: mechanism → `OrderKey`), `OPTIONS` (search options), `EDIT_FIELDS`, `LINK_KINDS`.
- **Pages**: `/charity/` (listing), `/charity/<id>/`, `/charity/add/`, `/charity/<id>/edit/`, their "sent" pages, `/charity/<id>/link/<id>/` (counts a click and redirects).
- **Reads**: through `repositories.py` only; calls `accounts.services` (to show a rabbi his haskama action) and `events.services` (`record_event`, and the sort expressions). Its **views** also call `approvals.services` when a visitor asks for a new charity or an edit — never its services (D-YOSEF-charity-addition).

### events — the activity log
- **Purpose**: one row per thing that happened to a charity; the listing's "trending", "most events" and "last changed" orders read it, and the member's history is its rows.
- **Models**: `Event` (charity, action, link, user, created, hidden_by_user).
- **Objects**: `HistoryEvent` (frozen dataclass).
- **Functions**: `record_event`, `get_history`, `hide_history`, `hide_all_history`, `recommendation_signals`, and the query expressions `event_count`, `trending_score`, `last_changed` that other apps annotate with.
- **Tables/dicts**: `HISTORY_ACTIONS` (tuple), `TRENDING_WEEK_WEIGHT` / `TRENDING_MONTH_WEIGHT` (ints).
- **Pages**: none of its own.

### approvals — the admin's decision queue
- **Purpose**: rabbi applications, owner claims, new-charity requests and edits, each decided by an admin, each decision emailed.
- **Models**: `ApprovalRequest` (kind, status, batch), `OwnerClaimRequest`, `NewCharityRequest`, `EditRequest`.
- **Objects**: `QueueItem` (dataclass), `SubmitOutcome` (enum), `DecideOutcome` (enum), `Kind`/`Status` (aliases of the model's enums).
- **Functions**: `submit_rabbi_request`, `submit_owner_claim`, `submit_new_charity`, `submit_edit`, `latest_application`, `pending_count`, `get_requests`, `decide_request`, `role_words`, `decision_email`.
- **Tables/dicts**: `DECIDABLE_KINDS`, `ROLE_KINDS` (sets), `ROLE_WORDS` (dict).
- **Pages**: `/admin/approvals/`, `/admin/approvals/<id>/decide/`.
- **Writes**: takes a row lock on the request (`select_for_update`) and a per-user advisory lock on a submission.

### support — help, reports, and the ticket queue
- **Purpose**: a visitor files a help request or a report (email verified with a code), an admin answers or closes it, and the sitewide nav.
- **Models**: `Ticket`.
- **Objects**: `TicketCard` (frozen dataclass), `CheckResult` (frozen dataclass), `NavDestination` (frozen dataclass), `DatabaseState` (enum).
- **Functions**: `submit_help`, `submit_report`, `get_tickets`, `count_open_tickets`, `resolve_ticket`, `role_words`, `nav`, and verification's `start` / `confirm` / `pending_email` / `verified_email`.
- **Tables/dicts**: `NAV_DESTINATIONS` (tuple of (URL name, label)), `STATUS_RANK`, `MAX_SENDS_PER_EMAIL_PER_HOUR` and its neighbours (ints), the session's pending-code **dict**.
- **Pages**: `/support/help/`, `/support/report/`, `/admin/tickets/`, `/admin/tickets/<id>/`.
- **Also owns**: `rds.py` (the wake gate) and `middleware.py` (the 503 page while the database wakes).
- **Calls**: `charities.services` for the charity a report names.

### tools — the maaser calculator
- **Purpose**: a member records income and donations and sees what maaser is owed (10% of income less donations).
- **Models**: `Transaction`.
- **Objects**: `Entry` (frozen dataclass), `MaaserSummary` (frozen dataclass), `TransactionError` (exception).
- **Functions**: `add_transaction`, `list_transactions`, `delete_transaction`, `maaser_summary`, `maaser_owed`.
- **Tables/dicts**: `MAASER_RATE`, `MAX_AMOUNT`, `CENT` (Decimal constants).
- **Pages**: `/tools/`, `/tools/income/`, `/tools/donations/`, `/tools/maaser/`.
- **Rule**: every function takes the member's id first and touches only that member's rows.

### recommendations — ranking, no storage
- **Purpose**: suggest charities from the member's own history, by sharing domains and locations with what they looked at.
- **Models**: none.
- **Objects**: `Recommendation` (frozen dataclass).
- **Functions**: `recommend_for(user_id)` — a pure function of charities plus the events' signals.
- **Tables/dicts**: `RECOMMENDATIONS_MIN_HISTORY`, `RECOMMENDATIONS_THRESHOLD`, the two offsets (settings).
- **Pages**: none of its own; the member dashboard renders its list.

### chatbot — the panel in the corner
- **Purpose**: a member asks a question; a Celery task asks an LLM (with read-only tools that go through other apps' services) and the panel polls for the answer.
- **Models**: none. Its job state is a **dict in the shared cache**.
- **Objects**: `Job` (dataclass), `Status` (frozen dataclass), `ChatbotError` (exception) and its two subclasses.
- **Functions**: `enqueue_question`, `poll_status`, `clean_question`, plus `jobs.create` / `get` / `answer` / `fail` / `uses_today` / `count_use`, and the tool table in `lookups.py`.
- **Tables/dicts**: `TOOLS` (tuple of `Tool`/`ToolFunction`), `_PURPOSES` in `common`; the cache keys `chatbot:job:<id>` and `chatbot:uses:<user>:<date>`.
- **Pages**: `/chatbot/` panel, `/chatbot/ask/`, `/chatbot/status/<id>/` (all HTMX fragments).

### dashboards — the landing pages, the only app allowed everywhere
- **Purpose**: send each user to their own page; render the member (tools, history, recommendations), owner, rabbi (haskamas) and admin dashboards; write a haskama; hide history; reject a recommendation.
- **Models**: none.
- **Objects**: none of its own — it hands other apps' dataclasses to templates.
- **Functions**: `dashboard` (the router), `owner_dashboard_view`, `admin_dashboard_view`, `rabbi_dashboard_view`, `rabbi_haskama_view`, `hide`, `clear_history`, `reject`.
- **Tables/dicts**: none; its data comes from six apps' services.
- **Pages**: `/dashboard/`, `/dashboard/member/`, `/dashboard/owner/`, `/dashboard/admin/`, `/dashboard/rabbi/`, `/dashboard/rabbi/haskama/<id>/`.

---

## 3. Diagrams

Six pictures, in the order a reader usually needs them: one request end to end, the
objects a page holds, the layers inside an app, who is allowed to call whom, what each
write locks, and what the numbers kept outside the database are. Kinds are named in the
boxes, so a box is never a mystery.

### 3.1 One request, end to end — the listing

The busiest page, and the one that shows every layer. Read it top to bottom: each
arrow is a function call, each box names the kind of value that travels along it.

```
GET /charity/?q=adas&domain=3&page=2
  │
  ▼  config/urls.py: path("charity/", include("apps.charities.urls"))
charities.urls ──► charities.views.listing(request)                       view (function)
  │
  ├─ PageState.from_query(request.GET) ───────────────► PageState         frozen dataclass
  │      ├─ search.from_query(QueryDict)  ────────────► Search           frozen dataclass
  │      ├─ filters.from_query(QueryDict) ────────────► CharityFilters   frozen dataclass
  │      │      └─ clamp_number(param, value) via CLAMPS                  dict lookup
  │      └─ sorting.from_query(QueryDict) ────────────► CharitySort      frozen dataclass
  │                                                     └─ Mechanism    frozen dataclass
  │
  ├─ DjangoFilterOptionsRepository()                                      class
  │      ├─ list_domains(   repo) ─── cache hit? shared cache : SELECT    tuple[DomainOption, ...]
  │      ├─ list_locations(repo) ─── same                                tuple[LocationOption, ...]
  │      └─ list_rabbis(   repo) ─── accounts.services.search_rabbis()    tuple[RabbiOption, ...]
  │
  ├─ filters.unknown_ids(filters, options) ───────────► dict[str, tuple[int, ...]]
  ├─ filters.keep_known_ids(filters, options) ────────► CharityFilters    (ids that name no row dropped)
  │
  ├─ services.listing.list_charities(DjangoCharityRepository(), state) ──► Page  (in listing.py)
  │      │
  │      └─ repository.page_and_count(offset, limit, filters, sort, search)
  │             ├─ _narrowed(...)   ──► QuerySet[Charity]   one EXISTS per filter group (OR inside)
  │             ├─ _annotated(...)  ──► QuerySet[Charity]   counts, averages, events subqueries
  │             ├─ _ordered(...)    ──► QuerySet[Charity]   ORDER_KEYS[mechanism]
  │             └─ _to_card(row)    ──► CharityCard        frozen dataclass
  │      └─ Page(items: tuple[CharityCard, ...], total: int, state: PageState)
  │
  ├─ views._canonical_page_address(request, page) ─────► str | None → 302 when the page was clamped
  │
  └─ render("charities/listing.html", context: dict)
         ├─ page:        Page
         ├─ form:        FilterForm   (groups: tuple[FilterGroup, ...])
         ├─ sort_form:   SortForm
         └─ search_form: SearchForm
```

What the template does with them: `page.items` renders one `CharityCard` per `<li>`;
`form.groups` renders either checkboxes (`FilterGroup.kind == "checkboxes"`, with
`options: tuple[FilterOption, ...]`) or one number input; `page.numbers()` gives
`list[tuple[int, str]]` — the page number and its query string — so every link is
built by `PageState.query_string()` and two addresses for one listing are identical.

### 3.2 The objects one listing page holds

Composition, not inheritance: everything is a small frozen value, and nothing lazily
queries the database when a template touches it.

```
Page                                     frozen dataclass
├── items: tuple[CharityCard, ...]        frozen dataclass, one per row
│     ├── id: int
│     ├── name: str
│     ├── tagline: str
│     ├── image: str
│     ├── domains:   tuple[DomainTag, ...]        DomainTag(name: str)
│     ├── locations: tuple[LocationTag, ...]      LocationTag(name, region, country)
│     ├── reviews:   ReviewSummary                (count: int, average: float | None)
│     └── activity:  ActivitySummary              (events, approving_haskamas, last_changed: datetime)
├── total: int
└── state: PageState                      frozen dataclass — the address, as one value
      ├── search:    Search               (term: str, whole_words: bool, tagline: bool)
      ├── filters:   CharityFilters       (domains/locations/haskama_rabbis: tuple[int, ...];
      │                                    min_rating/min_reviews/...: int | None)
      ├── sort:      CharitySort          (mechanism: Mechanism, direction: str)
      └── page: int, page_size: int
```

The same shape holds for the other pages: `CharityPage` for one charity, `TicketCard`
for one ticket, `QueueItem` for one approval, `Entry`/`MaaserSummary` for the tools,
`Recommendation` for a suggestion, `Status`/`Job` for a chatbot question. In every
case the view passes **only** these values to the template — never a model row.

### 3.3 The layers inside an app, and where a change goes

Every app has the same stack. Only charities adds the repository, because only its
queries are big enough to need swapping in tests.

```
        template            apps/<app>/templates/<app>/*.html
           ▲                  reads dataclasses, never a model
           │
        view                apps/<app>/views.py
           ▲                  HTTP in, HTTP out; the composition root: builds repositories
           │
        service             apps/<app>/services.py  (charities: services/ package)
           ▲                  the only public surface; other apps call only this
           │
     repository             apps/charities/repositories.py  (charities only)
           ▲                  Protocol + Django implementation; the only SQL for charities
           │
        model               apps/<app>/models.py
                               tables, constraints, small properties
```

A change belongs in the lowest layer that can hold it: a new column is a model and a
migration; a new query shape is the repository; a new rule is the service; a new
control is the view and the template. Cross-app reads go through the other app's
service, never its models (D-006) — the one exception is the dev seed command and the
test factories (D-022).

### 3.4 Who may call whom

`A ──► B` means "A calls functions in B's `services.py`", and nothing else is allowed:
no model imports, no queries against another app's tables (D-006). This is the whole
matrix as the code has it — one arrow per pair that exists.

```
accounts        ──► approvals     an application becomes an ApprovalRequest
accounts        ──► charities     the owner signup looks a charity up by name
approvals       ──► accounts      approving grants the role
approvals       ──► charities     approving a new charity or an edit applies it
charities       ──► accounts      a rabbi's own haskama; the sidebar's rabbi list
charities       ──► events        record_event on view and click; the sort expressions
charities       ──► approvals     only from views: the add and edit pages file a request
chatbot         ──► charities     its read-only tools
chatbot         ──► tools         its read-only tools, for maaser figures
recommendations ──► charities     the candidates it ranks
recommendations ──► events        the member's own history, as signals
support         ──► charities     a report names a charity; the admin queue links it
dashboards      ──► accounts, approvals, charities, events, recommendations, tools
events          ──► nothing
tools           ──► nothing
```

Two arrows run both ways and both are deliberate, not accidents:

- **accounts ⟷ approvals.** §6.2.2.5 has the signup page call `submit_rabbi_request`,
  while approving calls `grant_role` (D-YOSEF-rabbi-signup). Each side calls only
  services, so there is no import cycle.
- **charities ⟶ approvals** exists only in `apps/charities/views.py`, never in
  `charities.services`. The view files the request; the services stay free of
  approvals, which is what keeps the pair acyclic below the view layer
  (D-YOSEF-charity-addition).

`dashboards` is the one app §6.1 lets depend on everything, and the seed command is the
one place that writes other apps' tables directly (D-022).

### 3.5 What each write locks, and what it costs when two arrive at once

Every write path, the lock it takes, and the comment or decision that says why. Rows
are exact because of these locks; the counters in §3.6 are best effort on purpose
(D-080).

```
write                                      lock taken                                 where
──────────────────────────────────────────────────────────────────────────────────────────────────────────────────
update_charity / publish / hide            SELECT … FOR UPDATE on the row             charities/services/writes.py
apply_charity_edit                         row lock on the charity, then on its link  charities/services/edits.py
submit_rabbi / owner / edit / new charity  per-user advisory lock                     approvals/services.py
decide_request                             row lock, then a status check              approvals/services.py
resolve_ticket                             row lock, then a status check              support/services.py
count a code try (signup, support)         pg_advisory_xact_lock, then incr           common/verification.py
count a login failure                      pg_advisory_xact_lock, before the hash     accounts/login.py
──────────────────────────────────────────────────────────────────────────────────────────────────────────────────
```

### 3.6 The numbers kept outside the rows they describe

Thirteen keys carry state between requests, plus the pending code in the session. None
of them is a column on the row it is about, so none is covered by that row's lock. Four
are counted under an advisory lock and are exact; the rest are best effort on purpose,
and D-080 says what each failure costs. Since D-YOSEF-shared-cache every cache is a
**database table** (`django_cache`, `login_cache`), so these keys survive a restart —
which is why they are listed here rather than called "in memory".

```
key                                kind         written by                 alias      exact?
─────────────────────────────────────────────────────────────────────────────────────────────────────
login:failures:<sha256(account)>   int          accounts/login.py          login      yes (lock)
login:locked:<sha256(account)>     bool         accounts/login.py          login      yes (lock)
signup:tries:<code id>             int          accounts/signup.py         login      yes (lock)
support:tries:<code id>            int          common/verification.py     login      yes (lock)
login:<sha256(client network)>     (float,int)  accounts/ratelimit.py      ratelimit  no (bucket)
support:email-code-sends:<sha>     int          support/verification.py    default    no (incr)
support:email-code-sends-ip:<sha>  int          support/verification.py    default    no (incr)
support:code-tries-ip:<sha>        int          support/verification.py    default    no (incr)
chatbot:job:<job id>               dict         chatbot/jobs.py            default    no (read+write)
chatbot:uses:<user>:<date>         int          chatbot/jobs.py            default    no (incr)
filter-options:domains             tuple        charities/repositories.py  options    cached 60s
filter-options:locations           tuple        charities/repositories.py  options    cached 60s
rds-state:<identifier>             str          support/rds.py             default    per process
─────────────────────────────────────────────────────────────────────────────────────────────────────
```

The four exact ones run `pg_advisory_xact_lock` and then bump the count inside the same
transaction, so two guesses cannot read the same old value (D-079). The rest are spam
limits, per-day caps and a job record: two racing requests can each spend the last unit,
which over-reports a user's usage rather than letting them through (D-080).

---

## 4. The tree

Every tracked file, with its line count. `manage.py` and the root files come first,
then the areas in the order the rest of this map reads them.

```
├── .comtai/
│   ├── .gitignore  (10 lines)
│   └── tasks.json  (754 lines)
├── .github/
│   └── workflows/
│       └── ci.yml  (32 lines)
├── apps/
│   ├── accounts/
│   │   ├── management/
│   │   │   ├── commands/
│   │   │   │   └── __init__.py  (0 lines)
│   │   │   └── __init__.py  (0 lines)
│   │   ├── migrations/
│   │   │   ├── 0001_initial.py  (62 lines)
│   │   │   ├── 0002_initial.py  (55 lines)
│   │   │   └── __init__.py  (0 lines)
│   │   ├── services/
│   │   │   ├── __init__.py  (84 lines)
│   │   │   ├── _repository.py  (9 lines)
│   │   │   ├── identities.py  (50 lines)
│   │   │   ├── landing.py  (24 lines)
│   │   │   ├── notify.py  (26 lines)
│   │   │   ├── roles.py  (203 lines)
│   │   │   └── signup.py  (82 lines)
│   │   ├── templates/
│   │   │   └── accounts/
│   │   │       ├── _also_roles.html  (14 lines)
│   │   │       ├── _owner_charity_results.html  (16 lines)
│   │   │       ├── _password_input.html  (12 lines)
│   │   │       ├── add_member.html  (19 lines)
│   │   │       ├── choose_application.html  (42 lines)
│   │   │       ├── choose_dashboard.html  (15 lines)
│   │   │       ├── login.html  (26 lines)
│   │   │       ├── owner_application.html  (23 lines)
│   │   │       ├── owner_signup.html  (40 lines)
│   │   │       ├── password_reset.html  (20 lines)
│   │   │       ├── password_reset_confirm.html  (32 lines)
│   │   │       ├── password_reset_done.html  (14 lines)
│   │   │       ├── pending.html  (17 lines)
│   │   │       ├── rabbi_application.html  (31 lines)
│   │   │       ├── rabbi_signup.html  (40 lines)
│   │   │       ├── signup.html  (41 lines)
│   │   │       ├── signup_choice.html  (35 lines)
│   │   │       └── signup_verify.html  (26 lines)
│   │   ├── views/
│   │   │   ├── __init__.py  (75 lines)
│   │   │   ├── apply.py  (184 lines)
│   │   │   ├── auth.py  (57 lines)
│   │   │   ├── password.py  (62 lines)
│   │   │   └── signup_pages.py  (189 lines)
│   │   ├── __init__.py  (1 lines)
│   │   ├── admin.py  (35 lines)
│   │   ├── apps.py  (19 lines)
│   │   ├── backends.py  (45 lines)
│   │   ├── context_processors.py  (59 lines)
│   │   ├── forms.py  (13 lines)
│   │   ├── login.py  (182 lines)
│   │   ├── models.py  (77 lines)
│   │   ├── password_reset.py  (87 lines)
│   │   ├── ratelimit.py  (46 lines)
│   │   ├── repositories.py  (202 lines)
│   │   ├── routing.py  (69 lines)
│   │   ├── signup.py  (342 lines)
│   │   ├── tasks.py  (41 lines)
│   │   └── urls.py  (29 lines)
│   ├── approvals/
│   │   ├── migrations/
│   │   │   ├── 0001_initial.py  (68 lines)
│   │   │   ├── 0002_approvalrequest_approval_batch_status.py  (19 lines)
│   │   │   ├── 0003_newcharityrequest_contact_email.py  (18 lines)
│   │   │   └── __init__.py  (0 lines)
│   │   ├── templates/
│   │   │   └── approvals/
│   │   │       └── queue.html  (58 lines)
│   │   ├── __init__.py  (1 lines)
│   │   ├── admin.py  (30 lines)
│   │   ├── apps.py  (16 lines)
│   │   ├── models.py  (117 lines)
│   │   ├── repositories.py  (234 lines)
│   │   ├── services.py  (511 lines)
│   │   ├── tasks.py  (10 lines)
│   │   ├── urls.py  (10 lines)
│   │   └── views.py  (53 lines)
│   ├── charities/
│   │   ├── management/
│   │   │   ├── commands/
│   │   │   │   ├── __init__.py  (0 lines)
│   │   │   │   └── log_listing_order.py  (44 lines)
│   │   │   └── __init__.py  (0 lines)
│   │   ├── migrations/
│   │   │   ├── 0001_initial.py  (134 lines)
│   │   │   ├── 0002_charity_charity_name_idx_charity_charity_created_idx_and_more.py  (27 lines)
│   │   │   └── __init__.py  (0 lines)
│   │   ├── services/
│   │   │   ├── __init__.py  (119 lines)
│   │   │   ├── addition.py  (73 lines)
│   │   │   ├── edits.py  (62 lines)
│   │   │   ├── haskama.py  (103 lines)
│   │   │   ├── listing.py  (135 lines)
│   │   │   ├── lookups.py  (303 lines)
│   │   │   ├── page.py  (46 lines)
│   │   │   ├── sidebar.py  (43 lines)
│   │   │   ├── stats.py  (62 lines)
│   │   │   └── writes.py  (131 lines)
│   │   ├── templates/
│   │   │   └── charities/
│   │   │       ├── _request_field.html  (11 lines)
│   │   │       ├── add.html  (41 lines)
│   │   │       ├── add_done.html  (9 lines)
│   │   │       ├── detail.html  (172 lines)
│   │   │       ├── edit.html  (16 lines)
│   │   │       ├── edit_sent.html  (9 lines)
│   │   │       ├── filters.html  (81 lines)
│   │   │       ├── listing.html  (175 lines)
│   │   │       ├── search.html  (45 lines)
│   │   │       ├── sort.html  (43 lines)
│   │   │       └── state.html  (15 lines)
│   │   ├── templatetags/
│   │   │   ├── __init__.py  (0 lines)
│   │   │   └── charity_images.py  (26 lines)
│   │   ├── __init__.py  (1 lines)
│   │   ├── admin.py  (92 lines)
│   │   ├── apps.py  (34 lines)
│   │   ├── contracts.py  (227 lines)
│   │   ├── filters.py  (408 lines)
│   │   ├── forms.py  (84 lines)
│   │   ├── models.py  (162 lines)
│   │   ├── repositories.py  (624 lines)
│   │   ├── search.py  (211 lines)
│   │   ├── sorting.py  (188 lines)
│   │   ├── state.py  (159 lines)
│   │   ├── urls.py  (21 lines)
│   │   └── views.py  (329 lines)
│   ├── chatbot/
│   │   ├── migrations/
│   │   │   └── __init__.py  (0 lines)
│   │   ├── providers/
│   │   │   ├── __init__.py  (84 lines)
│   │   │   ├── base.py  (108 lines)
│   │   │   ├── fake.py  (33 lines)
│   │   │   └── openai_compat.py  (156 lines)
│   │   ├── templates/
│   │   │   └── chatbot/
│   │   │       ├── _exchange.html  (3 lines)
│   │   │       ├── _notice.html  (2 lines)
│   │   │       ├── _pending.html  (2 lines)
│   │   │       ├── _reply.html  (3 lines)
│   │   │       └── panel.html  (24 lines)
│   │   ├── templatetags/
│   │   │   ├── __init__.py  (0 lines)
│   │   │   └── chat_text.py  (39 lines)
│   │   ├── __init__.py  (1 lines)
│   │   ├── admin.py  (1 lines)
│   │   ├── apps.py  (7 lines)
│   │   ├── jobs.py  (101 lines)
│   │   ├── lookups.py  (189 lines)
│   │   ├── loop.py  (129 lines)
│   │   ├── models.py  (1 lines)
│   │   ├── prompt.py  (47 lines)
│   │   ├── services.py  (95 lines)
│   │   ├── tasks.py  (54 lines)
│   │   ├── urls.py  (14 lines)
│   │   └── views.py  (79 lines)
│   ├── dashboards/
│   │   ├── management/
│   │   │   ├── commands/
│   │   │   │   ├── __init__.py  (0 lines)
│   │   │   │   └── seed.py  (468 lines)
│   │   │   └── __init__.py  (0 lines)
│   │   ├── migrations/
│   │   │   └── __init__.py  (0 lines)
│   │   ├── templates/
│   │   │   └── dashboards/
│   │   │       ├── _charity_results.html  (9 lines)
│   │   │       ├── admin.html  (34 lines)
│   │   │       ├── dashboard.html  (49 lines)
│   │   │       ├── haskama_form.html  (34 lines)
│   │   │       ├── owner.html  (105 lines)
│   │   │       ├── rabbi.html  (51 lines)
│   │   │       ├── supporter.html  (55 lines)
│   │   │       └── supporter_logs.html  (39 lines)
│   │   ├── views/
│   │   │   ├── __init__.py  (53 lines)
│   │   │   ├── admin.py  (26 lines)
│   │   │   ├── member.py  (90 lines)
│   │   │   ├── owner.py  (61 lines)
│   │   │   ├── rabbi.py  (95 lines)
│   │   │   ├── router.py  (24 lines)
│   │   │   └── supporter.py  (78 lines)
│   │   ├── __init__.py  (1 lines)
│   │   ├── admin.py  (1 lines)
│   │   ├── apps.py  (7 lines)
│   │   ├── forms.py  (27 lines)
│   │   ├── models.py  (1 lines)
│   │   └── urls.py  (32 lines)
│   ├── events/
│   │   ├── migrations/
│   │   │   ├── 0001_initial.py  (33 lines)
│   │   │   └── __init__.py  (0 lines)
│   │   ├── __init__.py  (1 lines)
│   │   ├── admin.py  (5 lines)
│   │   ├── apps.py  (7 lines)
│   │   ├── models.py  (34 lines)
│   │   ├── repositories.py  (287 lines)
│   │   └── services.py  (86 lines)
│   ├── recommendations/
│   │   ├── migrations/
│   │   │   └── __init__.py  (0 lines)
│   │   ├── __init__.py  (1 lines)
│   │   ├── admin.py  (1 lines)
│   │   ├── apps.py  (7 lines)
│   │   ├── models.py  (1 lines)
│   │   └── services.py  (119 lines)
│   ├── support/
│   │   ├── management/
│   │   │   ├── commands/
│   │   │   │   ├── __init__.py  (0 lines)
│   │   │   │   ├── check_db_locale.py  (41 lines)
│   │   │   │   ├── reset_caches.py  (33 lines)
│   │   │   │   └── wake_db.py  (102 lines)
│   │   │   └── __init__.py  (0 lines)
│   │   ├── migrations/
│   │   │   ├── 0001_initial.py  (35 lines)
│   │   │   ├── 0002_ticket_email_response.py  (28 lines)
│   │   │   ├── 0003_logconsent.py  (23 lines)
│   │   │   └── __init__.py  (0 lines)
│   │   ├── templates/
│   │   │   └── support/
│   │   │       ├── _guest_email.html  (24 lines)
│   │   │       ├── _messages.html  (2 lines)
│   │   │       ├── help.html  (30 lines)
│   │   │       ├── report.html  (55 lines)
│   │   │       ├── sent.html  (16 lines)
│   │   │       └── ticket_queue.html  (79 lines)
│   │   ├── views/
│   │   │   ├── __init__.py  (29 lines)
│   │   │   ├── help.py  (86 lines)
│   │   │   ├── queue.py  (70 lines)
│   │   │   └── report.py  (54 lines)
│   │   ├── __init__.py  (1 lines)
│   │   ├── admin.py  (30 lines)
│   │   ├── admin_urls.py  (15 lines)
│   │   ├── apps.py  (15 lines)
│   │   ├── context_processors.py  (113 lines)
│   │   ├── contracts.py  (56 lines)
│   │   ├── middleware.py  (137 lines)
│   │   ├── models.py  (64 lines)
│   │   ├── rds.py  (235 lines)
│   │   ├── repositories.py  (184 lines)
│   │   ├── services.py  (247 lines)
│   │   ├── tasks.py  (50 lines)
│   │   ├── urls.py  (12 lines)
│   │   └── verification.py  (212 lines)
│   ├── tools/
│   │   ├── migrations/
│   │   │   ├── 0001_initial.py  (34 lines)
│   │   │   ├── 0002_alter_transaction_date_and_more.py  (26 lines)
│   │   │   └── __init__.py  (0 lines)
│   │   ├── templates/
│   │   │   └── tools/
│   │   │       ├── _nav.html  (5 lines)
│   │   │       ├── edit.html  (65 lines)
│   │   │       ├── index.html  (20 lines)
│   │   │       ├── ledger.html  (99 lines)
│   │   │       └── maaser.html  (29 lines)
│   │   ├── views/
│   │   │   ├── __init__.py  (29 lines)
│   │   │   ├── entries.py  (110 lines)
│   │   │   ├── guard.py  (25 lines)
│   │   │   └── pages.py  (111 lines)
│   │   ├── __init__.py  (1 lines)
│   │   ├── admin.py  (5 lines)
│   │   ├── apps.py  (16 lines)
│   │   ├── models.py  (35 lines)
│   │   ├── repositories.py  (114 lines)
│   │   ├── services.py  (244 lines)
│   │   └── urls.py  (16 lines)
│   └── __init__.py  (0 lines)
├── common/
│   ├── __init__.py  (5 lines)
│   ├── clients.py  (35 lines)
│   ├── permissions.py  (22 lines)
│   └── verification.py  (79 lines)
├── config/
│   ├── settings/
│   │   ├── __init__.py  (0 lines)
│   │   ├── base.py  (238 lines)
│   │   ├── local.py  (20 lines)
│   │   ├── prod.py  (117 lines)
│   │   └── test.py  (46 lines)
│   ├── __init__.py  (3 lines)
│   ├── celery.py  (9 lines)
│   ├── urls.py  (22 lines)
│   └── wsgi.py  (16 lines)
├── deploy/
│   ├── Caddyfile  (32 lines)
│   ├── predeploy.sh  (12 lines)
│   └── start.sh  (21 lines)
├── dilbert/
│   ├── charity-list.md  (1158 lines)
│   ├── filter.md  (3195 lines)
│   ├── pr-17-search.md  (1380 lines)
│   ├── pr-18-schema-and-writes.md  (1368 lines)
│   ├── pr-19-charity-page.md  (1175 lines)
│   ├── pr-20-defects.md  (1023 lines)
│   ├── pr-21-url-state.md  (797 lines)
│   └── sort.md  (2140 lines)
├── docs/
│   ├── dilbert/
│   │   ├── PR-28-help-report.md  (1374 lines)
│   │   ├── PR-29-ticket-queue.md  (927 lines)
│   │   ├── PR-30-maaser-tools.md  (864 lines)
│   │   ├── PR-31-chatbot-providers.md  (934 lines)
│   │   └── PR-32-chatbot-panel.md  (1503 lines)
│   ├── AUDIT-2026-11-17.md  (712 lines)
│   ├── AUDIT-2026-12-06.md  (509 lines)
│   ├── CODEBASE-MAP.md  (3272 lines)
│   ├── DECISIONS.md  (1582 lines)
│   ├── DEMO-SCRIPT.md  (197 lines)
│   ├── design.docx  (binary)
│   ├── member-dashboard-plan.md  (17 lines)
│   ├── NOTES.md  (127 lines)
│   └── requirements.docx  (binary)
├── prototypes/
│   ├── site/
│   │   ├── add-role.html  (71 lines)
│   │   ├── approvals-queue.html  (125 lines)
│   │   ├── become-member.html  (64 lines)
│   │   ├── charity-add-sent.html  (38 lines)
│   │   ├── charity-add.html  (73 lines)
│   │   ├── charity-detail-owner.html  (166 lines)
│   │   ├── charity-detail-visitor.html  (125 lines)
│   │   ├── charity-detail.html  (164 lines)
│   │   ├── charity-edit-sent.html  (58 lines)
│   │   ├── charity-edit.html  (86 lines)
│   │   ├── charity-listing.html  (424 lines)
│   │   ├── chatbot-open.html  (60 lines)
│   │   ├── choose-dashboard.html  (61 lines)
│   │   ├── dashboard-admin.html  (84 lines)
│   │   ├── dashboard-member.html  (104 lines)
│   │   ├── dashboard-owner-charity.html  (115 lines)
│   │   ├── dashboard-owner.html  (146 lines)
│   │   ├── dashboard-rabbi.html  (96 lines)
│   │   ├── dashboard-supporter.html  (92 lines)
│   │   ├── error-403.html  (38 lines)
│   │   ├── error-404.html  (38 lines)
│   │   ├── error-500.html  (38 lines)
│   │   ├── error-503.html  (49 lines)
│   │   ├── haskama-form.html  (74 lines)
│   │   ├── index.html  (122 lines)
│   │   ├── login.html  (55 lines)
│   │   ├── owner-application.html  (80 lines)
│   │   ├── owner-signup.html  (72 lines)
│   │   ├── password-reset-confirm.html  (55 lines)
│   │   ├── password-reset-done.html  (41 lines)
│   │   ├── password-reset-invalid.html  (40 lines)
│   │   ├── password-reset.html  (45 lines)
│   │   ├── pending.html  (57 lines)
│   │   ├── rabbi-application.html  (74 lines)
│   │   ├── rabbi-signup.html  (72 lines)
│   │   ├── signup-choice.html  (62 lines)
│   │   ├── signup-member.html  (73 lines)
│   │   ├── signup-verify.html  (48 lines)
│   │   ├── site.css  (1555 lines)
│   │   ├── site.js  (135 lines)
│   │   ├── support-help.html  (70 lines)
│   │   ├── support-report.html  (72 lines)
│   │   ├── support-sent.html  (57 lines)
│   │   ├── supporter-logs.html  (73 lines)
│   │   ├── ticket-queue.html  (113 lines)
│   │   ├── tools-donations.html  (108 lines)
│   │   ├── tools-edit.html  (89 lines)
│   │   ├── tools-income.html  (97 lines)
│   │   ├── tools-index.html  (75 lines)
│   │   └── tools-maaser.html  (108 lines)
│   ├── site2/
│   │   ├── add-role.html  (69 lines)
│   │   ├── approvals-queue.html  (164 lines)
│   │   ├── become-member.html  (64 lines)
│   │   ├── charity-add-sent.html  (40 lines)
│   │   ├── charity-add.html  (73 lines)
│   │   ├── charity-detail-owner.html  (166 lines)
│   │   ├── charity-detail-visitor.html  (125 lines)
│   │   ├── charity-detail.html  (164 lines)
│   │   ├── charity-edit-sent.html  (60 lines)
│   │   ├── charity-edit.html  (86 lines)
│   │   ├── charity-listing.html  (420 lines)
│   │   ├── chatbot-open.html  (60 lines)
│   │   ├── choose-dashboard.html  (61 lines)
│   │   ├── dashboard-admin.html  (75 lines)
│   │   ├── dashboard-member.html  (176 lines)
│   │   ├── dashboard-owner-charity.html  (134 lines)
│   │   ├── dashboard-owner.html  (177 lines)
│   │   ├── dashboard-rabbi.html  (116 lines)
│   │   ├── dashboard-supporter.html  (115 lines)
│   │   ├── error-403.html  (41 lines)
│   │   ├── error-404.html  (41 lines)
│   │   ├── error-500.html  (41 lines)
│   │   ├── error-503.html  (52 lines)
│   │   ├── haskama-form.html  (74 lines)
│   │   ├── index.html  (134 lines)
│   │   ├── login.html  (55 lines)
│   │   ├── owner-application.html  (80 lines)
│   │   ├── owner-signup.html  (72 lines)
│   │   ├── password-reset-confirm.html  (55 lines)
│   │   ├── password-reset-done.html  (41 lines)
│   │   ├── password-reset-invalid.html  (40 lines)
│   │   ├── password-reset.html  (45 lines)
│   │   ├── pending.html  (57 lines)
│   │   ├── rabbi-application.html  (74 lines)
│   │   ├── rabbi-signup.html  (72 lines)
│   │   ├── signup-choice.html  (47 lines)
│   │   ├── signup-member.html  (73 lines)
│   │   ├── signup-verify.html  (48 lines)
│   │   ├── site.css  (2039 lines)
│   │   ├── site.js  (135 lines)
│   │   ├── support-help.html  (69 lines)
│   │   ├── support-report.html  (71 lines)
│   │   ├── support-sent.html  (59 lines)
│   │   ├── supporter-logs.html  (69 lines)
│   │   ├── ticket-queue.html  (116 lines)
│   │   ├── tools-donations.html  (107 lines)
│   │   ├── tools-edit.html  (88 lines)
│   │   ├── tools-income.html  (96 lines)
│   │   ├── tools-index.html  (75 lines)
│   │   └── tools-maaser.html  (116 lines)
│   ├── site3/
│   │   ├── add-role.html  (26 lines)
│   │   ├── approvals-queue.html  (37 lines)
│   │   ├── become-member.html  (23 lines)
│   │   ├── charity-add-sent.html  (23 lines)
│   │   ├── charity-add.html  (41 lines)
│   │   ├── charity-detail-owner.html  (72 lines)
│   │   ├── charity-detail-visitor.html  (59 lines)
│   │   ├── charity-detail.html  (72 lines)
│   │   ├── charity-edit-sent.html  (23 lines)
│   │   ├── charity-edit.html  (39 lines)
│   │   ├── charity-listing.html  (88 lines)
│   │   ├── chatbot-open.html  (21 lines)
│   │   ├── choose-dashboard.html  (26 lines)
│   │   ├── dashboard-admin.html  (26 lines)
│   │   ├── dashboard-member.html  (34 lines)
│   │   ├── dashboard-owner-charity.html  (34 lines)
│   │   ├── dashboard-owner.html  (44 lines)
│   │   ├── dashboard-rabbi.html  (36 lines)
│   │   ├── dashboard-supporter.html  (45 lines)
│   │   ├── error-403.html  (23 lines)
│   │   ├── error-404.html  (23 lines)
│   │   ├── error-500.html  (23 lines)
│   │   ├── error-503.html  (23 lines)
│   │   ├── haskama-form.html  (34 lines)
│   │   ├── index.html  (22 lines)
│   │   ├── login.html  (30 lines)
│   │   ├── owner-application.html  (32 lines)
│   │   ├── owner-signup.html  (39 lines)
│   │   ├── password-reset-confirm.html  (26 lines)
│   │   ├── password-reset-done.html  (23 lines)
│   │   ├── password-reset-invalid.html  (22 lines)
│   │   ├── password-reset.html  (27 lines)
│   │   ├── pending.html  (22 lines)
│   │   ├── rabbi-application.html  (30 lines)
│   │   ├── rabbi-signup.html  (39 lines)
│   │   ├── signup-choice.html  (27 lines)
│   │   ├── signup-member.html  (39 lines)
│   │   ├── signup-verify.html  (27 lines)
│   │   ├── site.css  (744 lines)
│   │   ├── site.js  (153 lines)
│   │   ├── support-help.html  (26 lines)
│   │   ├── support-report.html  (30 lines)
│   │   ├── support-sent.html  (23 lines)
│   │   ├── supporter-logs.html  (25 lines)
│   │   ├── ticket-queue.html  (54 lines)
│   │   ├── tools-donations.html  (38 lines)
│   │   ├── tools-edit.html  (30 lines)
│   │   ├── tools-income.html  (34 lines)
│   │   ├── tools-index.html  (25 lines)
│   │   └── tools-maaser.html  (44 lines)
│   ├── 01-directory.html  (217 lines)
│   ├── 02-warm-community.html  (194 lines)
│   ├── 03-editorial.html  (222 lines)
│   ├── 04-app-shell.html  (216 lines)
│   ├── 05-bold-legible.html  (185 lines)
│   ├── 06-amazon-register.html  (461 lines)
│   ├── 07-amazon-charity.html  (320 lines)
│   ├── 08-listing-sticky.html  (790 lines)
│   ├── 09-sand-sapphire.html  (840 lines)
│   ├── 10-signal.html  (836 lines)
│   ├── 11-midnight.html  (842 lines)
│   ├── 12-ink-masthead.html  (1029 lines)
│   ├── 13-split-masthead.html  (1016 lines)
│   ├── 14-quiet-bar.html  (867 lines)
│   ├── 15-quiet-bar-name.html  (909 lines)
│   ├── 16-charity-page.html  (645 lines)
│   ├── 17-charity-split.html  (727 lines)
│   ├── CHOSEN.md  (132 lines)
│   └── index.html  (167 lines)
├── scripts/
│   ├── gen_map.py  (378 lines)
│   ├── map_to_html.py  (443 lines)
│   └── walkthrough.py  (221 lines)
├── static/
│   ├── charities/
│   │   └── img/
│   │       ├── charity-01.svg  (7 lines)
│   │       ├── charity-02.svg  (7 lines)
│   │       ├── charity-03.svg  (7 lines)
│   │       ├── charity-04.svg  (7 lines)
│   │       ├── charity-05.svg  (7 lines)
│   │       ├── charity-06.svg  (7 lines)
│   │       ├── charity-07.svg  (7 lines)
│   │       ├── charity-08.svg  (7 lines)
│   │       ├── charity-09.svg  (7 lines)
│   │       ├── charity-10.svg  (7 lines)
│   │       ├── charity-11.svg  (7 lines)
│   │       └── charity-12.svg  (7 lines)
│   ├── css/
│   │   ├── auth.css  (35 lines)
│   │   └── site.css  (1390 lines)
│   ├── js/
│   │   ├── auth.js  (125 lines)
│   │   ├── chat.js  (32 lines)
│   │   ├── retry.js  (57 lines)
│   │   └── sort.js  (33 lines)
│   └── vendor/
│       └── htmx-2.0.4.min.js  (1 lines)
├── templates/
│   ├── admin/
│   │   └── index.html  (13 lines)
│   ├── 403.html  (11 lines)
│   ├── 404.html  (11 lines)
│   ├── 500.html  (12 lines)
│   ├── 503.html  (26 lines)
│   └── base.html  (82 lines)
├── tests/
│   ├── factories/
│   │   ├── __init__.py  (43 lines)
│   │   ├── accounts.py  (59 lines)
│   │   ├── approvals.py  (26 lines)
│   │   ├── charities.py  (91 lines)
│   │   ├── events.py  (14 lines)
│   │   └── tools.py  (15 lines)
│   ├── integration/
│   │   ├── __init__.py  (0 lines)
│   │   ├── test_account_pages.py  (57 lines)
│   │   ├── test_admin_role_sync.py  (84 lines)
│   │   ├── test_base_template.py  (99 lines)
│   │   ├── test_charity_addition.py  (546 lines)
│   │   ├── test_charity_admin.py  (112 lines)
│   │   ├── test_charity_edit.py  (348 lines)
│   │   ├── test_dashboard_router.py  (158 lines)
│   │   ├── test_login_pages.py  (177 lines)
│   │   ├── test_member_dashboard.py  (132 lines)
│   │   ├── test_member_role_check.py  (99 lines)
│   │   ├── test_multi_role_signup.py  (148 lines)
│   │   ├── test_owner_signup.py  (333 lines)
│   │   ├── test_owner_stats.py  (123 lines)
│   │   ├── test_password_reset.py  (99 lines)
│   │   ├── test_rabbi_haskama.py  (303 lines)
│   │   ├── test_rabbi_request.py  (593 lines)
│   │   ├── test_seed.py  (99 lines)
│   │   ├── test_signup.py  (600 lines)
│   │   └── test_stacked_roles.py  (287 lines)
│   ├── support/
│   │   ├── __init__.py  (0 lines)
│   │   ├── css.py  (85 lines)
│   │   └── rds.py  (71 lines)
│   ├── unit/
│   │   ├── urlconfs/
│   │   │   ├── __init__.py  (0 lines)
│   │   │   └── dashboards_stub.py  (27 lines)
│   │   ├── __init__.py  (0 lines)
│   │   ├── test_app_boundaries.py  (64 lines)
│   │   ├── test_audit_log.py  (68 lines)
│   │   ├── test_auth_backend.py  (83 lines)
│   │   ├── test_cache.py  (55 lines)
│   │   ├── test_charity_page.py  (200 lines)
│   │   ├── test_charity_services.py  (225 lines)
│   │   ├── test_chatbot_panel.py  (375 lines)
│   │   ├── test_chatbot_providers.py  (352 lines)
│   │   ├── test_chatbot_retrieval.py  (108 lines)
│   │   ├── test_codebase_map.py  (61 lines)
│   │   ├── test_css_helper.py  (55 lines)
│   │   ├── test_dashboard_guards.py  (116 lines)
│   │   ├── test_database_settings.py  (88 lines)
│   │   ├── test_database_wake.py  (144 lines)
│   │   ├── test_decisions_log.py  (45 lines)
│   │   ├── test_event_services.py  (44 lines)
│   │   ├── test_filter_repository.py  (333 lines)
│   │   ├── test_filter_service.py  (421 lines)
│   │   ├── test_find_role.py  (127 lines)
│   │   ├── test_listing_order_audit.py  (40 lines)
│   │   ├── test_login_lockout.py  (295 lines)
│   │   ├── test_login_redirect.py  (163 lines)
│   │   ├── test_maaser_tools.py  (423 lines)
│   │   ├── test_member_history.py  (83 lines)
│   │   ├── test_models.py  (118 lines)
│   │   ├── test_page_state.py  (162 lines)
│   │   ├── test_prod_settings.py  (194 lines)
│   │   ├── test_query_counts.py  (80 lines)
│   │   ├── test_ratelimit.py  (202 lines)
│   │   ├── test_rds_wake.py  (203 lines)
│   │   ├── test_recommendation_audit_logging.py  (68 lines)
│   │   ├── test_recommendation_thresholds.py  (93 lines)
│   │   ├── test_recommendations.py  (110 lines)
│   │   ├── test_repositories.py  (227 lines)
│   │   ├── test_reset_caches_command.py  (34 lines)
│   │   ├── test_reviews.py  (140 lines)
│   │   ├── test_search.py  (181 lines)
│   │   ├── test_search_rabbis.py  (51 lines)
│   │   ├── test_search_repository.py  (151 lines)
│   │   ├── test_services.py  (304 lines)
│   │   ├── test_sort_repository.py  (404 lines)
│   │   ├── test_sorting.py  (143 lines)
│   │   ├── test_support_tickets.py  (458 lines)
│   │   ├── test_supporter_dashboard.py  (172 lines)
│   │   ├── test_template_contract.py  (379 lines)
│   │   ├── test_test_settings.py  (59 lines)
│   │   ├── test_ticket_queue.py  (252 lines)
│   │   ├── test_verification_helper.py  (42 lines)
│   │   ├── test_views.py  (11 lines)
│   │   ├── test_views_clamp.py  (42 lines)
│   │   ├── test_views_filter.py  (271 lines)
│   │   ├── test_views_listing.py  (281 lines)
│   │   ├── test_views_search.py  (177 lines)
│   │   ├── test_views_sort.py  (150 lines)
│   │   └── test_wake_db_command.py  (103 lines)
│   ├── __init__.py  (0 lines)
│   └── conftest.py  (126 lines)
├── .dockerignore  (17 lines)
├── .env.example  (72 lines)
├── .gitignore  (43 lines)
├── .python-version  (1 lines)
├── CLAUDE.md  (62 lines)
├── dev.sh  (239 lines)
├── Dockerfile  (41 lines)
├── live.sh  (158 lines)
├── manage.py  (23 lines)
├── pyproject.toml  (67 lines)
├── railway.json  (12 lines)
├── README.md  (144 lines)
└── uv.lock  (636 lines)
```

## 5. Reference: every file, with what kind of thing it is

One table per area: the file, what kind it is, how long, and what it is for. Then the
objects, functions and tables each module defines, with the kind of each name.

### 5.1 the repository root

| File | Kind | Lines | What it is |
|---|---|---|---|
| `.comtai/.gitignore` | file | 10 |  |
| `.comtai/tasks.json` | json | 754 |  |
| `.dockerignore` | file | 17 |  |
| `.env.example` | example | 72 |  |
| `.github/workflows/ci.yml` | yaml | 32 |  |
| `.gitignore` | file | 43 |  |
| `.python-version` | file | 1 |  |
| `CLAUDE.md` | markdown | 62 |  |
| `Dockerfile` | file | 41 |  |
| `README.md` | markdown | 144 |  |
| `dev.sh` | shell script | 239 |  |
| `dilbert/charity-list.md` | markdown | 1158 |  |
| `dilbert/filter.md` | markdown | 3195 |  |
| `dilbert/pr-17-search.md` | markdown | 1380 |  |
| `dilbert/pr-18-schema-and-writes.md` | markdown | 1368 |  |
| `dilbert/pr-19-charity-page.md` | markdown | 1175 |  |
| `dilbert/pr-20-defects.md` | markdown | 1023 |  |
| `dilbert/pr-21-url-state.md` | markdown | 797 |  |
| `dilbert/sort.md` | markdown | 2140 |  |
| `live.sh` | shell script | 158 |  |
| `manage.py` | python | 23 | Django's command-line utility for administrative tasks. |
| `prototypes/01-directory.html` | template | 217 | template |
| `prototypes/02-warm-community.html` | template | 194 | template |
| `prototypes/03-editorial.html` | template | 222 | template |
| `prototypes/04-app-shell.html` | template | 216 | template |
| `prototypes/05-bold-legible.html` | template | 185 | template |
| `prototypes/06-amazon-register.html` | template | 461 | template |
| `prototypes/07-amazon-charity.html` | template | 320 | template |
| `prototypes/08-listing-sticky.html` | template | 790 | template |
| `prototypes/09-sand-sapphire.html` | template | 840 | template |
| `prototypes/10-signal.html` | template | 836 | template |
| `prototypes/11-midnight.html` | template | 842 | template |
| `prototypes/12-ink-masthead.html` | template | 1029 | template |
| `prototypes/13-split-masthead.html` | template | 1016 | template |
| `prototypes/14-quiet-bar.html` | template | 867 | template |
| `prototypes/15-quiet-bar-name.html` | template | 909 | template |
| `prototypes/16-charity-page.html` | template | 645 | template |
| `prototypes/17-charity-split.html` | template | 727 | template |
| `prototypes/CHOSEN.md` | markdown | 132 |  |
| `prototypes/index.html` | template | 167 | template |
| `prototypes/site/add-role.html` | template | 71 | template |
| `prototypes/site/approvals-queue.html` | template | 125 | template |
| `prototypes/site/become-member.html` | template | 64 | template |
| `prototypes/site/charity-add-sent.html` | template | 38 | template |
| `prototypes/site/charity-add.html` | template | 73 | template |
| `prototypes/site/charity-detail-owner.html` | template | 166 | template |
| `prototypes/site/charity-detail-visitor.html` | template | 125 | template |
| `prototypes/site/charity-detail.html` | template | 164 | template |
| `prototypes/site/charity-edit-sent.html` | template | 58 | template |
| `prototypes/site/charity-edit.html` | template | 86 | template |
| `prototypes/site/charity-listing.html` | template | 424 | template |
| `prototypes/site/chatbot-open.html` | template | 60 | template |
| `prototypes/site/choose-dashboard.html` | template | 61 | template |
| `prototypes/site/dashboard-admin.html` | template | 84 | template |
| `prototypes/site/dashboard-member.html` | template | 104 | template |
| `prototypes/site/dashboard-owner-charity.html` | template | 115 | template |
| `prototypes/site/dashboard-owner.html` | template | 146 | template |
| `prototypes/site/dashboard-rabbi.html` | template | 96 | template |
| `prototypes/site/dashboard-supporter.html` | template | 92 | template |
| `prototypes/site/error-403.html` | template | 38 | template |
| `prototypes/site/error-404.html` | template | 38 | template |
| `prototypes/site/error-500.html` | template | 38 | template |
| `prototypes/site/error-503.html` | template | 49 | template |
| `prototypes/site/haskama-form.html` | template | 74 | template |
| `prototypes/site/index.html` | template | 122 | template |
| `prototypes/site/login.html` | template | 55 | template |
| `prototypes/site/owner-application.html` | template | 80 | template |
| `prototypes/site/owner-signup.html` | template | 72 | template |
| `prototypes/site/password-reset-confirm.html` | template | 55 | template |
| `prototypes/site/password-reset-done.html` | template | 41 | template |
| `prototypes/site/password-reset-invalid.html` | template | 40 | template |
| `prototypes/site/password-reset.html` | template | 45 | template |
| `prototypes/site/pending.html` | template | 57 | template |
| `prototypes/site/rabbi-application.html` | template | 74 | template |
| `prototypes/site/rabbi-signup.html` | template | 72 | template |
| `prototypes/site/signup-choice.html` | template | 62 | template |
| `prototypes/site/signup-member.html` | template | 73 | template |
| `prototypes/site/signup-verify.html` | template | 48 | template |
| `prototypes/site/site.css` | stylesheet | 1555 |  |
| `prototypes/site/site.js` | javascript | 135 |  |
| `prototypes/site/support-help.html` | template | 70 | template |
| `prototypes/site/support-report.html` | template | 72 | template |
| `prototypes/site/support-sent.html` | template | 57 | template |
| `prototypes/site/supporter-logs.html` | template | 73 | template |
| `prototypes/site/ticket-queue.html` | template | 113 | template |
| `prototypes/site/tools-donations.html` | template | 108 | template |
| `prototypes/site/tools-edit.html` | template | 89 | template |
| `prototypes/site/tools-income.html` | template | 97 | template |
| `prototypes/site/tools-index.html` | template | 75 | template |
| `prototypes/site/tools-maaser.html` | template | 108 | template |
| `prototypes/site2/add-role.html` | template | 69 | template |
| `prototypes/site2/approvals-queue.html` | template | 164 | template |
| `prototypes/site2/become-member.html` | template | 64 | template |
| `prototypes/site2/charity-add-sent.html` | template | 40 | template |
| `prototypes/site2/charity-add.html` | template | 73 | template |
| `prototypes/site2/charity-detail-owner.html` | template | 166 | template |
| `prototypes/site2/charity-detail-visitor.html` | template | 125 | template |
| `prototypes/site2/charity-detail.html` | template | 164 | template |
| `prototypes/site2/charity-edit-sent.html` | template | 60 | template |
| `prototypes/site2/charity-edit.html` | template | 86 | template |
| `prototypes/site2/charity-listing.html` | template | 420 | template |
| `prototypes/site2/chatbot-open.html` | template | 60 | template |
| `prototypes/site2/choose-dashboard.html` | template | 61 | template |
| `prototypes/site2/dashboard-admin.html` | template | 75 | template |
| `prototypes/site2/dashboard-member.html` | template | 176 | template |
| `prototypes/site2/dashboard-owner-charity.html` | template | 134 | template |
| `prototypes/site2/dashboard-owner.html` | template | 177 | template |
| `prototypes/site2/dashboard-rabbi.html` | template | 116 | template |
| `prototypes/site2/dashboard-supporter.html` | template | 115 | template |
| `prototypes/site2/error-403.html` | template | 41 | template |
| `prototypes/site2/error-404.html` | template | 41 | template |
| `prototypes/site2/error-500.html` | template | 41 | template |
| `prototypes/site2/error-503.html` | template | 52 | template |
| `prototypes/site2/haskama-form.html` | template | 74 | template |
| `prototypes/site2/index.html` | template | 134 | template |
| `prototypes/site2/login.html` | template | 55 | template |
| `prototypes/site2/owner-application.html` | template | 80 | template |
| `prototypes/site2/owner-signup.html` | template | 72 | template |
| `prototypes/site2/password-reset-confirm.html` | template | 55 | template |
| `prototypes/site2/password-reset-done.html` | template | 41 | template |
| `prototypes/site2/password-reset-invalid.html` | template | 40 | template |
| `prototypes/site2/password-reset.html` | template | 45 | template |
| `prototypes/site2/pending.html` | template | 57 | template |
| `prototypes/site2/rabbi-application.html` | template | 74 | template |
| `prototypes/site2/rabbi-signup.html` | template | 72 | template |
| `prototypes/site2/signup-choice.html` | template | 47 | template |
| `prototypes/site2/signup-member.html` | template | 73 | template |
| `prototypes/site2/signup-verify.html` | template | 48 | template |
| `prototypes/site2/site.css` | stylesheet | 2039 |  |
| `prototypes/site2/site.js` | javascript | 135 |  |
| `prototypes/site2/support-help.html` | template | 69 | template |
| `prototypes/site2/support-report.html` | template | 71 | template |
| `prototypes/site2/support-sent.html` | template | 59 | template |
| `prototypes/site2/supporter-logs.html` | template | 69 | template |
| `prototypes/site2/ticket-queue.html` | template | 116 | template |
| `prototypes/site2/tools-donations.html` | template | 107 | template |
| `prototypes/site2/tools-edit.html` | template | 88 | template |
| `prototypes/site2/tools-income.html` | template | 96 | template |
| `prototypes/site2/tools-index.html` | template | 75 | template |
| `prototypes/site2/tools-maaser.html` | template | 116 | template |
| `prototypes/site3/add-role.html` | template | 26 | template |
| `prototypes/site3/approvals-queue.html` | template | 37 | template |
| `prototypes/site3/become-member.html` | template | 23 | template |
| `prototypes/site3/charity-add-sent.html` | template | 23 | template |
| `prototypes/site3/charity-add.html` | template | 41 | template |
| `prototypes/site3/charity-detail-owner.html` | template | 72 | template |
| `prototypes/site3/charity-detail-visitor.html` | template | 59 | template |
| `prototypes/site3/charity-detail.html` | template | 72 | template |
| `prototypes/site3/charity-edit-sent.html` | template | 23 | template |
| `prototypes/site3/charity-edit.html` | template | 39 | template |
| `prototypes/site3/charity-listing.html` | template | 88 | template |
| `prototypes/site3/chatbot-open.html` | template | 21 | template |
| `prototypes/site3/choose-dashboard.html` | template | 26 | template |
| `prototypes/site3/dashboard-admin.html` | template | 26 | template |
| `prototypes/site3/dashboard-member.html` | template | 34 | template |
| `prototypes/site3/dashboard-owner-charity.html` | template | 34 | template |
| `prototypes/site3/dashboard-owner.html` | template | 44 | template |
| `prototypes/site3/dashboard-rabbi.html` | template | 36 | template |
| `prototypes/site3/dashboard-supporter.html` | template | 45 | template |
| `prototypes/site3/error-403.html` | template | 23 | template |
| `prototypes/site3/error-404.html` | template | 23 | template |
| `prototypes/site3/error-500.html` | template | 23 | template |
| `prototypes/site3/error-503.html` | template | 23 | template |
| `prototypes/site3/haskama-form.html` | template | 34 | template |
| `prototypes/site3/index.html` | template | 22 | template |
| `prototypes/site3/login.html` | template | 30 | template |
| `prototypes/site3/owner-application.html` | template | 32 | template |
| `prototypes/site3/owner-signup.html` | template | 39 | template |
| `prototypes/site3/password-reset-confirm.html` | template | 26 | template |
| `prototypes/site3/password-reset-done.html` | template | 23 | template |
| `prototypes/site3/password-reset-invalid.html` | template | 22 | template |
| `prototypes/site3/password-reset.html` | template | 27 | template |
| `prototypes/site3/pending.html` | template | 22 | template |
| `prototypes/site3/rabbi-application.html` | template | 30 | template |
| `prototypes/site3/rabbi-signup.html` | template | 39 | template |
| `prototypes/site3/signup-choice.html` | template | 27 | template |
| `prototypes/site3/signup-member.html` | template | 39 | template |
| `prototypes/site3/signup-verify.html` | template | 27 | template |
| `prototypes/site3/site.css` | stylesheet | 744 |  |
| `prototypes/site3/site.js` | javascript | 153 |  |
| `prototypes/site3/support-help.html` | template | 26 | template |
| `prototypes/site3/support-report.html` | template | 30 | template |
| `prototypes/site3/support-sent.html` | template | 23 | template |
| `prototypes/site3/supporter-logs.html` | template | 25 | template |
| `prototypes/site3/ticket-queue.html` | template | 54 | template |
| `prototypes/site3/tools-donations.html` | template | 38 | template |
| `prototypes/site3/tools-edit.html` | template | 30 | template |
| `prototypes/site3/tools-income.html` | template | 34 | template |
| `prototypes/site3/tools-index.html` | template | 25 | template |
| `prototypes/site3/tools-maaser.html` | template | 44 | template |
| `pyproject.toml` | config | 67 |  |
| `railway.json` | json | 12 |  |
| `uv.lock` | lockfile | 636 |  |

**`manage.py`**

| Function | Takes | Returns |
|---|---|---|
| `main` | — | — |

### 5.2 accounts — people and login

| File | Kind | Lines | What it is |
|---|---|---|---|
| `apps/accounts/__init__.py` | python (package marker) | 1 | Users, role assignments and charity ownership; signup, login, password reset. |
| `apps/accounts/admin.py` | python | 35 | Django admin registration for this app's tables. |
| `apps/accounts/apps.py` | python | 19 | Django's app configuration for this app. |
| `apps/accounts/backends.py` | python | 45 | Login that ignores username case (D-032, D-YOSEF-accounts-login). |
| `apps/accounts/context_processors.py` | python | 59 | Nav tabs that depend on the logged-in user's roles (D-YOSEF-stacked-roles). |
| `apps/accounts/forms.py` | python | 13 | The rabbi application, filled in after signup (D-YOSEF-rabbi-signup). |
| `apps/accounts/login.py` | python | 182 | Logging in, with the 5-tries lockout (§6.2.1.8, D-YOSEF-accounts-login). |
| `apps/accounts/management/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/accounts/management/commands/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/accounts/migrations/0001_initial.py` | python | 62 | migration: one schema change; never edited after it is merged (D-007). |
| `apps/accounts/migrations/0002_initial.py` | python | 55 | migration: one schema change; never edited after it is merged (D-007). |
| `apps/accounts/migrations/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/accounts/models.py` | python | 77 | Tables owned by accounts (design doc §5.2.1-5.2.4). |
| `apps/accounts/password_reset.py` | python | 87 | Password reset by email (SRS FR 14-16, §6.1 accounts' public interface). |
| `apps/accounts/ratelimit.py` | python | 46 | Per-client rate limiting with a token bucket (D-YOSEF-accounts-login). |
| `apps/accounts/repositories.py` | python | 202 | Data access for USER, ROLE_ASSIGNMENT, RABBI_PROFILE and CHARITY_OWNER (§5.2.1-5.2.4). |
| `apps/accounts/routing.py` | python | 69 | Where each role's dashboard lives, and which one a stack of roles lands on (#84). |
| `apps/accounts/services/__init__.py` | python (package marker) | 84 | The accounts services, split by what they answer (D-101). |
| `apps/accounts/services/_repository.py` | python | 9 | The repository the accounts services share. |
| `apps/accounts/services/identities.py` | python | 50 | The accounts services — identities. |
| `apps/accounts/services/landing.py` | python | 24 | The accounts services — landing. |
| `apps/accounts/services/notify.py` | python | 26 | The accounts services — notify. |
| `apps/accounts/services/roles.py` | python | 203 | The accounts services — roles. |
| `apps/accounts/services/signup.py` | python | 82 | The accounts services — signup. |
| `apps/accounts/signup.py` | python | 342 | Member signup with an emailed 6-digit code (§6.2.2, D-YOSEF-member-signup). |
| `apps/accounts/tasks.py` | python | 41 | Emails accounts sends, through Celery (§4.14). |
| `apps/accounts/templates/accounts/_also_roles.html` | template | 14 | template |
| `apps/accounts/templates/accounts/_owner_charity_results.html` | template | 16 | template |
| `apps/accounts/templates/accounts/_password_input.html` | template | 12 | A password box with an eye button that shows or hides what was typed. Without JavaScript the button stays hidden and the box stays a password box. Use |
| `apps/accounts/templates/accounts/add_member.html` | template | 19 | page: Become a member · MaaserMart |
| `apps/accounts/templates/accounts/choose_application.html` | template | 42 | page: Add a role · MaaserMart |
| `apps/accounts/templates/accounts/choose_dashboard.html` | template | 15 | page: Choose a dashboard · MaaserMart |
| `apps/accounts/templates/accounts/login.html` | template | 26 | page: Log in · MaaserMart |
| `apps/accounts/templates/accounts/owner_application.html` | template | 23 | page: Claim your charity · MaaserMart |
| `apps/accounts/templates/accounts/owner_signup.html` | template | 40 | page: Sign up as a charity owner · MaaserMart |
| `apps/accounts/templates/accounts/password_reset.html` | template | 20 | page: Reset your password · MaaserMart |
| `apps/accounts/templates/accounts/password_reset_confirm.html` | template | 32 | page: Choose a new password · MaaserMart |
| `apps/accounts/templates/accounts/password_reset_done.html` | template | 14 | page: Check your email · MaaserMart |
| `apps/accounts/templates/accounts/pending.html` | template | 17 | page: Your application · MaaserMart |
| `apps/accounts/templates/accounts/rabbi_application.html` | template | 31 | page: Rabbi application · MaaserMart |
| `apps/accounts/templates/accounts/rabbi_signup.html` | template | 40 | page: Sign up as a rabbi · MaaserMart |
| `apps/accounts/templates/accounts/signup.html` | template | 41 | page: Sign up · MaaserMart |
| `apps/accounts/templates/accounts/signup_choice.html` | template | 35 | page: Sign up · MaaserMart |
| `apps/accounts/templates/accounts/signup_verify.html` | template | 26 | page: Enter your code · MaaserMart |
| `apps/accounts/urls.py` | python | 29 |  |
| `apps/accounts/views/__init__.py` | python (package marker) | 75 | package marker. |
| `apps/accounts/views/apply.py` | python | 184 | The accounts pages — apply. |
| `apps/accounts/views/auth.py` | python | 57 | The accounts pages — auth. |
| `apps/accounts/views/password.py` | python | 62 | The accounts pages — password. |
| `apps/accounts/views/signup_pages.py` | python | 189 | The accounts pages — signup pages. |

**`apps/accounts/admin.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `CharityOwnerAdmin` | admin |  |

**`apps/accounts/apps.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `AccountsConfig` | class |  |

**`apps/accounts/backends.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `CaseInsensitiveModelBackend` | class |  |

| Function | Takes | Returns |
|---|---|---|
| `find_user` | username | — |

**`apps/accounts/context_processors.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `AccountTab` | dataclass | `label: str`, `url: str` |

| Function | Takes | Returns |
|---|---|---|
| `account_tabs` | request | dict |

**`apps/accounts/forms.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `RabbiApplicationForm` | form |  |

**`apps/accounts/login.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `LoginResult` | enum |  |

| Function | Takes | Returns |
|---|---|---|
| `is_locked_out` | username | — |
| `attempt_login` | request, username, password | — |
| `safe_next_url` | request | — |
| `redirect_after_login` | request, user | — |
| `dashboard_for` | user | — |
| `regular_dashboard_for` | user | — |

| Name | Kind |
|---|---|
| `RATE_CAPACITY` | int |
| `RATE_REFILL_SECONDS` | int |
| `MAX_FAILURES` | int |
| `LOCKOUT_SECONDS` | int |
| `FAILURE_WINDOW_SECONDS` | int |
| `DASHBOARD_URL_NAMES` | expression |
| `CHOOSER_URL_NAME` | expression |

**`apps/accounts/migrations/0001_initial.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Migration` | class |  |

**`apps/accounts/migrations/0002_initial.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Migration` | class |  |

**`apps/accounts/models.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `User` | model |  |
| `RoleAssignment` | model |  |
| `RabbiProfile` | model |  |
| `CharityOwner` | model |  |

**`apps/accounts/password_reset.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `ResetOutcome` | enum |  |
| `PasswordError` | class |  |

| Function | Takes | Returns |
|---|---|---|
| `request_reset` | request, email | ResetOutcome |
| `user_from_token` | uidb64, token | — |
| `set_password` | user, password, confirm | None |

| Name | Kind |
|---|---|
| `RESET_CAPACITY` | int |
| `RESET_REFILL_SECONDS` | int |

**`apps/accounts/ratelimit.py`**

| Function | Takes | Returns |
|---|---|---|
| `take_token` | key, capacity, refill_seconds | — |

**`apps/accounts/repositories.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `RabbiIdentity` | dataclass | `user_id: int`, `display_name: str`, `title: str | None` |
| `AccountRepository` | protocol |  |
| `DjangoAccountRepository` | class |  |

**`apps/accounts/routing.py`**

| Function | Takes | Returns |
|---|---|---|
| `url_or_home` | name | str |
| `dashboard_url` | role | str |
| `dashboard_for_roles` | roles | str |
| `regular_dashboard_for_roles` | roles | str |

| Name | Kind |
|---|---|
| `DASHBOARD_URL_NAMES` | dict |
| `CHOOSER_URL_NAME` | str |
| `HOME_URL_NAME` | str |
| `MEMBER_ROLE` | str |

**`apps/accounts/services/identities.py`**

| Function | Takes | Returns |
|---|---|---|
| `search_rabbis` | term | tuple[RabbiIdentity, ...] |
| `rabbi_identities` | user_ids | dict[int, RabbiIdentity] |
| `emails` | user_ids | dict[int, str] |
| `usernames` | user_ids | dict[int, str] |
| `save_rabbi_profile` | user_id, display_name, title | — |

**`apps/accounts/services/landing.py`**

| Function | Takes | Returns |
|---|---|---|
| `dashboard_for` | user | — |
| `regular_dashboard_for` | user | — |

**`apps/accounts/services/notify.py`**

| Function | Takes | Returns |
|---|---|---|
| `notify_user` | user_id, subject, message | — |

**`apps/accounts/services/roles.py`**

| Function | Takes | Returns |
|---|---|---|
| `find_role` | user | — |
| `is_rabbi` | user_id | bool |
| `is_member` | user_id | bool |
| `is_technical_supporter` | user_id | bool |
| `is_charity_owner` | user_id | bool |
| `grant_role` | user_id, role | — |
| `grant_member_role` | user_id | — |
| `add_charity_owner` | user_id, charity_id | — |
| `sync_charity_owner_role` | user_id | — |
| `owned_charity_ids` | user_id | list[int] |
| `role_tabs` | user, roles | — |
| `can_use_chatbot` | user, roles | bool |
| `applicable_roles` | user, roles, pending_applications | — |

| Name | Kind |
|---|---|
| `ADMIN` | str |
| `MEMBER` | expression |
| `RABBI` | expression |
| `CHARITY_OWNER` | expression |
| `_ROLE_ORDER` | list |
| `ROLE_TAB_LABELS` | dict |
| `CHATBOT_ROLES` | frozenset |

**`apps/accounts/services/signup.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `SignupOutcome` | enum |  |

| Function | Takes | Returns |
|---|---|---|
| `create_account` | username, email, password_hash | — |
| `create_signup_account` | username, email, password_hash, roles | — |
| `submit_member_signup` | username, email, password_hash | — |
| `enqueue_signup_code` | email, code | — |

**`apps/accounts/signup.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `SignupResult` | enum |  |
| `SignupForm` | form |  |

| Function | Takes | Returns |
|---|---|---|
| `email_taken` | email | — |
| `mailbox` | email | — |
| `start_signup` | request, form, next_url, applying_for | — |
| `pending_signup` | request | — |
| `resend_code` | request | — |
| `verify_signup` | request, code | — |
| `pending_applications` | request | — |
| `next_application` | request | — |
| `finish_application` | request | — |
| `signup_batch` | request | — |
| `tries_left` | request | — |
| `masked_email` | email | — |

| Name | Kind |
|---|---|
| `SESSION_KEY` | str |
| `APPLICATIONS_KEY` | str |
| `BATCH_KEY` | str |
| `APPLICATION_ORDER` | tuple |
| `MEMBER_ROLE` | str |
| `SIGNUP_CAPACITY` | int |
| `SIGNUP_REFILL_SECONDS` | int |
| `EMAIL_CAPACITY` | int |
| `EMAIL_REFILL_SECONDS` | int |
| `VERIFY_CAPACITY` | int |
| `VERIFY_REFILL_SECONDS` | int |
| `BACKEND` | str |

**`apps/accounts/tasks.py`**

| Function | Takes | Returns |
|---|---|---|
| `send_signup_code` | email, code | — |
| `send_password_reset` | email, url | — |
| `send_notice` | user_id, subject, message | — |

| Name | Kind |
|---|---|
| `_EMAIL_RETRY` | dict |

**`apps/accounts/views/apply.py`**

| Function | Takes | Returns |
|---|---|---|
| `rabbi_application_view` | request | — |
| `owner_application_view` | request | — |
| `apply_view` | request | — |
| `pending_view` | request | — |

| Name | Kind |
|---|---|
| `CLAIM_ERRORS` | dict |

**`apps/accounts/views/auth.py`**

| Function | Takes | Returns |
|---|---|---|
| `role_label` | role | — |
| `login_view` | request | — |
| `logout_view` | request | — |
| `choose_dashboard_view` | request | — |

| Name | Kind |
|---|---|
| `MESSAGES` | dict |

**`apps/accounts/views/password.py`**

| Function | Takes | Returns |
|---|---|---|
| `password_reset_view` | request | — |
| `password_reset_confirm_view` | request, uidb64, token | — |
| `password_reset_done_view` | request | — |

**`apps/accounts/views/signup_pages.py`**

| Function | Takes | Returns |
|---|---|---|
| `signup_choice_view` | request | — |
| `signup_view` | request | — |
| `rabbi_signup_view` | request | — |
| `owner_signup_view` | request | — |
| `signup_verify_view` | request | — |

| Name | Kind |
|---|---|
| `SIGNUP_MESSAGES` | dict |
| `SIGNUP_PAGES` | dict |
| `APPLICATION_PAGES` | dict |
| `APPLIED_ROLES` | dict |
| `PAGE_ROLES` | dict |
| `APPLIED_ROLES_INVERSE` | dict |
| `APPLICATION_URL_NAMES` | dict |

### 5.3 charities — the directory

| File | Kind | Lines | What it is |
|---|---|---|---|
| `apps/charities/__init__.py` | python (package marker) | 1 | Charities, locations, domains, links, reviews and haskamas; public read queries. |
| `apps/charities/admin.py` | python | 92 | Django admin registration for this app's tables. |
| `apps/charities/apps.py` | python | 34 | Django's app configuration for this app. |
| `apps/charities/contracts.py` | python | 227 | Read models for the charity listing. |
| `apps/charities/filters.py` | python | 408 | The listing's filter groups, as §6.2.4 defines them (D-045). |
| `apps/charities/forms.py` | python | 84 | Forms for the charity page. |
| `apps/charities/management/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/charities/management/commands/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/charities/management/commands/log_listing_order.py` | python | 44 | Log the default charity listing order, for the audit trail (SRS 3.4.2). |
| `apps/charities/migrations/0001_initial.py` | python | 134 | migration: one schema change; never edited after it is merged (D-007). |
| `apps/charities/migrations/0002_charity_charity_name_idx_charity_charity_created_idx_and_more.py` | python | 27 | migration: one schema change; never edited after it is merged (D-007). |
| `apps/charities/migrations/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/charities/models.py` | python | 162 | Tables owned by charities (design doc §5.2.9-5.2.16). |
| `apps/charities/repositories.py` | python | 624 | Data access for the charity listing. |
| `apps/charities/search.py` | python | 211 | The listing's search, as §6.2.6 defines it (D-054). |
| `apps/charities/services/__init__.py` | python (package marker) | 119 | Public interface of the charities app, one module per concern (#77). |
| `apps/charities/services/addition.py` | python | 73 | Adding a charity and spotting one that is already there (§6.2.14). |
| `apps/charities/services/edits.py` | python | 62 | Editing a charity, one approved field at a time (§6.2.15). |
| `apps/charities/services/haskama.py` | python | 103 | A rabbi's haskama on a charity (§6.2.9). |
| `apps/charities/services/listing.py` | python | 135 | The listing: one page of charities, narrowed, searched and ordered (§6.2.4-§6.2.6). |
| `apps/charities/services/lookups.py` | python | 303 | The small reads other apps need, without their own query (D-006, D-072). |
| `apps/charities/services/page.py` | python | 46 | The charity page and its reviews (§6.2.7). |
| `apps/charities/services/sidebar.py` | python | 43 | The filter sidebar: the groups and their option lists (D-045). |
| `apps/charities/services/stats.py` | python | 62 | A charity's engagement and feedback for its owner's dashboard (§6.2.12, FR 10). |
| `apps/charities/services/writes.py` | python | 131 | Charity writes: creating a value shape and recording every save (D-039, D-052). |
| `apps/charities/sorting.py` | python | 188 | The listing's sort orders, as §6.2.5 defines them (D-048). |
| `apps/charities/state.py` | python | 159 | The listing's whole URL state, in one value (audit S1, S7; D-068). |
| `apps/charities/templates/charities/_request_field.html` | template | 11 | template |
| `apps/charities/templates/charities/add.html` | template | 41 | page: Add a charity · MaaserMart |
| `apps/charities/templates/charities/add_done.html` | template | 9 | page: Request sent · MaaserMart |
| `apps/charities/templates/charities/detail.html` | template | 172 | page: {{ charity.name }} &middot; MaaserMart |
| `apps/charities/templates/charities/edit.html` | template | 16 | page: Edit {{ charity_name }} · MaaserMart |
| `apps/charities/templates/charities/edit_sent.html` | template | 9 | page: Changes sent · MaaserMart |
| `apps/charities/templates/charities/filters.html` | template | 81 | The listing's filter sidebar (§6.2.4, D-045). Amazon-style: groups on the left, results on the right. Everything is a plain GET form, so filters live  |
| `apps/charities/templates/charities/listing.html` | template | 175 | page: Charities &middot; MaaserMart |
| `apps/charities/templates/charities/search.html` | template | 45 | The listing's search bar (§6.2.6, D-054). A plain GET form, like the sort and filter controls, so the term lives in the URL and the browser's Back but |
| `apps/charities/templates/charities/sort.html` | template | 43 | The listing's sort control (§6.2.5, D-048): one dropdown and two direction buttons, all in a plain GET form, so the order lives in the URL like the re |
| `apps/charities/templates/charities/state.html` | template | 15 | Every parameter that describes the current result set — the search, the filters and the order — as hidden inputs, so a form that changes one of them c |
| `apps/charities/templatetags/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/charities/templatetags/charity_images.py` | python | 26 | The one place that turns a stored `Charity.image` into a safe `src` (audit B8). |
| `apps/charities/urls.py` | python | 21 | URL table for the charities app. |
| `apps/charities/views.py` | python | 329 | Page logic for the charities app. |

**`apps/charities/admin.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `CharityAdminUnappliedFieldError` | class |  |
| `CharityAdmin` | admin |  |
| `LinkAdmin` | admin |  |

**`apps/charities/apps.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `CharitiesConfig` | class |  |

**`apps/charities/contracts.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `DomainTag` | dataclass | `name: str` |
| `LocationTag` | dataclass | `name: str`, `region: str`, `country: str` |
| `ReviewSummary` | dataclass | `count: int`, `average: float | None` |
| `ActivitySummary` | dataclass | `events: int`, `approving_haskamas: int`, `last_changed: datetime` |
| `CharityCard` | dataclass | `id: int`, `name: str`, `tagline: str`, `image: str`, `domains: tuple[DomainTag, ...]`, `locations: tuple[LocationTag, ...]`, `reviews: ReviewSummary`, `activity: ActivitySummary` |
| `DomainOption` | dataclass | `id: int`, `name: str` |
| `LocationOption` | dataclass | `id: int`, `name: str`, `region: str`, `country: str` |
| `RabbiOption` | dataclass | `id: int`, `display_name: str`, `title: str | None` |
| `CharityLink` | dataclass | `id: int`, `kind: str`, `label: str`, `url: str` |
| `ReviewEntry` | dataclass | `author: str`, `rating: int`, `body: str`, `created: datetime` |
| `HaskamaEntry` | dataclass | `rabbi: str`, `approving: bool`, `importance: int | None`, `body: str`, `created: datetime`, `updated: datetime` |
| `CharityPage` | dataclass | `id: int`, `name: str`, `tagline: str | None`, `description: str | None`, `image: str | None`, `domains: tuple[DomainTag, ...]`, `locations: tuple[LocationTag, ...]`, `links: tuple[CharityLink, ...]`, `reviews: tuple[ReviewEntry, ...]`, `review_summary: ReviewSummary`, `haskamas: tuple[HaskamaEntry, ...]`, `approving_haskamas: int`, `disapproving_haskamas: int`, `activity: ActivitySummary`, `is_visible: bool` |
| `LinkStat` | dataclass | `id: int`, `label: str`, `url: str`, `clicks: int` |
| `CharityStats` | dataclass | `id: int`, `name: str`, `is_visible: bool`, `views: int`, `link_clicks: int`, `links: tuple[LinkStat, ...]`, `review_summary: ReviewSummary`, `reviews: tuple[ReviewEntry, ...]`, `approving_haskamas: int`, `disapproving_haskamas: int`, `haskamas: tuple[HaskamaEntry, ...]`, `last_changed: datetime` |
| `OwnHaskama` | dataclass | `charity_id: int`, `charity_name: str`, `verdict: str`, `importance: int | None`, `body: str`, `created: datetime`, `updated: datetime` |

**`apps/charities/filters.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Group` | dataclass | `parameter: str`, `attribute: str`, `repeatable: bool` |
| `CharityFilters` | dataclass | `domains: tuple[int, ...]`, `locations: tuple[int, ...]`, `haskama_rabbis: tuple[int, ...]`, `min_rating: int | None`, `min_reviews: int | None`, `min_approving_haskamas: int | None`, `max_disapproving_haskamas: int | None` |
| `FilterForm` | dataclass | `filters: CharityFilters`, `groups: tuple[FilterGroup, ...]`, `dropped_note: str` |
| `FilterOption` | dataclass | `id: int`, `label: str` |
| `FilterGroup` | dataclass | `parameter: str`, `legend: str`, `kind: str`, `options: tuple[FilterOption, ...]`, `selected: tuple[int, ...]`, `value: int | None`, `is_set: bool`, `label: str`, `min: int | None`, `max: int | None`, `empty_note: str`, `none_note: str`, `adjusted_note: str` |

| Function | Takes | Returns |
|---|---|---|
| `query_pairs` | filters | tuple[tuple[str, object], ...] |
| `from_query` | query | CharityFilters |
| `keep_known_ids` | filters, options | CharityFilters |
| `unknown_ids` | filters, options | dict[str, tuple[int, ...]] |
| `dropped_note` | unknown | str |
| `clamp_number` | parameter, value | int | None |
| `requested_numbers` | query | dict[str, int | None] |
| `sidebar_groups` | filters, options, requested | tuple[FilterGroup, ...] |

| Name | Kind |
|---|---|
| `GROUPS` | tuple |
| `OPTION_SOURCES` | dict |
| `CLAMPS` | dict |
| `LEGENDS` | dict |
| `NUMBER_LABELS` | dict |
| `NONE_NOTES` | dict |
| `EMPTY_NOTES` | dict |

**`apps/charities/forms.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `ReviewForm` | form |  |
| `CharityDetailsForm` | form |  |
| `CharityEditForm` | form |  |
| `CharityRequestForm` | form |  |

| Function | Takes | Returns |
|---|---|---|
| `one_line` | value | — |

| Name | Kind |
|---|---|
| `REVIEW_BODY_MAX_LENGTH` | int |
| `DESCRIPTION_MAX_LENGTH` | int |

**`apps/charities/management/commands/log_listing_order.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Command` | command |  |

**`apps/charities/migrations/0001_initial.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Migration` | class |  |

**`apps/charities/migrations/0002_charity_charity_name_idx_charity_charity_created_idx_and_more.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Migration` | class |  |

**`apps/charities/models.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Location` | model |  |
| `Domain` | model |  |
| `Charity` | model |  |
| `CharityDomain` | model |  |
| `CharityLocation` | model |  |
| `Link` | model |  |
| `Review` | model |  |
| `Haskama` | model |  |

**`apps/charities/repositories.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `OrderKey` | dataclass | `column: str`, `tiebreak: tuple[str, ...]`, `nulls_last: bool` |
| `CharityLister` | protocol |  |
| `CharityReader` | protocol |  |
| `CharityRepository` | protocol |  |
| `DjangoCharityRepository` | class |  |
| `FilterOptionsRepository` | protocol |  |
| `DjangoFilterOptionsRepository` | class |  |

| Name | Kind |
|---|---|
| `LINK_LABELS` | dict |

**`apps/charities/search.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Option` | dataclass | `parameter: str`, `attribute: str`, `label: str`, `note: str` |
| `Search` | dataclass | `term: str`, `whole_words: bool`, `tagline: bool` |
| `SearchOption` | dataclass | `parameter: str`, `label: str`, `note: str`, `checked: bool` |
| `SearchForm` | dataclass | `term: str`, `options: tuple[SearchOption, ...]`, `is_advanced: bool`, `parameter: str`, `label: str`, `placeholder: str`, `submit_label: str`, `advanced_label: str` |

| Function | Takes | Returns |
|---|---|---|
| `from_query` | query | Search |
| `query_pairs` | search | tuple[tuple[str, str], ...] |
| `search_form` | search | SearchForm |

| Name | Kind |
|---|---|
| `TERM_PARAMETER` | str |
| `MAX_TERM_LENGTH` | int |
| `OPTIONS` | tuple |

**`apps/charities/services/addition.py`**

| Function | Takes | Returns |
|---|---|---|
| `create_charity` | name, tagline, description, links | int |
| `find_similar_charities` | name, urls | tuple[CharityChoice, ...] |

| Name | Kind |
|---|---|
| `LINK_KINDS` | tuple |
| `SIMILAR_LIMIT` | int |

**`apps/charities/services/edits.py`**

| Function | Takes | Returns |
|---|---|---|
| `can_edit` | user, charity_id | bool |
| `edit_values` | charity_id | dict[str, str] | None |
| `apply_charity_edit` | charity_id, field, new_value, by_user_id | None |

| Name | Kind |
|---|---|
| `EDIT_FIELDS` | tuple |

**`apps/charities/services/haskama.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `HaskamaOutcome` | enum |  |

| Function | Takes | Returns |
|---|---|---|
| `get_haskama` | user_id, charity_id | OwnHaskama | None |
| `list_own_haskamas` | user_id | tuple[OwnHaskama, ...] |
| `get_charity_name` | charity_id | str | None |
| `get_published_charity_name` | charity_id | str | None |
| `save_haskama` | user_id, charity_id, verdict, importance, body | HaskamaOutcome |

| Name | Kind |
|---|---|
| `HASKAMA_VERDICTS` | tuple |
| `HASKAMA_IMPORTANCE_RANGE` | tuple |

**`apps/charities/services/listing.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Page` | dataclass | `items: tuple[CharityCard, ...]`, `total: int`, `state: PageState` |

| Function | Takes | Returns |
|---|---|---|
| `list_charities` | repository, state | Page |

**`apps/charities/services/lookups.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `CharityChoice` | dataclass | `id: int`, `name: str` |
| `CharityExcerpt` | dataclass | `id: int`, `name: str`, `excerpt: str` |
| `RecommendationCharity` | dataclass | `id: int`, `name: str`, `tagline: str | None`, `is_visible: bool`, `domain_ids: frozenset[int]`, `location_ids: frozenset[int]` |
| `HistoryLink` | dataclass | `label: str`, `url: str` |

| Function | Takes | Returns |
|---|---|---|
| `find_charities_by_name` | term, limit | tuple[CharityChoice, ...] |
| `get_charity_choice` | charity_id | CharityChoice | None |
| `search_charities_by_text` | term, limit | tuple[CharityExcerpt, ...] |
| `get_charity_choices` | charity_ids | dict[int, CharityChoice] |
| `search_charities` | term | tuple[CharityCard, ...] |
| `get_charity` | charity_id, repository | CharityPage | None |
| `domain_names` | options_repository | tuple[str, ...] |
| `recommendation_charities` | history_ids | tuple[RecommendationCharity, ...] |
| `charity_names` | charity_ids | dict[int, str] |
| `history_links` | link_ids | dict[tuple[int, int], HistoryLink] |

| Name | Kind |
|---|---|
| `CHARITY_LOOKUP_LIMIT` | int |
| `EXCERPT_WORDS` | int |
| `RETRIEVAL_RESULT_LIMIT` | int |
| `CHAT_RESULT_LIMIT` | int |
| `MAX_SEARCH_RESULTS` | int |

**`apps/charities/services/page.py`**

| Function | Takes | Returns |
|---|---|---|
| `get_charity_page` | repository, charity_id | CharityPage | None |
| `get_link_url` | repository, charity_id, link_id | str | None |
| `get_user_review` | user, charity_id | Review | None |
| `save_review` | user, charity_id, rating, body | None |

**`apps/charities/services/sidebar.py`**

| Function | Takes | Returns |
|---|---|---|
| `list_domains` | repository | tuple[DomainOption, ...] |
| `list_locations` | repository | tuple[LocationOption, ...] |
| `list_rabbis` | repository | tuple[RabbiOption, ...] |
| `filter_form` | filters, options, requested, dropped | FilterForm |

**`apps/charities/services/stats.py`**

| Function | Takes | Returns |
|---|---|---|
| `get_charity_stats` | charity_ids | tuple[CharityStats, ...] |

| Name | Kind |
|---|---|
| `NO_STATS` | tuple |

**`apps/charities/services/writes.py`**

| Function | Takes | Returns |
|---|---|---|
| `validate_image` | value | str | None |
| `publish_charity` | charity_id, by_user_id | — |
| `hide_charity` | charity_id, by_user_id | — |
| `update_charity` | charity_id, by_user_id | — |

| Name | Kind |
|---|---|
| `EDITABLE_FIELDS` | tuple |
| `NULLABLE_FIELDS` | tuple |
| `IMAGE_SCHEMES` | tuple |

**`apps/charities/sorting.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Mechanism` | dataclass | `value: str`, `label: str`, `descending_by_default: bool`, `low_label: str`, `high_label: str` |
| `CharitySort` | dataclass | `mechanism: Mechanism`, `descending: bool` |
| `SortOption` | dataclass | `value: str`, `label: str` |
| `SortForm` | dataclass | `options: tuple[SortOption, ...]`, `selected: str`, `descending: bool`, `low_label: str`, `high_label: str`, `parameter: str`, `direction_parameter: str`, `ascending_value: str`, `descending_value: str` |

| Function | Takes | Returns |
|---|---|---|
| `from_query` | query | CharitySort |
| `query_pairs` | sort | tuple[tuple[str, str], ...] |
| `sort_form` | sort | SortForm |

| Name | Kind |
|---|---|
| `SORT_PARAMETER` | str |
| `DIRECTION_PARAMETER` | str |
| `ASCENDING` | str |
| `DESCENDING` | str |
| `DIRECTIONS` | tuple |
| `ALPHABETICAL` | mechanism |
| `TRENDING` | mechanism |
| `POPULAR` | mechanism |
| `RATING` | mechanism |
| `HASKAMOS` | mechanism |
| `NEWEST` | mechanism |
| `UPDATED` | mechanism |
| `MECHANISMS` | tuple |
| `DEFAULT_MECHANISM` | expression |
| `DEFAULT_SORT` | charitysort |

**`apps/charities/state.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Part` | dataclass | `name: str`, `read: Callable[[Any], Any]`, `write: Callable[[Any], tuple[tuple[str, object], ...]]` |
| `PageState` | dataclass | `search: Search`, `filters: CharityFilters`, `sort: CharitySort`, `page: int`, `page_size: int` |

| Function | Takes | Returns |
|---|---|---|
| `clamp_page_size` | requested | int |
| `page_count` | total, page_size | int |

| Name | Kind |
|---|---|
| `DEFAULT_PAGE_SIZE` | int |
| `MAX_PAGE_SIZE` | int |
| `PAGE_PARAMETER` | str |
| `PAGE_SIZE_PARAMETER` | str |
| `PARTS` | tuple |
| `SKIPPABLE` | tuple |

**`apps/charities/templatetags/charity_images.py`**

| Function | Takes | Returns |
|---|---|---|
| `image_src` | value | str |

**`apps/charities/views.py`**

| Function | Takes | Returns |
|---|---|---|
| `listing` | request | HttpResponse |
| `detail` | request, charity_id | HttpResponse |
| `review` | request, charity_id | HttpResponse |
| `link_redirect` | request, charity_id, link_id | HttpResponse |
| `add` | request | HttpResponse |
| `add_sent` | request | HttpResponse |
| `edit` | request, charity_id | HttpResponse |
| `edit_sent` | request, charity_id | HttpResponse |

| Name | Kind |
|---|---|
| `CLAIM_REFUSED` | dict |

### 5.4 events — the activity log

| File | Kind | Lines | What it is |
|---|---|---|---|
| `apps/events/__init__.py` | python (package marker) | 1 | The EVENT log: records clicks and changes and answers member history queries. |
| `apps/events/admin.py` | python | 5 | Django admin registration for this app's tables. |
| `apps/events/apps.py` | python | 7 | Django's app configuration for this app. |
| `apps/events/migrations/0001_initial.py` | python | 33 | migration: one schema change; never edited after it is merged (D-007). |
| `apps/events/migrations/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/events/models.py` | python | 34 | Tables owned by events (design doc §5.2.17). |
| `apps/events/repositories.py` | python | 287 | Data access for EVENT (§5.2.17), and the SQL other apps annotate with (D-048). |
| `apps/events/services.py` | python | 86 | Public interface of the events app. |

**`apps/events/apps.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `EventsConfig` | class |  |

**`apps/events/migrations/0001_initial.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Migration` | class |  |

**`apps/events/models.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Event` | model |  |

**`apps/events/repositories.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `HistoryEvent` | dataclass | `id: int`, `charity_id: int`, `link_id: int | None`, `action: str`, `created: datetime` |
| `CharityActivity` | dataclass | `views: int`, `link_clicks: int`, `links: dict[int, int]` |
| `EventRepository` | protocol |  |
| `DjangoEventRepository` | class |  |

| Function | Takes | Returns |
|---|---|---|
| `event_count` | charity_ref | Expression |
| `trending_score` | charity_ref | Expression |
| `last_changed` | charity_ref | Expression |

| Name | Kind |
|---|---|
| `HISTORY_ACTIONS` | tuple |
| `NO_ACTIVITY` | charityactivity |
| `TRENDING_WEEK_WEIGHT` | int |
| `TRENDING_MONTH_WEIGHT` | int |
| `TRENDING_WEEK` | timedelta |
| `TRENDING_MONTH` | timedelta |

**`apps/events/services.py`**

| Function | Takes | Returns |
|---|---|---|
| `activity_counts` | charity_ids, repository | dict[int, CharityActivity] |
| `get_history` | user_id, repository | tuple[HistoryEvent, ...] |
| `hide_history` | user_id, event_id, repository | bool |
| `hide_all_history` | user_id, repository | int |
| `recommendation_signals` | user_id, repository | tuple[int, dict[int, int], set[int]] |
| `record_event` | charity_id, action, link_id, user_id, repository | None |

### 5.5 approvals — the decision queue

| File | Kind | Lines | What it is |
|---|---|---|---|
| `apps/approvals/__init__.py` | python (package marker) | 1 | Approval requests (new charity, owner claim, edit) and the admin pending queue. |
| `apps/approvals/admin.py` | python | 30 | Django admin registration for this app's tables. |
| `apps/approvals/apps.py` | python | 16 | Django's app configuration for this app. |
| `apps/approvals/migrations/0001_initial.py` | python | 68 | migration: one schema change; never edited after it is merged (D-007). |
| `apps/approvals/migrations/0002_approvalrequest_approval_batch_status.py` | python | 19 | migration: one schema change; never edited after it is merged (D-007). |
| `apps/approvals/migrations/0003_newcharityrequest_contact_email.py` | python | 18 | migration: one schema change; never edited after it is merged (D-007). |
| `apps/approvals/migrations/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/approvals/models.py` | python | 117 | Tables owned by approvals (design doc §5.2.5-5.2.8). |
| `apps/approvals/repositories.py` | python | 234 | Data access for APPROVAL_REQUEST and its child tables (§5.2.5-5.2.8). |
| `apps/approvals/services.py` | python | 511 | Public interface of the approvals app. |
| `apps/approvals/tasks.py` | python | 10 | Emails approvals sends itself, through Celery (§4.14). |
| `apps/approvals/templates/approvals/queue.html` | template | 58 | template |
| `apps/approvals/urls.py` | python | 10 |  |
| `apps/approvals/views.py` | python | 53 | The admin approval queue (§6.2.13, §7.1.6). |

**`apps/approvals/admin.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `ViewOnlyAdmin` | admin |  |
| `ApprovalRequestAdmin` | class |  |

**`apps/approvals/apps.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `ApprovalsConfig` | class |  |

**`apps/approvals/migrations/0001_initial.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Migration` | class |  |

**`apps/approvals/migrations/0002_approvalrequest_approval_batch_status.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Migration` | class |  |

**`apps/approvals/migrations/0003_newcharityrequest_contact_email.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Migration` | class |  |

**`apps/approvals/models.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `ApprovalRequest` | model |  |
| `NewCharityRequest` | model |  |
| `OwnerClaimRequest` | model |  |
| `EditRequest` | model |  |

**`apps/approvals/repositories.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `EditRow` | dataclass | `id: int`, `sender_id: int | None`, `field: str` |
| `RequestRow` | dataclass | `id: int`, `kind: str`, `status: str`, `submitted_at: datetime`, `batch_id: uuid.UUID`, `submitted_by_id: int | None`, `charity_id: int | None`, `contact_email: str | None`, `field: str | None`, `old_value: str | None`, `new_value: str | None`, `target_type: str | None`, `has_child: bool` |
| `ApprovalRepository` | protocol |  |
| `DjangoApprovalRepository` | class |  |

**`apps/approvals/services.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `SubmitOutcome` | enum |  |
| `DecideOutcome` | enum |  |
| `QueueItem` | dataclass | `id: int`, `kind: str`, `kind_label: str`, `submitted_at: datetime`, `batch_id: uuid.UUID`, `username: str | None`, `email: str | None`, `detail: str`, `decidable: bool` |
| `Batch` | dataclass | `id: uuid.UUID`, `items: tuple[QueueItem, ...]` |
| `NewCharityOutcome` | dataclass | `outcome: SubmitOutcome`, `charity_id: int | None`, `published: bool` |

| Function | Takes | Returns |
|---|---|---|
| `role_words` | kind | — |
| `decision_email` | kind, approved, charity_name, field_label | — |
| `replaced_email` | charity_name, field_label | — |
| `rejected_message` | role | — |
| `submit_rabbi_request` | user, display_name, title, batch_id | — |
| `submit_owner_claim` | user, charity_id, batch_id | — |
| `pending_application_roles` | user | — |
| `can_apply` | user | — |
| `submit_new_charity` | user, name, tagline, description, links, claim, contact_email | — |
| `submit_edit` | user, charity_id, changes | — |
| `latest_application` | user | — |
| `pending_application` | user | — |
| `pending_count` | — | — |
| `get_requests` | — | — |
| `get_batches` | — | tuple[Batch, ...] |
| `decide_request` | request_id, approve, admin_user | — |

| Name | Kind |
|---|---|
| `ROLE_WORDS` | dict |
| `KIND_ROLES` | dict |

**`apps/approvals/tasks.py`**

| Function | Takes | Returns |
|---|---|---|
| `send_to_address` | email, subject, message | — |

**`apps/approvals/views.py`**

| Function | Takes | Returns |
|---|---|---|
| `queue_view` | request | — |
| `decide_view` | request, request_id | — |

| Name | Kind |
|---|---|
| `DECIDE_MESSAGES` | dict |

### 5.6 support — help, reports, tickets, the nav

| File | Kind | Lines | What it is |
|---|---|---|---|
| `apps/support/__init__.py` | python (package marker) | 1 | Help and report tickets and the admin ticket queue. |
| `apps/support/admin.py` | python | 30 | The Django admin's view of a Ticket: read only, like the approval requests. |
| `apps/support/admin_urls.py` | python | 15 | The admin ticket queue at /admin/tickets/ (§7.3.10, D-027). |
| `apps/support/apps.py` | python | 15 | Django's app configuration for this app. |
| `apps/support/context_processors.py` | python | 113 | The nav bar's links, so the template cannot advertise a page that 404s. |
| `apps/support/contracts.py` | python | 56 | Values support hands to its own templates (D-073). |
| `apps/support/management/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/support/management/commands/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/support/management/commands/check_db_locale.py` | python | 41 | Refuse a database whose text collation is C (D-084, audit S2/M2). |
| `apps/support/management/commands/reset_caches.py` | python | 33 | Empty the shared caches on a development database (D-104). |
| `apps/support/management/commands/wake_db.py` | python | 102 | Start the RDS instance from the command line, where waiting is fine (D-070). |
| `apps/support/middleware.py` | python | 137 | Cross-cutting HTTP behaviour that no single domain app owns. |
| `apps/support/migrations/0001_initial.py` | python | 35 | migration: one schema change; never edited after it is merged (D-007). |
| `apps/support/migrations/0002_ticket_email_response.py` | python | 28 | migration: one schema change; never edited after it is merged (D-007). |
| `apps/support/migrations/0003_logconsent.py` | python | 23 | migration: one schema change; never edited after it is merged (D-007). |
| `apps/support/migrations/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/support/models.py` | python | 64 | Tables owned by support (design doc §5.2.19). |
| `apps/support/rds.py` | python | 235 | Wake the RDS instance the database lives on, through the AWS API (D-070). |
| `apps/support/repositories.py` | python | 184 | Data access for TICKET and LOG_CONSENT (§5.2.19, §6.3). |
| `apps/support/services.py` | python | 247 | Public interface of the support app. |
| `apps/support/tasks.py` | python | 50 | Emails support sends, queued through Celery (§4.14: email goes out through SES). |
| `apps/support/templates/support/_guest_email.html` | template | 24 | template |
| `apps/support/templates/support/_messages.html` | template | 2 | template |
| `apps/support/templates/support/help.html` | template | 30 | page: Help &middot; MaaserMart |
| `apps/support/templates/support/report.html` | template | 55 | page: Report a charity &middot; MaaserMart |
| `apps/support/templates/support/sent.html` | template | 16 | page: Sent &middot; MaaserMart |
| `apps/support/templates/support/ticket_queue.html` | template | 79 | Page through the open tickets rather than one long page (issue #34); Prev and Next are enough for a queue somebody works through. |
| `apps/support/urls.py` | python | 12 | Support's pages under /support/ (D-026). |
| `apps/support/verification.py` | python | 212 | A guest proves they own an email address before filing a ticket (§6.3 Tickets, D-072). |
| `apps/support/views/__init__.py` | python (package marker) | 29 | The support pages: help, report, and the admin ticket queue (D-101). |
| `apps/support/views/help.py` | python | 86 | The support pages — help. |
| `apps/support/views/queue.py` | python | 70 | The support pages — queue. |
| `apps/support/views/report.py` | python | 54 | The support pages — report. |

**`apps/support/admin.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `TicketAdmin` | admin |  |

**`apps/support/apps.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `SupportConfig` | class |  |

**`apps/support/context_processors.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `NavDestination` | dataclass | `label: str`, `url: str`, `members_only: bool` |
| `TicketAlert` | dataclass | `label: str`, `url: str`, `count: int` |

| Function | Takes | Returns |
|---|---|---|
| `nav` | request | dict |

| Name | Kind |
|---|---|
| `NAV_DESTINATIONS` | tuple |
| `QUEUE_URL_NAME` | str |
| `LOGIN_URL_NAME` | str |
| `SIGNUP_URL_NAME` | str |
| `LOGOUT_URL_NAME` | str |
| `CHATBOT_URL_NAME` | str |

**`apps/support/contracts.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `TicketCard` | dataclass | `id: int`, `kind: str`, `kind_label: str`, `body: str`, `email: str | None`, `from_member: bool`, `charity_id: int | None`, `charity_name: str | None`, `status: str`, `status_label: str`, `response: str | None`, `responded: datetime | None`, `created: datetime`, `logs_approved: bool` |
| `TicketLog` | dataclass | `ticket_id: int`, `approved: bool`, `decided: datetime | None`, `filed: datetime`, `answered: datetime | None`, `closed: datetime | None`, `status_label: str`, `body: str`, `response: str | None` |

**`apps/support/management/commands/check_db_locale.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Command` | command |  |

| Function | Takes | Returns |
|---|---|---|
| `is_c_collation` | value | bool |

| Name | Kind |
|---|---|
| `_C_COLLATIONS` | set |

**`apps/support/management/commands/reset_caches.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Command` | command |  |

**`apps/support/management/commands/wake_db.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Command` | command |  |

| Name | Kind |
|---|---|
| `LABELS` | dict |

**`apps/support/middleware.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `ContentSecurityPolicyMiddleware` | class |  |
| `DatabaseWakeMiddleware` | class |  |

| Function | Takes | Returns |
|---|---|---|
| `waking_response` | request | HttpResponse |

| Name | Kind |
|---|---|
| `SITE_POLICY` | str |
| `NO_POLICY_PREFIXES` | tuple |

**`apps/support/migrations/0001_initial.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Migration` | class |  |

**`apps/support/migrations/0002_ticket_email_response.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Migration` | class |  |

**`apps/support/migrations/0003_logconsent.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Migration` | class |  |

**`apps/support/models.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Ticket` | model |  |
| `LogConsent` | model |  |

**`apps/support/rds.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `DatabaseState` | enum |  |
| `RdsConfigurationError` | class |  |
| `RdsInstance` | class |  |

| Name | Kind |
|---|---|
| `STOPPED_STATUSES` | frozenset |
| `WAKING_STATUSES` | frozenset |
| `_NOT_FOUND_CODES` | frozenset |
| `_ALREADY_STARTING_CODES` | frozenset |

**`apps/support/repositories.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `TicketRecord` | dataclass | `id: int`, `kind: str`, `kind_label: str`, `body: str`, `email: str`, `from_member: bool`, `charity_id: int | None`, `status: str`, `status_label: str`, `response: str | None`, `responded: datetime.datetime | None`, `closed: datetime.datetime | None`, `created: datetime.datetime`, `logs_approved: bool`, `consent_decided: datetime.datetime | None` |
| `TicketRepository` | protocol |  |
| `DjangoTicketRepository` | class |  |

| Name | Kind |
|---|---|
| `STATUS_RANK` | dict |
| `UNRANKED` | int |

**`apps/support/services.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `TicketError` | class |  |

| Function | Takes | Returns |
|---|---|---|
| `submit_help` | body | int |
| `submit_report` | body, charity_id | int |
| `count_open_tickets` | repository | int |
| `count_unanswered_tickets` | repository | int |
| `get_tickets` | offset, limit, kind, repository | list[TicketCard] |
| `get_help_tickets` | limit | list[TicketCard] |
| `help_ticket_approved` | ticket_id, repository | bool |
| `get_ticket_logs` | ticket_id, user_id | TicketLog | None |
| `resolve_ticket` | ticket_id, user_id, text, action, repository | None |

| Name | Kind |
|---|---|
| `MAX_BODY_LENGTH` | int |
| `QUEUE_PAGE_SIZE` | int |
| `RESPOND` | str |
| `CLOSE` | str |

**`apps/support/tasks.py`**

| Function | Takes | Returns |
|---|---|---|
| `send_ticket_email_code` | email, code | None |
| `send_ticket_reply` | ticket_id | None |

| Name | Kind |
|---|---|
| `REPLY_MAX_RETRIES` | int |

**`apps/support/verification.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `CheckResult` | dataclass | `ok: bool`, `message: str` |

| Function | Takes | Returns |
|---|---|---|
| `start` | session, email, network | CheckResult |
| `confirm` | session, code, network | CheckResult |
| `pending_email` | session | str | None |
| `verified_email` | session | str | None |

| Name | Kind |
|---|---|
| `PENDING_KEY` | str |
| `VERIFIED_KEY` | str |
| `MAX_TRIES` | expression |
| `MAX_SENDS_PER_EMAIL_PER_HOUR` | int |
| `MAX_SENDS_PER_IP_PER_HOUR` | int |
| `MAX_TRIES_PER_NETWORK_PER_HOUR` | int |
| `LIMIT_WINDOW_SECONDS` | int |

**`apps/support/views/help.py`**

| Function | Takes | Returns |
|---|---|---|
| `help_page` | request | HttpResponse |

**`apps/support/views/queue.py`**

| Function | Takes | Returns |
|---|---|---|
| `ticket_queue` | request | HttpResponse |
| `resolve` | request, ticket_id | HttpResponse |

**`apps/support/views/report.py`**

| Function | Takes | Returns |
|---|---|---|
| `report_page` | request | HttpResponse |

### 5.7 tools — the maaser calculator

| File | Kind | Lines | What it is |
|---|---|---|---|
| `apps/tools/__init__.py` | python (package marker) | 1 | Maaser tools: income and donation transactions and the maaser calculation. |
| `apps/tools/admin.py` | python | 5 | Django admin registration for this app's tables. |
| `apps/tools/apps.py` | python | 16 | Django's app configuration for this app. |
| `apps/tools/migrations/0001_initial.py` | python | 34 | migration: one schema change; never edited after it is merged (D-007). |
| `apps/tools/migrations/0002_alter_transaction_date_and_more.py` | python | 26 | migration: one schema change; never edited after it is merged (D-007). |
| `apps/tools/migrations/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/tools/models.py` | python | 35 | Tables owned by tools (design doc §5.2.18). |
| `apps/tools/repositories.py` | python | 114 | Data access for the maaser ledger (§5.2.18, SRS FR 20-22). |
| `apps/tools/services.py` | python | 244 | Public interface of the tools app (§6.1: income and donation CRUD, maaser calculation). |
| `apps/tools/templates/tools/_nav.html` | template | 5 | template |
| `apps/tools/templates/tools/edit.html` | template | 65 | page: Edit {{ ledger.noun }} &middot; MaaserMart |
| `apps/tools/templates/tools/index.html` | template | 20 | page: Maaser tools &middot; MaaserMart |
| `apps/tools/templates/tools/ledger.html` | template | 99 | page: {{ ledger.title }} &middot; MaaserMart |
| `apps/tools/templates/tools/maaser.html` | template | 29 | page: Maaser calculator &middot; MaaserMart |
| `apps/tools/urls.py` | python | 16 | The maaser tools pages under /tools/ (D-026, D-027). |
| `apps/tools/views/__init__.py` | python (package marker) | 29 | The maaser tool pages, one module per job (D-101). |
| `apps/tools/views/entries.py` | python | 110 | The maaser tool pages — entries. |
| `apps/tools/views/guard.py` | python | 25 | The maaser tool pages — guard. |
| `apps/tools/views/pages.py` | python | 111 | The maaser tool pages — pages. |

**`apps/tools/apps.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `ToolsConfig` | class |  |

**`apps/tools/migrations/0001_initial.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Migration` | class |  |

**`apps/tools/migrations/0002_alter_transaction_date_and_more.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Migration` | class |  |

**`apps/tools/models.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Transaction` | model |  |

**`apps/tools/repositories.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `TransactionRecord` | dataclass | `id: int`, `user_id: int`, `type: str`, `amount: Decimal`, `date: datetime.date`, `note: str`, `charity_id: int | None` |
| `TransactionRepository` | protocol |  |
| `DjangoTransactionRepository` | class |  |

| Name | Kind |
|---|---|
| `INCOME` | str |
| `DONATION` | str |

**`apps/tools/services.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `TransactionError` | class |  |
| `Entry` | dataclass | `id: int`, `type: str`, `amount: Decimal`, `date: datetime.date`, `note: str`, `charity_id: int | None`, `charity_name: str | None` |
| `MaaserSummary` | dataclass | `income: Decimal`, `donations: Decimal`, `due: Decimal`, `owed: Decimal`, `given_beyond: Decimal` |

| Function | Takes | Returns |
|---|---|---|
| `add_transaction` | user_id, type, amount, date, note, charity_id, repository | int |
| `list_transactions` | user_id, type, repository | list[Entry] |
| `get_transaction` | user_id, transaction_id, repository | Entry | None |
| `update_transaction` | user_id, transaction_id, amount, date, note, charity_id, repository | bool |
| `delete_transaction` | user_id, transaction_id, repository | bool |
| `maaser_summary` | user_id, repository | MaaserSummary |
| `maaser_owed` | user_id, repository | Decimal |

| Name | Kind |
|---|---|
| `INCOME` | str |
| `DONATION` | str |
| `MAX_AMOUNT` | decimal |
| `MAX_NOTE_LENGTH` | int |
| `MAASER_RATE` | decimal |
| `CENT` | decimal |

**`apps/tools/views/entries.py`**

| Function | Takes | Returns |
|---|---|---|
| `edit` | request, type, transaction_id | HttpResponse |
| `delete` | request, type, transaction_id | HttpResponse |

**`apps/tools/views/guard.py`**

| Function | Takes | Returns |
|---|---|---|
| `member_required` | view | — |

**`apps/tools/views/pages.py`**

| Function | Takes | Returns |
|---|---|---|
| `index` | request | HttpResponse |
| `maaser` | request | HttpResponse |
| `income` | request | HttpResponse |
| `donations` | request | HttpResponse |

| Name | Kind |
|---|---|
| `LEDGERS` | dict |

### 5.8 recommendations — ranking

| File | Kind | Lines | What it is |
|---|---|---|---|
| `apps/recommendations/__init__.py` | python (package marker) | 1 | Ranked charity recommendations for a member. |
| `apps/recommendations/admin.py` | python | 1 | Django admin registration for this app's tables. |
| `apps/recommendations/apps.py` | python | 7 | Django's app configuration for this app. |
| `apps/recommendations/migrations/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/recommendations/models.py` | python | 1 |  |
| `apps/recommendations/services.py` | python | 119 | Rank recommendations from a member's activity (§6.2.11). |

**`apps/recommendations/apps.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `RecommendationsConfig` | class |  |

**`apps/recommendations/services.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Recommendation` | dataclass | `id: int`, `name: str`, `tagline: str | None` |

| Function | Takes | Returns |
|---|---|---|
| `thresholds` | — | tuple[int, Fraction, Fraction, Fraction] |
| `has_enough_history` | user_id | bool |
| `recommend_for` | user_id | tuple[Recommendation, ...] |

### 5.9 chatbot — the panel, the tools, the provider

| File | Kind | Lines | What it is |
|---|---|---|---|
| `apps/chatbot/__init__.py` | python (package marker) | 1 | Chatbot questions queued through Celery. |
| `apps/chatbot/admin.py` | python | 1 | Django admin registration for this app's tables. |
| `apps/chatbot/apps.py` | python | 7 | Django's app configuration for this app. |
| `apps/chatbot/jobs.py` | python | 101 | Where a question waits for its answer, and the daily usage count (D-076). |
| `apps/chatbot/lookups.py` | python | 189 | What the model may look up, and how (D-076). |
| `apps/chatbot/loop.py` | python | 129 | The tool-calling loop: the model decides what to look up, and we look it up (D-075). |
| `apps/chatbot/migrations/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/chatbot/models.py` | python | 1 |  |
| `apps/chatbot/prompt.py` | python | 47 | The chatbot's system prompt: its scope, its tone and its sources (§6.3.2, D-076). |
| `apps/chatbot/providers/__init__.py` | python (package marker) | 84 | Pick the chat model from settings (D-075). |
| `apps/chatbot/providers/base.py` | python | 108 | The provider-neutral shapes every chat model speaks through (D-075). |
| `apps/chatbot/providers/fake.py` | python | 33 | A provider that needs no network: for tests and for local work without a key (D-075). |
| `apps/chatbot/providers/openai_compat.py` | python | 156 | Providers that speak the OpenAI Chat Completions API: OpenAI and DeepSeek (D-075). |
| `apps/chatbot/services.py` | python | 95 | Public interface of the chatbot app. |
| `apps/chatbot/tasks.py` | python | 54 | The Celery task that asks the model (§6.3.2, D-076). |
| `apps/chatbot/templates/chatbot/_exchange.html` | template | 3 | template |
| `apps/chatbot/templates/chatbot/_notice.html` | template | 2 | template |
| `apps/chatbot/templates/chatbot/_pending.html` | template | 2 | template |
| `apps/chatbot/templates/chatbot/_reply.html` | template | 3 | template |
| `apps/chatbot/templates/chatbot/panel.html` | template | 24 | template |
| `apps/chatbot/templatetags/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/chatbot/templatetags/chat_text.py` | python | 39 | Render a chatbot answer safely (D-076). |
| `apps/chatbot/urls.py` | python | 14 | The chatbot panel's endpoints. |
| `apps/chatbot/views.py` | python | 79 | The chatbot panel's HTMX endpoints (§6.3.2, §7: a panel, not a page). |

**`apps/chatbot/apps.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `ChatbotConfig` | class |  |

**`apps/chatbot/jobs.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Job` | dataclass | `user_id: int`, `question: str`, `state: str`, `answer: str`, `created: float` |

| Function | Takes | Returns |
|---|---|---|
| `create` | user_id, question | str |
| `get` | job_id | Job | None |
| `answer` | job_id, text | None |
| `fail` | job_id | None |
| `delete` | job_id | None |
| `uses_today` | user_id | int |
| `count_use` | user_id | int |

| Name | Kind |
|---|---|
| `PENDING` | str |
| `ANSWERED` | str |
| `FAILED` | str |
| `JOB_SECONDS` | int |
| `DAY_SECONDS` | int |

**`apps/chatbot/lookups.py`**

| Function | Takes | Returns |
|---|---|---|
| `search_charities` | query, domain, location, sort | — |
| `get_charity` | charity_id | — |
| `research_charities` | topic | — |
| `list_domains` | — | — |
| `functions_for` | user_id | list[ToolFunction] |

| Name | Kind |
|---|---|
| `DESCRIPTION_CHARS` | int |
| `REVIEW_CHARS` | int |
| `REVIEWS_SHOWN` | int |
| `SORTS` | list |
| `_SEARCH` | tool |
| `_GET` | tool |
| `_RESEARCH` | tool |
| `_DOMAINS` | tool |
| `_MAASER` | tool |

**`apps/chatbot/loop.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `ToolError` | class |  |
| `ToolFunction` | dataclass | `tool: Tool`, `run: Callable[..., Any]` |
| `Outcome` | dataclass | `text: str`, `rounds: int`, `tools_called: list[str]`, `prompt_tokens: int`, `completion_tokens: int` |

| Function | Takes | Returns |
|---|---|---|
| `converse` | provider, messages, functions | Outcome |

| Name | Kind |
|---|---|
| `MAX_ROUNDS` | int |
| `MAX_RESULT_CHARS` | int |

**`apps/chatbot/prompt.py`**

| Function | Takes | Returns |
|---|---|---|
| `system_prompt` | — | str |

| Name | Kind |
|---|---|
| `SYSTEM_PROMPT` | str |

**`apps/chatbot/providers/base.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `ToolCall` | dataclass | `id: str`, `name: str`, `arguments: dict[str, Any] | None` |
| `Message` | dataclass | `role: Role`, `content: str`, `tool_calls: tuple[ToolCall, ...]`, `tool_call_id: str | None` |
| `Tool` | dataclass | `name: str`, `description: str`, `parameters: dict[str, Any]` |
| `Usage` | dataclass | `prompt_tokens: int`, `completion_tokens: int` |
| `Reply` | dataclass | `text: str`, `tool_calls: tuple[ToolCall, ...]`, `usage: Usage | None` |
| `ProviderError` | class |  |
| `ProviderConfigError` | class |  |
| `ChatProvider` | class |  |

**`apps/chatbot/providers/fake.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `FakeProvider` | class |  |

**`apps/chatbot/providers/openai_compat.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `OpenAICompatibleProvider` | class |  |
| `OpenAIProvider` | class |  |
| `DeepSeekProvider` | class |  |

**`apps/chatbot/services.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `ChatbotError` | class |  |
| `LimitReached` | class |  |
| `SubmitFailed` | class |  |
| `Status` | dataclass | `state: str`, `question: str`, `answer: str` |

| Function | Takes | Returns |
|---|---|---|
| `clean_question` | text | str |
| `enqueue_question` | user_id, question, history | str |
| `poll_status` | user_id, task_id | Status | None |

| Name | Kind |
|---|---|
| `MAX_QUESTION_CHARS` | int |

**`apps/chatbot/tasks.py`**

| Function | Takes | Returns |
|---|---|---|
| `answer_question` | job_id, user_id, history | None |

| Name | Kind |
|---|---|
| `MAX_RETRIES` | int |

**`apps/chatbot/templatetags/chat_text.py`**

| Function | Takes | Returns |
|---|---|---|
| `chat_text` | value | str |

| Name | Kind |
|---|---|
| `_LINK` | compile |

**`apps/chatbot/views.py`**

| Function | Takes | Returns |
|---|---|---|
| `allowed` | view | — |
| `panel` | request | HttpResponse |
| `ask` | request | HttpResponse |
| `status` | request, task_id | HttpResponse |
| `clear` | request | HttpResponse |

| Name | Kind |
|---|---|
| `HISTORY_KEY` | str |
| `HISTORY_TURNS` | int |

### 5.10 dashboards — the landing pages

| File | Kind | Lines | What it is |
|---|---|---|---|
| `apps/dashboards/__init__.py` | python (package marker) | 1 | The four role landing pages (member, owner, rabbi, admin). |
| `apps/dashboards/admin.py` | python | 1 | Django admin registration for this app's tables. |
| `apps/dashboards/apps.py` | python | 7 | Django's app configuration for this app. |
| `apps/dashboards/forms.py` | python | 27 | The haskama box on the rabbi dashboard (§6.2.9, UC-06). |
| `apps/dashboards/management/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/dashboards/management/commands/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/dashboards/management/commands/seed.py` | python | 468 | Fill an empty local database from a small directory of real charities. |
| `apps/dashboards/migrations/__init__.py` | python (package marker) | 0 | package marker. |
| `apps/dashboards/models.py` | python | 1 |  |
| `apps/dashboards/templates/dashboards/_charity_results.html` | template | 9 | template |
| `apps/dashboards/templates/dashboards/admin.html` | template | 34 | template |
| `apps/dashboards/templates/dashboards/dashboard.html` | template | 49 | page: Your dashboard &middot; MaaserMart |
| `apps/dashboards/templates/dashboards/haskama_form.html` | template | 34 | page: Haskama for {{ charity_name }} · MaaserMart |
| `apps/dashboards/templates/dashboards/owner.html` | template | 105 | page: Charity owner dashboard · MaaserMart |
| `apps/dashboards/templates/dashboards/rabbi.html` | template | 51 | page: Rabbi dashboard · MaaserMart |
| `apps/dashboards/templates/dashboards/supporter.html` | template | 55 | page: Technical supporter · MaaserMart |
| `apps/dashboards/templates/dashboards/supporter_logs.html` | template | 39 | page: Ticket {{ log.ticket_id }} record · MaaserMart |
| `apps/dashboards/urls.py` | python | 32 | Role dashboards and the member dashboard (§6.2.1, D-YOSEF-dashboard-router). |
| `apps/dashboards/views/__init__.py` | python (package marker) | 53 | The dashboards: one module per role, and the router that picks one (D-101). |
| `apps/dashboards/views/admin.py` | python | 26 | The role dashboards — admin. |
| `apps/dashboards/views/member.py` | python | 90 | The role dashboards — member. |
| `apps/dashboards/views/owner.py` | python | 61 | The role dashboards — owner. |
| `apps/dashboards/views/rabbi.py` | python | 95 | The role dashboards — rabbi. |
| `apps/dashboards/views/router.py` | python | 24 | The role dashboards — router. |
| `apps/dashboards/views/supporter.py` | python | 78 | The role dashboards — supporter. |

**`apps/dashboards/apps.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `DashboardsConfig` | class |  |

**`apps/dashboards/forms.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `HaskamaForm` | form |  |

| Name | Kind |
|---|---|
| `BODY_MAX_LENGTH` | int |

**`apps/dashboards/management/commands/seed.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `SeedCharity` | class |  |
| `Command` | command |  |

| Name | Kind |
|---|---|
| `DOMAINS` | list |
| `LOCATIONS` | list |
| `REAL_CHARITIES` | tuple |
| `IMAGE_PATHS` | expression |
| `PENDING` | int |
| `APPROVED` | len |
| `BATCH_SIZE` | int |
| `EVENTS` | int |

**`apps/dashboards/views/admin.py`**

| Function | Takes | Returns |
|---|---|---|
| `admin_dashboard_view` | request | — |

**`apps/dashboards/views/member.py`**

| Function | Takes | Returns |
|---|---|---|
| `member_required` | view | — |
| `dashboard` | request | HttpResponse |
| `hide` | request, event_id | HttpResponse |
| `clear_history` | request | HttpResponse |
| `reject` | request, charity_id | HttpResponse |

**`apps/dashboards/views/owner.py`**

| Function | Takes | Returns |
|---|---|---|
| `owner_dashboard_view` | request | — |
| `owner_charity_view` | request, charity_id | — |

**`apps/dashboards/views/rabbi.py`**

| Function | Takes | Returns |
|---|---|---|
| `rabbi_dashboard_view` | request | — |
| `rabbi_haskama_view` | request, charity_id | — |

| Name | Kind |
|---|---|
| `FROM_CHARITY` | str |

**`apps/dashboards/views/router.py`**

| Function | Takes | Returns |
|---|---|---|
| `dashboard_view` | request | — |

**`apps/dashboards/views/supporter.py`**

| Function | Takes | Returns |
|---|---|---|
| `supporter_dashboard_view` | request | — |
| `supporter_logs_view` | request, ticket_id | — |

### 5.11 common — the two pieces two apps share

| File | Kind | Lines | What it is |
|---|---|---|---|
| `common/__init__.py` | python (package marker) | 5 | Primitives shared by apps that may not import each other (§6.1, D-006). |
| `common/clients.py` | python | 35 | Visitor addresses used for rate limits (D-079). |
| `common/permissions.py` | python | 22 | One answer for an admin-only page (AQ3). |
| `common/verification.py` | python | 79 | Verification codes shared by signup and guest support (D-079). |

**`common/clients.py`**

| Function | Takes | Returns |
|---|---|---|
| `client_ip` | request | str |
| `client_network` | request | str |

**`common/permissions.py`**

| Function | Takes | Returns |
|---|---|---|
| `require_admin` | request | None |

**`common/verification.py`**

| Function | Takes | Returns |
|---|---|---|
| `new_code` | — | str |
| `spend_try` | key | int |
| `exhaust_tries` | key | None |
| `send_verification_code` | email, code, purpose | None |

| Name | Kind |
|---|---|
| `CODE_LENGTH` | int |
| `CODE_LIFETIME_SECONDS` | int |
| `MAX_CODE_TRIES` | int |
| `_TRIES_TIMEOUT` | expression |
| `_LIFETIME_MINUTES` | expression |
| `_PURPOSES` | dict |

### 5.12 config — settings, URLs, Celery, WSGI

| File | Kind | Lines | What it is |
|---|---|---|---|
| `config/__init__.py` | python (package marker) | 3 | package marker. |
| `config/celery.py` | python | 9 |  |
| `config/settings/__init__.py` | python (package marker) | 0 | package marker. |
| `config/settings/base.py` | python | 238 | Settings shared by every environment. |
| `config/settings/local.py` | python | 20 | Local development: DEBUG on, console email unless SES is asked for, Celery inline. |
| `config/settings/prod.py` | python | 117 | Production: behind Caddy + Gunicorn, Postgres on RDS, SQS for Celery, SES for email. |
| `config/settings/test.py` | python | 46 | Test runs: fast hashing, in-memory email, Celery inline. |
| `config/urls.py` | python | 22 | Root URLconf. |
| `config/wsgi.py` | python | 16 | WSGI config for config project. |

**`config/settings/base.py`**

| Name | Kind |
|---|---|
| `BASE_DIR` | expression |
| `SECRET_KEY` | env |
| `ADMIN_SEED_PASSWORD` | env |
| `DEBUG` | bool |
| `ALLOWED_HOSTS` | list |
| `INSTALLED_APPS` | list |
| `MIDDLEWARE` | list |
| `ROOT_URLCONF` | str |
| `WSGI_APPLICATION` | str |
| `TEMPLATES` | list |
| `DATABASES` | dict |
| `LOCAL_DATABASE_HOSTS` | frozenset |
| `DATABASE_HOST` | expression |
| `CACHES` | dict |
| `TRUSTED_PROXY_IPS` | list |
| `AUTH_USER_MODEL` | str |
| `AUTHENTICATION_BACKENDS` | list |
| `AUTH_PASSWORD_VALIDATORS` | list |
| `LANGUAGE_CODE` | str |
| `TIME_ZONE` | str |
| `USE_I18N` | bool |
| `USE_TZ` | bool |
| `STATIC_URL` | str |
| `STATICFILES_DIRS` | list |
| `STATIC_ROOT` | expression |
| `RDS_INSTANCE_ID` | env |
| `AWS_REGION` | env |
| `DATABASE_WAKE_AVAILABLE_TTL` | int |
| `DATABASE_WAKE_WAKING_TTL` | int |
| `DATABASE_WAKE_RETRY_AFTER` | int |
| `CHARITY_IMAGE_HOSTS` | list |
| `DEFAULT_AUTO_FIELD` | str |
| `CELERY_BROKER_URL` | env |
| `CELERY_TASK_ALWAYS_EAGER` | bool |
| `DEFAULT_FROM_EMAIL` | env |
| `CHATBOT_PROVIDER` | env |
| `CHATBOT_MODEL` | env |
| `CHATBOT_TIMEOUT_SECONDS` | int |
| `OPENAI_API_KEY` | env |
| `DEEPSEEK_API_KEY` | env |
| `CHATBOT_DAILY_LIMIT` | int |
| `CHATBOT_ANSWER_SECONDS` | int |
| `RECOMMENDATIONS_MIN_HISTORY` | int |
| `RECOMMENDATIONS_THRESHOLD` | float |
| `RECOMMENDATIONS_SINGLE_OFFSET` | float |
| `RECOMMENDATIONS_PAIR_OFFSET` | float |
| `LOGGING` | dict |
| `SUPPORT_EMAIL` | env |

**`config/settings/local.py`**

| Name | Kind |
|---|---|
| `DEBUG` | bool |
| `ALLOWED_HOSTS` | list |
| `CELERY_TASK_ALWAYS_EAGER` | bool |

**`config/settings/prod.py`**

| Name | Kind |
|---|---|
| `DEBUG` | bool |
| `_INSECURE_KEY` | str |
| `_DB_SSL_MODES` | set |
| `CONTENT_SECURITY_POLICY` | str |
| `SECURE_PROXY_SSL_HEADER` | tuple |
| `SECURE_SSL_REDIRECT` | bool |
| `SESSION_COOKIE_SECURE` | bool |
| `CSRF_COOKIE_SECURE` | bool |
| `SECURE_HSTS_SECONDS` | int |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS` | bool |
| `SECURE_HSTS_PRELOAD` | bool |
| `SECURE_CONTENT_TYPE_NOSNIFF` | bool |
| `CSRF_TRUSTED_ORIGINS` | list |
| `STORAGES` | dict |
| `EMAIL_BACKEND` | str |
| `EMAIL_HOST` | env |
| `EMAIL_PORT` | int |
| `EMAIL_HOST_USER` | env |
| `EMAIL_HOST_PASSWORD` | env |
| `EMAIL_USE_TLS` | bool |
| `CELERY_BROKER_URL` | env |
| `CELERY_BROKER_TRANSPORT_OPTIONS` | dict |
| `CELERY_TASK_ALWAYS_EAGER` | bool |
| `CHATBOT_PROVIDER` | env |
| `LOG_DIR` | path |
| `LOGGING` | dict |

**`config/settings/test.py`**

| Name | Kind |
|---|---|
| `DEBUG` | bool |
| `PASSWORD_HASHERS` | list |
| `EMAIL_BACKEND` | str |
| `CELERY_TASK_ALWAYS_EAGER` | bool |
| `CELERY_BROKER_URL` | str |
| `RDS_INSTANCE_ID` | str |
| `MIDDLEWARE` | expression |
| `CHATBOT_PROVIDER` | str |
| `CHATBOT_MODEL` | str |
| `OPENAI_API_KEY` | str |
| `DEEPSEEK_API_KEY` | str |
| `LOCAL_TEST_HOSTS` | expression |

### 5.13 templates — the files no app owns

| File | Kind | Lines | What it is |
|---|---|---|---|
| `templates/403.html` | template | 11 | page: Not allowed &middot; MaaserMart |
| `templates/404.html` | template | 11 | page: Page not found &middot; MaaserMart |
| `templates/500.html` | template | 12 | page: Something went wrong &middot; MaaserMart |
| `templates/503.html` | template | 26 | page: MaaserMart is waking up |
| `templates/admin/index.html` | template | 13 | template |
| `templates/base.html` | template | 82 | page: MaaserMart |

### 5.14 static — CSS, JS, vendor, images

| File | Kind | Lines | What it is |
|---|---|---|---|
| `static/charities/img/charity-01.svg` | image | 7 |  |
| `static/charities/img/charity-02.svg` | image | 7 |  |
| `static/charities/img/charity-03.svg` | image | 7 |  |
| `static/charities/img/charity-04.svg` | image | 7 |  |
| `static/charities/img/charity-05.svg` | image | 7 |  |
| `static/charities/img/charity-06.svg` | image | 7 |  |
| `static/charities/img/charity-07.svg` | image | 7 |  |
| `static/charities/img/charity-08.svg` | image | 7 |  |
| `static/charities/img/charity-09.svg` | image | 7 |  |
| `static/charities/img/charity-10.svg` | image | 7 |  |
| `static/charities/img/charity-11.svg` | image | 7 |  |
| `static/charities/img/charity-12.svg` | image | 7 |  |
| `static/css/auth.css` | stylesheet | 35 |  |
| `static/css/site.css` | stylesheet | 1390 |  |
| `static/js/auth.js` | javascript | 125 |  |
| `static/js/chat.js` | javascript | 32 |  |
| `static/js/retry.js` | javascript | 57 |  |
| `static/js/sort.js` | javascript | 33 |  |
| `static/vendor/htmx-2.0.4.min.js` | javascript | 1 |  |

### 5.15 tests — unit, integration, factories, support

| File | Kind | Lines | What it is |
|---|---|---|---|
| `tests/__init__.py` | python (package marker) | 0 | package marker. |
| `tests/conftest.py` | python | 126 | Test-wide fixtures. |
| `tests/factories/__init__.py` | python (package marker) | 43 | Shared factory_boy factories for tests and the dev seed command. |
| `tests/factories/accounts.py` | python | 59 |  |
| `tests/factories/approvals.py` | python | 26 |  |
| `tests/factories/charities.py` | python | 91 |  |
| `tests/factories/events.py` | python | 14 |  |
| `tests/factories/tools.py` | python | 15 |  |
| `tests/integration/__init__.py` | python (package marker) | 0 | package marker. |
| `tests/integration/test_account_pages.py` | python | 57 | Existing members can sign in safely and reach their dashboard. |
| `tests/integration/test_admin_role_sync.py` | python | 84 | Django admin edits to CHARITY_OWNER keep the charity-owner role in step (C5). |
| `tests/integration/test_base_template.py` | python | 99 | The base template and nav bar (design doc §7.2, D-026, D-029, D-037, audit B1, A3). |
| `tests/integration/test_charity_addition.py` | python | 546 | Adding a charity: anyone asks, an admin approves (§6.2.14, D-YOSEF-charity-addition). |
| `tests/integration/test_charity_admin.py` | python | 112 | Django admin changes charity visibility only through the services (D-038, D-039). |
| `tests/integration/test_charity_edit.py` | python | 348 | Editing a charity: an owner asks, an admin approves each change (D-YOSEF-charity-edit). |
| `tests/integration/test_dashboard_router.py` | python | 158 | The nav's Dashboard link and the charity owner dashboard (D-YOSEF-dashboard-router). |
| `tests/integration/test_login_pages.py` | python | 177 | Login, logout and chooser pages (§6.2.1, D-YOSEF-accounts-login). |
| `tests/integration/test_member_dashboard.py` | python | 132 | Member dashboard: private activity, recommendation actions, and navigation. |
| `tests/integration/test_member_role_check.py` | python | 99 | The member dashboard and its actions are for the member role (D-YOSEF-member-check). |
| `tests/integration/test_multi_role_signup.py` | python | 148 | One signup may ask for several roles at once (D-100). |
| `tests/integration/test_owner_signup.py` | python | 333 | Charity owner signup: claiming a charity and the admin deciding it (D-YOSEF-owner-signup). |
| `tests/integration/test_owner_stats.py` | python | 123 | The numbers on the charity owner dashboard (§6.2.12, FR 10, UC-09). |
| `tests/integration/test_password_reset.py` | python | 99 | Password reset by email (SRS FR 14-16, D-088). |
| `tests/integration/test_rabbi_haskama.py` | python | 303 | The rabbi dashboard and writing a haskama (§6.2.9, UC-06). |
| `tests/integration/test_rabbi_request.py` | python | 593 | Rabbi signup, the application, its status page and the admin queue (D-YOSEF-rabbi-signup). |
| `tests/integration/test_seed.py` | python | 99 | The dev seed command every developer runs after setup (D-022, D-030, D-038). |
| `tests/integration/test_signup.py` | python | 600 | Member signup with an emailed code (§6.2.2, D-YOSEF-member-signup). |
| `tests/integration/test_stacked_roles.py` | python | 287 | Roles are separate, and adding one is deliberate (D-YOSEF-roles-separate). |
| `tests/support/__init__.py` | python (package marker) | 0 | package marker. |
| `tests/support/css.py` | python | 85 | Read the stylesheet the way a browser resolves it, as far as text can. |
| `tests/support/rds.py` | python | 71 | Fakes for the AWS calls the wake gate makes (D-070). |
| `tests/unit/__init__.py` | python (package marker) | 0 | package marker. |
| `tests/unit/test_app_boundaries.py` | python | 64 | The app boundary is a rule the build checks, not a convention (AQ2). |
| `tests/unit/test_audit_log.py` | python | 68 | Every change the docs ask to be audited is in django-auditlog (§4.15, SRS 3.4.2). |
| `tests/unit/test_auth_backend.py` | python | 83 | Case-insensitive login through CaseInsensitiveModelBackend (D-032, D-YOSEF-accounts-login). |
| `tests/unit/test_cache.py` | python | 55 | The rate-limit cache is shared through PostgreSQL (D-YOSEF-shared-cache). |
| `tests/unit/test_charity_page.py` | python | 200 | The charity page (§6.2.7, D-057) and the events it writes (audit M4). |
| `tests/unit/test_charity_services.py` | python | 225 | Charity visibility through the charities services (D-038, D-039). |
| `tests/unit/test_chatbot_panel.py` | python | 375 | The chatbot panel: job store, services, task, lookups and views (§6.3.2, §7, D-076). |
| `tests/unit/test_chatbot_providers.py` | python | 352 | The chatbot's provider layer and tool loop (D-075). |
| `tests/unit/test_chatbot_retrieval.py` | python | 108 | The chatbot's retrieval over written charity text (§6.3.2, D-092). |
| `tests/unit/test_codebase_map.py` | python | 61 | The map lists every tracked file (#63). |
| `tests/unit/test_css_helper.py` | python | 55 | `tests/support/css.py` answers the question the contract tests ask it (audit T2). |
| `tests/unit/test_dashboard_guards.py` | python | 116 | Each dashboard checks its own role on the server, on every request (issue #88). |
| `tests/unit/test_database_settings.py` | python | 88 | The connection settings a database that gets stopped needs (D-070). |
| `tests/unit/test_database_wake.py` | python | 144 | The wake gate where it meets a request (D-070). |
| `tests/unit/test_decisions_log.py` | python | 45 | The decisions log has one entry per ID (#90, #91). |
| `tests/unit/test_event_services.py` | python | 44 | The events app's public interface (§6.1). |
| `tests/unit/test_filter_repository.py` | python | 333 | The §6.2.4 filter groups, applied to real rows by DjangoCharityRepository. |
| `tests/unit/test_filter_service.py` | python | 421 | Tests for the filter rules of §6.2.4 (D-045), using a stand-in repository. |
| `tests/unit/test_find_role.py` | python | 127 | accounts.services.find_role and User.is_admin (§6.2.1.5, D-YOSEF-admin-superuser). |
| `tests/unit/test_listing_order_audit.py` | python | 40 | The default listing order is logged at the times the audit asks for (SRS 3.4.2). |
| `tests/unit/test_login_lockout.py` | python | 295 | attempt_login and the 5-tries, 1-hour lockout (§6.2.1.8, D-YOSEF-accounts-login). |
| `tests/unit/test_login_redirect.py` | python | 163 | Where a user goes after login (§6.2.1.6, D-YOSEF-accounts-login). |
| `tests/unit/test_maaser_tools.py` | python | 423 | Maaser tools: income, donations and the calculator (§6.3.1, §6.4, SRS FR 20–22, D-074). |
| `tests/unit/test_member_history.py` | python | 83 | A member's history and recommendation inputs stay private and scoped. |
| `tests/unit/test_models.py` | python | 118 | Database constraints that the schema relies on (design doc §5.2, D-014, D-019). |
| `tests/unit/test_page_state.py` | python | 162 | The listing's whole URL state (audit S1, S7; D-068). |
| `tests/unit/test_prod_settings.py` | python | 194 | Production settings and the Celery wiring (audit T4). |
| `tests/unit/test_query_counts.py` | python | 80 | The pages that used to cost a query per row stay flat (P1, P2, P4). |
| `tests/unit/test_ratelimit.py` | python | 202 | Token-bucket rate limit and the client IP behind Caddy (D-YOSEF-accounts-login). |
| `tests/unit/test_rds_wake.py` | python | 203 | The wake gate's conversation with the AWS API, against a fake client (D-070). |
| `tests/unit/test_recommendation_audit_logging.py` | python | 68 | Personal recommendation signals stay out of ordinary application logs. |
| `tests/unit/test_recommendation_thresholds.py` | python | 93 | The thresholds production actually ships (D-087). |
| `tests/unit/test_recommendations.py` | python | 110 | Recommendation ranking, privacy and activity semantics (§6.2.11). |
| `tests/unit/test_repositories.py` | python | 227 | Tests for the Postgres-backed repository. |
| `tests/unit/test_reset_caches_command.py` | python | 34 | Clearing the shared caches, and only on a development database (D-104). |
| `tests/unit/test_reviews.py` | python | 140 | Members can write and edit one review; everyone can read it. |
| `tests/unit/test_search.py` | python | 181 | The §6.2.6 search vocabulary and the URL it reads (D-054). |
| `tests/unit/test_search_rabbis.py` | python | 51 | search_rabbis lists only approved rabbis (D-058). |
| `tests/unit/test_search_repository.py` | python | 151 | §6.2.6 search, applied to real rows (D-054). |
| `tests/unit/test_services.py` | python | 304 | Tests for the listing rules, using a stand-in repository. |
| `tests/unit/test_sort_repository.py` | python | 404 | Every §6.2.5 sort order, applied to real rows (D-048). |
| `tests/unit/test_sorting.py` | python | 143 | The §6.2.5 sort vocabulary and the URL it reads (D-048). |
| `tests/unit/test_support_tickets.py` | python | 458 | Help and report tickets (§6.3 Tickets, SRS FR 18 and FR 19, D-072). |
| `tests/unit/test_supporter_dashboard.py` | python | 172 | The technical supporter's pages and the submitter's consent (§6.3.4, SRS 2.4, D-089, D-090). |
| `tests/unit/test_template_contract.py` | python | 379 | Contract tests between the listing template and the values it receives. |
| `tests/unit/test_test_settings.py` | python | 59 | The test settings refuse a remote database, so the suite stays fast. |
| `tests/unit/test_ticket_queue.py` | python | 252 | The admin ticket queue at /admin/tickets/ (§7.3.10, D-073). |
| `tests/unit/test_verification_helper.py` | python | 42 | The verification plumbing shared by accounts and support (D-079). |
| `tests/unit/test_views.py` | python | 11 | Black-box page contracts for the listing (design doc §6.2.x). |
| `tests/unit/test_views_clamp.py` | python | 42 | Black-box page contracts: out-of-range numbers being clamped visibly (D-046). |
| `tests/unit/test_views_filter.py` | python | 271 | Black-box page contracts: domain, location and rabbi filters. |
| `tests/unit/test_views_listing.py` | python | 281 | Black-box page contracts: the listing, its page size and its pagination. |
| `tests/unit/test_views_search.py` | python | 177 | Black-box page contracts: the tracer-bullet search (D-050). |
| `tests/unit/test_views_sort.py` | python | 150 | Black-box page contracts: ordering by name, rating, activity and recency. |
| `tests/unit/test_wake_db_command.py` | python | 103 | `manage.py wake_db`: the CLI half of the wake gate (D-070). |
| `tests/unit/urlconfs/__init__.py` | python (package marker) | 0 | package marker. |
| `tests/unit/urlconfs/dashboards_stub.py` | python | 27 | A URLconf where the dashboards and the chooser exist, for redirect tests. |

### 5.16 docs — decisions, notes, the design document

| File | Kind | Lines | What it is |
|---|---|---|---|
| `docs/AUDIT-2026-11-17.md` | markdown | 712 |  |
| `docs/AUDIT-2026-12-06.md` | markdown | 509 |  |
| `docs/CODEBASE-MAP.md` | markdown | 2967 |  |
| `docs/DECISIONS.md` | markdown | 1582 |  |
| `docs/DEMO-SCRIPT.md` | markdown | 197 |  |
| `docs/NOTES.md` | markdown | 127 |  |
| `docs/design.docx` | document | 0 |  |
| `docs/dilbert/PR-28-help-report.md` | markdown | 1374 |  |
| `docs/dilbert/PR-29-ticket-queue.md` | markdown | 927 |  |
| `docs/dilbert/PR-30-maaser-tools.md` | markdown | 864 |  |
| `docs/dilbert/PR-31-chatbot-providers.md` | markdown | 934 |  |
| `docs/dilbert/PR-32-chatbot-panel.md` | markdown | 1503 |  |
| `docs/member-dashboard-plan.md` | markdown | 17 |  |
| `docs/requirements.docx` | document | 0 |  |

### 5.17 deploy — Caddy, the container's start and predeploy

| File | Kind | Lines | What it is |
|---|---|---|---|
| `deploy/Caddyfile` | file | 32 |  |
| `deploy/predeploy.sh` | shell script | 12 |  |
| `deploy/start.sh` | shell script | 21 |  |

### 5.18 scripts — the map's generator and the page's renderer

| File | Kind | Lines | What it is |
|---|---|---|---|
| `scripts/gen_map.py` | python | 378 | Regenerate the generated half of the codebase map: the tree (section 4) and the reference (section 5). |
| `scripts/map_to_html.py` | python | 443 | Render `docs/CODEBASE-MAP.md` as one self-contained HTML page. |
| `scripts/walkthrough.py` | python | 221 | Walk the running app over HTTP and report what a person would see. |

**`scripts/gen_map.py`**

| Function | Takes | Returns |
|---|---|---|
| `tracked` | — | — |
| `line_count` | path | — |
| `html_summary` | path | — |
| `first_sentence` | path | — |
| `class_kind` | node | — |
| `value_kind` | node | — |
| `fields_of` | node | — |
| `scan` | path | — |
| `tree_lines` | paths | — |
| `emit_tree` | files | — |
| `area_of` | path | — |
| `emit_reference` | files | — |
| `generated` | files | str |
| `splice` | text, section | str |
| `main` | — | None |

| Name | Kind |
|---|---|
| `ROOT` | expression |
| `MAP` | expression |
| `TREE_MARKER` | str |
| `KEEP_MARKER` | str |
| `KIND_BY_SUFFIX` | dict |
| `BINARY` | tuple |
| `NO_DOCSTRING` | dict |
| `AREA_TITLES` | dict |

**`scripts/map_to_html.py`**

| Function | Takes | Returns |
|---|---|---|
| `inline` | text | str |
| `badge` | kind | str | None |
| `cells` | line | list[str] |
| `slug` | text, seen | str |
| `is_separator` | line | bool |
| `render_table` | block, number | str |
| `render_code` | block | str |
| `render_list` | items | str |
| `convert` | markdown | tuple[str, list[tuple[str, str, list[tuple[str, str]]]]] |
| `page` | body, contents | str |
| `main` | — | None |

| Name | Kind |
|---|---|
| `ROOT` | expression |
| `SOURCE` | expression |
| `TARGET` | expression |
| `KINDS` | list |
| `CSS` | str |
| `SCRIPT` | str |

**`scripts/walkthrough.py`**

| Name | Kind | Fields / notes |
|---|---|---|
| `Browser` | class |  |

| Function | Takes | Returns |
|---|---|---|
| `check` | label, ok, detail | — |
| `form_token` | html | — |
| `log_in` | username, password | — |

| Name | Kind |
|---|---|
| `BASE` | str |
| `LOG` | str |
| `SUFFIX` | hex |
| `NAME` | expression |
| `BASE` | expression |
| `LOG` | expression |

---

## 6. Keeping it true

- **The map is part of the commit.** A change to the tree updates this file in the same
  commit — the rule `docs/DECISIONS.md` has, applied to the tree (CLAUDE.md, issue #63).
- **The tree and the reference are generated, not typed.** §4 and §5 come from
  `git ls-files` plus each module's docstring, so a file with no docstring shows an
  empty "What it is" — the fix is a docstring, not an edit here.
- **A test guards it.** `tests/unit/test_codebase_map.py` fails when a tracked file is
  missing from §4, so a commit that adds a file and forgets the map is caught by the
  suite rather than by a reader.
- **When a decision changes a rule described here**, name its D-ID in the sentence, so
  `grep D-068 docs/` finds both the decision and the explanation.
- **This file is the source of truth; the HTML page is rendered from it.**
  `uv run python scripts/gen_map.py` rewrites sections 4 and 5 from `git ls-files`;
  `uv run python scripts/map_to_html.py` renders `artifacts/reference/codebase-map.html`
  (contents list, filter box, badges, diagrams kept verbatim). Never edit the HTML by
  hand — edit the markdown or the two scripts.

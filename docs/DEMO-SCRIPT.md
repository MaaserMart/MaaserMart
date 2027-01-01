# MaaserMart final video script

Three speakers, about **45 minutes total** (roughly 15 minutes each). The assignment
asks for about 30 minutes; this plan runs longer on purpose so every speaker has
15 minutes of material, and the editor can cut the blocks marked **[CUT FOR 30]**
to land near 30 minutes without losing a speaker or a code tour.

Ownership below comes from git history and the team's own account of the work:

- **Shaul Khayyat (Platform Lead):** the UI prototype and its port, the charity
  listing and charity pages, filters, sort, search, the recommendations
  algorithm, app boundaries and repositories, support, maaser tools, chatbot,
  production settings and the worker queue.
- **Yosef Wolf (CEO):** accounts, login and signup, roles, approvals, charity
  addition and edits, dashboards, the nav, and the Railway deployment.
- **Benjamin Yazdi (AWS environment owner):** reviews on charity pages, the
  event log and activity history, the member dashboard, and the AWS environment
  record in `us-east-2`.

The important thing is that each speaker shows real code they wrote.

---

## Before you record

1. **Pull `main` after the merge.** Run `uv sync` once if dependencies changed.
2. **Start from a clean seeded local database:**

   ```bash
   ADMIN_SEED_PASSWORD=demo-admin ./dev.sh --fresh
   ```

   This creates the local Postgres database, migrates, seeds, clears the rate-limit
   caches, starts the server **and** starts a Celery worker. Keep the terminal
   output visible for the admin password and for local emails. Open the URL it
   prints (usually `http://127.0.0.1:8000/charity/`).

3. **Accounts to have ready:**
   - `admin` / `demo-admin` (admin and superuser)
   - `member1` / `password` (member)
   - `owner1` / `password` (charity owner)
   - `rabbi1` / `password` (rabbi)
   - The seed also has 100 members, 30 owners, 10 rabbis, 3 pending charity
     requests, and 18 published charities.
4. **Have these windows ready:** browser (normal size or 110%), editor with the
   repository open, and a terminal at the project root. Close personal tabs.
5. **Font size:** editor and terminal large enough to read at 1080p. Use the file
   names in the script as your cue; you do not have to read every code comment.
6. **Do not run `./live.sh` unless you need the live RDS/SES demo.** It wakes RDS
   and stops it on Ctrl-C. If you show the live Railway site, wake the database
   first with `uv run python manage.py wake_db --wait`, and stop RDS when done.
7. **Speak at a normal pace and pause after clicks.** Do not narrate every
   keystroke. Say the point of the screen, then let the viewer see it.

> The script is written as spoken lines, with `SHOW` / `CLICK` / `CODE` directions.
> Headings and stage directions are not read aloud.

---

# Part 1 — Shaul: UI prototype, listing and charity pages, recommendations, boundaries and chatbot (15:00)

## 0:00–2:30 — What MaaserMart is, and the design highlight

**SAY:**

> I'm Shaul, the Platform Lead. This is MaaserMart, a Django app for finding
> Jewish charities and keeping track of maaser. We are three students and this
> was about four months of work.
>
> The design document made a few big choices early. It chose a modular monolith:
> one Django project, with nine apps, instead of microservices, because three
> people have to operate it. It chose Django templates with HTMX and a little
> plain JavaScript, not a separate front end. It chose PostgreSQL on RDS, Caddy
> and Gunicorn, and Celery over SQS for background work. The SRS also sets the
> budget and the AWS constraint, which is why the deployed shape is one Railway
> container talking to AWS RDS, SQS and SES.
>
> My part is the platform and the public UI: I built the UI prototype, wrote the
> charity listing and the charity pages, and wrote the recommendations algorithm,
> plus the app boundaries, the production checks, and the worker and chatbot
> plumbing.

**SHOW:** `docs/CODEBASE-MAP.md`, the section "The nine apps, one card each".

> The codebase map is generated from `git ls-files` and a test fails if a tracked
> file is missing from it. Each app owns its routes under its own prefix:
> `charities`, `accounts`, `dashboards`, `tools`, `support`, `approvals`,
> `chatbot`. The design document is the customer's document, so when we had to
> fill a gap or record a deviation we wrote a numbered decision in
> `docs/DECISIONS.md` and pointed it at the code.

**SHOW:** `docs/DECISIONS.md`, the top rules and one D-entry with a `Where in
code` line. Do not scroll through all 141 entries.

---

## 2:30–5:30 — Live demo: the charity listing

**CLICK:** `/charity/`.

**SAY:**

> The listing is the front page. The design says the listing is described
> entirely by its address: the search term, the filters, the sort order, and the
> page. We kept that rule, so copying the URL copies the exact view.

**DEMO:**

1. Type `Tomchei` in the search box and submit.
2. Open the advanced search options; tick **Search the tagline too**, then
   untick it. Point out the URL changed and the result count changed.
3. Tick a domain and a location in the sidebar. Point at the active filter
   summary. Clear filters.
4. Change the sort dropdown to **Highest rated**, then click the direction button.
5. Change to **Trending** or **Most popular**. Point at the URL: `sort=` and
   `direction=` are in the address.
6. Change the page size or go to page 2; point out that the filters and sort
   stayed in the URL.

**SAY:**

> Two rules from the design are visible here. One, only published charities
> appear. We flipped `is_visible` on when the approval queue started publishing
> charities, so a request is not public before an admin approves it.
> Two, a filter, a search and a sort narrow the same result set; they do not
> replace each other. Every link on the page carries the whole state.

**[CUT FOR 30] Optional: copy the listing URL into a second tab and show the
same result set.**

---

## 5:30–9:30 — Code: the prototype, the listing and the charity page

**SHOW:** `docs/DECISIONS.md`, D-111, and the top comment of
`static/css/site.css`.

> The UI started as a static prototype on the `prototypes` branch. That branch
> stays out of `main`, because it is a reference, not product code. D-111 records
> the port: the Django templates and `site.css` follow the chosen site 3 design,
> while the views, URLs and forms stay as they were. The comment at the top of
> `site.css` says which prototype behaviours the listing and charity page keep.

**SHOW:** `apps/charities/state.py`.

> This is `PageState`. It is one frozen dataclass holding search, filters, sort,
> page and page size. `PARTS` lists the three result-set slices in the one order
> a URL spells them. Each slice still owns its own rules in its own module; this
> file owns the plumbing that joins them, so two links that describe the same
> listing produce the same query string.

**SHOW:** `PageState.from_query`, `replaced`, `with_page`, `query_string`,
`clamp_page_size`.

> Junk is ignored, not a 500: a bad page number becomes page 1, and a page size
> is clamped between 1 and 100. Because the object is frozen, building a page
> link can't change the state it was built from.

**SHOW:** `apps/charities/filters.py`.

> `GROUPS` is the single table of the design's seven filter groups: domain,
> location, a rabbi's haskama, minimum rating, minimum reviews, minimum approving
> haskamas and maximum disapproving haskamas. Each entry names the URL parameter,
> the field on `CharityFilters`, and whether it repeats. A group's vocabulary is
> defined once. The value carries ids and numbers, never names.

**SHOW:** `apps/charities/sorting.py`, `MECHANISMS`.

> The sort table has seven mechanisms: name, trending, most popular, highest
> rated, most haskamas, most recently added, most recently updated. Direction is
> part of the value object, not a free string. That matters because "high to low"
> means something different for a date or a name, so each mechanism supplies its
> own two direction labels.

**SHOW:** `apps/charities/search.py`, `OPTIONS`, `MAX_TERM_LENGTH`, and the
lookup property.

> Search has its own value object for the same reason: the term and the two
> advanced options have to be carried by every other control. The term is capped
> at 100 characters so an over-long URL cannot turn into a huge pattern.

**SHOW:** `apps/charities/views.py`, `listing`.

> The view does very little HTTP work. It reads `PageState.from_query`, loads
> the sidebar options, drops filter ids that no longer name a row, calls
> `list_charities`, and redirects to the canonical address if the requested page
> number was wrong. That redirect matters for the design's "same view means the
> same address" rule.

**SHOW:** `apps/charities/services/listing.py`.

> `list_charities` is the rule layer. It calls `repository.page_and_count` once,
> so the page and its total come from one snapshot; a row inserted between two
> separate queries can't make a charity repeat or disappear across a page
> boundary. The `Page` value object builds the previous, next, first and last
> links from the same state.

**SHOW:** `apps/charities/repositories.py`, `DjangoCharityRepository`.

> This is the only place that builds a charity queryset. `_narrowed` applies the
> filters, `_annotated` adds the review and haskama counts, and `ORDER_KEYS`
> maps each sort mechanism to an `ORDER BY`. `published_only` is on by default,
> so a public caller has to say explicitly if it wants hidden rows.

**SHOW:** `apps/charities/contracts.py`, then
`apps/charities/templates/charities/listing.html` and `sort.html`.

> Services return typed read models like `CharityCard` and `CharityPage`, not
> model instances, so templates never touch the ORM. The template gets a form
> for the search, a form for the filters, and a form for the sort; each one
> carries the rest of the page state in hidden fields. `site.js` and `sort.js`
> improve the controls, but the page works as ordinary HTML forms too.

**SHOW:** `apps/charities/views.py`, `detail`, `_charity_page`, `link_redirect`,
and `apps/charities/services/page.py`, `get_charity_page`.

> The charity page uses the same read-model rule as the listing.
> `get_charity_page` returns one `CharityPage`, and the template never sees a
> model. `detail` records a view through `events.record_event`, and
> `link_redirect` records a link click only for a link that belongs to this
> charity before redirecting to the stored safe URL. Both go through
> `_count_visit`, which logs a warning and serves the page if the bookkeeping
> write fails: counting a visit is not worth a 500. `_charity_page` is shared by
> reading and reviewing, so an unapproved charity is a 404 in both places.

**SHOW:** `apps/charities/templates/charities/detail.html` briefly.

> The detail template follows the prototype's layout: a sticky aside on wide
> screens and the review form behind one button. The page still works as
> ordinary HTML if the scripts do not run.

---

## 9:30–11:00 — Code: the recommendations algorithm

**SHOW:** `apps/recommendations/services.py`, `thresholds`, `has_enough_history`,
`recommend_for`.

> Recommendations are a pure ranking over the member's events and published
> charities. `thresholds()` reads the minimum history count and the three
> proportions from settings, so there is one source of truth for the numbers.
> The loop counts domains, locations, and domain-location pairs from the
> member's activity.
>
> A charity the member already browsed above the first threshold is tier 0.
> Otherwise a matching domain-and-location pair above the pair threshold is tier
> 1. Otherwise a matching domain or location above the single threshold is tier
> 2. The comparisons are strict, matching the design. Rejected charities are
> skipped, and the remaining ones are sorted by tier, then name, then id. Hidden
> events stay in the denominator but do not count toward a charity's score.
>
> The audit line logs only the user id, the total, domain and location shares,
> and tier membership. It never logs event ids, review text or names. In
> production that logger writes to a separate file with tighter permissions,
> because browsing signals are personal.

**SHOW:** `tests/unit/test_recommendations.py`,
`tests/unit/test_recommendation_thresholds.py`,
`tests/unit/test_recommendation_audit_logging.py`.

> The tests pin the tier boundaries, the strict greater-than comparisons,
> rejections staying excluded, the "not enough history" path, and the audit log
> not containing personal content.

---

## 11:00–12:30 — Code: the boundary rule is tested

**SHOW:** `tests/unit/test_app_boundaries.py`.

> The design's boundary rule (D-006) is: apps may call each other only through
> `from apps.<other> import services as <alias>`. Never import another app's
> models, never import another app's service module directly. This test parses
> every Python file under `apps/` and fails on any other cross-app import. The
> only exception is the dev seed command, which D-022 allows to create rows in
> any app.

**RUN IN TERMINAL:**

```bash
uv run pytest tests/unit/test_app_boundaries.py -q
```

> That's one pass. We found old imports that bypassed the rule because nothing
> checked it; now the build checks it instead of review. The same idea backs the
> codebase map: `tests/unit/test_codebase_map.py` fails when a tracked file is
> not in the map.

**SHOW:** `apps/charities/repositories.py` protocol at the top, then
`apps/charities/services/` folder.

> Inside an app we use a repository protocol and one Django implementation. The
> service receives the repository as an argument in many places, so unit tests
> have an in-memory fake and don't need Postgres to test a rule. For example
> `tests/unit/test_services.py`, `test_repositories.py`, `test_page_state.py`.

---

## 12:30–15:00 — Deployment, security checks and the chatbot

**SHOW:** `config/settings/prod.py`, the top checks and the middleware section.

> Production settings refuse to boot with the development secret, with no
> allowed hosts, or with a `DATABASE_URL` that doesn't ask for TLS. RDS refuses
> plain connections, so a missing `sslmode` should fail at startup, not at the
> first query. In production only, we add the CSP middleware, HSTS for a year, a
> secure session and CSRF cookie, and the rotated audit log for recommendation
> inputs. Secrets come from environment variables, never the repository.

**SHOW:** `deploy/start.sh`, `deploy/predeploy.sh`, `deploy/Caddyfile`,
`railway.json`, `Dockerfile`.

> Railway builds one container from the Dockerfile. Caddy listens on Railway's
> `$PORT`, serves versioned static files from `collectstatic`, and proxies
> everything else to Gunicorn on `127.0.0.1:8000`. `start.sh` also runs the
> Celery worker and exits if any of the three processes exits, so Railway
> restarts the container. `predeploy.sh` runs before traffic: it wakes RDS,
> checks the database collation, runs migrations, creates the cache table, and
> writes the listing-order audit line. Production queues work goes over SQS;
> nothing runs eagerly inside a web request.

**[CUT FOR 30] Optional: show the Railway dashboard and the deployed URL, with
the disclaimer that a deploy only runs migrations from `main`.**

**SHOW:** `apps/chatbot/services.py` (`enqueue_question`, `poll_status`) and
`apps/chatbot/tasks.py`.

> The chatbot is the queued feature. The web request only validates the question,
> checks the daily cap, creates a job record in the database cache, and puts a
> Celery task on the queue. The panel polls for the job status. The worker asks
> the model through the provider interface; local runs and tests use a fake
> provider, production uses OpenRouter.

**SHOW:** `apps/chatbot/loop.py` and `apps/chatbot/lookups.py` (`functions_for`).

> The model does not get SQL. It gets read-only tools that are thin wrappers over
> other apps' services: search charities, get a charity page, search full text,
> read a charity's own linked website page with size and timeout limits, list
> domains, read the signed-in member's maaser totals, and read that member's own
> recommendations. The two member tools are bound to the signed-in user id, so
> one member cannot ask about another member's data. A tool failure is returned
> as a JSON error, not an exception that kills the answer. The loop caps the
> number of rounds and cuts oversized tool results.

**CLICK:** open the chatbot corner panel as `member1` (log in first if needed),
ask `Find a food charity in Lakewood` or `What do I still owe in maaser?`.

> While that runs, note that the question appears immediately and the answer
> arrives from the worker. The audit log records who asked, the provider, tool
> names and token counts, never the question or answer text.

**SAY:**

> That's my part: the prototype and its port, the listing and charity pages from
> URL state down to one query, the recommendations algorithm, the boundary
> rule, the production checks and the worker queue. Yosef will take accounts,
> roles, approvals and the Railway side.

---

# Part 2 — Yosef: accounts, roles, approvals and Railway (15:00)

## 0:00–2:00 — Product decisions and where they live

**SAY:**

> I'm Yosef, the CEO. My part is the account and admin side: who can sign up,
> how roles stack, how applications reach an admin, how charities are added or
> edited, the role dashboards, and the Railway deployment shape.
>
> The design document has the requirements, but it cannot answer every question
> that comes up during implementation. We kept those answers in
> `docs/DECISIONS.md`. It has 141 entries now, and each one says what was
> decided, why, and where in the code it lives. We also updated the design
> document and SRS to match what we actually built, including AWS SQS and SES,
> Railway for hosting, and the fact that roles do not grant each other.

**SHOW:** `docs/DECISIONS.md`, the D-entries for stacked roles, dashboards,
charity addition and Railway. If short on time, show the headings only.

> The role rule from the design is simple and important: one account can hold
> several roles, but holding one role never grants another by itself. A member
> can add rabbi or charity owner by applying; an admin approves it. For example,
> a rabbi cannot open the member dashboard unless they also add the member role.

---

## 2:00–6:30 — Live demo: signup, roles, approval queue and dashboards

**CLICK:** `/accounts/signup/`.

**SAY:**

> The signup chooser offers member, rabbi and charity owner; there is also an
> owner flow to claim an existing charity. I'll show a multi-role signup because
> it exercises the newest part.

**DEMO:**

1. Click **Charity owner signup** (or member signup) and fill in a fresh
   username, email and password. Tick **also a rabbi** and/or the other role box
   that the page offers. Agree to the terms and submit.
2. Switch to the terminal. Because this is local offline mode, the email is
   printed there: look for the 6-digit code. Back in the browser, enter the code
   in the six boxes and verify.
3. Show the **application** page: the account exists, is signed in, but has no
   approved role yet. If there are two applications, there is one page per role
   and a shared batch id.
4. In a second browser window or private window, log in as `admin` /
   `demo-admin`. Open `/dashboard/` or `/admin/approvals/`.
5. Show the approval queue grouped by submission batch: the new charity, owner
   claim, edit, or rabbi application sits together with earlier pending requests.
   Open the application. Approve one. Point at the success message and the
   decision email printed in the terminal.
6. Show the nav as the approved user: the dashboard link routes to the right
   role page, and a second role gets its own nav tab. If they hold both member
   and rabbi, every dashboard is reachable; typing someone else's dashboard as
   the wrong role gets a 404.
7. Log in as `owner1` / `password` and open `/dashboard/`. Show the charity
   owner dashboard: views, per-link clicks, reviews, approving and disapproving
   haskamas. With more than one charity, it shows an overview and a link to each
   charity's own stats page. No individual visitors are shown, only counts.
8. Log in as `rabbi1` / `password` and open `/dashboard/`. Show the rabbi's own
   haskamas and the search box for writing a new one.
9. Back as admin, show `/admin/tickets/` for the support ticket queue (if there
   is a ticket) and the admin dashboard links to approvals, tickets and Django
   admin.

**[CUT FOR 30] Optional: show the owner edit flow. As `owner1`, open a charity
page, click Edit, change the tagline, submit; it goes to the approval queue
because owner edits need an admin. As admin, approve it and show the new value
and the updated timestamp.**

---

## 6:30–11:30 — Code: signup, login, roles and approvals

**SHOW:** `apps/accounts/signup.py`.

> Signup is two steps. `start_signup` checks the cheapest things first: form
> validity and password rules, then the per-network signup limit, then whether
> the username and email are taken, and only then spends one of the inbox's
> email sends. That order means fixing a typo doesn't burn a signup allowance,
> and an attacker can't use the endpoint to cheaply enumerate usernames.
>
> When every check passes, it hashes the password and stores the pending signup
> in the session. The session already lives in the database; the 6-digit code is
> never stored in it. Only a keyed digest of the code is stored, so a leaked
> session row doesn't reveal the code. The code email is queued to Celery.
>
> The `also` field on the form is how one signup asks for several roles at once.
> One code covers all of them, and each role that needs approval gets its own
> application linked by one batch id.

**SHOW:** `apps/accounts/services/signup.py` or the relevant part of
`signup.py` for `verify_signup`, and `apps/accounts/services/__init__.py`.

> Verify checks the code, the 15-minute lifetime and the try limit. The right
> code creates the user, logs them in, and grants only the member role if they
> asked for member; rabbi and charity owner stay pending until an admin decides.
> This is the D-YOSEF-roles-separate rule.

**SHOW:** `apps/accounts/login.py`.

> Login has a per-IP token bucket for bursts and a per-account failure count.
> Five failures lock the account for an hour. Failures are counted before the
> password hash runs, so a burst of parallel guesses can't all read the same old
> count and each get a password check. A PostgreSQL advisory lock makes the
> parallel tries take turns. Usernames that don't exist are counted by their
> lowercase text too, so the response doesn't reveal whether a username exists.
> `backends.py` matches usernames case-insensitively, so `Yosef`, `YOSEF` and
> `yosef` are one account.

**SHOW:** `apps/accounts/services/roles.py` (`find_role`, `role_tabs`,
`CHATBOT_ROLES`, `grant_role`, `add_charity_owner`) and
`apps/accounts/routing.py`.

> `find_role` returns only granted roles; a pending application is not a role
> yet. `role_tabs` builds the extra nav tabs only when a member also holds
> another role. `routing.py` is a tiny module with the table of where each role
> lands after login; it deliberately imports neither login nor services, which
> broke an import cycle. A user with several roles goes to the chooser.

**SHOW:** `apps/approvals/services.py`, `get_batches` and `decide_request`.

> The approval queue groups requests by `batch_id`, oldest batch first. A batch
> is shown as a unit but decided request by request, because an edit can be
> legitimately half accepted.
>
> `decide_request` runs in one transaction and locks the row first, so two admins
> clicking at once don't both approve. Each kind of request calls the owning
> app's service on approval: a new charity is published through
> `charities.publish_charity`, a rabbi gets the role through
> `accounts.grant_role`, an owner claim calls `accounts.add_charity_owner`, and
> an edit calls `charities.apply_charity_edit`. Emails are sent on
> `transaction.on_commit`, so a rolled-back decision never sends mail. If the
> email fails, the decision still stands and the admin sees a warning.

**SHOW:** `apps/approvals/views.py` and `common/permissions.py`.

> The queue view uses one admin guard. A non-admin gets a 404, not a 403, so the
> route doesn't reveal that it exists. The same guard is used across the admin
> endpoints.

**SHOW:** `apps/charities/services/addition.py` and `edits.py`.

> A new charity is saved hidden with its link rows; the approval request holds
> the rest. An admin's own request is approved and published immediately. A
> visitor's request carries an email address for the decision. A signed-in user
> can tick that they run the charity, which files an ownership claim in the same
> batch.
>
> For edits, each changed field is its own request. If an owner edits a field
> that already has a waiting edit, the newer edit replaces it and the older
> sender is told by email. An admin's edit applies at once and closes a waiting
> owner edit to the same field. The charity page shows the last-changed date,
> not the admin's clock.

**SHOW:** `apps/dashboards/views/owner.py` and `apps/dashboards/views/supporter.py`.

> The owner dashboard checks ownership on every request and returns 404 to
> anyone else. It calls `charities.get_charity_stats` and turns the result into
> totals for an overview. The stats are counts only: views, per-link clicks,
> reviews, haskamas and the last change date; no user ids leave the events app.
>
> The technical supporter dashboard is the one place where consent matters. A
> help ticket carries the submitter's answer to "may a technical supporter read
> this ticket's logs?" Without approval, the page lists the ticket without its
> text and offers no reply; the direct logs URL is a 404. Reports stay with
> admins always.

---

## 11:30–15:00 — Railway, the nav, and the browser-side details

**SHOW:** `railway.json`, `Dockerfile`, `deploy/predeploy.sh`,
`deploy/start.sh`, `deploy/Caddyfile`.

> The design's deployment shape is Caddy, Gunicorn, a Celery worker, and AWS.
> Railway hosts one container. The Dockerfile builds with `uv`, installs Caddy,
> collects static files with a throwaway secret, and runs as a non-root user.
>
> `predeploy.sh` is the important safety gate. It wakes RDS if configured, runs
> `check_db_locale` so a byte-sorted database fails the deploy instead of
> shipping wrong alphabetical order, runs migrations, creates the cache table,
> and writes the listing-order audit line. Migrations only run from `main`,
> because this hits the shared RDS database.
>
> `start.sh` starts Gunicorn, the Celery worker and Caddy. `wait -n` means if any
> one of them dies, the script exits and Railway restarts the container. The
> worker is not optional: emails and chatbot answers are only processed there.
>
> The Caddyfile trusts forwarded headers only from Railway's edge and sends an
> explicit `X-Forwarded-Proto: https` to Django, so Django knows the request is
> HTTPS behind the proxy and the login rate limit sees the real visitor IP, not
> the proxy's.

**SHOW:** `.env.example`.

> These are the deployment's inputs: `DATABASE_URL` with `sslmode=require`,
> `RDS_INSTANCE_ID`, `AWS_REGION`, the SQS queue name, the SES SMTP settings,
> the OpenRouter key and model, and Django's secret and allowed hosts. Secrets
> exist only in the environment and Railway's variables, never in the repo.

**SHOW:** `templates/base.html`.

> The nav is in one base template that every page extends. It builds links from
> URL names, so a route that doesn't exist can't be advertised. It hides the
> member-only links from signed-in non-members, shows the extra role tabs only
> when they apply, hides "Add a role" when there is nothing to add, and shows
> the admin's unanswered-ticket badge only to admins. A visitor sees the maaser
> tools link, but it leads to login. Request a charity and Report this charity
> are buttons on the pages, not nav links.

**SHOW:** `static/js/auth.js`, `static/js/site.js`, `static/js/chat.js`.

> We removed Alpine because nothing used it. These small plain JavaScript files
> handle the password show/hide eye, the six code boxes, the sort dropdown, the
> phone nav fold, the listing controls, and the retry/waking display. The
> chatbot script listens to HTMX events to empty the box and show a send is
> under way. There is no inline script, so the production CSP can stay strict,
> and HTMX is served from `static/vendor/`, never a CDN.

**SAY:**

> That's my part. Benjamin will take the member side and the AWS environment.

---

# Part 3 — Benjamin: reviews, member history and AWS (15:00)

## 0:00–2:00 — Scope and design highlights

**SAY:**

> I'm Benjamin. My part is the member experience and the AWS environment
> record: reviews on a charity page, private activity history, the member
> dashboard, and the decisions that fixed our AWS setup in `us-east-2`.
>
> The design document has three highlights that my code is meant to realize.
> First, the charity page records views and link clicks through the events
> service, and those events drive both history and the listing's popular and
> trending orders. Second, activity history is private: it belongs to the member,
> can be hidden or cleared, and no charity can see who visited. Third, the member
> dashboard presents history and shows recommendations from Shaul's ranking
> algorithm, with the reasons and tiers that explain each one.
>
> The SRS privacy section also says owners see counts, never identities. That
> constraint shows up in both the events service and the owner dashboard.

**SHOW:** `docs/design.docx` or the relevant section headings in the design doc,
and `docs/DECISIONS.md` entries D-077, D-087 and D-044 if time permits.

---

## 2:00–6:30 — Live demo: review, history, recommendations and privacy

**CLICK:** `/charity/`, open a published charity page. Log in as `member1` /
`password` if prompted.

**DEMO:**

1. On the charity page, point out the sections: description, links, haskamas,
   reviews, last updated date. Point out the **view** count is not shown to
   visitors as a personal attribution, but the event is recorded.
2. Write a review: pick a star rating (point out the accessible star choices),
   type a short review, submit. Show the review appears and the "added" message.
   Submit again with an edited review and show it updates instead of duplicating.
3. Click an outbound link on the charity page. It counts the click and redirects
   to the charity's URL (in local data this may open an external site; go back).
   Point out that the link-click event is what makes the "most popular" sort
   real.
4. Open `/dashboard/`. As `member1`, show the member dashboard: history entries
   with views and link clicks, the link that was clicked named on its history
   row, the maaser summary, and the recommendations that use Shaul's ranking
   algorithm, with their reasons and tiers.
5. Hide one history item; show it disappears from the history list. (Do not
   clear all history yet unless you can restore seed data; hiding one is enough.)
6. If recommendations are present, reject one. It disappears and stays excluded
   even if the member browses it again.
7. If a member has fewer than the minimum number of events, show the dashboard's
   "not enough history yet" state instead of an empty recommendation list. You
   can use a fresh member account for this, or mention it from the code.
8. Log in as `owner1` / `password` and open `/dashboard/`. Point at the views
   and per-link click counts. There are no names or user ids anywhere: the
   owner only sees the aggregate.

**[CUT FOR 30] Optional: look at a charity page as a guest and show it still
records a view, so guest activity counts toward the owner's numbers.**

---

## 6:30–12:00 — Code: the event log, reviews and the member dashboard

**SHOW:** `apps/charities/forms.py`, the review form and star choices, then
`apps/charities/services/page.py`, `get_user_review`, `save_review`.

> The review form uses radio inputs with labels for the stars, so the rating
> works with a keyboard and a screen reader. It preloads the member's existing
> review, so a second submission edits instead of creating a second row.
> `save_review` does the permission and rating checks again in the service, not
> only in the form, because other callers might not go through the web form.
> The database uniqueness constraint on author and charity is the final guard
> against duplicate reviews.

> The charity page that hosts these reviews is Shaul's; my part is the review
> rule and the event data behind the page.

**SHOW:** `apps/events/services.py`.

> The events app owns one `EVENT` table for views, link clicks, rejections and
> charity changes. `record_event` validates the action and the reference; a bad
> charity or link id becomes a `ValueError` with the id in it, not a raw
> `IntegrityError`. `get_history` returns only the member's own visible events,
> most recent first. `hide_history` and `hide_all_history` flip the member's
> events hidden; they do not delete the audit trail. `activity_counts` returns
> counts per charity and per link, with no user ids and no event rows, which is
> exactly what the owner dashboard and the SRS privacy rule allow.

**SHOW:** `apps/events/repositories.py`, `history`, `hide`, `signals`, and the
count queries.

> The SQL lives here, not in the service. `signals` returns the total visible
> activity count, the per-charity counts, and the rejected charity ids. Hidden
> browsing events still count toward whether the member has enough total
> activity, but they do not contribute to the charity scores; rejections stay
> effective regardless of history.

**SHOW:** `apps/dashboards/views/member.py`, `dashboard`, `hide`,
`clear_history`, `reject`, and `apps/dashboards/templates/dashboards/dashboard.html`.

> Every member dashboard view uses `member_required`: login first, then 404 for
> anyone without the member role, checked on every request. `hide`, `clear` and
> `reject` are POST actions. `reject` first checks that the charity is currently
> offered to this member; otherwise it is a 404, so a member cannot reject an
> arbitrary charity id. `never_cache` stops the browser from showing a stale
> history or recommendation list after an action.
>
> The dashboard calls Shaul's `recommend_for` and passes the result to the
> template, and `has_enough_history` chooses the "not enough history yet"
> message. The template reads only fields on the read models and makes each
> action a POST form.

**SHOW:** tests: `tests/unit/test_reviews.py`,
`tests/unit/test_member_history.py`,
`tests/integration/test_member_dashboard.py`.

> The tests cover the permission checks, duplicate review prevention, history
> hiding and clearing, and the reject action's membership check and permanence.

---

## 12:00–15:00 — AWS environment and the production path of these features

**SHOW:** `docs/DECISIONS.md`, D-044. Then `.env.example`.

> I set up and recorded the AWS environment in `us-east-2`, because that is the
> region AWS assigned the account and it is not changeable. The record documents
> RDS PostgreSQL 16 with encryption, backups, deletion protection and a security
> group restricted to the team's IPs. RDS requires SSL, so `DATABASE_URL` must
> include `sslmode=require`; the production settings check that at boot.
>
> SQS is a standard queue with a dead-letter queue after five receives, kept for
> 14 days. SES has our domain `maasermart.com` verified with DKIM and DMARC, and
> production access is granted. Secrets live only in `.env` and Railway's
> environment variables, never in git.

**SHOW:** `config/settings/prod.py`, the email, Celery/SQS and audit log
sections. Then `apps/support/rds.py` briefly if time allows.

> In production, email goes through SES SMTP, not the console backend. Celery
> uses SQS and the `maasermart-tasks` queue, with the region from AWS settings.
> Django sends log output to files; the recommendation audit log gets its own
> file and permissions. The worker is the only process that sends email or
> answers chat questions, so a request never blocks on an external service.
>
> Local development uses the offline path: `./dev.sh` starts local Postgres, a
> local filesystem broker and a worker, and prints emails to the terminal. That
> lets us demo the same task and email code without waking RDS. `./live.sh` is
> the opt-in version that wakes RDS, sends real SES email, and stops RDS again
> when you press Ctrl-C.

**SHOW:** `tests/unit/test_prod_settings.py`, `test_database_wake.py`,
`test_test_settings.py` if useful.

> The production settings have tests because a boot check that silently stops
> working is worse than no check. The RDS wake path also has tests for the
> cached state check and for not retrying an already-up database.

**SAY:**

> That's my part: the review rule, the event log and private member history, the
> dashboard that presents them, and the AWS environment they run on.

---

# Closing (inside Part 3's last minute, all three on camera if possible)

**SAY (any speaker):**

> To wrap up: MaaserMart is a Django modular monolith with nine apps, one rule
> for talking between them, and tests that enforce the rule and keep the map
> honest. The design document and SRS match the code, including the Railway
> deployment and the AWS services. Everything we showed is running from the
> repository on screen: listing, signup and roles, approvals, dashboards,
> reviews, history, recommendations, maaser tools, support and the chatbot.

---

# If the video runs short

- Show `docs/CODEBASE-MAP.md` as a walk through the nine apps, one card each.
- Show `scripts/walkthrough.py` and explain the HTTP walk-through against a
  running server.
- Run `uv run pytest -q` and show the pass count (do not record the whole run if
  it is slow; a cut to the summary line is enough).
- Show the `docs/DECISIONS.md` entry for a bug you fixed and point at the test
  that now covers it.

# If something fails live

- **Admin password:** `seed` prints it. If you missed it, rerun
  `ADMIN_SEED_PASSWORD=demo-admin ./dev.sh --fresh`, or use `member1` /
  `owner1` / `rabbi1` with `password`.
- **Signup code email:** in offline mode it prints in the terminal running
  `./dev.sh`; if it scrolled past, use the Resend button on the verify page.
- **Chatbot or emails don't arrive:** check the worker is running. `./dev.sh`
  starts one and logs it to `/tmp/maasermart-celery.log`. In production the
  worker runs in the same container, started by `deploy/start.sh`.
- **RDS is asleep or the live site is slow:** `./live.sh` or
  `uv run python manage.py wake_db --wait` wakes it; a stopped instance can take
  a few minutes. Record the local seeded demo instead if you don't want to wait.
- **A page shows an empty listing:** the seed has 18 published and 3 pending
  charities. Run `./dev.sh --fresh` to restore the seeded state.

# Likely questions

- **Why a modular monolith?** Three people, four months, low budget; one
  deployable unit but clear app boundaries, checked by
  `tests/unit/test_app_boundaries.py`.
- **Why a repository layer?** It keeps SQL out of services and templates, lets
  unit tests use in-memory fakes, and leaves room for another front end.
- **Why not Django admin for the queues?** Django admin is still there at
  `/django-admin/` for raw data fixes, but approvals and tickets need the
  workflow rules and the site's own layout; those live in our views and services.
- **How is privacy enforced?** The owner stats service returns counts only, no
  user ids and no event rows; member history is filtered by the signed-in user;
  the technical supporter sees a ticket's text only after explicit consent.
- **Why is RDS stopped sometimes?** Cost. The app wakes it through the AWS API
  when a request arrives, and deploy runs `wake_db --wait` first.
- **What is left out?** Payment processing, a public API, and the remaining SRS
  stretch items; the design doc's open questions list the known limits.

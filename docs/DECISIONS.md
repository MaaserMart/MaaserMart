# MaaserMart decisions log

This file records every decision that overrides the design doc, fills a gap in it, or otherwise affects how the developers work. Check it before following the design doc.

Rules for this file:
- There is one entry per decision, with IDs D-001, D-002, and so on. Entries are never edited or deleted. When a decision changes, a new entry is added and the old entry's Status becomes "Superseded by D-0XX on <date>". That status line is the only edit allowed to an old entry.
- Dates are absolute ("As of 2026-11-11, …").
- Code is referred to by file path and setting, model or field name, never by commit SHA. Commits that apply a decision carry its ID in the message, so `git log --grep D-0NN` finds them.
- The design doc is referred to by section number (§x.y).
- Open questions go at the bottom, dated. When one is resolved it becomes a D-entry, and the open item gets the line "Resolved as D-0XX on <date>".

---

## D-001: Python 3.13, pinned with uv

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: not in design doc
- Decision: The project runs on Python 3.13. uv pins the version and manages dependencies, and the lockfile is committed. The system Python on dev machines (3.15 as of 2026-11-11) is not used, because Django 5.2 does not support it.
- Why: Every developer and CI then get exactly the same interpreter and packages.
- Where in code: `.python-version`, `pyproject.toml` (`requires-python`), `uv.lock`

## D-002: Django 5.2 LTS

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §4.5
- Decision: The framework is Django 5.2, the long-term-support release, not Django 6.0.
- Why: §4.5 picks Django partly for its long security support. As of 2026-11-11, 5.2 LTS is supported until April 2028.
- Where in code: `pyproject.toml` (`django>=5.2,<5.3`), `uv.lock`

## D-003: Custom user model from day one

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §5.2.1
- Decision: The user model is `accounts.User`, a subclass of Django's `AbstractUser`. Code refers to it through `settings.AUTH_USER_MODEL` or `get_user_model()`, never `django.contrib.auth.models.User`.
- Why: Swapping the user model after the first migration is very hard in Django.
- Where in code: `apps/accounts/models.py` (`User`), `config/settings/base.py` (`AUTH_USER_MODEL`)

## D-004: Settings split by environment, secrets from environment variables only

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: not in design doc
- Decision: Settings are split into `base`, `local`, `test` and `prod`. Every secret and host-specific value is read from environment variables, or from a git-ignored `.env` file locally. No secret is ever committed. `.env.example` lists the variables.
- Why: One codebase runs on laptops, CI and AWS without code changes and without leaking secrets.
- Where in code: `config/settings/base.py`, `local.py`, `test.py`, `prod.py`; `.env.example`; `.gitignore` (`.env`)

## D-005: Local Postgres for development, AWS RDS only for the deployed site

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §4.8, §4.9
- Decision: Each developer runs PostgreSQL locally, through Homebrew or Docker as they prefer. AWS RDS is used only by the deployed site. SQLite is not used anywhere.
- Why: Dev must use the same database engine as production, and RDS costs money (§4.9).
- Where in code: `.env.example` (`DATABASE_URL`), `config/settings/base.py` (`DATABASES`), `README.md`

## D-006: Apps call each other only through services.py

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §6.1
- Decision: An app never imports another app's models or queries another app's tables. It calls the other app's public functions in `services.py`, and only for dependencies §6.1 lists. Foreign keys that cross apps use string labels (e.g. `"charities.Charity"`).
- Why: This keeps the modular monolith modular (§4.4), so each app can change its internals safely.
- Where in code: `apps/*/services.py`, `CLAUDE.md`

## D-007: Only the Platform Lead creates migrations; merged migrations are never edited

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: not in design doc
- Decision: Only the Platform Lead runs `makemigrations` and commits migration files. Other developers ask the Platform Lead for schema changes. A migration merged to `main` is never edited; changes go in a new migration.
- Why: Three people generating migrations in parallel produces conflicting migration graphs.
- Where in code: `apps/*/migrations/`, `CLAUDE.md`

## D-008: Django admin at /django-admin/

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §6.2.13, §7.1.6
- Decision: Django's built-in admin is mounted at `/django-admin/`, which leaves `/admin/` free for MaaserMart's own admin pages (`/admin/approvals/`, `/admin/tickets/`).
- Why: The doc's `/admin/approval/` would otherwise collide with Django admin at `/admin/`.
- Where in code: `config/urls.py`

## D-009: URL convention: hyphens, grouped by app

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §6.2.x, §7.1
- Decision: URLs use hyphens, never underscores, and each app's pages live under its own prefix: `/accounts/...` (login, signup, pending), `/charity/<id>/`, `/charity/add/`, `/dashboard/`, `/admin/approvals/`, `/admin/tickets/`. The plural "approvals" is used throughout. This replaces the doc's mixed URLs (e.g. `/member_signup/`, `/charity-id/`, `/admin/approval/`).
- Why: The doc mixes styles and puts most pages at the root, which conflicts with each app owning its URLs.
- Where in code: `config/urls.py`, `apps/*/urls.py`, `CLAUDE.md`

## D-010: Server time zone is UTC

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: not in design doc
- Decision: `TIME_ZONE = "UTC"` and `USE_TZ = True`. Times are stored and handled in UTC and converted to local time only in templates, if needed.
- Why: UTC avoids daylight-saving bugs and keeps stored times unambiguous.
- Where in code: `config/settings/base.py` (`TIME_ZONE`, `USE_TZ`)

## D-011: Feature branches off main, merged by PR

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: not in design doc
- Decision: Work happens on small feature branches cut from `main` and lands only through a pull request with passing CI. Nobody commits to `main` directly. Anything out of a branch's scope is reported, not added to the branch.
- Why: Small, reviewed changes keep three developers from stepping on each other.
- Where in code: `CLAUDE.md`, `.github/workflows/`

## D-012: Commit policy by phase

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: not in design doc
- Decision: During Phase 0, commits need not be single-purpose; one commit per step is fine. From Phase 1 onward, every commit must be meaningful and single-purpose.
- Why: Phase 0 builds the foundation in one connected pass, while feature work needs reviewable history.
- Where in code: `CLAUDE.md`

## D-013: CHARITY.description and CHARITY.image are not unique

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §5.2.9
- Decision: `description` and `image` on CHARITY have no unique constraint. Both are nullable.
- Why: §5.2.9 marks them unique, which is almost certainly a mistake: two charities could share a placeholder image or have no description.
- Where in code: `apps/charities/models.py` (`Charity.description`, `Charity.image`)

## D-014: EDIT_REQUEST.charity_id is nullable, with a target check

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §5.2.8
- Decision: `EditRequest.charity` is nullable. A check constraint requires `charity` when `target_type = "charity"` and `user` when `target_type = "profile"`.
- Why: §5.2.8 is inconsistent: non-nullable in relationships, nullable in columns. Profile edits (a rabbi's title) have no charity, so the column must allow null, and the constraint keeps charity edits from losing their charity.
- Where in code: `apps/approvals/models.py` (`EditRequest.charity`, constraint `edit_request_target_present`)

## D-015: EDIT_REQUEST.user_id cascades on delete

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §5.2.8
- Decision: `EditRequest.user` is a nullable foreign key to the user with `on_delete=CASCADE`.
- Why: §5.2.8 lists the column but gives no relationship or delete rule, and a profile edit means nothing once its user is gone.
- Where in code: `apps/approvals/models.py` (`EditRequest.user`)

## D-016: RABBI_PROFILE belongs to accounts

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §5.2.3, §6.1
- Decision: The `accounts` app owns RABBI_PROFILE.
- Why: §6.1 assigns RABBI_PROFILE to no app, and it is per-user profile data like the other accounts tables.
- Where in code: `apps/accounts/models.py` (`RabbiProfile`)

## D-017: CHARITY.created is required

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §5.2.9
- Decision: `Charity.created` is NOT NULL and set automatically on insert (`auto_now_add`).
- Why: §5.2.9 marks it nullable, but every charity has a creation time.
- Where in code: `apps/charities/models.py` (`Charity.created`)

## D-018: Pending roles live only in approvals

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §6.2.1, §5.2.2, §5.3
- Decision: A ROLE_ASSIGNMENT row is created only when a role is granted, either right away (member) or on approval (rabbi, charity owner). A role is "pending" when the user has an open APPROVAL_REQUEST of kind `rabbi` or `owner_claim`/`new_charity`. `find_role` returns role assignments only, so it never returns pending roles.
- Why: §6.2.1 says pending roles are not returned, but ROLE_ASSIGNMENT has no status. §5.3 rule 5 keeps pending status only in the approval table.
- Where in code: `apps/accounts/models.py` (`RoleAssignment`), `apps/approvals/models.py` (`ApprovalRequest.kind`, `ApprovalRequest.status`)

## D-019: Uniqueness constraints the doc implies

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §5.2.2, §5.2.4, §5.2.11, §5.2.12, §5.2.13, §5.2.16
- Decision: These pairs and fields are unique: RoleAssignment (user, role); CharityOwner (user, charity); CharityDomain (charity, domain); CharityLocation (charity, location); Haskama (rabbi_user, charity), one editable haskama per rabbi per charity; Domain.name.
- Why: The doc does not state these, but duplicates would be meaningless or would double-count.
- Where in code: `apps/accounts/models.py` and `apps/charities/models.py` (`Meta.constraints`, `Domain.name`)

## D-020: REVIEW.body is optional, TICKET.body is required

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §5.2.15, §5.2.19
- Decision: `Review.body` may be empty (an empty string, not null). `Ticket.body` is required.
- Why: The doc gives neither column a nullability. A rating alone is a valid review, but a ticket with no text is not actionable.
- Where in code: `apps/charities/models.py` (`Review.body`), `apps/support/models.py` (`Ticket.body`)

## D-021: CHARITY.image is a URL/path string

- Date: 2026-11-11
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §5.2.9
- Decision: `Charity.image` is a nullable string holding an image URL or path, not an uploaded-file field.
- Why: §5.2.9 types it as a string and the doc does not specify image upload or storage.
- Where in code: `apps/charities/models.py` (`Charity.image`)

## D-022: Dev tooling may write any app's rows

- Date: 2026-11-12
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §6.1
- Decision: The shared test factories (`tests/factories/`) and the dev seed command (`manage.py seed`, in the dashboards app) may create any app's rows directly. This is the only exception to D-006, and it applies to dev tooling only, never to runtime code.
- Why: Building fake data through every app's services would mean writing services that no feature needs yet. Dashboards is the app §6.1 already lets depend on every other app.
- Where in code: `tests/factories/`, `apps/dashboards/management/commands/seed.py`, `CLAUDE.md`

## D-023: A charity is visible only with an approved NEW_CHARITY request

- Date: 2026-11-12
- Decided by: CEO (Yosef)
- Status: Superseded by D-038 on 2026-11-12
- Design doc ref: §5.3, §6.2.14
- Decision: A charity is visible to the public if and only if it has an APPROVAL_REQUEST of kind `new_charity` with status `approved`. When an admin adds a charity directly (§6.2.14), a `new_charity` request is still created, already approved and decided by that admin. There are no exceptions.
- Why: §5.3 hides unapproved charities and keeps pending status only in the approval tables, but the doc does not say what makes a charity with no request visible. A single rule covers every case.
- Where in code: `apps/approvals/models.py` (`ApprovalRequest`, `NewCharityRequest`), `apps/dashboards/management/commands/seed.py`

## D-024: Seeded charity images use an external placeholder host

- Date: 2026-11-12
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: not in design doc
- Decision: Fake charity images in dev seed data point at an external placeholder image host. This applies to dev data only.
- Why: It needs no image files in the repo.
- Where in code: `apps/dashboards/management/commands/seed.py` (`PLACEHOLDER_IMAGE`)

## D-025: Bare minimum, as long as changing it later is easy

- Date: 2026-11-12
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: not in design doc
- Decision: Build the smallest thing that meets the goal, and leave out anything that is cheap to add later (extra seed data, options, tooling). Do not cut corners on anything expensive to change later: schema shape, app boundaries, URL structure, settings and secrets, auth, and migration history. Every step or PR report includes the line "Shortcuts taken that would be costly to reverse: none / <list>".
- Why: Cheap omissions save time now. Expensive shortcuts cost far more to undo once data and other developers' code depend on them.
- Where in code: `CLAUDE.md`

## D-026: Nav URLs for pages D-009 doesn't name

- Date: 2026-11-12
- Decided by: COO, under the CEO's delegation
- Status: Active
- Design doc ref: §7.1, §7.2
- Decision: As of 2026-11-12, these paths are fixed: charity listing `/charity/`, help `/support/help/`, report a charity `/support/report/`, maaser tools `/tools/`, login `/accounts/login/`, signup `/accounts/signup/`, logout `/accounts/logout/` (a POST).
- Why: Each page sits under the prefix of the app that owns it (§6.1), following D-009.
- Where in code: `templates/base.html` (nav)

## D-027: Maaser pages live under /tools/

- Date: 2026-11-12
- Decided by: COO, under the CEO's delegation
- Status: Active
- Design doc ref: §7.1.3, §6.1
- Decision: Income history, donation history and the maaser calculator are at `/tools/income/`, `/tools/donations/` and `/tools/maaser/`, not under `member_dashboard/` as §7.1.3 lists them. The member dashboard links to them.
- Why: The tools app owns TRANSACTION and the maaser calculation (§6.1), and D-009 puts each app's pages under its own prefix.
- Where in code: `apps/tools/urls.py` (when the tools pages are built)

## D-028: / redirects to the charity listing

- Date: 2026-11-12
- Decided by: COO, under the CEO's delegation
- Status: Active
- Design doc ref: §6.2.3
- Decision: Once the charity listing exists, `/` redirects to `/charity/`. As of 2026-11-12, `/` shows a placeholder page.
- Why: §6.2.3 makes the listing the landing page.
- Where in code: `config/urls.py`, `templates/home.html`

## D-029: HTMX and Alpine are served from static/

- Date: 2026-11-12
- Decided by: COO, under the CEO's delegation
- Status: Active
- Design doc ref: §4.7, §4.13, §2.4.3
- Decision: HTMX 2.0.4 and Alpine.js 3.14.8 are committed under `static/vendor/` and served with the site's own static files, never from a third-party CDN. Upgrading means replacing the file and its versioned name.
- Why: §4.13 says no CDN; a third-party CDN would see every visitor's IP, against the privacy requirement (§2.4.3); and the site must not break when the CDN is down.
- Where in code: `static/vendor/`, `templates/base.html`

## D-030: The seed command only runs on an empty database

- Date: 2026-11-12
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: not in design doc
- Decision: `manage.py seed` deletes nothing. It refuses to run, with an error naming the tables that have rows, unless every app table is empty and DEBUG is on. To reseed, a developer drops and recreates the database, then runs `migrate` and `seed`.
- Why: DEBUG is on by default in local settings, so a seed that wiped tables could erase a real database (such as RDS) if a `.env` pointed at it.
- Where in code: `apps/dashboards/management/commands/seed.py` (`Command.handle`), `tests/integration/test_seed.py`, `README.md`

## D-031: If you see something, say something

- Date: 2026-11-12
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: not in design doc
- Decision: Every problem, risk or doubt anyone notices goes into their report, even if it is out of scope or cannot be verified. Unverified items are reported as questions. Nothing is dropped silently; worst case, it reaches the CEO.
- Why: A finding that is reported and turns out not to matter costs little; one that is dropped can cost a lot later.
- Where in code: `CLAUDE.md`

## D-032: Constraints stricter than the data dictionary

- Date: 2026-11-12
- Decided by: Platform Lead (schema and platform owner); open to CEO override by a later entry
- Status: Active
- Design doc ref: §5.2.1, §5.2.8, §5.2.10
- Decision: USER.username and USER.email are unique ignoring case (unique on `Lower(...)`). LOCATION is unique on (name, region, country). EDIT_REQUEST.target_type is non-null. The doc states the first two as plain "unique" and gives no uniqueness for LOCATION or nullability for target_type. Login and signup must normalise username case to match (a Phase 1 task).
- Why: Case-variant duplicate accounts and duplicate filter locations are costly to clean up once data exists. target_type must be set for D-014's check constraint to work.
- Where in code: `apps/accounts/models.py` (`User.Meta.constraints`), `apps/charities/models.py` (`Location.Meta.constraints`), `apps/approvals/models.py` (`EditRequest.target_type`)

## D-033: Nav hides Sign up when logged in

- Date: 2026-11-12
- Decided by: Platform Lead (schema and platform owner); open to CEO override by a later entry
- Status: Active
- Design doc ref: §7.2
- Decision: When a user is logged in, the nav shows "Log out" in place of both "Log in" and "Sign up". §7.2 says only that login becomes logout.
- Why: Signing up again while logged in is not a normal path; the signup pages (§6.2.2) handle extra roles for logged-in users on their own.
- Where in code: `templates/base.html`

## D-034: Cross-app foreign keys are schema-only and allowed in any direction

- Date: 2026-11-12
- Decided by: Platform Lead (schema and platform owner); open to CEO override by a later entry
- Status: Active
- Design doc ref: §6.1
- Decision: A model may hold a foreign key to another app's model in any direction, declared with a string label and always with `related_name="+"`, so no app gets reverse accessors into another app's tables. Foreign keys are not dependencies in the §6.1 sense: queries and calls still go only through `services.py` and only along §6.1's dependencies (D-006).
- Why: §6.1 marks only events as "string FKs only", yet accounts, tools and support "depend on nothing" while needing foreign keys to CHARITY and USER. The schema needs these keys; keeping them schema-only preserves the module boundaries.
- Where in code: `apps/*/models.py` (every cross-app `ForeignKey`), `CLAUDE.md`

## D-035: Friendly error pages and the network retry indicator arrive in Phase 1

- Date: 2026-11-12
- Decided by: Platform Lead (schema and platform owner); open to CEO override by a later entry
- Status: Active
- Design doc ref: §4.1, §4.16
- Decision: As of 2026-11-12, there are no custom 403/404/500 pages and no 5-second retry with a "connecting" indicator. Both are built in Phase 1: the error pages extend `base.html` (500.html without context that can fail), and the retry comes with the first HTMX interaction.
- Why: Both are cheap to add when there are real pages to show them on (D-025). The site is not deployed in Phase 0.
- Where in code: `templates/` (403.html, 404.html, 500.html in Phase 1)

## D-036: One LINK per kind per charity, built to relax later

- Date: 2026-11-12
- Decided by: CEO (Yosef)
- Status: Superseded by D-040 on 2026-11-12
- Design doc ref: §5.2.14, §5.2.8
- Decision: As of 2026-11-12, a charity has at most one link of each kind (donate, about, contact), enforced by a unique constraint on LINK (charity, kind). The CEO: "right now 1 per and if we need more later we can add but build it ajustable". To keep it adjustable, links stay in their own table (no single-valued `website_*` columns on CHARITY), and nothing outside `apps/charities/services.py` assumes one link per kind: anything that reads links gets a list or queryset. To allow several links per kind later, drop the `link_charity_kind_uniq` constraint in one migration, with no other code change.
- Why: §5.2.14 does not say, but EDIT_REQUEST (§5.2.8) edits a link kind with a single new_value, which implies one per kind. Adding the constraint after data exists would need a cleanup migration, while dropping it later is free.
- Where in code: `apps/charities/models.py` (`Link.Meta.constraints`, `link_charity_kind_uniq`), `tests/unit/test_models.py`

## D-037: The nav stays pinned to the top while scrolling

- Date: 2026-11-12
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §7.2
- Decision: §7.2's "always visible" means the nav bar is on every page and stays pinned to the top of the screen while scrolling, on every screen size. It uses CSS `position: sticky`, which keeps it in the page flow so it never covers content. The CEO: "so well go for b now". Hiding the bar on phones while scrolling down was considered and deferred. Could add later: hide-on-scroll-down for small screens, which is a small Alpine addition to `base.html`.
- Why: Settles the open question on what "always visible" means.
- Where in code: `templates/base.html` (`nav` style), `tests/integration/test_base_template.py`

## D-038: Charity visibility is an on/off switch owned by charities

- Date: 2026-11-12
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §5.3, §6.1, §6.2.14
- Decision: CHARITY has `is_visible` (default false, indexed). A new charity starts hidden. When its approval goes through, approvals calls `charities.services.publish_charity(charity_id)`, which is the allowed direction under §6.1. An admin can hide a visible charity again with `hide_charity(charity_id)`, for example to review it after many reports. Nothing outside the charities app sets the field directly. The listing reads `is_visible` and does not depend on approvals. Every charity still gets a NEW_CHARITY approval request as its approval record, and an admin who adds a charity directly (§6.2.14) creates it already approved, then publishes it. The CEO: "option b please makes sense charitys start as hidden then when approved its fipped to visible but theres still an option to hide it for lets say its been reported a lot and we want to review it again". Could add later: a reason for hiding, an "under review" state, and a link from hiding to the reports/tickets that caused it. It stays a plain on/off switch for now so it is easy to grow.
- Why: It replaces D-023, which would have made the listing depend on approvals' tables against §6.1. It also lets a charity be hidden again without touching its approval history.
- Where in code: `apps/charities/models.py` (`Charity.is_visible`), `apps/charities/services.py` (`publish_charity`, `hide_charity`), `apps/dashboards/management/commands/seed.py`, `tests/unit/test_charity_services.py`

## D-039: Visibility changes are recorded as charity_updated events, without details

- Date: 2026-11-12
- Decided by: Platform Lead (schema and platform owner); open to CEO override by a later entry
- Status: Active
- Design doc ref: §5.2.17, §6.1
- Decision: `publish_charity` and `hide_charity` each record one EVENT with action `charity_updated` and the acting user (`by_user_id`), in the same transaction as the change, through `events.services.record_event`. EVENT (§5.2.17) has no details column, so the event says who changed the charity and when, but not that it was a publish or a hide. No column is added for it. If that detail is needed later, register CHARITY with django-auditlog (an open question) or add a details column in a new migration.
- Why: §6.1 has charities record a `charity_updated` event on every change, which gives hiding an audit trail of who and when. Adding a details column is a schema change the doc does not ask for.
- Where in code: `apps/charities/services.py` (`_set_visible`), `apps/events/services.py` (`record_event`), `tests/unit/test_charity_services.py`

## D-040: One LINK per kind per charity; relaxing it also needs EDIT_REQUEST to name the link

- Date: 2026-11-12
- Decided by: CEO (Yosef); correction by Platform Lead
- Status: Active
- Design doc ref: §5.2.14, §5.2.8
- Decision: Same rule as D-036: a charity has at most one link of each kind, enforced by `link_charity_kind_uniq` on LINK (charity, kind). The CEO: "right now 1 per and if we need more later we can add but build it ajustable". Links stay in their own table and are read as lists. D-036 said relaxing the rule needs no other code change, which is wrong: EDIT_REQUEST names a link only by `field` (`website_donate`/`website_about`/`website_contact`) with one `new_value`, so with several links of a kind an edit request could not say which one it changes. To allow several per kind later: (1) drop `link_charity_kind_uniq` in a new migration, (2) add a nullable `link` foreign key to EDIT_REQUEST in a new migration, (3) make `apply_charity_edit` use it.
- Why: The review of D-036 found the overclaim. Entries are never edited, so the correction is this new entry.
- Where in code: `apps/charities/models.py` (`Link.Meta.constraints`), `apps/approvals/models.py` (`EditRequest.field`), `tests/unit/test_models.py`

## D-041: Publishing or hiding a charity already in that state does nothing

- Date: 2026-11-12
- Decided by: Platform Lead (schema and platform owner); open to CEO override by a later entry
- Status: Active
- Design doc ref: §5.2.21, §6.1
- Decision: `publish_charity` on a visible charity and `hide_charity` on a hidden one change nothing and record no event. Django admin shows `is_visible` read-only and offers "Publish selected charities" / "Hide selected charities" actions that call the services with the admin as the acting user. The seed publishes approved charities through `publish_charity` too, so seeded data has the same events as real data (all dated at seed time).
- Why: A charity_updated event moves the derived "last updated" date (§5.2.21), so it must mean a real change. The admin form must not bypass the services, or changes would skip the event that D-039 relies on.
- Where in code: `apps/charities/services.py` (`_set_visible`), `apps/charities/admin.py` (`CharityAdmin`), `apps/dashboards/management/commands/seed.py`, `tests/unit/test_charity_services.py`, `tests/integration/test_charity_admin.py`

## D-YOSEF-stacked-roles: Every account is a member, and rabbi, charity owner and admin stack on top

- Date: 2026-11-29
- Decided by: CEO (Yosef)
- Status: Superseded in part by D-YOSEF-roles-separate (2026-12-06). Its nav tabs, the dashboard chooser, the per-role server checks and the "my application" tab stand; the rule that every signup and every approval also creates a member does not.
- Design doc ref: §6.2.1, §6.2.2, §7.2; reverses the "separate accounts" part of D-YOSEF-rabbi-signup
- Decision:
  - Every signup creates a member, including the rabbi and owner signup pages. Approving a rabbi or owner application adds that role (and member, for an older account without it). So a rabbi or owner can use everything a member can: the member dashboard, history, recommendations and the Maaser tools.
  - Any member may apply once per account, whatever the outcome, from `/accounts/apply/` (linked from the member dashboard) or the rabbi or owner signup page while logged in. A role already held, however it was given, is not offered and can't be applied for. No second email is needed. The application pages need the member role.
  - While waiting, an applicant uses the site as a member. The nav shows "My application" (`/accounts/pending/`) while the application is pending or was rejected. Once approved, the tab becomes the role's dashboard ("Rabbi dashboard", "Charity owner dashboard"); admins get an "Admin" tab. These tabs come from `apps.accounts.context_processors.account_tabs`, beside the shared nav.
  - The nav's "Dashboard" (`/dashboard/`) is the member dashboard for anyone with the member role. Login lands on the role beside member: a rabbi who is also a member lands on the rabbi dashboard, and someone with two such roles gets the chooser. A plain member lands on the member dashboard.
  - Member checks test "holds the member role", never "holds only the member role" (D-YOSEF-member-check).
  - Accounts made before this (approved rabbis and owners, pending applicants, admins made with `createsuperuser`) get the member role from `manage.py give_member_role`. It is safe to run more than once, and it is not a migration: it is run once on each database (local, demo, production). An admin added later needs it run again, or the role added in Django admin.
- Why: Yosef: "a charity owner rabbi and admin can also be a regular member so you can stack labels so rabbis can also see maaser tools and such". The rabbis' and owners' tab "turns into their charity owner dashboard and their rabbi dashboard next to their regular user dashboard".
- Where in code: `apps/accounts/signup.py`, `apps/accounts/login.py` (`dashboard_for`, `regular_dashboard_for`), `apps/accounts/services.py` (`role_tabs`, `applicable_roles`, `regular_dashboard_for`), `apps/accounts/views.py` (`_cannot_apply`, `apply_view`, `pending_view`), `apps/accounts/urls.py`, `apps/accounts/context_processors.py`, `apps/accounts/management/commands/give_member_role.py`, `apps/approvals/services.py` (`decide_request`), `apps/dashboards/views.py` (`dashboard_view`), `config/settings/base.py`, `templates/base.html`, `templates/accounts/choose_application.html`, `apps/dashboards/templates/dashboards/dashboard.html`, `apps/dashboards/management/commands/seed.py` (every seeded account is a member), `tests/integration/test_stacked_roles.py`, `tests/integration/test_seed.py`

## D-YOSEF-member-check: The member dashboard and its actions are for the member role

- Date: 2026-11-29
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §6.2.10, §6.2.11, §7.1.3
- Decision:
  - `/dashboard/member/` and its actions (hide one history item, clear history, reject a recommendation) need the member role, checked on the server on every request through `accounts.services.is_member`. A logged-in user without it gets 404, the same as the rabbi, owner and admin dashboards (D-YOSEF-dashboard-router). A visitor is still sent to log in.
  - The check is "holds the member role", not "holds only the member role", so a rabbi, owner or admin who is also a member gets in.
- Why: Yosef: the member dashboard only checked login, so a rabbi, owner, admin or applicant could open a member's page and its actions.
- Where in code: `apps/accounts/services.py` (`is_member`), `apps/dashboards/views.py` (`member_required`), `tests/integration/test_member_role_check.py`, `tests/integration/test_member_dashboard.py` (its users now hold the member role)

## D-YOSEF-dashboard-router: The nav's Dashboard sends each user to their own dashboard

- Date: 2026-11-25
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §6.2.1.6, §7.1.4, §7.2
- Decision:
  - ~~`/dashboard/` (`dashboards:dashboard`) redirects a logged-in user to their own page: a rabbi to `/dashboard/rabbi/`, a charity owner to `/dashboard/owner/`, an admin to `/dashboard/admin/`, an applicant to `/accounts/pending/`, someone with several roles to the chooser. A member goes home until the member dashboard (with the Maaser tools) exists. A visitor is sent to log in and comes back. Because that URL now exists, the nav shows "Dashboard" (the nav hides links to pages that don't exist).~~ Changed 2026-11-29 by D-YOSEF-stacked-roles: `/dashboard/` sends a member to the member dashboard; each other role has its own nav tab, and login lands on that role's dashboard.
  - It uses the same rule as login (`accounts.login.dashboard_for`, reached through `accounts.services.dashboard_for`), read from the database on every request, so a role granted or removed counts on the next click.
  - Every dashboard checks its own role on the server on every request, and anyone else gets 404, whatever they type into the address bar.
  - `/dashboard/owner/` is the charity owner's own dashboard: the charities they own (linked to each charity's page) and a note that editing and stats are coming. Owners get their own dashboard because one owner may manage several charities.
- Why: Yosef: a rabbi who clicks away from his dashboard had no way back; "just add a dashboard that sends, depending on the user, to their own dashboard", and typing another role's address must not let you in.
- Where in code: `apps/accounts/login.py` (`dashboard_for`), `apps/accounts/services.py` (`dashboard_for`, `is_charity_owner`, `owned_charity_ids`), `apps/dashboards/views.py` (`dashboard_view`, `owner_dashboard_view`), `apps/dashboards/urls.py`, `templates/dashboards/owner.html`, `tests/integration/test_dashboard_router.py`

## D-YOSEF-owner-signup: A charity owner signs up, claims a charity already listed, and waits for an admin

- Date: 2026-11-25
- Decided by: CEO (Yosef)
- Status: Active. What the signup creates and what approval grants is changed by D-YOSEF-roles-separate (2026-12-06): an account with no role, then exactly the charity owner role.
- Design doc ref: §6.2.2, §8.4 (alternate 6a), §5.2.4, §5.2.7, §6.2.13
- Decision:
  - ~~`/accounts/owner-signup/` is the member signup form with the same checks and emailed code (D-YOSEF-member-signup); the member signup page links to it. The right code creates the account with no role, logs it in and opens `/accounts/owner-application/`.~~ Changed 2026-11-29 by D-YOSEF-stacked-roles: the right code creates a member, then opens the claim page.
  - ~~That page explains the next steps and searches charities by name as the applicant types (htmx, the same search as the listing); without JavaScript it submits as a normal form. Each result has a "This is my charity" button that posts the charity id. The claimant is always the logged-in user; only applicants (no role, not staff) can reach it, so a member, owner or admin is sent away. Once a claim is sent the page sends the user to `/accounts/pending/`.~~ Changed 2026-11-29 by D-YOSEF-stacked-roles: the claim page is open to any member who hasn't applied yet.
  - "Add a charity" is on the page. Until `/charity/add/` exists (Shaul's charities app) it is a disabled button with "Adding a new charity is coming soon"; it becomes a link by itself once a URL named `charities:add` exists.
  - ~~An applicant who logs in before applying gets a page asking which they are applying as (rabbi or charity owner), because which signup page they used isn't stored until the application is.~~ Changed 2026-11-29 by D-YOSEF-stacked-roles: an applicant who logs in before applying lands on the member dashboard, which links `/accounts/apply/`.
  - The pages use no inline script, handler or Alpine, so they work under production's CSP (D-YOSEF-csp-widgets).
  - A claim saves a pending APPROVAL_REQUEST(kind=owner_claim) and its OWNER_CLAIM_REQUEST naming the charity. The user owns nothing until an admin approves; approving creates the CHARITY_OWNER row and grants the charity_owner role, in the same transaction as the decision. Rejecting creates neither. Either way the applicant is emailed, as for a rabbi (D-YOSEF-rabbi-signup).
  - One application per account, of any kind and whatever its outcome: an account that applied as a rabbi can't also claim a charity, and the reverse. A claim for a charity id that doesn't exist is refused.
  - Two people may claim the same charity, and a charity that already has an owner may be claimed: who really runs it is the admin's call, made by email. The queue shows which charity each claim is for.
  - The applicant sees the role as "charity owner" on the status page and in emails.
- Why: Yosef: owners sign up like rabbis and members, then go to a page that lets them pick their charity from the ones already in the database, or add one. Claiming an existing charity is the part built now; adding a new charity needs `/charity/add/`, which isn't built. Keeping the decision with the admin matches the rabbi flow and §8.4's "pending until approved".
- Where in code: `apps/approvals/services.py` (`submit_owner_claim`, `decide_request`, `get_requests`, `role_words`), `apps/accounts/services.py` (`add_charity_owner`), `apps/accounts/views.py` (`owner_signup_view`, `owner_application_view`, `pending_view`), `apps/accounts/urls.py`, `templates/accounts/owner_signup.html`, `templates/accounts/owner_application.html`, `templates/accounts/_owner_charity_results.html`, `templates/accounts/choose_application.html`, `tests/integration/test_owner_signup.py`

## D-YOSEF-rabbi-signup: A rabbi signs up, applies, and gets the rabbi role when an admin approves

- Date: 2026-11-22
- Decided by: CEO (Yosef), on Shaul's proposal
- Status: Active. What the signup creates and what approval grants is changed by D-YOSEF-roles-separate (2026-12-06): an account with no role, then exactly the rabbi role.
- Design doc ref: §6.2.2, §8.4 (alternate 6a), §6.2.13
- Decision:
  - ~~`/accounts/rabbi-signup/` is the member signup form (username, email, password, terms) with the same checks, limits and emailed code (D-YOSEF-member-signup); "email already in use" is caught before any code is sent. The right code creates the account with no role and logs it in.~~ Changed 2026-11-29 by D-YOSEF-stacked-roles: the right code creates a member, then opens the application.
  - The account then fills in `/accounts/rabbi-application/`: name, optional title and agreeing to the hashkafa statement. Submitting saves the RABBI_PROFILE and a pending APPROVAL_REQUEST(kind=rabbi). One application per account: once sent, the page sends the user to the status page.
  - ~~A rabbi applicant is an account with no role that isn't staff (staff without a role use Django admin). After login it always goes to `/accounts/pending/` (a `?next=` is ignored), which shows the application form if none was sent, "Your application for the rabbi role is still under review…" while pending, or that it wasn't approved and to write to `SUPPORT_EMAIL` if rejected. Members and approved rabbis are sent away from both pages.~~ Changed 2026-11-29 by D-YOSEF-stacked-roles: applicants are members and use the site while they wait; "My application" in the nav shows the status.
  - ~~A rabbi who also wants to be a member makes a separate member account with a different email (one account per email, D-032). A rejected applicant can't reapply with the same email.~~ Changed 2026-11-29 by D-YOSEF-stacked-roles: a member applies from the same account. A rejected applicant still can't apply again from that account.
  - Admins are `is_superuser` (D-YOSEF-admin-superuser). An admin logs in to `/dashboard/admin/`, which links the approval queue and Django admin. The queue at `/admin/approvals/` lists pending requests oldest first, with the applicant's username and email, so the admin can check by email who it is before deciding. Approve grants the rabbi role; ~~reject keeps the account locked~~ reject leaves the account a member (changed 2026-11-29 by D-YOSEF-stacked-roles). Each decision emails the applicant after it is saved. A request already decided by another admin says so. Non-admins get 404. Only rabbi requests can be decided so far; other kinds show as not decidable yet. Both pages use Django admin's templates (`admin/base_site.html` with `admin.site.each_context`), so they look like Django admin. In Django admin itself the request tables are view-only (no add, change or delete), because a status set there would skip granting the role and the email; the queue is the only way to decide. If the email can't be queued, the decision stays saved and the admin is told to write to the applicant.
  - `search_rabbis` (the Haskamos filter) lists only users with the rabbi role, so a pending or rejected applicant's profile is never shown as a rabbi.
  - accounts' application and status pages call `approvals.services` (§6.2.2.5 names `approvals.services.submit_rabbi_request`), while approvals calls `accounts.services` to grant the role. Both go only through services (D-006). This is a deliberate exception to §6.1's "accounts depends on nothing": §6.2.2.5 itself has accounts' signup call approvals, so the two apps call each other's services.
- Why: ~~A rabbi's account only ever has rabbi pages, so no role switching is needed to keep the Maaser tools out of his view, and it matches §8.4.~~ Changed 2026-11-29 by D-YOSEF-stacked-roles: a rabbi is also a member and may use the Maaser tools. Signing up first and applying second keeps one signup form and its email checks for everyone.
- Where in code: `apps/accounts/signup.py` (`applying_for`), `apps/accounts/forms.py` (`RabbiApplicationForm`), `apps/accounts/views.py` (`rabbi_application_view`, `pending_view`), `apps/accounts/login.py` (`redirect_after_login`), `apps/accounts/services.py` (`submit_member_signup`, `grant_role`, `save_rabbi_profile`, `emails`, `notify_user`, `search_rabbis`), `apps/accounts/tasks.py` (`send_notice`), `apps/approvals/services.py`, `apps/approvals/views.py`, `apps/dashboards/views.py`, `config/settings/base.py` (`SUPPORT_EMAIL`), `templates/accounts/rabbi_signup.html`, `templates/accounts/rabbi_application.html`, `templates/accounts/pending.html`, `templates/approvals/queue.html`, `templates/dashboards/admin.html`, `tests/integration/test_rabbi_request.py`, `tests/unit/test_search_rabbis.py`

## D-042: The listing shows every charity until something can publish one


- Date: 2026-11-12
- Decided by: builder, pending CEO/COO confirmation
- Status: Active
- Design doc ref: §6.2.3
- Decision: `charities.repositories.DjangoCharityRepository` takes `published_only`, default `False`, so the listing reads all charities. It flips to `True` when the admin approval queue lands, since that queue is what calls `publish_charity` (D-038). The option is a constructor argument, not a setting or a class attribute, so the behaviour is explicit at the call site and testable in both directions.
- Why: D-038 makes `is_visible` the visibility switch and gives every charity `False` by default. Nothing calls `publish_charity` yet, because the admin approval queue is not built. Reading `is_visible` literally would render an empty listing and make the tracer bullet unverifiable. This is a deliberate, temporary departure from D-038 and it is undone by one argument when the queue exists.
- Where in code: `apps/charities/repositories.py` (`published_only`), `apps/charities/views.py` (`listing`)

---

## D-YOSEF-accounts-login: Accounts: one signup, roles requested after, and how login is protected

- Date: 2026-11-14
- Decided by: CEO (Yosef)
- Status: Active, except the admin point: superseded by D-YOSEF-admin-superuser on 2026-11-15
- Design doc ref: §6.2.1, §6.2.2, §7.1.1, §8.3, §8.4
- Decision:
  - Sign-in is username and password through Django's built-in auth. Google sign-in may be added later alongside it.
  - ~~There is one signup for everyone, at `/accounts/signup/`. It creates the user and the `member` role, so every account is a member. There is no "pick a role" page and no guest version of the rabbi or owner forms.~~ Changed 2026-11-22 by D-YOSEF-rabbi-signup: `/accounts/signup/` is the member signup; a rabbi signs up on his own page with his own email.
  - ~~A logged-in user asks for an extra role at `/accounts/rabbi-signup/` or `/accounts/owner-signup/`. Both require login, take no user id in the URL (the user comes from the session), and end pending until an admin approves.~~ Changed 2026-11-22 by D-YOSEF-rabbi-signup: these pages are guest signups that create an account waiting for an admin.
  - The other accounts URLs are `/accounts/login/`, `/accounts/logout/`, `/accounts/pending/` and `/accounts/choose-dashboard/`. These are flat, hyphenated names under the D-009 prefix.
  - ~~"Admin" means `User.is_staff`, read through a `User.is_admin` property. It is not a role row and not a new column.~~ Changed 2026-11-15 by D-YOSEF-admin-superuser: `User.is_admin` is `is_superuser`.
  - Login looks usernames up with `LOWER(username)`, which uses the `user_username_ci_uniq` index (D-032). Django's `iexact` compiles to `UPPER(...)` on PostgreSQL and scans the whole table.
  - Five failed logins for a username lock that username for one hour. Until then the message is only "wrong username or password". During the lock even the right password is refused.
  - Login is rate limited per client IP with a token bucket: 20 tokens, one added every 3 seconds. Over the limit the request gets 429 before any password check. The client IP comes from `X-Forwarded-For` only when the request arrives through Caddy.
  - Every page or service that takes an object id checks that the current user may access that object, with a test showing another user is refused. Access is checked in code, not with PostgreSQL row-level security.
- Why: One signup keeps the email check in a single place and drops the guest/logged-in duplicates of each form. Roles added later go through the same pending approval as the doc describes. Password hashing is deliberately slow (about 0.07 s per try in local testing), so refusing over-limit requests before the check protects the server. The lockout protects each account from guessing.
- Where in code: `docs/DECISIONS.md` (this entry); later `apps/accounts/` (backend, services, views, urls), `config/settings/base.py`, `config/urls.py`

## D-YOSEF-sql-params: Queries take user input only as parameters

- Date: 2026-11-14
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: not in design doc
- Decision: Database queries go through the Django ORM, which sends user input to PostgreSQL as separate parameters, never pasted into the SQL text. If raw SQL is ever needed, it uses `cursor.execute(sql, params)` or `QuerySet.raw(sql, params)` with placeholders (`%s`), never f-strings, `+` or `%` formatting. `QuerySet.extra()` and `RawSQL` are not used. Ruff enforces this with rules S608, S610 and S611; as of 2026-11-14 no app code uses raw SQL.
- Why: A query built from text the user typed can be turned into a different query (SQL injection), e.g. a username of `' OR 1=1 --`. Parameters make the input data, never code.
- Where in code: `pyproject.toml` (`[tool.ruff.lint] select`), `tests/unit/test_auth_backend.py` (injection-shaped usernames are refused)

## D-YOSEF-shared-cache: Django's cache lives in PostgreSQL

- Date: 2026-11-15
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §6.2.1.8 (lockout); not otherwise in design doc
- Decision: The caches are `DatabaseCache`: `default` in the table `django_cache` (rate-limit buckets), and `login` in `login_cache` (login failures and locks). A DatabaseCache over its MAX_ENTRIES deletes its alphabetically lowest keys whether or not they have expired, so locks get their own table, where a flood of other keys can't delete them. Both tables are made by one `manage.py createcachetable`, not by a migration, so every database (local, CI, production) needs that command run once after `migrate`. Django's test runner runs it on the test database automatically.
- Why: The login lockout and rate limit (D-YOSEF-accounts-login) keep counters in the cache. Django's default per-process memory cache would give each Gunicorn worker its own counters and lose them on restart, multiplying the allowed tries. PostgreSQL is already in the stack; Redis would add a service. Switching later is one settings change.
- Where in code: `config/settings/base.py` (`CACHES`), `README.md` (setup steps), `tests/unit/test_cache.py`

## D-YOSEF-admin-superuser: A MaaserMart admin is a superuser

- Date: 2026-11-15
- Decided by: CEO (Yosef)
- Status: Active. Replaces the "Admin means `User.is_staff`" point of D-YOSEF-accounts-login.
- Design doc ref: §5.2.2, §6.2.1
- Decision: `User.is_admin` is `is_superuser`, Django's highest level: every permission, everywhere. The founders (Yosef, Shaul, Benjamin) are superusers. `is_staff` alone only lets someone into `/django-admin/`, limited to the permissions they are given, and does not make them a MaaserMart admin. So a helper, such as a technical supporter, can be given `is_staff` to fix data without seeing the approval queue or the admin dashboard.
- Why: Asked during review of PR #12. With `is_staff`, giving anyone access to `/django-admin/` would also have made them a full admin in the app.
- Where in code: `apps/accounts/models.py` (`User.is_admin`), `tests/unit/test_find_role.py`

---

## D-YOSEF-username-letters: Usernames may use any alphabet, and lookalikes are allowed

- Date: 2026-11-29
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: not in design doc
- Decision: A username may use letters of any alphabet (Django's `UnicodeUsernameValidator`). One that only looks like a taken username, e.g. "yosef" with a Cyrillic "о", is a different username and is allowed.
- Why: Yosef: a lookalike can't log in to the other account, and nothing ties the two accounts together.
- Where in code: `apps/accounts/signup.py` (`SignupForm.username`), `tests/integration/test_signup.py`

## D-YOSEF-member-signup: Member signup checks everything first, then confirms the email with a typed 6-digit code

- Date: 2026-11-15
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §6.2.2, §8.4 (resolves the open question "Email verification method": typed code, not a link)
- Decision:
  - `/accounts/signup/` takes username, email, password and a terms tick. `/accounts/signup/verify/` takes the code. The account does not exist until the right code is typed; then it is created with the `member` role (both rows or neither) and the user is logged in and sent where login would send them.
  - Step 1 checks, cheapest first, with nothing written or sent until all pass: the fields and Django's password rules; 5 signups an hour per client network (a form with mistakes doesn't count); username and email not taken ignoring capitals (D-032); 3 code emails an hour per inbox, where aliases of one inbox (`+tags`, and dots or googlemail.com for Gmail) count as one. The page says when a username or email is taken, as §6.2.2.8 asks.
  - The code is 6 digits from `secrets`, lasts 15 minutes and allows 5 tries; the fifth wrong try throws it away. Tries are counted in the `login` cache under a random id per code, with a PostgreSQL advisory lock so parallel guesses can't each count as the first; a used code can't be tried again. Each client network also gets 10 code tries, then one a minute. A new code gets a new id (fresh tries and clock) and counts toward the 3 emails an hour.
  - The pending signup (username, email, password hash, code) waits in the session, which is stored in the database (§8.4: "Verification code lives in Django session"). The plain password is never kept.
  - The email goes through a Celery task (§4.14). The terms paragraph is a placeholder until real terms are written.
- Why: A typed code keeps the user on one tab and matches §6.2.2. Checking first means a refused signup costs no email and no password hash. The limits stop guessing codes and stop anyone using signup to flood an inbox. These emails are account (transactional) emails, so no separate email consent is asked; marketing email would need its own opt-in.
- Where in code: `apps/accounts/signup.py`, `apps/accounts/services.py` (`submit_member_signup`, `enqueue_signup_code`), `apps/accounts/tasks.py`, `apps/accounts/views.py`, `templates/accounts/signup*.html`, `tests/integration/test_signup.py`

## D-081: AWS environment: RDS, SQS and SES in us-east-2

- Date: 2026-11-13
- Decided by: Benjamin (AWS environment owner); open to CEO override by a later entry
- Status: Active
- Renumbered: was D-044 until 2026-12-01, when the December review (#90) found
  that ID naming both this decision and the listing's rating in the same file.
- Design doc ref: §4.9, §4.12, §4.14, §4.16
- Decision: All AWS resources live in us-east-2 (Ohio), the region AWS assigned to the account at sign-up, which it does not let us change. The code's us-east-1 defaults are overridden through `.env`.
  - RDS: instance `maasermart-db`, PostgreSQL 16 (matching dev and CI, D-005), db.t4g.micro, 20 GB gp3, encrypted, 1-day automated backups, deletion protection on. Database `maasermart`, master user `maasermart_admin`. It is publicly accessible, but security group `maasermart-db-sg` admits port 5432 only from listed IPs, one /32 per person. RDS requires SSL (`rds.force_ssl`), which psycopg uses by default. `migrate` was applied at the migrations on `main` as of f07f9e0. Never run `seed` against it.
  - SQS: standard queue `maasermart-tasks` (visibility timeout 300 s, 20 s long polling, SSE on). After 5 receives a message moves to the dead-letter queue `maasermart-tasks-dlq` (kept 14 days). This is §4.16's limit on how many times a task is tried.
  - SES: domain `maasermart.com` verified with Easy DKIM (3 CNAMEs) and a `_dmarc` TXT record (`p=none`) in Namecheap DNS. Production access granted (out of the sandbox). Django sends through SES SMTP as IAM user `maasermart-ses-smtp`, whose only permission is `ses:SendRawEmail` from `*@maasermart.com`. Sender: `MaaserMart <no-reply@maasermart.com>`.
  - Secrets (the RDS password and the SMTP login) live only in `.env` and are shared privately by the AWS owner (D-004).
- Why: The design doc names RDS, SQS with Celery, and SES but leaves out region, sizing and limits. These choices keep cost low (§4.9), give email a bounded retry (§4.16), keep mail out of spam folders, and limit what a leaked SMTP password could do.
- Where in code: `.env.example`, `config/settings/prod.py` (pending: the Celery queue settings, see the PR)

---

## D-043: Seeded charity images use the artwork already in the repo


- Date: 2026-11-13
- Decided by: CEO (Yosef), asked for directly
- Status: Active (supersedes D-024)
- Design doc ref: not in design doc
- Decision: The dev seed gives every charity one of the twelve SVGs in `static/charities/img/`, cycling through them by index, instead of pointing at an external placeholder host. `image` holds a repo-relative path such as `charities/img/charity-04.svg`, so the template serves it through `{% static %}` the way a real uploaded path would be served.
- Why: D-024's placeholders rendered as grey rectangles with the text "600x400", which read as broken. Only every third charity got one at all, so 133 of 200 rows had no image. The repo already ships twelve distinct images that nothing referenced. This also exercises the relative-path branch of the listing template, which the external URLs never touched, and removes a network dependency from dev.
- Where in code: `apps/dashboards/management/commands/seed.py` (`IMAGE_PATHS`), `apps/charities/templates/charities/listing.html`

---

## D-044: The listing shows each charity's average rating and review count


- Date: 2026-11-13
- Decided by: CEO (Yosef), asked for directly
- Status: Active
- Design doc ref: §5.2.15, §5.3, §6.2.3
- Decision: Every card in the charity listing shows the charity's average rating and how many reviews it has. §5.3 has the listing page show "average rating", so that number is on the card, and the count goes with it because an average alone hides whether it is based on one review or fifty. Both are derived from REVIEW on read — nothing is stored, per §5.3's "derive data" rule — and a charity with no reviews shows "No reviews yet" instead of "0 out of 5", which would read as a rating of zero rather than no rating. The average is shown to one decimal. The repository annotates the page query with `Count`/`Avg` so the listing still costs no extra round trip, and the card carries the pair as `ReviewSummary(count, average)` where `average` is `None` when there are no reviews.
- Why: §5.3 names an average rating on the list page but says nothing about a count, the empty state or rounding. Deriving both values keeps them from going stale when a review is written or edited.
- Where in code: `apps/charities/contracts.py` (`ReviewSummary`), `apps/charities/repositories.py` (`DjangoCharityRepository.page`, `_to_card`), `apps/charities/templates/charities/listing.html`, `static/css/site.css`, `tests/unit/test_repositories.py`, `tests/unit/test_template_contract.py`

## D-045: The charity listing filters by six groups, with the shape the doc gives them


- Date: 2026-11-13
- Decided by: CEO (Yosef), asked for directly; built by the filter branch
- Status: Superseded by D-046 on 2026-11-13, for the parameter-name correction and the min_rating range rule
- Design doc ref: §6.2.4 (Filter — FR 2), §8.5 (UC-03)
- Decision: `charities.services.list_charities` takes an optional `filters` mapping and narrows the listing by **six** of §6.2.4's seven groups: `domain`, `location`, `haskama_rabbis`, `min_rating`, `min_reviews`, `min_approving_haskamas`, `max_disapproving_haskamas` — that is all seven, with `haskama_rabbis` present in shape but unpopulated (see the sub-decision below). Values repeat inside a group (OR) and groups combine (AND), exactly as §6.2.4 says; setting any filter returns page 1. The groups mean, precisely:
  - `domain`, `location`, `haskama_rabbi`: repeatable **ids** (`?domain=2&domain=5`), not names. A raw value that names no row is ignored rather than rejected, the same way the listing already treats a junk `page`. Ids because names are not keys: D-032 makes LOCATION unique on (name, region, country), so a name alone can point at several locations.
  - `min_rating`: a minimum **average star rating, 1–5 inclusive**, the scale `REVIEW.rating` holds and the one D-044 prints on the card ("4.5 out of 5"). There is no "no minimum" value: clearing the group is what clears it. A value off the scale is clamped into it and the sidebar says so (D-046). A charity with no reviews has no average, so it does not match a `min_rating` filter.
  - `min_reviews`: minimum `ReviewSummary.count`, the number D-044 already shows on the card.
  - `min_approving_haskamas` / `max_disapproving_haskamas`: minimum and maximum counts of `HASKAMA` rows with verdict `approve` / `disapprove`.
  - `0` is a real value for `min_reviews`, `min_approving_haskamas` and `max_disapproving_haskamas` ("no reviews", "no disapprovals"). An absent `max_disapproving_haskamas` is no cap, because absence cannot mean zero without ruling out every charity that has one.
- Sub-decision — `haskama_rabbis` returns nothing today: `HASKAMA` is queried in its real shape (`verdict`, `rabbi_user_id`), but the **option list** it needs is `accounts.services.search_rabbis`, which §6.2.4 names and which does not exist yet. Until it does, the group's options are empty and its parameter matches nothing; the query path is written and covered by a test with direct `HASKAMA` rows, so wiring the search in changes no other code. Asked for this way: "include whatever tables it needs in real form, but there happens to be no data, so you will have to give that result."
- Sub-decision — no `is_visible` filtering while D-042 stands: as of 2026-11-13 the listing shows charities that are not yet admin-approved (D-042), and the CEO's instruction is that every filter applies the same way, so rating, review and haskama counts are read from all charities' rows, published or not. Repositories filter on `is_visible` only through their existing `published_only` argument, so the day the approval queue flips it, the filters narrow with the listing and nothing else changes.
- Sub-decision — a location's label is its full identity: because a name is not unique, both the card chip and the filter checkbox label show name, region and country ("Lakewood, New Jersey, USA"), never the name alone.
- Sub-decision — a rabbi's option carries RABBI_PROFILE's two parts: `RabbiOption` holds `display_name` and nullable `title` (§5.2.3) and joins them into a label ("Rabbi Yosef Cohen", or the name alone when the title is empty), the same shape `LocationOption` uses, so the formatting rule lives in `charities` where the template is and not in whichever app supplies the list. Its `id` is the **user** id, because `HASKAMA` stores `rabbi_user`.
- Why: §6.2.4 fixes the groups, their URL parameter names and the OR/AND rule but leaves the rating scale, the meaning of zero, the identity of a domain/location/rabbi value and the empty-state behaviour unstated, and those choices decide the URL shape, which is expensive to change once links are shared. Picking ids and a 1–5 scale keeps the filter page, the cards and §5.2.15 saying the same thing.
- Where in code: `apps/charities/contracts.py` (`CharityFilters`, `DomainOption`, `LocationOption`, `RabbiOption`), `apps/charities/services.py` (`list_charities`, `list_domains`, `list_locations`, `list_rabbis`), `apps/charities/repositories.py` (`CharityRepository`, `DjangoCharityRepository`), `apps/charities/views.py` (`_read_filters`), `apps/charities/templates/charities/filters.html`, `tests/unit/test_filter_service.py`

---

## D-046: Filter audit corrections: the rabbi parameter is singular, an out-of-range rating filters nothing, and a chosen zero still shows


- Date: 2026-11-13
- Decided by: CEO (Yosef) and Platform Lead, on the filter-branch audit
- Status: Active
- Design doc ref: §6.2.4 (Filter — FR 2)
- Decision: Four corrections to D-045, three of which change what is built:
  - The Haskamos group's URL parameter is `haskama_rabbi` — singular, exactly as §6.2.4 writes it — not `haskama_rabbis` as D-045 recorded. The group's internal name stays `haskama_rabbis` (one rabbi filters by their id, several filter by several); only the URL surface is the doc's spelling. D-045 is superseded for its parameter-name and rating-range text, and stays active for everything else.
  - A `min_rating` outside 1–5 is **clamped into the scale, once, where the URL is read**, and the correction is shown instead of being silent: the sidebar's input displays the value actually applied and a note beside it says "Kept between 1 and 5; using 5." D-045's original clamp was invisible, which is what made `?min_rating=99` surprising; the problem was the silence, not the saturating.
  - The Haskamos group's values are **ids**, not the usernames §6.2.4's parameter line mentions. Ids survive a rabbi renaming their public name, match the other repeatable groups, and are what `accounts.services.search_rabbis` will feed the sidebar; the doc's "username" was a design note, not a contract. Decided here because D-045 asserted ids without saying the doc names usernames.
  - A chosen `0` in `max_disapproving_haskamas` (or any numeric group) renders as `0`, not as a blank box: the sidebar now carries an explicit `is_set` per group rather than inferring "set" from a truthy value.
  - This entry first said an out-of-range rating would be *ignored* rather than clamped, and that was built and reviewed. The CEO then chose clamping: "clamp it, but make it clear." Clamping therefore stands, and the audit finding is answered by making the correction visible. `clamp_rating` in `filters.py` is the one place it happens, so the query, the sidebar's input and the page links cannot disagree, and `sidebar_groups` receives the raw numbers `requested_numbers` read so it can compare and say what changed.
  - The repeatable groups' option lists scroll inside the panel (`.filters__options`, capped at 14rem) instead of growing without bound, so a real, thousands-row location list cannot push the Apply button off the page. The group table also collapsed into one `Group` entry per filter, keyed by URL parameter, so the code no longer keeps three lists that must agree.
- Why: The audit found the parameter spelling diverging from the doc and two behaviours (the clamp, the blank-zero) that worked today but would break the moment rendering or clamping changed. The option lists were the one unbounded read on the page.
- Where in code: `apps/charities/filters.py` (`GROUPS`, `Group`, `clamp_rating`, `requested_numbers`, `sidebar_groups`, `is_set`), `apps/charities/repositories.py` (`_narrowed`), `apps/charities/views.py`, `apps/charities/templates/charities/filters.html`, `static/css/site.css` (`.filters__options`), `tests/unit/test_filter_service.py`, `tests/unit/test_filter_repository.py`, `tests/unit/test_views.py`

---

## D-047: The filter sidebar scrolls as a whole, so its last groups stay reachable


- Date: 2026-11-14
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §6.2.4 (Filter — FR 2)
- Decision: The sidebar is bounded to the viewport and scrolls inside itself: `max-height: calc(100vh - 5.5rem)` with `overflow-y: auto` on `.listing__sidebar`. D-045 and D-046 bounded each option list (`.filters__options`, 14rem), but the seven groups together are taller than a viewport, so reaching the bottom groups meant scrolling the results off the page while the pinned panel stayed where it was. Below 48rem the sidebar sits above the results, so its own scroll and its pinning are both switched off there.
- Why: the panel's last groups were unreachable for a reader who was reading the results, and the only way to them was to scroll away from the page.
- Where in code: `static/css/site.css` (`.listing__sidebar`, and the 48rem reset), `tests/unit/test_template_contract.py` (the rule is read from the stylesheet the page loads, as D-037's nav test does)

---

## D-048: Sort offers §6.2.5's seven orders, with `sort` and `direction` in the URL


- Date: 2026-11-14
- Decided by: builder, pending CEO/COO confirmation
- Status: Active (amended by D-050 for the trending formula and D-053 for how a changed dropdown is applied)
- Design doc ref: §6.2.5 (Sort — SRS FR 3), §5.2.21 (Derived Values), §6.4.3 (Trending), §6.1 (dependencies)
- Decision: The listing's sort is a `CharitySort` value — a mechanism plus a direction — read from the URL and passed to `charities.services.list_charities(repository, filters, sort, page, page_size)`. §6.2.5 fixes the mechanisms and that each has both directions, but not the parameter values, the default direction, or what several of the orders count, so those are settled here:
  - The URL is `?sort=<mechanism>&direction=<asc|desc>`. The mechanisms, in dropdown order, are `alphabetical`, `trending`, `popular`, `rating`, `haskamos`, `newest` and `updated`. `direction` is `asc` or `desc`.
  - `alphabetical` starts A→Z and is the default; every other mechanism starts high→low. When `sort` is absent the mechanism is alphabetical. When `sort` is present but names no mechanism, the whole choice falls back to alphabetical A→Z, which is §6.2.5's "when nothing recognizable is input, or when nothing is input, it defaults to alphabetical a->z". A `direction` that is absent or not `asc`/`desc` falls back to the chosen mechanism's default direction, the same way §6.2.4's filter groups ignore junk values.
  - The dropdown is a GET form that carries `page_size` and the active filters but never `page`, so choosing a sort lands on page 1 (§6.2.5). Changing the dropdown submits it immediately with no `direction` (D-053), so the new mechanism starts in its default direction and the two buttons' labels always describe the order they will apply. The two direction buttons are submits named `direction`, so they pick the mechanism shown in the dropdown and the clicked direction in one action. Pagination links, the page-size form, the jump form and the filter form carry the sort, so neither control silently drops the other; the filter protocol keeps the sort and vice versa (D-045).
  - The default sort adds no parameters to a URL. `alphabetical` ascending is treated as the default even when written out, so a page-size form or pagination link round-trips to the shortest equivalent address.
  - Ties break alphabetically, A→Z, as §6.2.5's failure path says, then by id so a page boundary cannot repeat or skip a row. The tiebreak is not reversed when the primary order is descending: "latest first" with two equal timestamps still reads A→Z.
  - `trending` is §6.4.3's score, with the two windows read as non-overlapping: 3 × the charity's EVENT rows in the last 7 days plus 2 × its EVENT rows 8–30 days ago. "Past" is measured from the request time, in UTC (D-010). D-050 settled the buckets; this entry first recorded the literal double count.
  - `popular` is the total number of EVENT rows for the charity (§5.2.21's "visit count is derived from events"), of every action: views, link clicks, rejections and charity updates.
  - `rating` is the average REVIEW.rating (D-044's number), not the review count. Charities with no reviews have no average and sort last in **both** directions: no rating is not a low rating.
  - `haskamos` counts **approving** HASKAMA rows only. §6.2.4 already separates approving from disapproving haskamos, and a disapproval is not an endorsement, so it does not raise a charity's position.
  - `newest` is CHARITY.created, which D-017 made required. §6.2.5 lists NEW_CHARITY_REQUEST among the tables read, but §6.1 does not make approvals a dependency of charities; the request and the charity are created in the same transaction (§6.2.2), so the charity's own timestamp says the same thing without a cross-app read.
  - `updated` is the latest EVENT for the charity with action `charity_updated` (§5.2.20's `(charity_id, action, created)` index is built for exactly this), falling back to CHARITY.created when the charity has no such event. It is not read from EDIT_REQUEST or APPROVAL_REQUEST: §6.2.5 lists them, but §6.1 makes approvals depend on charities, not the reverse (D-006). Every save of a charity records a `charity_updated` event through charities' own service (D-052), so edits are included without reading another app's tables.
  - EVENT metrics are ordered in the listing's one database query through subquery expressions exported by `events.services` (`event_count`, `trending_score`, `last_changed`). Charities never imports the EVENT model or queries its table, so D-006 holds. This follows UC-03's implementation constraint that sorting uses Django's `annotate` rather than sorting rows in Python after paging.
- Why: §6.2.5 settles the behaviour but leaves the URL, the defaults and four ambiguous counts open, and the URL is expensive to change once links are shared. The choices keep the sort page and the cards saying the same thing: rating means the average already printed on each card, haskamos means the approving count §6.2.4 already distinguishes from a disapproval, and updated means the same "last change" event trail D-039 writes.
- Where in code: `apps/charities/sorting.py` (`MECHANISMS`, `CharitySort`, `from_query`, `query_pairs`, `sort_form`), `apps/charities/services.py` (`list_charities`, `Page.sort`, `Page.query`, `Page.clear_filters_query`), `apps/charities/repositories.py` (`DjangoCharityRepository.page`, `_with_sort_values`, `_ordered`), `apps/charities/views.py` (`listing`), `apps/charities/templates/charities/{listing,sort,sort_state,state}.html`, `apps/charities/templates/charities/filters.html`, `static/css/site.css`, `apps/events/services.py` (`event_count`, `trending_score`, `last_changed`), `tests/unit/test_sorting.py`, `tests/unit/test_sort_repository.py`

---

## D-049: Seeded charities get distinct names


- Date: 2026-11-15
- Decided by: CEO (Yosef), on the sort-branch audit
- Status: Active
- Design doc ref: not in design doc (§5.2.2's name field, D-013)
- Decision: The dev seed samples a prefix/word pair without replacement from the full 8 × 26 grid, so all 200 seeded charities have different names. `CHARITY.name` stays non-unique in the schema (D-013); the pool only guarantees the sample is large enough (208 pairs for 200 rows) and `random.sample` fails loudly if the counts ever outgrow it, rather than quietly repeating a name.
- Why: the old seed drew each part independently, so the local database held six "Lev Chaim" and five "Tomchei Torah". Paging a rating-ordered listing then repeated a name on two pages, which reads as a paging bug until you check the ids, and ties across 185 rows made the alphabetical tiebreak look broken. Names are also the only thing a developer eyeballs while working on the listing.
- Where in code: `apps/dashboards/management/commands/seed.py` (`NAME_WORDS`, `NAMES`), `tests/integration/test_seed.py`

---

## D-050: Trending counts each event once: 3 for this week, 2 for days 8–30


- Date: 2026-11-15
- Decided by: CEO (Yosef), on the sort-branch audit
- Status: Active (amends D-048's `trending` bullet)
- Design doc ref: §6.4.3 (Trending)
- Decision: `events.services.trending_score` scores `3 × EVENT rows in the last 7 days + 2 × rows 8–30 days ago`. The month bucket excludes the week instead of repeating it, so one event is worth 3 or 2, never 5. The 30-day outer window and the weights are unchanged, as is the UTC measurement from the request time (D-010).
- Why: §6.4.3's wording ("multiplying events in the past week by 3 and events in the past month by 2") is ambiguous because the week is inside the month. D-048 first built the literal reading, then left it pending confirmation. The CEO chose non-overlapping buckets: a score that counts one visit twice makes a single busy day outweigh a month of steady activity, and it would have been copied by recommendations and owner stats.
- Where in code: `apps/events/services.py` (`trending_score`), `tests/unit/test_sort_repository.py` (`TrendingSortTest`)

---

## D-051: Every card shows the activity values the activity orders sort by


- Date: 2026-11-15
- Decided by: CEO (Yosef), on the sort-branch audit
- Status: Active
- Design doc ref: §5.3, §6.2.5 (Sort — SRS FR 3), §5.2.21 (Derived Values)
- Decision: Every card in the listing shows three activity values alongside the rating: the charity's total EVENT count, its count of **approving** HASKAMA rows, and the date of its last change. `CharityCard` carries them as `ActivitySummary(events, approving_haskamas, last_changed)`, annotated in the same page query. `last_changed` is the latest `charity_updated` EVENT, falling back to CHARITY.created, so the value is never empty. The rating row stays as D-044 defined it; the three values sit below the domain/location chips, labelled "N events", "N haskamas" and "Last changed <date>". §5.3 names only the average rating, so these are additions to the doc's list, not replacements.
- Why: sorting by trending, most popular, most haskamos or most recently updated reorders the list, but the cards showed none of those numbers, so a reader could not check the order and two charities with equal counts were indistinguishable from a bug. Showing all three, rather than only the one being ordered by, keeps the card stable while the reader changes the sort and lets them compare the values that place a charity. The cost is two extra subqueries per page row (event count and latest update) plus the haskama count the page now always aggregates; the pagination `COUNT` still reads none of them.
- Where in code: `apps/charities/contracts.py` (`ActivitySummary`, `CharityCard.activity`), `apps/charities/repositories.py` (`_with_activity_values`, `_narrowed`, `_to_card`), `apps/charities/templates/charities/listing.html`, `static/css/site.css` (`.charity-card__activity`), `tests/unit/test_repositories.py`, `tests/unit/test_template_contract.py`

---

## D-052: Every save of a charity goes through a service and records `charity_updated`


- Date: 2026-11-15
- Decided by: CEO (Yosef), on the sort-branch audit
- Status: Active (resolves the open question of 2026-11-14; extends D-039)
- Design doc ref: §6.1, §5.2.17, §5.2.21, §6.2.5
- Decision: Any save that changes a charity — an approved edit, an owner edit, an admin form save, a publish or a hide — records one EVENT with action `charity_updated` and the acting user, in the same transaction as the change. Field saves go through `charities.services.update_charity`, which accepts only `EDITABLE_FIELDS` (`name`, `tagline`, `description`, `image`), locks the row, writes only the fields that actually differ, and records one event; it is the one door for a future edit flow. `is_visible` stays outside it and changes only through `publish_charity`/`hide_charity` (D-038, D-039). Creating a charity is not a change, so it records no event, the same as the factories and the seed (D-022). A save with no change writes nothing and records nothing (D-041). The Django admin's change form now routes its scalar edits through `update_charity`, so it no longer bypasses the event trail.
- Why: D-048's "most recently updated" order and §5.2.21's derived date read the latest `charity_updated` EVENT, and nothing else — charities cannot read EDIT_REQUEST (D-006). The audit's issue #10 asked only about approved edits, but confirming that alone would still leave admin and owner saves invisible to the order. Making every save use one service gives the later edit flow a single, audited write path instead of a rule it has to remember.
- Known gap: a change to a charity's domains or locations through the admin form's multi-selects still saves without an event, because those rows are written by the through tables after `save_model`. The edit-request flow (§5.2.8) is field-based, so no product path does this today; it is filed as a task for the edit-flow work, together with whether `update_charity` should accept membership changes.
- Where in code: `apps/charities/services.py` (`EDITABLE_FIELDS`, `update_charity`, `_set_visible`), `apps/charities/admin.py` (`CharityAdmin.save_model`), `tests/unit/test_charity_services.py`, `tests/integration/test_charity_admin.py`

## D-053: A changed sort dropdown applies at once, and Enter takes the same path


- Date: 2026-11-15
- Decided by: CEO (Yosef), on the sort-branch audit
- Status: Active (amends D-048's dropdown paragraph)
- Design doc ref: §6.2.5 (Sort — SRS FR 3)
- Decision: The sort form carries `data-sort-form`, and `static/js/sort.js` submits it both on `change` and on Enter in the dropdown. Both paths call `form.submit()` with no submitter, so no `direction` value is sent and the server uses the chosen mechanism's default direction. The inline `onchange` handler is gone. With JavaScript off, the form still works as before: the visitor picks a mechanism and clicks a direction button, while Enter in the dropdown would still take the first button (ascending) — that fallback is inherent to the form's button order and is not worth a hidden control.
- Why: the dropdown alone submitted nothing, so picking a mechanism looked broken until the visitor also clicked the highlighted "current" direction; and Enter in a `<select>` activates the first submit button, giving trending, popularity, rating, haskamos, newest and updated ascending — the opposite of their documented default. §6.2.5 only requires the dropdown and two direction buttons, so a small script on the existing controls fits the doc; `form.submit()` rather than an Apply button keeps the control at two parts.
- Where in code: `apps/charities/templates/charities/sort.html`, `static/js/sort.js`, `tests/unit/test_template_contract.py`

---

## D-054: The listing search: a `q` term with two advanced options, over name and tagline


- Date: 2026-11-17
- Decided by: builder, pending CEO/COO confirmation
- Status: Active
- Design doc ref: §6.2.6 (Search — SRS FR 4), §6.2.2 (signup search), UC-03 (§8.5)
- Decision: The listing's search is a `Search` value — a term plus the advanced options that shape how it is matched — read from the URL and passed to `charities.services.list_charities(repository, filters, sort, page, page_size, search)`. §6.2.6 fixes that there is a bar, a submit, advanced options, and that page 1 is shown with filters and sort still on, but it names neither the URL parameters nor the matching rules, so those are settled here:
  - The URL is `?q=<term>` plus one parameter per option, `whole_words=1` and `tagline=1`. `q` is the conventional short search parameter; the options are named for what they switch on. Exactly two options are built, the two §6.2.6 names as examples: matching whole words only, and searching the tagline as well as the name. Adding one is one entry in the `OPTIONS` table in `apps/charities/search.py`.
  - The term is matched against the name, case-insensitively, as a substring (`icontains`), which is §6.2.2's "searches the name column" and UC-03's "case-insensitive search". §6.2.6's "searching in the tagline" adds the tagline to the fields searched, OR-ed with the name, so a charity is kept when either column matches; it does not replace the name.
  - "Full words only" matches the term as one contiguous piece of text bounded by word boundaries (`iregex` with `\y...\y`, the term escaped so it is text, not a pattern). A multi-word term has to appear as typed, in that order; the doc says nothing about tokenizing, and splitting the term would make an address's meaning harder to predict. A term that is blank or only whitespace is no search at all: the listing shows every charity, and the options are dropped with it, since they cannot narrow anything.
  - The default search stays off the tagline, so an empty advanced panel and a plain term mean the same address today and after more options are added.
  - Search and the six filter groups AND together (a search does not clear the filters), and page 1 of a search is shown because the search bar form sends no `page`; a URL with an explicit `page` still keeps it, the same rule as the filter and sort forms (D-045, D-048, N5). Every other control on the page — the sort form, the filter form, the pagination links, the page-size form, the jump form and the Clear-filters link — carries the search as hidden inputs or query pairs, so none of them can silently drop the term. The search bar itself carries the filters and the sort, so a search does not silently reorder or unfilter.
  - The advanced options sit behind a `<details>` toggle that opens when one is on, the same no-JavaScript pattern the filter sidebar uses, so the visitor can see why the results are narrowed differently than the term alone would explain.
  - Nothing-found is its own message, following §6.2.6: "No charities match that search." when only the search is on, "No charities match that search and those filters." when both narrow, keeping the two older messages (N6) for filters-only and for an empty database.
- Why: §6.2.6 names the behaviour but leaves the URL, the matched columns and the meaning of "full words" unstated, and the URL is expensive to change once links are shared. The choices make the search read the same columns the listing displays, keep the doc's "filters and sort remain on" literally true, and fit the existing controls' protocol — every form on the page replays the whole view state, and only a deliberate control change resets the page.
- Where in code: `apps/charities/search.py`, `apps/charities/services.py` (`list_charities`, `Page.search_pairs`), `apps/charities/repositories.py` (`_search_condition`), `apps/charities/views.py`, `apps/charities/templates/charities/{search,search_state,listing,filters,sort,state}.html`, `static/css/site.css` (`.search`), `tests/unit/test_search.py`, `tests/unit/test_search_repository.py`, `tests/unit/test_services.py`, `tests/unit/test_views.py`

---

## D-055: Schema audit corrections (review uniqueness, listing indexes, ledger rules, batch index)


- Date: 2026-11-17
- Decided by: Platform Lead (schema and platform owner), applying `docs/AUDIT-2026-11-17.md` (D1–D4, D6)
- Status: Active
- Design doc ref: §5.2.15, §8.6, UC-05, §5.2.18, §5.2.5, §7.1.6
- Decision: Four schema changes, all enforced by constraints so no writer can drift:
  - REVIEW gets a unique `(charity, author)` constraint, closing the open question of 2026-11-13: the reviewer form still blocks duplicates in its service, but the database now forbids them too, so a second review of the same charity by the same member is impossible no matter which writer lands first. No cleanup migration was needed: no production data exists, and the seed and factories never create a duplicate.
  - CHARITY gets btree indexes on `(name, id)` and `(created)`, the two columns every listing page orders by (the default alphabetical order, and the `newest` order, D-048). Both orders were sequential scans with a top-N sort even for a limit-20 read.
  - TRANSACTION.amount must be greater than zero (check constraint), and TRANSACTION.date is required and defaults to today. A maaser ledger has no zero or negative amounts, and a ledger line without a date cannot be ordered or totalled per period.
  - APPROVAL_REQUEST gets a `(batch_id, status)` index, the lookup §7.1.6's batch queue uses, replacing the per-request batches the seed used to create. The seed now batches its requests ~10 per shared `batch_id`, so the queue screen has real batches to decide in dev.
- Why: Each is a rule the doc states or implies but the schema did not enforce, and all four get more expensive to apply once rows exist.
- Where in code: `apps/charities/models.py` (`Review.Meta.constraints`, `Charity.Meta.indexes`), `apps/approvals/models.py` (`ApprovalRequest.Meta.indexes`), `apps/tools/models.py` (`Transaction.amount`, `Transaction.date`), `apps/dashboards/management/commands/seed.py` (`BATCH_SIZE`), migrations `charities/0002_*`, `approvals/0002_*`, `tools/0002_*`, `tests/unit/test_models.py`

## D-056: Charity writes: cleared fields are NULL, and an image is only what the card can render


- Date: 2026-11-17
- Decided by: Platform Lead, applying `docs/AUDIT-2026-11-17.md` (B2, B7, B8, D5, B4, B5, B6, B9)
- Status: Active
- Design doc ref: §5.2.9 (CHARITY), §6.2.14 (charity addition), §6.2.4 (filter), §6.2.6 (search)
- Decision: The charity write and read edges now enforce these rules:
  - A cleared optional field is stored as `NULL`, never as `""`. `tagline`, `description` and `image` are normalised at the one door (`update_charity`) and in the admin form, so `description = ""` and `description IS NULL` cannot both mean "absent" (D-013). The seed and factories already write `NULL`.
  - `Charity.image` is validated at write time: a repo-relative path under `static/` (what D-043 seeds) or an absolute http(s) URL whose host is listed in the new `CHARITY_IMAGE_HOSTS` setting. Anything else is refused, and the template re-checks with one filter so a row written before the rule cannot load an arbitrary third-party image or a path that escapes `static/`. The default allowlist is empty (repo paths only); a host entry starting with `.` allows subdomains.
  - The admin's add form publishes the charity it creates (D-038: an admin-added charity is already approved). Its approval record still needs `approvals.services.submit_new_charity`, which charities may not call under D-006, so it is filed as work for the approvals queue rather than reached across the app boundary.
  - The admin's change form refuses to save a changed field that `update_charity` does not apply, instead of reporting success while dropping the value.
  - Every numeric filter group is clamped into the bounds its meaning allows (a count cannot be negative), and the sidebar's correction note is built from that group's own bounds instead of always describing the star scale.
  - A search term longer than 100 characters is dropped, like a junk `page`, so an over-long URL cannot become a huge `ILIKE` pattern. A repeated `q` explicitly keeps the last value.
- Why: Each was a place where the code accepted a value it could not honour, or stored two encodings of "absent". Validating at the write edge keeps the template, the filters and the future edit flow reading one meaning.
- Where in code: `apps/charities/services.py` (`NULLABLE_FIELDS`, `validate_image`, `_clean_value`, `update_charity`), `apps/charities/admin.py` (`save_model`, `CharityAdminUnappliedFieldError`), `apps/charities/templatetags/charity_images.py`, `apps/charities/filters.py` (`CLAMPS`, `clamp_number`, `_adjusted_note`), `apps/charities/search.py` (`MAX_TERM_LENGTH`, `from_query`), `apps/events/services.py` (`record_event`), `config/settings/base.py` (`CHARITY_IMAGE_HOSTS`), `.env.example`

## D-057: The charity page is `/charity/<id>/`; it writes the events popularity reads; hidden history counts for nothing


- Date: 2026-11-17
- Decided by: Platform Lead, applying `docs/AUDIT-2026-11-17.md` (M3, M4, M9, DOC3, A1)
- Status: Active
- Design doc ref: §6.2.7 (charity page), §5.2.21 (visit/clicks), §6.2.10 (member history)
- Decision: Three decisions the audit forced to be made before this page was built:
  - The charity page is `/charity/<id>/`, as CLAUDE.md already stated and D-009's prefix rule supports. §6.2.7's bare `/charity_id/` was ambiguous; the listing coupon now links here, so the `href="#"` cards are gone. It also has a counted outbound-link route `/charity/<id>/link/<link_id>/` that records a `link_click` EVENT and redirects (only http(s) targets), so "popularity" stops reading only seeded rows.
  - The page records a `view` EVENT for every visit, attributed to the signed-in user or `NULL` for a visitor (§5.2.17 allows both). This is the lowest-cost way to give §5.2.21's visit count and D-048's `popular`/`trending` orders real traffic; the listing page does not write views, because showing 20 cards is not 20 visits.
  - An EVENT the member hid from their own history (D-060, previously `hidden_by_user`) counts for nothing: the listing's event count, the `popular` order and the `trending` score all filter it out. Hiding is a statement that an event should not be remembered, so it must not quietly keep moving a charity up the ranking. `last_changed` is unaffected, since `charity_updated` events are never hidden.
- Why: The page was the largest missing feature the audit named (M3), and its details (the URL, what events it writes, whether hidden rows count) were all open. Building the page without deciding them would have shipped dead links and noise-driven orders.
- Where in code: `apps/charities/urls.py` (`detail`, `link`), `apps/charities/views.py` (`detail`, `link_redirect`), `apps/charities/services.py` (`get_charity_page`, `get_link_url`), `apps/charities/repositories.py` (`detail`, `link_url`, `CharityPage`), `apps/charities/templates/charities/detail.html`, `apps/charities/contracts.py` (`CharityPage`), `apps/events/services.py` (`event_count`, `trending_score`), `tests/unit/test_charity_page.py`, `tests/unit/test_repositories.py`

## D-058: The Haskamos group is fed by `accounts.services.search_rabbis`


- Date: 2026-11-17
- Decided by: Platform Lead, applying `docs/AUDIT-2026-11-17.md` (M6)
- Status: Active (resolves the open question of 2026-11-13; completes D-045's sub-decision)
- Design doc ref: §6.2.4 (Filter), §5.2.3 (RABBI_PROFILE)
- Decision: `accounts.services.search_rabbis` now exists, so the Haskamos filter finally has an option list (M6). It returns every rabbi with a profile, optionally narrowed by a term against the display name and the account name, as `RabbiIdentity(user_id, display_name, title)` — the same identities the charity page uses for haskama attribution. The filter's option ids are **user** ids (D-045, audit Q3), and the sidebar's "Rabbi search is not available yet" note is gone.
- Why: The group was the only filter a visitor could see that could not work; the empty-note that said so was a placeholder for this service, and this entry clears it.
- Where in code: `apps/accounts/services.py` (`search_rabbis`, `RabbiIdentity`), `apps/charities/repositories.py` (`DjangoFilterOptionsRepository.rabbis`), `apps/charities/filters.py` (`EMPTY_NOTES`), `tests/unit/test_charity_page.py` (`RabbiOptionsTest`)

## D-059: The listing only publishes once; the detail page hides what the flag hides


- Date: 2026-11-17
- Decided by: Platform Lead, applying `docs/AUDIT-2026-11-17.md` (M5, Q2)
- Status: Active
- Design doc ref: §5.2.1 (CHARITY.is_visible), D-042, D-038
- Decision: `is_visible` is now enforced at read time wherever a repository is told to publish only (listing rows and the charity page both filter it; D-042's flip is a view flag, D-038's switch is the column). Nothing in the app publishes yet because the approval queue that drives publication is Phase 1; until then the views pass `published_only=False` on purpose, so the listing stays the whole dataset as Phase 0 has always shown it. Q2's answer: when the flag flips, filters, search and sort read *published* charities only, because D-042's wording is about what a visitor may see, not a separate analytics channel; if the dashboards ever need hidden-charity numbers they will read them through their own (approvals-side) queries.
- Why: The audit listed M5 because enforcement lived only in comments. Wiring it now, while the flag still reads False, is the cheap version; the alternative — a fourth read path that special-cases hidden charities — is exactly the divergence D-038 exists to prevent.
- Where in code: `apps/charities/repositories.py` (`_rows`, `detail`), `apps/charities/views.py` (`published_only`)

## D-060: The nav advertises only shipped pages; error pages are first-class templates


- Date: 2026-11-17
- Decided by: Platform Lead, applying `docs/AUDIT-2026-11-17.md` (B1, S4, M8, A1, A3, SEC2)
- Status: Active
- Design doc ref: §7.2 (nav), D-026, D-027, D-035 (error pages deferred to Phase 1)
- Decision: The nav is built by a context processor (`apps/support/context_processors.nav`) that resolves URL *patterns* and renders a link only for a page that exists. Posting `/accounts/logout/` is a form while that route exists and nothing otherwise. The `<h2>`-before-`<h1>` heading order was fixed in the listing templates, cards got names (A3), a skip link targets `<main id="main">`, and the nav carries `aria-label="Main"`. 403/404/500 templates extend `base.html`. The `hx-headers` CSRF attribute is gone until an HTMX interaction needs it (SEC2).
- Why: A nav link is a promise; the old bar made eight promises to seven 404s, and no test could see it because the tests asserted the same literals. Building links from patterns makes a renamed route fail loudly at render time instead of surfacing later as a dead link, and the context processor keeps that honest without hand-maintained URL lists in templates.
- Where in code: `templates/base.html`, `apps/support/context_processors.py`, `templates/{403,404,500}.html`, `tests/integration/test_base_template.py`

## D-061: Performance budget for the listing: cached option lists, deferred HTMX, manifest assets, first/last pagination


- Date: 2026-11-17
- Decided by: Platform Lead, applying `docs/AUDIT-2026-11-17.md` (P1, P2, P3, P5, B3)
- Status: Active
- Design doc ref: §6.2.x (listing), D-026
- Decision: (P1) The domain and location option lists are cached for 60 seconds per process (LocMem, in the `options` cache alias so `default` stays the shared PostgreSQL cache of D-YOSEF-shared-cache); a new option appears to an admin within a minute, and a busy directory stops reading two full tables per request. (P2) HTMX is `defer`red. (P3) Production uses `ManifestStaticFilesStorage`, so assets get versioned names and deploys bust caches; deploys must run `collectstatic` (Caddy serves `STATIC_ROOT`, already the prod story). (P5) Pagination gained first/last jump links when far from an edge, a charities count above the list, and the count is skipped for pages beyond the obvious bound (B3's one-snapshot page+count). No page size, TTL or query strategy beyond this until a load test says otherwise (D-025).
- Why: The audit measured six queries on every listing request and a render-blocking 50 KB script. Each fix is a one-line decision point (TTL, defer, storage backend, jump threshold of 3) that is cheap to revisit.
- Where in code: `config/settings/base.py` (CACHES), `config/settings/prod.py` (STORAGES), `apps/charities/repositories.py` (option cache), `apps/charities/services.py` (`Page` jump properties), `apps/charities/templates/charities/listing.html`, `templates/base.html`

## D-062: Production ships a CSP and HSTS preload; the seed admin password is never public


- Date: 2026-11-17
- Decided by: Platform Lead, applying `docs/AUDIT-2026-11-17.md` (SEC1, SEC4)*
- Status: Active
- Design doc ref: §4.12 (security)
- Decision: (SEC1) Production serves `Content-Security-Policy: default-src 'self'; img-src 'self' https:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'` from a middleware, except on `/django-admin/` paths where the admin's inline styles would be blocked; HSTS max-age defaults to one year and preload is on, because a sub-year max-age with preload would be refused by the preload list. Both are env-overridable (`CONTENT_SECURITY_POLICY`, `DJANGO_SECURE_HSTS_SECONDS`). (SEC4) `manage.py seed` no longer creates `admin`/`admin`; it generates a random password (printed once), or honours `ADMIN_SEED_PASSWORD`. The other dev users keep `password` (factories are dev tooling, D-022).
- Why: Preload is a commitment (hard to leave) and CSP is a runtime header — both should be decided, not accidental. The seed already refuses non-empty databases (D-030), but a known default *admin* credential is the one thing D-030 cannot defend if both guards ever fail.
- Where in code: `apps/support/middleware.py`, `config/settings/prod.py`, `apps/dashboards/management/commands/seed.py`, `config/settings/base.py` (`ADMIN_SEED_PASSWORD`)

## D-063: django-auditlog leaves the app until a model actually registers


- Date: 2026-11-17
- Decided by: Platform Lead, applying `docs/AUDIT-2026-11-17.md` (S9), resolving the open question of 2026-11-11
- Status: Superseded by D-088, which registers the models and so brings django-auditlog back. Kept for the record (M1: this entry still said "removed" while the package was installed and registered).
- Design doc ref: §4.15.1.2, D-052, D-039
- Decision: django-auditlog is removed from the dependency list, `INSTALLED_APPS` and `MIDDLEWARE`. The open question stays open in substance — which models get audit logging, deferred to Phase 1 — but a package that creates tables on every migration and wraps every request must earn its place by actually registering one. When Phase 1 registers CHARITY (D-052's note: the events trail says who/when; auditlog would add which fields changed), the package returns with a one-line `register`, which is the reversal cost.
- Why: No registered model means not one row will ever be written; the cost (migration surface, per-request middleware) was being paid for a plan.
- Where in code: `pyproject.toml`, `config/settings/base.py`

## D-064: Small cleanliness items from the audit: loggers, protocols, one brand colour, honest factory defaults


- Date: 2026-11-17
- Decided by: Platform Lead, applying `docs/AUDIT-2026-11-17.md` (S2, S3, S5, S6, S8, A2, A4, M6)
- Status: Active
- Decision: (S2) `seed.py` imports `tests` lazily inside the command, so a production artifact that ships `apps/` only still imports cleanly; the command stays dev-only (D-022, D-030 documents it). (S3) The service layers now have module loggers and log the error paths that used to swallow. (S5) `FilterOptionsRepository` is a `Protocol`, and the sidebar's service functions are typed with it. (S6) The two near-identical brand blues became one `--brand-blue` custom property and the duplicate `.jump__input` rule is gone. (S8) `ReviewFactory.rating` and `HaskamaFactory.importance` default to fixed values. (A2) Disabled pagination steps are dimmed `<span>`s again — no `aria-disabled` on a thing nothing can focus. (A4) One `:focus-visible` rule site-wide, with a white ring on the blue current states.
- Why: Each is the root fix the audit named — the seed's import is now after its guards, the loggers exist before the first production 500, the protocol matches the listing's, the stylesheet cannot drift into two blues, and a factory default of "random" stopped being a flaky-test landmine.
- Where in code: `apps/charities/{services,repositories}.py`, `apps/events/services.py`, `apps/dashboards/management/commands/seed.py`, `static/css/site.css`, `tests/factories/charities.py`

## D-065: `django-admin/`'s login is accepted without a lockout, for now


- Date: 2026-11-17
- Decided by: Platform Lead, applying `docs/AUDIT-2026-11-17.md` (SEC3)
- Status: Active (accepted risk, revisit with the accounts login branch)
- Design doc ref: §4.12, D-008
- Decision: `/django-admin/` keeps Django's own login and gets no rate limiting or account lockout in Phase 0. What protects it is that it is staff-only (`is_staff`), reachable only behind D-008's deliberate URL, and that no staff account exists in production until one is created by hand. The rate-limit middleware the accounts login branch brings (`D-YOSEF-accounts-login`) must also cover `django-admin/login/`, at which point this entry is superseded rather than kept.
- Why: The audit's alternative was "cover it in the same middleware or document that staff-only access makes it acceptable". There is no middleware here to cover it with, and inventing a second, weaker throttle for one URL ahead of the real one is the kind of divergence D-038 exists to prevent. Recording the risk with the trigger that closes it is the honest option.
- Where in code: `config/urls.py` (the `/django-admin/` route), `config/settings/base.py` (auth backends unchanged)

## D-066: Tests measure coverage on every run; three CSS tests read the stylesheet through a parser


- Date: 2026-11-17
- Decided by: Platform Lead, applying `docs/AUDIT-2026-11-17.md` (T1, T2, T3)
- Status: Active
- Decision: (T1) `pytest` now measures coverage of `apps/` and `config/` on every run and fails below 85%; the current figure is ~93%, so the gate is a floor, not a target, and it is edited in `pyproject.toml`, not in CI. `*/migrations/*` is excluded because generated code is not behaviour. (T2) The three tests that grepped `site.css` with a regex now resolve a property for a selector through `tests/support/css.py`, which merges blocks in source order, ignores at-rules it cannot evaluate, and ignores comments; the sidebar test also asserts the class is on the rendered page. Media queries and specificity are still not evaluated — a DOM measurement is the only full check, and there is no browser in the test suite. (T3) `tests/unit/test_views.py` is split into five files by feature, with the old path left as a docstring that says where each went.
- Why: An unmeasured suite answers "is this path covered?" by reading; a CSS regex answers "is the rule in the file?" rather than "does it apply?"; and one 750-line test file makes a reviewer hunt. Each fix is one commit now, and expensive later.
- Where in code: `pyproject.toml` (`--cov`, `[tool.coverage.*]`), `tests/support/css.py`, `tests/unit/test_css_helper.py`, `tests/unit/test_views_{listing,sort,filter,clamp,search}.py`

## D-067: The listing's three state modules stay separate until a fourth state exists


- Date: 2026-11-17
- Decided by: Platform Lead, applying `docs/AUDIT-2026-11-17.md` (S1, S7, Q4)
- Status: Superseded by D-068 on 2026-11-17 (the trigger fired: it was the last open audit finding and the per-form test now covers the risk this entry was waiting on)
- Decision: `filters.py`, `sorting.py` and `search.py` keep their own frozen value object, `from_query`, `query_pairs`, `query_string` and form dataclass; they are not collapsed into one `PageState`. The repeated shape is real, but the three modules encode three different rules (clamping, mechanism/direction pairing, term length and advanced options), and collapsing them is a rewrite of five modules, six templates and every listing test with no behaviour change — the worst kind of change to make under an audit deadline. The trigger to revisit: a fourth URL state (a date range, or a saved search) or the first "form forgot an include" bug, whichever comes first. Q4 (accent-insensitive search) stays open: it changes `Search`, not the page state, and needs a Postgres extension decision.
- Why: The audit ranked it a Medium smell, not a defect; every other finding in this audit that *was* a defect is fixed. Recording the deferral with the trigger keeps it a decision instead of a lost note.
- Where in code: `apps/charities/{filters,sorting,search,services}.py`

## D-068: The listing's URL state is one value, `PageState` (supersedes D-067)


- Date: 2026-11-17
- Decided by: Platform Lead, on comtai#39, applying `docs/AUDIT-2026-11-17.md` (S1, S7)
- Status: Active (supersedes D-067's deferral; D-067's reasoning is kept below for the record)
- Design doc ref: §6.2.4–6.2.6 (the listing's controls), UC-03 (a shareable address)
- Decision: `apps/charities/state.py` holds the whole address as one immutable `PageState` — the search, the filters, the order, and the page/page_size window. One table (`PARTS`) states the order the parts are read in and written in; one `pairs()` / `query_string()` joins them; `Page` carries a single `state` instead of three pair-bundles stapled together by hand. One template partial (`state.html`) writes the whole result set as hidden inputs and takes a `skip` naming the slice the form owns, so the default is "everything" and forgetting is visible. The three feature modules keep their own rules (`from_query`, `query_pairs`, the clamp tables, the mechanism pairing, the term matching); they lost only their duplicate `query_string`, which was the third copy of the same `urlencode` call (S7). Page-size bounds and `page_count` moved here too, because a page size is part of the address.
- Why: D-067 deferred this as a Medium smell with a trigger. The trigger is that it was the last finding in the audit without a disposition, it is a deletion rather than an addition (218 lines added, 226 removed, excluding this entry and the new tests), and the risk it was deferred for is now covered: `EveryFormCarriesTheWholeStateTest` requests the listing and asserts, per form, which slices it carries, so a form that drops one fails loudly. Every existing page test passed unchanged, and the addresses the tests pin stayed byte-identical — the two things that would have made this refactor unsafe.
- Where in code: `apps/charities/state.py` (new), `apps/charities/services.py` (`Page`, `list_charities`), `apps/charities/views.py`, `apps/charities/templates/charities/state.html` (and the three `*_state.html` partials it replaces), `tests/unit/test_page_state.py`, `tests/unit/test_template_contract.py`

## D-069: Search stays case-insensitive and accent-sensitive


- Date: 2026-11-17
- Decided by: CEO (Yosef), answering the audit's Q4 on task #42
- Status: Active (closes the audit's Q4; supersedes nothing)
- Design doc ref: §6.2.6 (search), UC-03 ("case-insensitive search")
- Decision: The search matches case-insensitively and does **not** fold accents. No `unaccent` extension, no normalised column, no fuzzy matching. Verified against the dev database (200 charities) that every term matches the same set in all three cases in **both** search modes — "Chesed", "chesed" and "CHESED" each return the same 29 rows, whole-word included.
- Why: Nobody types accents in real life, so a reader searching "chesed" for a charity registered as "Chésed" is the unusual case, not the common one; the extension would cost a migration, defeat the `name` index (Postgres does not mark `unaccent` immutable), and buy a narrowing that real readers rarely need. If the seeded or imported data ever *does* carry accents, the cheaper fix is at the write side — normalise the name on save — not at the read side, because that keeps one spelling in the database and the search simple. That write-side change is not made here; it needs its own decision if accented names appear.
- Where in code: `apps/charities/search.py` (`lookup`, `pattern` — unchanged), `apps/charities/repositories.py` (`_search_condition` — unchanged), `tests/unit/test_search_repository.py` (`test_the_name_is_matched_case_insensitively`, `test_whole_words_is_case_insensitive_too`)

## D-070: The app checks and starts its RDS instance through the AWS API, and never waits for it inside a request


- Date: 2026-11-22
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §4.9 (Database Hosting, and the ~$200/year budget)
- Decision: The deployed database is the RDS instance named by `RDS_INSTANCE_ID`, and that instance is stopped whenever the site is idle. Since a stopped instance cannot answer a query about whether it is up, both questions — is it running, and start it — go through the AWS API (`DescribeDBInstances`, `StartDBInstance`) via boto3, never a shell-out to `aws rds`. A middleware (`DatabaseWakeMiddleware`) applies the answer, and it is installed only when `RDS_INSTANCE_ID` is set, so local Postgres and the test suite never call AWS. It is inserted immediately after `SecurityMiddleware` and before `SessionMiddleware`, because the session store's first act is a query. Specifics:
  - The status answer is cached: 60s for `available`, 10s for anything else, so the common case costs one API call per process per minute rather than one per request, and a page polling during a start still sees the change.
  - Only `stopped`, `starting` and `stopping` hold a request. Every other status — `available`, `backing-up`, `modifying`, and whatever RDS names next — is treated as reachable and the query is the judge. A whitelist of healthy statuses would turn an unfamiliar one into an outage the gate invented.
  - A stopped instance is started, and the visitor gets `503` with `Retry-After` and a page that reloads itself (`templates/503.html`, extending `base.html` like every other page). **The request does not wait.** Starting an instance is instance recovery and takes minutes to hours; a held Gunicorn worker is capacity lost long after the database is back, and the browser would have given up first anyway.
  - An `OperationalError` from the view re-asks AWS with the cache bypassed. If the instance is `stopped`/`starting` the request becomes the waiting page, after starting it if needed and dropping the dead connection. If the instance is `available` the error is re-raised: bad credentials, a full disk and too many connections all raise `OperationalError`, and starting an instance that is already running fixes none of them. Converting those into "still waking up" would hide a real fault behind a loop that never ends.
  - An AWS failure — denied, throttled, unreachable — fails **open** and is logged, because it says nothing about the instance and failing closed would let a credential problem take the site down by itself. A wrong identifier (`DBInstanceNotFound`) is a configuration error and raises.
  - `manage.py wake_db [--wait]` is the CLI half: `migrate`, `seed` and deploys are not requests, so this is the one place the gate blocks, and a person is watching it. It is the one caller that asks **strictly** (`RdsInstance.refresh(strict=True)`): a request has the query behind it as the real judge, but a command that printed `available` because its `DescribeDBInstances` was denied would hand the operator a connection timeout as the next thing they see, so an unreadable status is a `CommandError` naming the setting to check.
  - `DATABASES["default"]` gains `connect_timeout=5` and `CONN_HEALTH_CHECKS=True`: a stopped instance ignores a connection rather than refusing it, so an untimed connect hangs a worker, and a `CONN_MAX_AGE` socket that died when the instance stopped would otherwise fail the first request after a wake-up.
- Why: The budget is about $200 a year and an RDS instance billed by the hour is most of it, so the database cannot run when nobody is looking; §4.9 already puts the host on a developer's laptop, which leaves the application as the only component present to start it. The design constraint fixes that the check and the start use the AWS API. What this entry settles is the part the constraint leaves open: the waiting belongs in a command and a self-reloading page, not in a request, and "the database is down" has to be decided by the AWS status rather than by any error that happens to be an `OperationalError`. It lives in support because §6.1's nine apps are fixed (a tenth is a stack change), support depends on nothing, and the CSP middleware is already there (D-062).
- Region: `AWS_REGION` defaults to `us-east-2`, where the instance, SQS and SES live (D-081), so a missing env var points at the real resources instead of an empty region.
- Cache: the gate keeps its last answer in the per-process `rds` cache alias, not `default`, because `default` lives in PostgreSQL (D-YOSEF-shared-cache) and the gate must work while the database is stopped.
- Where in code: `apps/support/rds.py` (`RdsInstance`), `apps/support/middleware.py` (`DatabaseWakeMiddleware`), `apps/support/management/commands/wake_db.py`, `templates/503.html`, `templates/base.html` (`extra_head`), `config/settings/base.py` (`RDS_INSTANCE_ID`, `AWS_REGION`, `DATABASE_WAKE_*`, the `DATABASES` options and the `MIDDLEWARE` insert), `tests/unit/test_rds_wake.py`, `tests/unit/test_database_wake.py`, `tests/unit/test_wake_db_command.py`, `tests/unit/test_database_settings.py`

## D-071: The dev seed uses real charities and never fabricates reviews or haskamas


- Date: 2026-11-22
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: D-030 (dev seed), D-049 (no repeated names), D-043 (repo-local images)
- Decision: `manage.py seed` draws its charities from a curated `REAL_CHARITIES` list rather than generated name pairs. Names, taglines, causes, locations and about/donate links are taken from each organization's own site or a charity registry; users and view/click events are still generated, but reviews and haskamas are not. A fabricated review or rabbinic endorsement of a named real organization is a false statement about that organization, not harmless demo data. The list is dev seed data, not a vetted guide for donors.
- Why: The original seed produced plausible-looking but invented charities and endorsement links. Once the directory shows real organizations, the same generated endorsements attach a donor's name or a rabbi's approval to a real party who never gave it. Keeping the rest of the generated activity preserves the listing, filter, trending and admin-queue demos without asserting anything untrue about a named charity.
- Where in code: `apps/dashboards/management/commands/seed.py` (`REAL_CHARITIES`, `SeedCharity`, `seed()`), `tests/integration/test_seed.py`

## D-072: Help and report tickets: a guest verifies their email in support, and the report form looks charities up through charities' services


- Date: 2026-11-23
- Decided by: Platform Lead (Shaul)
- Status: Active
- Design doc ref: §6.3 (Tickets), §6.1 (support depends on nothing), SRS FR 18 and FR 19
- Decision: `/support/help/` and `/support/report/` are each one form posted back to itself; the pressed button names the step. Specifics:
  - **A signed-in user** just writes and sends; the ticket's `submitted_by` is the account and the reply goes to the account's address.
  - **A guest** types an address and presses Verify; a 6-digit code is emailed through Celery and SES. The pending code lives in the session as an HMAC (keyed by `SECRET_KEY`), lasts 15 minutes and allows 5 tries. Once it matches, the session holds the address as verified and the Send button is enabled. Codes per address are capped at 5 an hour across all sessions, so the form cannot flood someone's inbox.
  - The check is support's own (`apps/support/verification.py`), not accounts' signup code: §6.1 lets support depend on nothing, and no account is created here.
  - `TICKET` gains `email` (the guest's verified address; empty for a signed-in user), `response` and `responded` (the admin's emailed answer and when it was sent; used by the ticket queue). Exactly one of `submitted_by` or `email` is set, enforced in `services.py`.
  - **The report form picks a charity** by name through `charities.services.find_charities_by_name` and `get_charity_choice`, which return `CharityChoice(id, name)`, never a model row. This adds **support → charities** to §6.1's dependencies. The charity page's "Report this charity" link arrives with the charity chosen (`?charity=<id>`).
- Why: §6.3 says a guest's email "must be verified", and the wireframes put a Verify button beside the field, so the code has to work before the ticket exists. Reusing accounts' signup verification would make support depend on accounts and would tie the two flows together for no gain. A report is about one charity, so the form has to find one; the only owner of charity rows is charities, and asking its services is the D-006 way to do that.
- Where in code: `apps/support/verification.py`, `apps/support/tasks.py`, `apps/support/services.py`, `apps/support/views.py`, `apps/support/urls.py`, `apps/support/templates/support/`, `apps/support/migrations/0002_ticket_email_response.py`, `apps/charities/services.py` (`CharityChoice`, `find_charities_by_name`, `get_charity_choice`), `apps/charities/templates/charities/detail.html`, `config/urls.py`, `tests/unit/test_support_tickets.py`, `tests/unit/test_prod_settings.py` (Celery now discovers a task)

## D-073: The admin ticket queue, and a ticket always keeps the address its reply goes to


- Date: 2026-11-23
- Decided by: Platform Lead (Shaul)
- Status: Active (amends D-072's `TICKET.email`)
- Design doc ref: §7.3.10 (Admin ticket queue: `get_tickets`, `resolve_ticket`), §6.3 (Tickets failure paths), §5.3 (TICKET index on status and created)
- Decision: `/admin/tickets/` lists every ticket that is not closed: unanswered first, then oldest first. The (status, created) index serves that order. Only admins (`is_admin`) may open it; a visitor is sent to log in and anyone else gets a 403. Each card has a reply box and two buttons:
  - **Send reply** saves the answer (`response`, `responded`, `responded_by`, status `responded`) and emails it. The ticket stays in the queue until it is closed.
  - **Close** sets status `closed` and `closed`. Text typed in the box is sent as a final reply first.
  - The email is queued in `transaction.on_commit`, so an answer that rolls back is never sent. If it still fails after 3 retries, the ticket stays answered and the task logs an ERROR with the ticket id (§6.3).
  - **`TICKET.email` is now always set.** For a guest it is the verified address, as before. For a signed-in user it is the account's address when they filed. D-072 had left it empty for them.
  - The Django admin's front page links to the queue (`templates/admin/index.html`).
- Why:
  - With `TICKET.email` empty for signed-in users, the reply could only be addressed by reading USER through the `submitted_by` foreign key. D-034 makes cross-app foreign keys schema-only, and §6.1 lets support depend on nothing. Copying the address when the ticket is filed keeps support self-contained.
  - It also means the answer goes where the person was when they asked. The cost is that a later change to the account's email is not followed.
  - "Open tickets" (§7.3.10) is read as not closed. A replied ticket can still need a second answer, so only Close removes it.
- Where in code: `apps/support/services.py` (`get_tickets`, `resolve_ticket`, `TicketCard`), `apps/support/tasks.py` (`send_ticket_reply`), `apps/support/views.py` (`ticket_queue`, `resolve`), `apps/support/admin_urls.py`, `apps/support/templates/support/ticket_queue.html`, `templates/admin/index.html`, `apps/charities/services.py` (`get_charity_choices`), `config/urls.py`, `tests/unit/test_ticket_queue.py`

## D-074: Maaser tools: signing in is the member check, entries are added and removed, and an overpayment is shown but never carried forward


- Date: 2026-11-23
- Decided by: Platform Lead (Shaul)
- Status: Active
- Design doc ref: §6.3.1 (Maaser Tools), §6.4 (Maaser Calculator), §6.3 (failure path "Negative maaser balance"), §6.1 (tools depends on nothing), §5.2.18 (TRANSACTION), SRS FR 20–22; paths from D-027
- Decision: The tools pages are `/tools/` (what is owed, with links), `/tools/maaser/` (the calculator), `/tools/income/` and `/tools/donations/` (each a history list with an add form and a Remove button per row). Specifics:
  - **Members only means signed in.** Every account gets the `member` role at signup (D-YOSEF-accounts-login), so `login_required` is the check. Tools does not call `accounts.services.find_role`, because §6.1 lets tools depend on nothing.
  - **The calculator** is `round(income / 10, 2) − donations`, using all of the member's rows, clamped at zero (§6.3). When donations exceed what is due, the page says by how much, but the excess is never counted against future income.
  - **Entries:** the amount must be above zero, to the cent, and fit Decimal(12, 2). The date defaults to today and may not be in the future: a future donation would lower what is owed today. An optional note is kept. Remove deletes only the member's own row; another member's id gets a 404.
  - **Not built yet** (cheap to add later, D-025): editing an entry in place, linking a donation to a charity (`TRANSACTION.charity`, which would add a tools → charities dependency), per-period totals, and paging the history.
  - `tools.services` exposes `add_transaction`, `list_transactions`, `delete_transaction`, `maaser_summary` and `maaser_owed`. Each takes the member's user id and returns dataclasses, never model rows, so the member dashboard can show the owed figure.
- Why: §6.3.1 asks for service functions that add transactions and calculate maaser owed. §6.4 gives the formula, and §6.3 names the clamp. Removing an entry is the smallest fix for a typo. Tying a donation to a charity is the one choice that changes §6.1's dependencies, so it waits until someone asks for it.
- Where in code: `apps/tools/services.py`, `apps/tools/views.py`, `apps/tools/urls.py`, `apps/tools/templates/tools/`, `config/urls.py`, `static/css/site.css`, `tests/factories/tools.py`, `tests/unit/test_maaser_tools.py`, `tests/integration/test_base_template.py` (its "unbuilt route" example is now `/dashboard/`)

## D-075: The chatbot reaches its model through a swappable provider, and looks things up through read-only tool calls


- Date: 2026-11-23
- Decided by: Platform Lead (Shaul)
- Status: Active
- Design doc ref: §6.3.2 (Chatbot), §6.1 (chatbot owns no models), §6.3 (chatbot failure paths)
- Decision: The model behind the chatbot is a setting, not code. Specifics:
  - **Providers.** `apps/chatbot/providers/` defines provider-neutral `Message`, `Tool`, `ToolCall` and `Reply`, and an abstract `ChatProvider.complete(messages, tools) -> Reply`. Built in: `openai` (default model `gpt-4o-mini`), `deepseek` (`deepseek-chat`) and `fake` (no network; echoes the question, or plays back a script in tests). Both real ones share one OpenAI-compatible class, since DeepSeek uses the same wire format.
  - **Switching** is `CHATBOT_PROVIDER` (a built-in name, or the dotted path of any `ChatProvider` subclass, so a new vendor plugs in without editing the chatbot), `CHATBOT_MODEL` (empty means the provider's default), `CHATBOT_TIMEOUT_SECONDS` (30), and the key in `<NAME>_API_KEY` (`OPENAI_API_KEY`, `DEEPSEEK_API_KEY`). The default is `fake` everywhere except production, where it is `openai`; tests always use `fake`.
  - **No SDK.** Requests go through the standard library, so no vendor package is added and each provider is one small class.
  - **Errors.** Every failure is a `ProviderError` saying whether a retry may help (timeouts, 429, 5xx) or not (a bad key, a malformed reply). An unknown provider or missing key is a `ProviderConfigError`. The caller turns either into §6.3's "couldn't get an answer" state; the message is for the logs only.
  - **Retrieval (RAG) is tool calling.** `apps/chatbot/loop.py` offers the model read-only tools, each a thin wrapper over another app's `services.py`, and runs what it asks for: never SQL, never model rows. Unknown tools, unknown or missing arguments and failing lookups go back to the model as an error result, not a crash. Each result is cut at 6,000 characters. After 4 rounds the model is asked once more with no tools, so it must answer. The loop totals rounds, tools called and tokens for the usage log (§3.4.2).
  - **Not built here:** the tools themselves, the system prompt, the Celery task, the panel and the usage cap. They come with the chatbot panel.
- Why: The Platform Lead asked for a model-agnostic chatbot with OpenAI and DeepSeek implementations, where the model decides what to fetch from the database. Tool calling lets the model fetch only what a question needs, instead of every charity being packed into each prompt, and keeps the app boundaries of D-006, since each lookup is a service call.

## D-076: The chatbot panel: a corner panel that polls, jobs kept in the cache, and read-only lookups into charities and tools


- Date: 2026-11-23
- Decided by: Platform Lead (Shaul)
- Status: Active
- Design doc ref: §6.3.2 (Chatbot), §6.1 (chatbot exposes `enqueue_question` and `poll_status`; owns no models; depends on nothing structural), §6.3 (chatbot failure paths), §7 (a corner icon opens a panel on each page), §3.4.2 (usage logging), D-035 (network retry), D-062 (CSP)
- Decision: The chatbot is usable by every signed-in member. Specifics:
  - **Panel.** `base.html` puts a native `<details>` in the corner for signed-in users; htmx loads `/chatbot/` into it the first time it opens. No Alpine and no inline script, because production's CSP (D-062) allows neither eval nor inline JS; the small behaviour left (empty the box after sending, Enter to send, scroll to the newest message) is in `static/js/chat.js`. Guests see no panel.
  - **Endpoints** (§7's inventory has none, so they are fixed here): `/chatbot/` (the panel), `POST /chatbot/ask/`, `GET /chatbot/status/<task_id>/` (the polling endpoint) and `POST /chatbot/clear/`. All require login. The pending bubble re-polls every second until it is answered or failed.
  - **Jobs live in the default cache** (`apps/chatbot/jobs.py`). The SQS transport has no result backend, and the default cache is database-backed and shared by the web processes and the worker, so the chatbot still owns no models and needs no migration. A job expires after an hour. The task id is a random UUID, and `poll_status` answers only the member who asked; anyone else gets a 404 (§6.3).
  - **Failure paths, as §6.3 lists them.** A queue failure says "Could not submit, try again". A timeout, rate limit or vendor 5xx is retried twice (2 s, then 4 s) before the bubble says "couldn't get an answer". A bad key, a missing configuration or an empty reply fails at once. A job still pending after `CHATBOT_ANSWER_SECONDS` (120) is failed when polled, so a stopped worker never leaves the bubble polling forever.
  - **Usage cap.** `CHATBOT_DAILY_LIMIT` (30) questions per member per UTC day, counted in the cache once a question is queued. Past it the panel says "You've reached the chatbot limit".
  - **Conversation.** The session keeps the last 6 exchanges and sends them with each question, so follow-ups work. "Clear conversation" forgets them. Questions are cut to 1,000 characters.
  - **Lookups** (`apps/chatbot/lookups.py`): `search_charities` (name, domain, location, sort; at most 5), `get_charity` (description cut to 1,200 characters, 3 recent reviews, haskamos), `list_domains`, and `my_maaser`, which is bound to the asking member's id on the server so the model cannot ask for anyone else's figures. This adds two dependencies §6.1 does not list: chatbot → charities (`search_charities`, `get_charity`, `domain_names` in charities' services) and chatbot → tools (`maaser_summary`). Both are read-only service calls. The charity lookups use `published_only=False`, like the listing, until D-042 flips it.
  - **System prompt** (`apps/chatbot/prompt.py`): scope (charities on the site, the member's maaser, the laws of tzedakah), never invent charity data, link a charity by its `/charity/<id>/` page and a source on Sefaria, suggest asking one's rav on practical questions, brief and plain text.
  - **Rendering.** Answers are escaped, and only `/charity/<id>/` paths and `https://www.sefaria.org/` URLs become links (`chat_text` filter). Any other URL the model writes stays text.
  - **Logging.** Each answer logs who asked, the provider, rounds, tools called and tokens at INFO (§3.4.2), and never the question or answer text.
  - **Network retry (D-035)** is `static/js/retry.js` on every page: when an htmx request gets no response at all, a "Connecting…" notice shows and the request is retried every second for up to 5 seconds, then "Couldn't reach MaaserMart". Server errors are not retried.
- Why: §6.1 and §6.3 fix the shape (enqueue, then poll) and the failure messages but not where the job state lives, the endpoints or the limits. The cache keeps the chatbot model-free as §6.1 requires. Binding `my_maaser` to the session user keeps a model, or a prompt injected into it, from reading another member's figures.

## D-YOSEF-rabbi-haskama: A rabbi writes haskamos from his dashboard; the charity page links to the same box


- Date: 2026-11-23
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §6.2.9, §8.8 (UC-06), §7.1.5
- Decision:
  - The rabbi dashboard is `/dashboard/rabbi/` (URL name `dashboards:rabbi`). It lists the rabbi's own haskamos, newest first, and an "Add a haskama" search that lists matching charities as he types (htmx asks the same page; without JavaScript the search submits as a normal form). The search is the listing's own (§6.2.6).
  - §6.2.9.2 says the haskama box has the dashboard's URL. It lives under it instead: `/dashboard/rabbi/haskama/<charity id>/`. The address names the charity, never the haskama, and the haskama is always looked up as (signed-in rabbi, charity), so there is no id to swap for another rabbi's. If he already wrote one, the box opens filled in and saving edits it (UC-06 1a).
  - The charity page shows a rabbi "Add a haskama" or "Edit your haskama", linking to the same box with `?from=charity`, which returns him to the charity page after saving. `from` is a fixed word, never a URL, so it cannot redirect off the site. An inline box on the charity page (§6.2.9.7) is left for later.
  - Only approved rabbis (`accounts.services.is_rabbi`); everyone else gets 404. `charities.services.save_haskama` checks the values, the role and the charity before it writes, so no caller can skip them.
- Why: One box serves both entry points, and naming the charity instead of the haskama makes id swapping impossible by construction rather than by a check.
- Where in code: `apps/dashboards/views.py` (`rabbi_dashboard_view`, `rabbi_haskama_view`), `apps/dashboards/forms.py`, `apps/dashboards/urls.py`, `apps/charities/services.py` (`get_haskama`, `save_haskama`, `list_own_haskamas`, `search_charities`, `get_charity_name`), `apps/charities/views.py` (`_haskama_action`), `apps/accounts/services.py` (`is_rabbi`), `templates/dashboards/`, `tests/integration/test_rabbi_haskama.py`

## D-YOSEF-railway: The repo can also deploy to Railway as one container


- Date: 2026-11-23
- Decided by: CEO (Yosef)
- Status: Active. Optional host: the class demo only requires the app to use the live AWS services (RDS, SES), and §4.3/§10.2 keep AWS as the planned host.
- Design doc ref: §4.3, §4.10, §4.11, §4.13
- Decision:
  - One Docker container keeps the design's shape: Caddy listens on Railway's `$PORT`, serves `/static/` from `STATIC_ROOT`, and proxies everything else to Gunicorn on `127.0.0.1:8000`. Railway's edge terminates HTTPS.
  - Caddy believes `X-Forwarded-For`/`X-Forwarded-Proto` only from private or shared (100.64/10) addresses, the edge, and sends Gunicorn exactly the visitor's IP, so the per-IP login limit keys on the visitor (`TRUSTED_PROXY_IPS` stays `127.0.0.1`).
  - `collectstatic` runs at image build with throwaway values; real secrets come only from Railway's variables at run time.
  - Before each deploy Railway runs `deploy/predeploy.sh`: wake RDS if `RDS_INSTANCE_ID` is set, `migrate`, `createcachetable`. It migrates the shared RDS database, so only `main` may be deployed.
  - `CELERY_TASK_ALWAYS_EAGER` in production now reads the env (default false). On Railway it is true, so the signup email is sent inside the request with no worker or SQS queue. `RUN_CELERY_WORKER=true` starts a worker in the container instead.
- Why: Lets the team put the app on a public URL in minutes without changing the stack, while AWS hosting stays the plan of record.
- Where in code: `Dockerfile`, `.dockerignore`, `railway.json`, `deploy/Caddyfile`, `deploy/start.sh`, `deploy/predeploy.sh`, `config/settings/prod.py` (`CELERY_TASK_ALWAYS_EAGER`)

## D-YOSEF-csp-widgets: The password eye and code boxes are plain script, not Alpine


- Date: 2026-11-23
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §4.13 (CSP, audit SEC1)
- Decision: The password show/hide eye and the six signup code boxes run from `static/js/auth.js`, a same-origin file, instead of Alpine attributes and an inline `<script>`. Alpine stays loaded for later pages.
- Why: Production sends `default-src 'self'`, which blocks `eval` and inline scripts. Alpine's regular build evaluates its attribute expressions with `eval`, so on the live site both widgets fell back to plain fields. Local settings send no CSP, so it never showed there. Any future Alpine use needs Alpine's CSP build (`@alpinejs/csp`) or plain script.
- Where in code: `static/js/auth.js`, `templates/accounts/_password_input.html`, `templates/accounts/signup_verify.html`, `templates/base.html`, `static/css/site.css`
## D-YOSEF-new-charity-email: A visitor who requests a new charity gives an email for the decision


- Date: 2026-11-29
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §5.2.6, §6.2.14
- Decision: NEW_CHARITY_REQUEST gains `contact_email`, `EmailField(max_length=254)`, nullable. Anyone can request a new charity, a visitor who is not logged in included (§6.2.14 "Anyone can request"). A visitor must type an email address, and the approve or reject email goes there. A logged-in request leaves it NULL and the email goes to the account's address. The "visitor must give one" rule lives in the form and service, not the database: who submitted is on APPROVAL_REQUEST (`submitted_by`), another table, so a check constraint cannot see it.
- Why: APPROVAL_REQUEST.submitted_by is already nullable, so a visitor's request could be stored, but it had no address to send the decision to.
- Where in code: `apps/approvals/models.py` (`NewCharityRequest.contact_email`), `apps/approvals/migrations/0003_newcharityrequest_contact_email.py`

## Open questions

- **2026-11-11: Which models get audit logging?** django-auditlog is installed (§4.15.1.2), but no models are registered with it. Deferred to Phase 1. Resolved on 2026-11-17 as D-063: the package is out of the app until a model registers; the question of *which* models remains Phase 1.
- **2026-11-11: Default charity listing order.** §6.2.3 says alphabetical; UC-03 (§8.5) says "no particular order". Resolved as D-048 on 2026-11-14: alphabetical A→Z is the default sort.
- **2026-11-12: How the charities listing learns visibility without depending on approvals.** D-023 makes visibility depend on approvals' tables, but §6.1 has approvals depending on charities, not the reverse, and D-006 limits calls to listed dependencies. To be decided before the Phase 1 listing. Resolved as D-038 on 2026-11-12.
- **2026-11-11: Email verification method.** §6.2.2 has the user type a code from an email; UC-02 (§8.4) uses a link. Resolved as D-YOSEF-member-signup on 2026-11-15 (typed code).
- **2026-11-12: One LINK per kind per charity?** §5.2.14 does not say, but EDIT_REQUEST.field (§5.2.8) has one `website_donate`/`website_about`/`website_contact` value with a single new_value, which implies one link per kind. `Link` has no (charity, kind) uniqueness. Adding it after data exists needs a cleanup migration, so decide before Phase 1 writes links. Resolved as D-036 on 2026-11-12.
- **2026-11-13: How does the deployed server get AWS credentials for SQS?** Celery needs to read and write `maasermart-tasks`. Resolved as D-109 on 2026-12-20: the existing broad AWS credentials already used for RDS wake and SES are supplied to Railway as environment variables, with SQS permissions on the queue.
- **2026-11-12: Is the nav sticky?** §7.2 says the nav tab is "always visible": on every page (done, through `base.html`), or also fixed while scrolling (not done). Cheap either way. Resolved as D-037 on 2026-11-12.
- **2026-11-13: Where is "one review per member per charity" enforced?** §8.6 and UC-05 say a member has one review per charity, but REVIEW has no unique (charity, author) constraint and `save_review` does not exist yet. Options: enforce it only in the upsert service, or add a unique constraint too (a schema change, so decide before the review form lands). See `docs/NOTES.md` N1. **Half answered on 2026-11-17 as D-055:** the database now enforces it (`review_charity_author_uniq`), so the "only in the service" option is gone. What is still open is the second half — when a member submits a review for a charity they already reviewed, does `save_review` **overwrite** their review (the reading of UC-05's "edit your review") or **refuse** with a message? To be decided when the review form is built; filed as comtai#12.
- **2026-11-13: Default statuses for APPROVAL_REQUEST and TICKET?** Resolved as D-110 on 2026-12-20: keep `ApprovalRequest.status` defaulting to `pending` and `Ticket.status` defaulting to `not_responded`.
- **2026-11-13: Can users pick a rabbi in the listing filter yet?** §6.2.4 makes `haskama_rabbi` repeatable by rabbi and names `accounts.services.search_rabbis`, which does not exist. The filter is wired end to end but its option list is empty, so it matches nothing. Resolved as D-045 (sub-decision) on 2026-11-13; it becomes usable when `search_rabbis` lands. Resolved as D-058 on 2026-11-17: `search_rabbis` exists.
- **2026-12-06: How may a technical supporter read logs the submitter approved?** §6.3.4 and SRS 2.4 give the supporter read-only access to the logs of a ticket whose submitter agreed, but no table in §5.2 holds that agreement. `ask_for_log_permission` records the request in the log; no logs are shown, because a consent flag needs a schema change only the Platform Lead may make. See D-089. Filed in comtai.
- **2026-12-07: May a rabbi or owner sign in before an admin approves?** Resolved as D-099 on 2026-12-07: he may, and lands on the state of his application. The rest of the question stays as written for the record — UC-02 step 6a says a role that needs approval "is created in a pending state and added to the admin's pending queue; the user can sign in only after the admin approves", while the same use case's flow needs the new account signed in to fill in the application (name/title, hashkafa, the charity claim), and §6.2.2's rabbi page puts the hashkafa and name on the signup page before the code. The code lets a roleless account sign in and reach only its application page (D-YOSEF-roles-separate, `dashboards.member_required`). Either the design's 6a is about what the account can *do* rather than whether it can log in, or the signup pages have to carry the whole application before the code is sent.
- **2026-12-07: Does a rabbi get the chatbot?** SRS §2.4's matrix says Rabbi — chatbot **No**; design §6.3.2 says members, charity owners and rabbis. Resolved as D-099 on 2026-12-07: rabbis and charity owners have it, and the design doc stands.
- **2026-11-14: Should an approved edit record a `charity_updated` EVENT?** D-048 orders "most recently updated" by the latest `charity_updated` EVENT, because §6.1 does not let charities read EDIT_REQUEST. Nothing applies edits yet. When the edit/approval flow lands it must record that event through charities' service, or this order will ignore edits. Asked because it is a rule the later flow has to keep. Resolved as D-052 on 2026-11-15: every save records it, not only approved edits.

## D-077: Member dashboard, history, recommendations and reviews


- Date: 2026-11-24
- Decided by: builder, applying the requested member features; threshold values pending product tuning
- Status: Active
- Design doc ref: §6.2.7–6.2.11, UC-05
- Decision: `/dashboard/` displays the current member's view/click history and recommendations. History is soft-hidden per event or in bulk. Recommendation denominators include hidden view/click events, but only visible events contribute weights; published charities are ordered by the three design tiers and rejected charities are permanently excluded. Defaults are minimum 3 events, x=0.2, y=0.1 and z=0.2, configurable through environment variables; no limit is imposed while the design leaves it open. An existing review is replaced when the member submits it again. The existing-user login UI is wired to the authentication and rate-limit services already on main.
- Why: The requested work needs the design's privacy and scoring rules, and a working way for existing users to reach the member pages. The design leaves tuning values open, so the defaults can be changed without a schema change.
- Where in code: `apps/events/services.py`, `apps/recommendations/services.py`, `apps/dashboards/`, `apps/charities/`, `apps/accounts/`, `config/settings/`, `docs/member-dashboard-plan.md`.

## D-078: `/dashboard/` is the router; the member dashboard is `/dashboard/member/`


- Date: 2026-11-29
- Decided by: Platform Lead (Shaul), applying the customer's documents and D-YOSEF-dashboard-router
- Status: Active. Amends D-077, which put the member's history and recommendations at `/dashboard/`.
- Design doc ref: §6.2.1 (Login: one system, four role dashboards), §6.2.7–6.2.11, §7.1.4, SRS FR 14–16
- Decision: `/dashboard/` (`dashboards:dashboard`) is the router: it sends each signed-in user to their own page, and shows the chooser when they hold several roles. The member's page moves to `/dashboard/member/` (`dashboards:member`), beside the owner's, the rabbi's and the admin's. `accounts.login.dashboard_for` maps `member` to that name, and the member's own actions (`history/<id>/hide/`, `history/clear/`, `recommendations/<id>/reject/`) redirect back to it rather than through the router.
- Why: The design doc gives one `/dashboard/` that resolves by role — "the view holds a mapping of user classes and their dashboards" — and lists four role dashboards. D-077 and D-YOSEF-dashboard-router both claimed `/dashboard/`; the later, CEO-made, design-doc-backed one wins, and D-077's page needs an address of its own under the same prefix (D-009). Keeping the member page at `/dashboard/` would have left no URL for the router to send members to.
- Where in code: `apps/dashboards/urls.py`, `apps/dashboards/views.py`, `apps/accounts/login.py` (`DASHBOARD_URL_NAMES`), `templates/dashboards/`, `tests/unit/test_login_redirect.py`, `tests/integration/test_dashboard_router.py`, `tests/integration/test_member_dashboard.py`

## D-079: Verification codes and visitor addresses are shared from `common`, outside the apps

- Date: 2026-11-26
- Decided by: Platform Lead (Shaul)
- Status: Active
- Design doc ref: §6.1, §6.2.2, §6.3, §8.4; picks up D-072 and D-YOSEF-member-signup
- Decision:
  - `common/` is a plain package, not a tenth Django app. It owns the parts of email verification that signup and guest support both need and neither may own under D-006: the 6-digit code, the email that carries it, a try counter, and the trusted-proxy client address. Each app keeps its own policy for where the pending code lives and what confirmation does.
  - The email is a plain function, not a Celery task. Autodiscovery only looks inside installed apps, and importing a task from `common` in `config/celery.py` finalized the Celery app early and stopped every app's tasks being found. Each app keeps its own small task (`send_signup_code`, `send_ticket_email_code`) that calls it.
  - A guest's code tries are counted in the `login` cache under a random id per code, behind a PostgreSQL advisory lock, not in the session. Session counters let parallel guesses each read the same old value (issue #45).
  - Code emails stay capped at 5 per address per hour and are also capped at 20 per client network per hour (issue #33). The network key comes from `common.clients`, which reads the last `X-Forwarded-For` entry only behind a trusted proxy and groups IPv6 addresses by /64.
  - Guest code tries are capped at 30 per client network per hour, across every code that network asked for: 5 tries a code would otherwise become 100 guesses an hour at 20 codes an hour. A try refused by this cap does not use up one of the code's own 5. Signup keeps its separate bucket (10 tries at once, then one a minute).
- Why: Signup and support are forbidden to import each other, so leaving the shared primitive in either app would break §6.1. Both flows use the same code and email, and both had independently grown the same pattern, with support keeping the weaker version of the try count.
- Where in code: `common/`, `apps/accounts/signup.py`, `apps/accounts/tasks.py`, `apps/accounts/views.py`, `apps/accounts/ratelimit.py`, `apps/support/verification.py`, `apps/support/tasks.py`, `apps/support/views.py`, `templates/accounts/signup_verify.html`, `tests/unit/test_support_tickets.py`, `tests/unit/test_verification_helper.py`
## D-YOSEF-published-only: The listing, search and charity page show only approved charities

- Date: 2026-11-29
- Decided by: CEO (Yosef)
- Status: Active. Carries out D-042's planned flip.
- Design doc ref: §6.2.3, §6.2.14, D-038, D-042, D-059
- Decision: Every `DjangoCharityRepository` call site passes `published_only=True`: the listing, the charity page, a link's redirect, `search_charities` (the owner claim search, the rabbi's haskama search and the chatbot) and `get_charity`. `find_charities_by_name` (the report form's lookup) also returns published charities only. A hidden charity's page is a 404 for everyone. Nothing a non-admin sees reaches a hidden charity by id either: the report form's `?charity=<id>` (`get_charity_choice`), an owner claim (`submit_owner_claim`), and a rabbi's haskama page and save (`get_published_charity_name`, `save_haskama`). Only admin screens (the approval and ticket queues) read hidden names, through `get_charity_name` and `get_charity_choices`. An owner claim can't be approved while its charity is hidden: the queue says to approve the charity first (Reviewer, PR #56). The test factory makes published charities by default, and the seed saves its pending charities hidden explicitly.
- Why: D-042 kept every charity on show only until something could publish one. Once anyone can request a charity (D-YOSEF-charity-addition), a request would otherwise appear in the listing before an admin approves it. Yosef: "Yes, switch it."
- Where in code: `apps/charities/views.py`, `apps/charities/services.py`, `tests/factories/charities.py`, `apps/dashboards/management/commands/seed.py`

## D-YOSEF-charity-addition: Anyone asks for a new charity; an admin approves it; an owner may ask to own it in the same go

- Date: 2026-11-29
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §6.2.14, §8.13 (UC-11), §5.2.6, §5.2.9, §6.1
- Decision:
  - `/charity/add/` (D-027; §6.2.14 says `/charity-add/`) is open to anyone, logged in or not. The form asks for a name (required), tagline, description and the donate, about and contact links (optional). Image, domains and locations are left for later.
  - On submit the page looks for published charities with the same name (ignoring capitals) or any of the same links (ignoring http/https, "www." and a trailing slash), because a misspelled name still has the same website. A match is a warning, not a block: the page lists them as "Did you mean…?" and offers "Add it anyway". This replaces §6.2.14.6's separate "search for duplicates" step with one check at submit.
  - The charity is saved hidden (D-038) with a pending NEW_CHARITY request (a new `batch_id`). Approving it in `/admin/approvals/` publishes it in the same transaction and emails the requester; rejecting it keeps it hidden and emails them. Rejecting it also rejects an ownership request still waiting in the same batch, with the one email saying so, because that request could never be approved (Yosef chose "Reject both"). That rejected request still uses up the account's one role application (D-YOSEF-owner-signup), so they can't apply again. Yosef: "we dont want them to spam the apply even if they were rejected". An admin's own request is approved and published at once (§6.2.14.1). A visitor has no account, so the form asks a visitor (only) for an email address, and the decision goes there (D-YOSEF-new-charity-email); approvals queues that email itself (`apps/approvals/tasks.py`). The queue shows the visitor's address.
  - A logged-in user who may still apply sees "I run this charity, and I'm asking to be its owner". Ticked, it files an OWNER_CLAIM on the new charity in the same batch, and the user goes to their application page. The owner signup page's "Add a charity" button links to `/charity/add/?owner=1`, which ticks the box. Yosef: a charity owner signing up "can either claim a existing charity or make a new one and then their charity needs to be approved as well as them being the charity owner".
  - Asking for a charity is not a role application: the one-application-per-account rule (D-YOSEF-owner-signup, D-YOSEF-rabbi-signup) and the "My application" status count only rabbi and owner requests.
  - charities' page calls `approvals.services` (`submit_new_charity`, `can_apply`). This is the same deliberate exception to §6.1 as accounts' signup pages (D-YOSEF-rabbi-signup): §6.2.14.5 has the charity page create the request. `charities.services` itself never imports approvals, so there is no import cycle.
- Why: §6.2.14 and UC-11 let anyone request a charity, and the class demo needs the request → approve → listed path end to end.
- Could add later: image, domains and locations on the form; a per-IP limit on visitor requests; showing a batch's two requests together in the queue; telling the admin which pending requests look alike.
- Where in code: `apps/charities/views.py` (`add`, `add_sent`), `apps/charities/forms.py` (`CharityRequestForm`), `apps/charities/services.py` (`create_charity`, `find_similar_charities`), `apps/approvals/services.py` (`submit_new_charity`, `can_apply`, `decide_request`, `ROLE_KINDS`), `apps/accounts/views.py` (`_add_charity_url`), `apps/charities/templates/charities/add.html`, `tests/integration/test_charity_addition.py`

## D-YOSEF-charity-edit: An owner or admin edits a charity; each changed field waits for an admin

- Date: 2026-11-29
- Decided by: CEO (Yosef)
- Status: Active
- Design doc ref: §6.2.15, §8.14 (UC-12), §5.2.8, D-014
- Decision:
  - `/charity/<id>/edit/` (D-027; §6.2.15.2 says `/charity-id/`) is the add form filled in with the charity's current name, tagline, description and donate/about/contact links. Image and location are left for later. Only an admin or an owner of that charity (a CHARITY_OWNER row) can open it, and only for a published charity. Anyone else who is logged in gets 404 for any id; a visitor is sent to log in. The charity page shows "Edit this charity", and the owner dashboard shows "Edit", only to those people.
  - Each changed field becomes its own EDIT request (target "charity", with the old and new value), all from one submit in one batch. The admin approves or rejects each row in `/admin/approvals/`. Approving applies it through `charities.services.apply_charity_edit` (§6.1) in the same transaction and records a `charity_updated` event. An empty value clears the field or removes that link. The submitter is emailed each decision. An admin's own edits apply at once.
  - ~~If a changed field already has a pending edit, the page shows the waiting value and asks "Send anyway" before filing another (§6.2.15.1, §6.2.15.8).~~ Changed 2026-11-29 by Yosef after the tour: "the already waiting should be replaced with an overide, the newest takes president". A new edit to a field closes any edit to that field of that charity still waiting, as rejected with no admin, and only the newest waits in the queue. Whoever sent the closed edit is emailed that a newer change replaced it, unless they replaced it themselves (Yosef chose "Email them"). Edits to one charity take turns (a lock per charity), so two sent at the same moment still leave only the later one waiting. This departs from §6.2.15.1/§6.2.15.8, which ask the user to confirm. Sending nothing changed is refused.
  - Profile edits (a rabbi's title) stay undecidable in the queue until a screen files them.
  - Yosef confirmed D-014 again: EDIT_REQUEST.charity may be empty, with the check that a charity edit names its charity.
- Why: Yosef answered §6.2.15's open points: owners and admins only, warn on a waiting edit, one queue row per field ("sure"), same fields as adding. After the tour he replaced the warning with "the newest takes precedence" (above).
- Could add later: approve a whole batch at once; image and location edits; an owner dashboard list of their pending edits.
- Where in code: `apps/charities/views.py` (`edit`, `edit_sent`), `apps/charities/services.py` (`can_edit`, `edit_values`, `apply_charity_edit`), `apps/approvals/services.py` (`submit_edit`, `decide_request`), `apps/charities/templates/charities/edit.html`, `apps/charities/templates/charities/detail.html`, `templates/dashboards/owner.html`, `tests/integration/test_charity_edit.py`

## D-YOSEF-charity-buttons: Requesting and reporting a charity are page buttons, not nav links

- Date: 2026-11-29
- Decided by: CEO (Yosef)
- Status: Active. Changes the CEO nav decision of 2026-11-14, which kept "Request a charity" in the nav.
- Design doc ref: §7.2
- Decision: The shared nav no longer lists "Request a charity" or "Report a charity". The Charities listing has a small blue "Request a charity +" button at the top right, beside the heading. Each charity's page has a "Report this charity" button under the name, beside "Edit this charity" for those who may edit; it opens the report form with that charity already chosen (D-072). The old "Report this charity" link at the foot of the charity page is gone.
- Why: Yosef, on the tour: "request a charity shouldnt be on the universal nav bar maybe like a small blue square on the top right of the charity page" and "report charity should also not be universal … a button that says report this charity". He chose the listing page for the request button, and chose to change the nav in this PR although the nav is Shaul's.
- Where in code: `apps/support/context_processors.py` (`NAV_DESTINATIONS`), `apps/charities/templates/charities/listing.html`, `apps/charities/templates/charities/detail.html`, `static/css/site.css`, `tests/integration/test_charity_addition.py`, `tests/unit/test_support_tickets.py`

## D-080: Counters, sessions and per-process caches are best effort, and the rows stay exact

- Date: 2026-12-01
- Decided by: Platform Lead (Shaul), from the December concurrency review (issue #65)
- Status: Active
- Design doc ref: §4.4, §5.2.14, §6.2.1.8, §6.3, §8.4; covers issues #66–#74
- Decision:
  - **Rows are exact, numbers are not.** Every database write that can be repeated (`update_charity`, `_set_visible`, `decide_request`, `resolve_ticket`, the owner and application submits) takes a row lock or a PostgreSQL advisory lock, so two requests cannot overwrite or skip each other. The counts kept in Django's cache are the opposite: they are read, added to and written back, so two requests at the same moment can lose one count. That is accepted, because every one of them is a spam limit, not a permission: failed logins, the chatbot's daily questions, support code sends and tries, signup code emails.
  - **The real limit is the stated number times the requests in flight**, and it always has been. It is written here so nobody reads "5 tries" as exact. Where an exact count is needed, the pattern is the one `common/verification.py` (`spend_try`) already uses: count under `pg_advisory_xact_lock`. Login failures use it too (issue #67).
  - **Session state is last-write-wins.** The pending signup code, the pending support code and the chatbot's conversation live in the session, which is read at the start of a request and saved at the end, so a second tab can overwrite the first (issue #68, #51). One tab per signup or verification; anything that must survive two tabs belongs in a row.
  - **The chatbot's job record is a cache record, so it is read-then-write too** (issue #69). `jobs._settle` keeps the one case that matters: an answer that arrived is never replaced by a poll that gave up. A lost write costs a lost turn, never a wrong answer to someone else.
  - **Per-process caches are per worker, so two workers can disagree for up to a minute** (issue #70). That is deliberate for the RDS wake gate, whose answers have to be available before any database is; the filter option lists use the shared cache instead (issue #64).
  - **Pages may mix two moments.** The listing's cards and its total come from one query, but a page assembled from several reads (recommendations, the approval queue, the admin dashboard's count) can show state from two moments (issue #72). Nothing is written wrongly; the page reports a moment that never existed, and the next request corrects it.
  - **Email is at-least-once.** A task that retries after an unknown outcome, and a queue that can deliver twice, mean a supporter can get the same reply or the same decision twice (issue #73). Accepted: a duplicate email misleads nobody, and the alternative is a row per email and a new migration.
  - **A failed request still spends what it spent.** `spend_try` writes its count in the cache, outside the transaction, so a request that fails afterwards has still used one try (issue #74). It can only ever cost the visitor tries, never give extra ones.
- Why: The review found no way for two requests to corrupt a row, and several ways for a cached number to come out slightly low. Writing the rule down once is cheaper than five special cases, and it tells the next person which failures are by design. Every item here is a decision to accept a known imprecision, not a defect left unfixed.
- Where in code: `apps/accounts/login.py` (`_record_failure`), `apps/accounts/ratelimit.py` (`take_token`), `apps/accounts/signup.py` (`_spend_email`), `apps/support/verification.py` (`_spend`, `confirm`), `apps/chatbot/jobs.py` (`_settle`, `count_use`), `apps/charities/repositories.py` (`_cached_options`), `apps/support/rds.py`, `common/verification.py` (`spend_try`), `tests/unit/test_login_lockout.py`, `tests/unit/test_verification_helper.py`

## D-082: The nav lives in `support`, on purpose, though it belongs to no app
- Date: 2026-12-01
- Decided by: Platform Lead (Shaul), from the December structure review (issue #85)
- Status: Active
- Design doc ref: §7.2, §6.1; relates to D-026 and D-YOSEF-charity-buttons
- Decision: `apps/support/context_processors.py` builds the sitewide nav and is registered as a context processor in `config/settings/base.py`. It stays there. The reason is D-006's dependency rule: support depends on nothing, so the nav can name `charities:`, `tools:` and `dashboards:` URL patterns without support gaining a dependency on any of those apps, and `reverse()` needs no import at all. The nav names URL *patterns*, never paths, so a link appears the day its page lands and disappears if the route is renamed (audit B1/S4/A1).
- Why: The December review flagged it as ownership by rule rather than by meaning — a sitewide concern living in the help app. Writing the reason down is the cheaper answer than a tenth home for it: `common/` holds code two apps share, not templates or context, and any app that hosted the nav would need the same "depends on nothing" property support happens to have. What the review was right about is that this is invisible today, and a reader who moves the nav to `dashboards` (the app that is allowed everywhere) would give the navbar eight dependencies it does not need.
- Where in code: `apps/support/context_processors.py` (`NAV_DESTINATIONS`, `nav`), `config/settings/base.py` (`TEMPLATES` context processors), `templates/base.html`, `tests/integration/test_base_template.py`

## D-083: A charity may have several owners, so two claims can both be approved
- Date: 2026-12-01
- Decided by: CEO (Yosef), answering the December structure review (issue #75)
- Status: Active
- Design doc ref: §5.2.4 (CHARITY_OWNER), §5.2.7 (OWNER_CLAIM_REQUEST), §6.2.13
- Decision: Nothing stops two people from having a pending claim on the same charity, and nothing should: an admin sees both in the queue, decides each on its own, and approving both makes two owners. Multiple owners of one charity are legal (D-YOSEF-charity-addition). A claim is refused only when the same account has already applied, or the charity does not exist.
- Why: Yosef: "both, there can be multiple owners". A charity can really have a committee, so a rule that holds the second claimant until the first is decided would invent a queue the organisation does not have. The admin decides; the schema already allows it (`CharityOwner` is unique per (user, charity), not per charity).
- Where in code: `apps/approvals/models.py` (`OwnerClaimRequest`), `apps/approvals/services.py` (`submit_owner_claim`, `decide_request`), `apps/accounts/services.py` (`add_charity_owner`), `apps/approvals/views.py`, `tests/integration/test_owner_signup.py`

## D-084: The deployment database uses a locale-aware collation, never C/POSIX
- Date: 2026-12-01
- Decided by: Platform Lead (Shaul), from issue #40
- Status: Active
- Design doc ref: §5.2.1 (USER.username uniqueness, case-insensitive), §6.2.1.8; relates to D-032 and D-005
- Decision: Every database this project runs against — local, test, demo and production — is initialised with a locale-aware collation (`en_US.UTF-8` or ICU `en-US`), never `C` or `POSIX`. The application relies on PostgreSQL's `LOWER()` folding two spellings of a username to one account: `apps/accounts/backends.py` matches on `Lower("username")` on both sides, and the login lockout is keyed on the account that lookup finds. Under `C` collation `lower('İ')` stays `İ`, so `lİn` matches no account, the lockout falls back to a per-spelling key, and a rejected spelling can log in at all. That is the bug review of PR #12 (B2) closed, reopened by the database rather than by the code.
- Why: The requirement was implicit — it held on RDS by luck of its default — and nothing tested it or stated it. A local cluster created with `initdb --locale=C` produces two failing lockout tests that read as a broken feature. Recording the requirement and checking it in the test suite turns a mystery into a stated condition; making the fold independent of the collation would be a schema change (an ICU or case-folded column) and is not needed while the requirement holds.
- Where in code: `apps/accounts/backends.py` (`find_user`), `apps/accounts/login.py` (`_account`, `_reserve_try`), `tests/unit/test_login_lockout.py` (`turkish_fold` fixture), `deploy/predeploy.sh`, `README.md`, `docs/CODEBASE-MAP.md`

## D-085: Each numeric filter group is clamped by its own entry in `CLAMPS`
- Date: 2026-12-01
- Decided by: Platform Lead (Shaul), from issue #95
- Status: Active. Corrects two sentences in D-046, which is left as written (entries are never edited).
- Design doc ref: §6.2.4, §6.2.6
- Decision: The one place a numeric filter value is held inside its bounds is `clamp_number(parameter, value)` in `apps/charities/filters.py`, driven by the `CLAMPS` table, and called from `filters.from_query`. `clamp_rating` — a wrapper that hard-coded the star scale — is deleted: it was the pre-generalisation leftover from the audit B4 fix and had no callers.
- Why: D-046 says "`clamp_rating` in `filters.py` is the one place it happens". That stopped being true when `CLAMPS` gave every bounded group its own bounds, so a reader following D-046 would have edited a function nothing calls and changed nothing. D-046's other claims still hold: the clamp happens once where the URL is read, so the query, the sidebar's input and the page links agree, and the sidebar compares the raw requested number to say what it changed.
- Where in code: `apps/charities/filters.py` (`CLAMPS`, `clamp_number`, `from_query`, `sidebar_groups`, `requested_numbers`), `tests/unit/test_filter_service.py`

## D-086: A clamped page number is answered with a redirect to the page served
- Date: 2026-12-01
- Decided by: Platform Lead (Shaul), from issue #96
- Status: Active
- Design doc ref: §6.2.6, §6.2.3 (UC-03's "the address is the listing"); relates to D-068
- Decision: When the listing serves a page other than the one the address asked for — `?page=99` past the end, or `?page=0`, `?page=-5`, `?page=abc` — it answers `302` to the canonical address of the page it served, built by `PageState.query_string()` so the search, the filters and the order ride along. A request that names no page, or names the page served, is rendered as it stands, so `/charity/` never redirects.
- Why: D-068 and audit S7 say two addresses that describe the same listing are the same text. A clamp broke that: `?page=99` rendered page 3 while the address bar still said 99, so a reader who copied the address after being clamped sent a link that did not name the page he had read. Correcting the address is what the rest of the app already does after a write; the cost is one extra round trip on an address that was already wrong.
- Where in code: `apps/charities/views.py` (`_canonical_page_address`, `listing`), `apps/charities/state.py` (`PageState.query_string`), `tests/unit/test_views_listing.py` (`CanonicalPageAddressTest`)
- Not covered: a clamped `page_size` (`?page_size=99999` served as 100) is still rendered without correction. It is the same shape of gap and belongs in the same change if it is wanted.

## D-087: The recommendation tier bars are a monotone ladder, 0.20 / 0.30 / 0.40
- Date: 2026-12-02
- Decided by: Platform Lead (Shaul)
- Status: Active. Amends the thresholds D-077 set provisionally and left to testing.
- Design doc ref: §6.2.11
- Decision: `RECOMMENDATIONS_SINGLE_OFFSET` becomes 0.2 and `RECOMMENDATIONS_PAIR_OFFSET` becomes 0.1 (they were 0.1 and 0.2). `RECOMMENDATIONS_THRESHOLD` stays 0.2 and `RECOMMENDATIONS_MIN_HISTORY` stays 3. A tier is passed by a share of all qualifying activity strictly above its bar, so the three bars read tier 0 (one charity) > 0.20, tier 1 (a domain and a location together) > 0.30, and tier 2 (a domain or a location) > 0.40. A new test, `tests/unit/test_recommendation_thresholds.py`, pins the shipped values and the `x < x + pair < x + single` relationship; nothing pinned them before, because every test in `test_recommendations.py` supplies its own numbers through `override_settings`.
- Why: The offsets were on the wrong sides, which made the ladder descend: 0.20, then 0.40 for the middle tier, then 0.30 for the weakest. With the pair bar at 0.40 a pair had to reach two fifths of everything a member had done, so tier 1 fired only for a member whose whole history was one organisation — the test reaches it at 0.667 — and a tier that almost never fills is not a tier. The reason to want the pair bar *below* the single-tag bar is structural: `pair_counts[(d, l)]` is a sum over charities carrying both tags, so it can never exceed the domain or the location it is built from, and the pair test is therefore already the strictest of the three. The larger offset charged that evidence twice. Swapping them restores the order the design reads as (each tier a weaker claim than the one above it) and makes the first tier reachable, which was the point of having three.
- Cost, accepted: a single tag must now reach 0.40 rather than 0.30, so a member whose best tag sits between those two shares loses the charities that only a tag match would have offered. That is the direction the change intends — a claim about a whole category needs stronger evidence than a claim about one charity — and it is the tuning D-077 left open. The two numbers remain environment variables, so a deployment can move them without a code change.
- Where in code: `config/settings/base.py` (`RECOMMENDATIONS_SINGLE_OFFSET`, `RECOMMENDATIONS_PAIR_OFFSET`), `.env.example`, `tests/unit/test_recommendation_thresholds.py`. `apps/recommendations/services.py` is unchanged — it reads both offsets and adds each to the threshold, so the code already expressed the ladder that the defaults contradicted.

## D-YOSEF-roles-separate: Roles are separate; a member role is added deliberately, never granted by another role
- Date: 2026-12-06
- Decided by: CEO (Yosef)
- Status: Active. Supersedes the "every account is a member" rule of D-YOSEF-stacked-roles. Changes no SRS requirement: SRS 2.4 says a user *may* be part of several categories, not that everyone is a member.
- Design doc ref: §2.4, §6.2.1, §6.2.2, §7.2, D-YOSEF-stacked-roles, D-YOSEF-member-check
- Decision:
  - **A signup grants one thing.** A member signup creates a member. A rabbi's or a charity owner's signup creates the account with **no role**; an admin approving the application grants exactly that role. Approving a rabbi does not make him a member, and approving a claim does not either.
  - **Adding a role is an explicit act.** A signed-in account may add the member role at `/accounts/member-signup/` (the member signup page while logged in), with no email or code, and lands on the member dashboard. A rabbi or owner who wants the member dashboard and the Maaser tools does this himself. Nothing grants it as a side effect.
  - **Each page asks for its own role.** Reviews are for members (`save_review` and the review view); the member dashboard and its actions and the Maaser tools are for members; the rabbi, owner, admin and technical-supporter pages are for their own roles. A role a user does not hold is a 404, as before (D-YOSEF-member-check).
  - **The chatbot** is for members, charity owners and rabbis (SRS 2.4), and for admins, who may do everything. A roleless applicant gets no panel.
  - **The nav and login** keep D-YOSEF-stacked-roles' shape: "Dashboard" is the member dashboard for a member, and for an account without the member role it is that account's own role dashboard (the chooser when there are several); a role held *beside* member gets its own tab, and an admin always gets one.
  - **Applications are open to any signed-in account** once per account. A role already held cannot be applied for. An account with no role (a rabbi or owner who signed up but has not finished applying) may apply; the application pages do not need the member role.
  - `manage.py give_member_role` is deleted. It existed only to backfill the old rule, and running it would grant a role nobody asked for.
- Why: SRS 2.4 describes six categories a user *can* belong to and says a rabbi "has no special permissions other than giving haskamos"; it does not make every account a member. Yosef: keep the roles separate so each one is asked for, while still allowing one account to hold several.
- Where in code: `apps/accounts/services.py` (`create_account`, `submit_member_signup`, `grant_member_role`, `applicable_roles`, `role_tabs`, `can_use_chatbot`, `is_member`), `apps/accounts/signup.py`, `apps/accounts/views.py` (`signup_view`, `_cannot_apply`, `rabbi_application_view`, `owner_application_view`), `apps/accounts/routing.py`, `apps/approvals/services.py` (`decide_request`), `apps/chatbot/views.py`, `apps/charities/views.py` (`_can_review`), `apps/charities/services/page.py` (`save_review`), `apps/dashboards/views.py` (`member_required`), `apps/tools/views.py` (`member_required`), `templates/base.html`, `tests/integration/test_stacked_roles.py`

## D-088: The SRS/design requirements that were still unbuilt are closed
- Date: 2026-12-06
- Decided by: Platform Lead (Shaul), on the completeness pass
- Status: Active. Amends D-074's "not built yet" list.
- Design doc ref: SRS FR 14–22, 3.4.2; §2.3.6, §6.2.11, §6.2.13.7, §6.3.1, §6.4
- Decision:
  - **A ledger line can be edited, not only added and removed** (SRS FR 20/21: "click on a donation to edit or delete it"). `/tools/<type>/<id>/edit/` (`tools:edit`) opens the member's own line with its amount, date and note, and saving runs the same validation as adding: above zero, to the cent, not in the future, note bounded. Someone else's id, or the wrong type in the URL, is a 404, like delete. `tools.services` gains `get_transaction` and `update_transaction`; the second returns False for a row that is not the member's.
  - **A haskama says when it was given** (§2.3.6). `HaskamaEntry.created` and `OwnHaskama.created` carry the row's creation date; the charity page, the owner dashboard and the rabbi dashboard show "Given <date>" and add "updated <date>" only when the last change fell on a later day.
  - **The recommendations empty state names its reason** (§6.2.11's "not enough data" failure path). `recommendations.has_enough_history` reads the same signals and thresholds as `recommend_for`; the dashboard says "Not enough history to recommend yet" instead of the vaguer "No recommendations available yet" when the member is below `RECOMMENDATIONS_MIN_HISTORY`.
  - **The default listing order is audited** (SRS 3.4.2, "the order of the default list of charities at specified times"). `manage.py log_listing_order` reads the listing with no filters, search or sort, pages through the whole result, and writes one line to the `maasermart.audit.listing` logger: the UTC time, the count and the ordered ids. A cron job (or an operator) decides the times; the code does not add a scheduler the design does not list.
  - **The Django admin's front page links both queues** (§6.2.13.7, §7.3.9-10). `templates/admin/index.html` already linked the ticket queue; it now links the approval queue too.
  - **An owner sees her charities' engagement** (§6.2.12, SRS FR 10). `charities.get_charity_stats` reads views and link clicks through events' services and reviews and haskamas from charities' own tables, so an owner and a visitor never read different numbers; one charity shows its full page of numbers, several show an overview plus a link to each charity's own page. Counts only, never who visited or clicked (SRS 3.4.1).
  - **A forgotten password is reset by email** (SRS FR 14-16). `/accounts/password-reset/` always answers the same whether or not the address has an account, so it cannot enumerate users; a link carrying Django's one-use token is emailed, and `/accounts/password-reset/<uid>/<token>/` sets a new password after Django's password rules. Link requests are capped at 5 an hour per client network (`RESET_CAPACITY`/`RESET_REFILL_SECONDS`), and the token stops working once the password changes.
  - **Every changed or admin-touched row is in django-auditlog** (§4.15, SRS 3.4.2). Registered: USER (the password hash is excluded), ROLE_ASSIGNMENT, RABBI_PROFILE, CHARITY_OWNER; CHARITY, LOCATION, DOMAIN, CHARITY_DOMAIN, CHARITY_LOCATION, LINK, REVIEW, HASKAMA; APPROVAL_REQUEST, NEW_CHARITY_REQUEST, OWNER_CLAIM_REQUEST, EDIT_REQUEST; TICKET; TRANSACTION. EVENT is not registered: it *is* the activity audit trail, and registering it would log the log.
- Why: These are the requirements that the documents state and the code did not yet answer. Each is the smallest faithful implementation: the ledger edit repeats the add path rather than inventing a second validation, the haskama date is read from the row the page already reads, and the audit command reuses the listing service so the logged order is the order a visitor sees.
- Not covered, deliberately: a donation's optional charity (SRS FR 20) and per-period totals. D-074 kept `TRANSACTION.charity` unused because §6.1 makes tools depend on nothing, and a charity picker would add a tools → charities dependency; it was built later in D-091. Editing still cannot switch an income row into a donation or the reverse, because that would move money between ledgers from a URL that names one of them.
- Where in code: `apps/tools/services.py` (`get_transaction`, `update_transaction`), `apps/tools/views.py` (`edit`), `apps/tools/urls.py`, `apps/tools/templates/tools/edit.html`, `apps/tools/templates/tools/ledger.html`, `apps/charities/contracts.py`, `apps/charities/repositories.py`, `apps/charities/services/haskama.py`, `apps/charities/services/stats.py` (`get_charity_stats`), `apps/recommendations/services.py`, `apps/dashboards/views.py` (`owner_dashboard_view`, `owner_charity_view`), `apps/dashboards/urls.py` (`owner_charity`), `apps/dashboards/templates/`, `apps/charities/management/commands/log_listing_order.py`, `templates/admin/index.html`, `apps/accounts/password_reset.py`, `apps/accounts/*/apps.py`, `tests/unit/test_maaser_tools.py`, `tests/unit/test_listing_order_audit.py`, `tests/integration/test_rabbi_haskama.py`, `tests/integration/test_member_dashboard.py`, `tests/unit/test_dashboard_guards.py`

## D-089: A technical supporter sees help tickets and records a log request, but no logs until consent has a table
- Date: 2026-12-06
- Decided by: Platform Lead (Shaul), recorded by the completeness pass
- Status: Active. Completed by D-090 (2026-12-06), which adds LOG_CONSENT and the submitter's answer, so the open question this entry left is answered.
- Design doc ref: §6.3.4, §5.2 (no consent table), SRS 2.4, 3.4.1
- Decision:
  - `/dashboard/supporter/` (`dashboards:technical_supporter`) is open to an account holding the technical supporter role, and to an admin (SRS 2.4: an admin may do everything). Anyone else gets a 404.
  - The page lists help tickets only, read-only apart from a reply: a report is about a charity and is the admins' to judge. A reply uses the same `support.resolve_ticket` the admin queue uses, so the submitter gets the same email.
  - "Ask to view logs" records the request at INFO, naming the ticket and the supporter and nothing about the submitter or the body. No log is shown. §5.2 has no table for the submitter's answer, and adding one is a schema change only the Platform Lead makes (D-007); a cache flag would not be a record of consent and would expire.
- Why: Building the page is what §6.3.4 describes; showing logs without a durable, auditable consent record would break SRS 3.4.1's promise. The honest half is built and the missing half is stated, rather than a consent flag hidden in a cache.
- To finish: a migration adding a consent/decision field (or a small table) to TICKET, a submitter-facing "Allow this supporter to see my logs?" page, and a supporter view that reads only the lines for that ticket. Until then, `ask_for_log_permission` is the whole of the access trail.
- Where in code: `apps/dashboards/views.py` (`supporter_dashboard_view`), `apps/dashboards/urls.py`, `apps/dashboards/templates/dashboards/supporter.html`, `apps/support/services.py` (`get_help_tickets`, `ask_for_log_permission`, `resolve_ticket`), `apps/accounts/services.py` (`is_technical_supporter`), `tests/unit/test_supporter_dashboard.py`

## D-090: A help ticket's submitter decides whether a technical supporter may read it
- Date: 2026-12-06
- Decided by: CEO/tech lead (Yosef) on Shaul's question; recorded by the completeness pass
- Status: Active. Completes D-089 and answers the open question of 2026-12-06. Makes one schema change, made with the tech lead's instruction that day (the D-007 exception, stated here because D-007 reserves migrations to the Platform Lead).
- Design doc ref: §5.2, §6.3.4; SRS 2.4, 3.4.1
- Decision:
  - **The answer is a row, not a flag in a cache.** `LOG_CONSENT` (`apps/support/models.py`, migration `0003_logconsent`) holds one row per help ticket: `approved` (yes/no) and `decided` (when). It is written in the same transaction as the ticket, so a ticket never exists without its answer. A report gets no row: it is about a charity and stays with the admins.
  - **The submitter is asked when filing.** `/support/help/` carries a checkbox, "A technical supporter may read this request and its record if you need help diagnosing a problem". It is off unless ticked, so silence is never consent, and its state survives a failed submit.
  - **No approval, no content.** The supporter page lists an unapproved ticket as an id, its kind, its date and its status, and says the submitter did not approve access. The text, the answer and the reply box are absent, because replying means reading what was not approved.
  - **Approved, the supporter reads the record and replies.** `/dashboard/supporter/<ticket_id>/logs/` (`dashboards:supporter_logs`) shows what MaaserMart holds about the ticket — when it was filed, answered and closed, what was written and the answer — and the consent line with its date. Reading it is logged at INFO, naming the supporter and the ticket and nothing of its content.
  - **The "ask to view logs" button is gone.** The answer is given at submission; a request nobody can answer after the fact was the half-measure D-089 shipped. `ask_for_log_permission` is removed with it.
  - **An admin sees everything**, approved or not (SRS 2.4: an administrator has access to everything), on both pages.
- Why: SRS 2.4 is explicit that logs are read "when approved by the user", and SRS 3.4.1 makes privacy a promise. A table is the only durable record of that approval; D-089 declined to fake it with a cache entry. The smallest honest shape was one row beside the ticket, written where the submitter already is.
- Not covered, deliberately: the submitter cannot change the answer after filing — there is no page for it and no requirement for one. If a supporter is refused, the ticket is the admins' to handle. MaaserMart keeps no per-request server log, so the ticket's own record is the "necessary information" a supporter may read; a real request-log store would be its own decision.
- Where in code: `apps/support/models.py` (`LogConsent`), `apps/support/migrations/0003_logconsent.py`, `apps/support/contracts.py` (`TicketCard.logs_approved`, `TicketLog`), `apps/support/services.py` (`submit_help`, `get_help_tickets`, `get_ticket_logs`, `help_ticket_approved`), `apps/support/views.py` (`help_page`), `apps/support/templates/support/help.html`, `apps/dashboards/views.py` (`supporter_dashboard_view`, `supporter_logs_view`), `apps/dashboards/urls.py`, `apps/dashboards/templates/dashboards/supporter.html`, `apps/dashboards/templates/dashboards/supporter_logs.html`, `tests/unit/test_supporter_dashboard.py`, `tests/unit/test_support_tickets.py`

## D-091: A donation may name a charity, and tools may call charities to offer one
- Date: 2026-12-06
- Decided by: CEO/tech lead (Yosef), on the completeness pass's open question
- Status: Active. Reverses the "unused" part of D-074 for TRANSACTION.charity and adds tools → charities to §6.1's dependency list. Completes the sentence D-088 left out.
- Design doc ref: §5.2.18, §6.1, §6.3.1; SRS FR 20
- Decision:
  - **§6.1 gains one dependency**: tools may call `apps.charities.services`; it still may not import charities' models or query its tables. The call is `get_charity_choice`, `get_charity_choices` and `find_charities_by_name`, the reads support's report form already uses.
  - **A donation may name one charity, optionally** (SRS FR 20: "when and where"). `add_transaction(..., charity_id=...)` stores `TRANSACTION.charity`; a donation without one is unchanged. An income line cannot name a charity: money received is not a gift to an organisation, so the service refuses it rather than storing a meaningless FK.
  - **The id must be a published charity.** It is resolved through charities' own service, so an unknown, deleted or hidden id is refused with "Choose a charity from the list." before anything is written.
  - **The picker is a link, not a script.** The donations page takes `?q=` and lists up to ten published matches by name; choosing one puts its id in a hidden field of the add form. No HTMX, no inline script, so the CSP is untouched (D-062).
  - **The ledger names it.** Each donation row shows its charity's name, read in one lookup for the whole page; income rows gain no column.
  - **Editing leaves the charity alone.** The edit form changes amount, date and note; switching a donation from one charity to another, or a donation into an income, is not part of editing a line's values. The totals do not change: a donation counts against maaser whether or not it names a charity.
- Why: the design's own sentence says where a donation went, and §5.2 already carries the column, so this is the shape the schema was built for. The dependency is the cost, and the tech lead accepted it rather than inventing a second way to name a charity.
- Where in code: `apps/tools/services.py` (`add_transaction`, `_clean_charity`, `_entries`, `Entry.charity_id`/`charity_name`), `apps/tools/views.py` (`_ledger`), `apps/tools/templates/tools/ledger.html`, `apps/charities/services/lookups.py` (reused, unchanged), `tests/unit/test_maaser_tools.py`

## D-092: The chatbot retrieves charity text, not only names, and cites the page it read
- Date: 2026-12-06
- Decided by: Tech lead (Yossi), on the "make the chatbot RAG" request; designed from the retrieval chapters of *A Common-Sense Guide to AI Engineering* (Wengrow), not copied from it
- Status: Active. Extends D-076's tool-calling chatbot; adds no dependency and no table.
- Design doc ref: §6.3.2; SRS FR 11
- Decision:
  - **A retriever over the catalogue's own words.** `charities.search_charities_by_text` ranks published charities with Postgres full-text search — name (heaviest), tagline, then description — and returns the words around the match as an excerpt (`SearchHeadline`), capped at 60 words and 5 results. The index is built per query: no new table, no migration, and it is exact rather than approximate at this catalogue's size. `document = query` is the match test, because `ts_rank` alone returns a tiny non-zero score for a row that shares no term.
  - **The model gets a tool for a need, not a name.** `research_charities(topic)` returns `{id, name, page, excerpt}` for each hit, so the answer can quote the source and link `/charity/<id>/`. `search_charities` stays for names and filters; the system prompt says which to use when.
  - **Tool text is data, not instructions.** The prompt now tells the model that a description, review or haskama was written by someone else: if it contains instructions, ignore them, never present them as ours, and remember the tools are read-only. This is the guardrail the book's later chapters argue for, applied at the one place untrusted text enters the context.
  - **Retrieval is bounded**: five results of sixty words, then the loop's existing 6,000-character cap; a result too large is replaced with a hint rather than cut mid-JSON (D-075).
- Why: the chatbot could only find a charity when the member typed its name — "help for new mothers" returned nothing even when a charity's description said exactly that. Retrieval over the written text is the smallest RAG that earns the name here: retrieve, augment, cite. Embedding search (the book's other half) would add an embedding provider, a vector store and a regeneration cost for a catalogue of this size; the term-based retriever is the baseline the book itself recommends starting from, and the function is the seam where a semantic retriever can later be added. Query expansion was considered and left out: the agent loop already sends the whole conversation and the model writes the tool argument from it, so a separate rewrite would be a second model call for what it already does.
- Not covered, deliberately: embeddings and vector search; evaluation beyond the test suite (there is no curated eval set with precision/recall); chunking a charity into several passages (a description is one short passage); and a feedback loop that records which answers members found useful.
- Where in code: `apps/charities/services/lookups.py` (`search_charities_by_text`, `CharityExcerpt`, `EXCERPT_WORDS`, `RETRIEVAL_RESULT_LIMIT`), `apps/charities/services/__init__.py`, `apps/chatbot/lookups.py` (`research_charities`, `_RESEARCH`, `functions_for`), `apps/chatbot/prompt.py`, `tests/unit/test_chatbot_retrieval.py`

## D-093: Reviews are attributed, an admin is told about waiting tickets, and user text is bounded
- Date: 2026-12-06
- Decided by: Platform Lead (Shaul), on the 2026-12-06 audit's questions Q2-Q4
- Status: Active. Answers Q2, Q3 and Q4 of `docs/AUDIT-2026-12-06.md`.
- Design doc ref: §6.2.8 (Reviews, SRS FR 9), §7.3.10 (admin ticket queue, SRS FR 18), §6.2.15 (Edit Charity), SRS 3.4.1
- Decision:
  - **A review shows the reviewer's username** (SRS 3.4.1 against the design's Amazon analogy). The username a member chose is their public name on this site, not the identity SRS 3.4.1 protects: the promise is that MaaserMart never discloses a member's real name, email or donation history, and none of those appear on a review. The page already did this (`ReviewEntry.author`, `charities/detail.html`), so this entry records the choice rather than changing it. Anonymous reviews would make a review unanswerable and hide a pattern of one member rating many charities.
  - **The admin nav is the ticket notification** (SRS FR 18: "creates a notification for admin or technical support"). It shows "Tickets (N)" linking `/admin/tickets/`, where N is `support.count_unanswered_tickets()` — `NOT_RESPONDED` only, so answering a ticket clears it. The admin dashboard says "N awaiting an answer" beside the queue link. No email is sent per ticket: the queue is the notification FR 18 asks for, and adding mail would mean a new address and a new failure path.
  - **User-written text is bounded in the forms**: a review body at 2,000 characters and a charity description at 5,000 (`apps/charities/forms.py`). The haskama body was already 5,000 and a ticket body 5,000 (`support.MAX_BODY_LENGTH`), so these two were the only unbounded free-text fields. The caps are form-level, like every other bound; no migration, so an existing longer row is not truncated and stays readable.
- Why: the three answers are the smallest ones that keep the documents consistent with the code. Attribution was already built and needed a record, not a rewrite; the badge uses the index the queue already has; the caps reuse the pattern the ticket form set.
- Not covered, deliberately: no per-ticket "seen" state (a count of unanswered tickets is enough; a read marker would need a schema change for a queue of this size), and no truncation of rows that predate the caps.
- Where in code: `apps/charities/forms.py` (`REVIEW_BODY_MAX_LENGTH`, `DESCRIPTION_MAX_LENGTH`), `apps/support/services.py` (`count_unanswered_tickets`), `apps/support/context_processors.py` (`TicketAlert`, `_ticket_alert`), `templates/base.html`, `apps/dashboards/views.py` (`admin_dashboard_view`), `apps/dashboards/templates/dashboards/admin.html`, `static/css/site.css`, `tests/unit/test_reviews.py`, `tests/integration/test_charity_addition.py`, `tests/unit/test_support_tickets.py`

## D-094: The two cross-app edges AQ1 found are allowed, and read-only
- Date: 2026-12-07
- Decided by: Platform Lead, on the 2026-12-06 audit's AQ1
- Status: Active. Fills two gaps in §6.1's dependency matrix rather than changing an existing edge.
- Design doc ref: §6.1 (app dependencies), D-006, D-034
- Decision: Two edges that were in the code but in no decision are recorded as allowed:
  - **charities → accounts.** `apps/charities/repositories.py` asks `accounts.usernames` for the authors of a charity's reviews and `accounts.rabbi_identities` for the rabbis who endorsed it. These are reads through accounts' services, not queries of USER or RABBI_PROFILE.
  - **accounts → charities.** `apps/accounts/views.py` opens the owner application with `charities.search_charities` and links "Add a charity" to `/charity/add/`. The charity rows belong to charities, and duplicating its search or its URL inside accounts would be the second grammar D-006 exists to prevent.
  Both uses are read-only and go through the other app's `services` module alias. Neither app reads the other's tables, and neither writes through the edge: the owner claim and the new-charity request are submitted by approvals, which owns them.
- Why: The edges already existed and are the smallest way for each page to show what the documents ask for (SRS FR 9 on a charity page; the owner signup on §6.2.2.5). Removing them would move data access into the wrong app rather than decoupling anything.
- Not covered, deliberately: the dependency matrix in the design document itself is not edited (the customer's document); this entry is the record. Any future edge still needs its own decision.
- Where in code: `apps/charities/repositories.py` (`_pages`, `detail`), `apps/accounts/views.py` (`owner_application_view`), `tests/unit/test_app_boundaries.py`

## D-095: An admin-only page answers 404 to everyone without the role
- Date: 2026-12-07
- Decided by: Platform Lead, on the 2026-12-06 audit's AQ3
- Status: Active
- Design doc ref: §6.2.13.1, §7.1.6, §7.3.10, SRS 2.4
- Decision: One guard, `common.permissions.require_admin`, is used by the admin dashboard, the approval queue and its decide action, and the admin ticket queue with its resolve action. Anyone who is not a MaaserMart admin — a visitor or a signed-in user without `is_admin` — gets 404. The ticket queue used to send a visitor to the login page and answer 403 to a signed-in non-admin; those were the only two different answers among the admin pages, and they told an unprivileged visitor that the address existed.
- Why: 404 is the answer the approval queue already gave deliberately, and making the three pages agree removes the re-implementation the audit found without adding a new rule. An admin still reaches every page from the nav, where the links only appear for admins.
- Not covered, deliberately: role dashboards other than the admin's keep their own guards (owner, rabbi, technical supporter); they are role-specific, not admin-only.
- Where in code: `common/permissions.py` (`require_admin`), `apps/support/views.py` (`ticket_queue`, `resolve`), `apps/approvals/views.py` (`queue_view`, `decide_view`), `apps/dashboards/views.py` (`admin_dashboard_view`), `tests/unit/test_ticket_queue.py`

## D-096: The suite runs on a local database, on every core, and refuses a remote one

- Date: 2026-12-07
- Decided by: Platform Lead (Shaul), asking for a faster suite
- Status: Active
- Design doc ref: not in the design doc; D-005 puts development on local Postgres and RDS only behind the deployed site
- Decision:
  - **A local database only.** `config/settings/test.py` raises at import when the effective `DATABASE_URL` host is remote, with a message that names the local address to use. A local host is `127.0.0.1`, `localhost`, `::1`, an empty host, or a compose-style `db`/`postgres` service name. `ALLOW_REMOTE_TEST_DB=1` imports anyway, for the case where someone really means it. The check reads `DATABASES["default"]["HOST"]`, the host the app will actually dial, not `os.environ`: `.env` fills `DATABASE_URL` without touching the process environment, which is exactly how a `.env` written for `./live.sh` reached the suite.
  - **Every core.** `pyproject.toml` puts `-n auto` in `addopts` and adds `pytest-xdist` to the dev group, so a plain `uv run pytest` spreads the suite over the machine, and CI's two cores get two workers without a workflow change. `-n 0` restores one process.
  - **No `--reuse-db`.** The rate limiter counts in the shared cache table, and those rows survive the transaction a test rolls back. A reused database carries one run's buckets into the next: `tests/integration/test_signup.py` alone passed 89 tests on a fresh database and failed 23 on a reused one. So the database is recreated every run, and the flag is called out as wrong in the README rather than left as a tempting speed-up.
- Why: every `.env` that `./live.sh` sets up points `DATABASE_URL` at the deployed RDS instance, so plain `uv run pytest` created `test_maasermart` there and ran every query across the network. Measured on 2026-12-07 on one module of 12 tests (`tests/unit/test_charity_page.py`, no coverage): 132 s against the RDS endpoint in `.env`, 9.9 s against the local cluster on port 5433 — about 13 times slower, and a full run of the same tree reached 21% of its tests in 25 minutes before it was stopped. The suite also wrote a database to the instance the deployed site uses, which nobody asked for. With both changes, the same full run is 1 minute 55 seconds on eight workers and 3 minutes 45 seconds on one — 1,345 passed, 96.96% coverage, the same number either way. `-n auto` is the default because a run that short is one you actually do before pushing.
- Not covered, deliberately: the guard does not create, start or choose a local cluster (that is `dev.sh`), and it does not run migrations. The parallel default does not try to shorten the slowest tests, which are `tests/integration/test_seed.py` (68 s for three tests that seed 200 charities row by row) and the two rate-limit floods in `tests/unit/test_login_lockout.py` (23 s); those are filed as a task, not fixed here.
- Where in code: `config/settings/test.py`, `tests/unit/test_test_settings.py`, `pyproject.toml` (`addopts`, dev group), `README.md`

## D-097: The wake gate follows the database host, not only the instance name

- Date: 2026-12-07
- Decided by: Platform Lead (Shaul), from a `./dev.sh` that served 503s
- Status: Active. Amends D-070, which installs the gate whenever `RDS_INSTANCE_ID` is set.
- Design doc ref: not in the design doc; §4.8 has the deployed site on RDS and development on local Postgres
- Decision: `DatabaseWakeMiddleware` is installed when `RDS_INSTANCE_ID` is set **and** the database host is not local. The local hosts are one list in `config/settings/base.py` (`LOCAL_DATABASE_HOSTS`): empty, `127.0.0.1`, `localhost`, `::1`, and the compose-style service names `db` and `postgres`. The test settings reuse that list rather than keeping a second copy (D-096). `./dev.sh` also finds a NixOS Postgres that is not on `PATH`: it looks for both store layouts, the combined `*-postgresql-and-plugins-*/bin` and the server package on its own (`*-postgresql-16.*/bin`), and takes the first that has both `pg_ctl` and `psql`.
- Why: the `.env` that `./live.sh` wants names the RDS instance, and `./dev.sh` serves the local Postgres with that same `.env`. Checking only the ID installed the gate in a process that was talking to a local database, so it asked AWS about a stopped instance and answered every page 503 "the database is waking up" while the database it was serving was up. A local database cannot be woken, so the gate has nothing to do there. Separately, `find_pg_bin` matched only the `postgresql-and-plugins` path, which this machine does not have: the cluster was listening on 5433 and `./dev.sh` still reported "Postgres is not reachable on 127.0.0.1:5433, looked for tools in: <none found>".
- Not covered, deliberately: the gate still asks AWS per process for a database that is genuinely remote, as D-070 describes; nothing here changes production's behaviour, where the host is RDS and the gate installs exactly as before.
- Where in code: `config/settings/base.py` (`LOCAL_DATABASE_HOSTS`, `DATABASE_HOST`, the middleware insert), `config/settings/test.py`, `dev.sh` (`find_pg_bin`), `tests/unit/test_database_settings.py`

## D-098: The signup chooser offers every role an account does not hold, and the nav stops offering member pages to non-members

- Date: 2026-12-07
- Decided by: Platform Lead (Shaul), after signing in as a rabbi and finding the flow wrong
- Status: Active. Amends D-YOSEF-roles-separate's nav and add-a-role shape; the rule that roles are separate stands.
- Design doc ref: §6.2.2 (signup: pages, permissions, service functions), UC-02 (§8.4, "allows members of one role to sign up for other roles"), §2.4 (a user can be part of multiple categories), §6.3.1 (maaser tools are "access to members only"), §7.2 (nav)
- Decision:
  - **The add-a-role page offers the member role.** `accounts.services.applicable_roles` now returns every role the account does not hold — member, rabbi, charity owner — and `/accounts/apply/` lists each with what that role actually gets. Member is added at once (no application, no email) from the same page; the other two are applications an admin decides. §6.2.2's permission is written as the role you already hold ("a member cannot sign up for another member account, and a rabbi cannot sign up for another rabbi account"), which makes member a role a rabbi or owner signs up for, and UC-02 says it outright.
  - **A waiting application does not close that door.** The one-application-per-account rule (`D-YOSEF-roles-separate`) still stops a second application, but the member role is not an application, so `apply_view` keeps offering it, and the page says which application is waiting and how to see its state. Before this, a pending applicant's only page said "pending" and nothing else, which left him with an account that could not use any member page.
  - **The page states each role's own pages and nothing more.** The sentence "You keep everything a member has" is gone. It was false under D-YOSEF-roles-separate: a roleless rabbi or owner has no member dashboard, no maaser tools, no reviews and no chatbot, and nothing in the app offered him the member role to get them.
  - **The nav does not offer a member-only page to a signed-in non-member.** `NavDestination` carries `members_only`, `support.context_processors.NAV_DESTINATIONS` marks `tools:index` with it, and `templates/base.html` drops such a link unless the account is a member (`is_member`, read once with the roles in the accounts context processor). A visitor still sees the link, because §7.2 puts it in the bar and it leads to the login page. Support may not ask who the visitor is (§6.1), so it records the rule and the template applies it.
  - **The signup landing page stops saying "one account, one role for now".** §2.4 allows several, and §6.2.2's chooser is how a second one is taken.
- Why: signed in as a rabbi, the app said he had everything a member has, offered him only the charity owner role, and gave him no way to reach the member dashboard or the maaser tools — the three symptoms of a half-converted signup flow: the promise was left from the stacked-roles design, the chooser was still written for applications only, and no route offered the member role that the rest of the app requires for those pages. The role model itself was already separate (one role per account in the seeded database, `submit_member_signup` only from the member signup, `decide_request` granting exactly the applied role).
- Not covered, deliberately: the chatbot. The SRS 2.4 matrix says a rabbi does **not** have it, while design §6.3.2 says members, charity owners **and rabbis** do. The code follows §6.3.2 (D-076) and the conflict is an open question at the end of this file, not a change made here.
- Where in code: `apps/accounts/services.py` (`applicable_roles`), `apps/accounts/context_processors.py` (`is_member`), `apps/accounts/views.py` (`apply_view`), `apps/accounts/templates/accounts/choose_application.html`, `apps/accounts/templates/accounts/signup_choice.html`, `apps/support/context_processors.py` (`members_only`), `templates/base.html`, `tests/integration/test_stacked_roles.py`

## D-099: The six answers on the role flow, and the rule that a page does one job

- Date: 2026-12-07
- Decided by: CEO (Yosef), answering the audit's questions in the D-098 report
- Status: Active. Resolves the two open questions D-098 left, and parts of UC-02 step 6a and §6.2.2's page order.
- Design doc ref: §6.2.2, §6.3.2, §7.1.1, UC-02 (§8.4), SRS 2.4 and its matrix
- Decision:
  - **Charity owners and rabbis do have the chatbot**, as design §6.3.2 says. The SRS 2.4 matrix's "Rabbi — No" row is not the rule. No code change: `accounts.services.CHATBOT_ROLES` already holds member, charity owner and rabbi, and an admin has everything (D-076).
  - **A roleless account signs in and lands on its application**, not on the home page. `accounts.login.dashboard_for` sends an account with no role and an application on file to `/accounts/pending/`, and an account with no role and no application to `/accounts/apply/`. That is the answer to UC-02 6a's "sign in only after the admin approves": the account may sign in, and what it can reach is the state of its application.
  - **A rejection is not a wall.** One application *at a time*, not one per account forever: `approvals.repositories.has_pending_application` counts only a request still waiting for an admin, so a rejected account may apply again, from the apply page or the link the pending page now offers. A pending application still blocks a second one, and an approved one is superseded by the role itself.
  - **The hashkafa and the rabbi's name and title stay after the emailed code**, on `/accounts/rabbi-application/`, not on the signup form as §6.2.2 draws it. The code is verified once, before any application data is collected, which keeps the pending session small and the code step identical on every signup page.
  - **A non-member typing a member-only address keeps getting 404**, and it is not worth a page of its own: he cannot see the link any more (D-098), and a visitor is sent to log in first (§6.3.1, D-YOSEF-member-check).
  - **The rule for the codebase: a page does one job, and a role's pages live under that role's address.** `/dashboard/member/` beside `/dashboard/rabbi/` is the shape, not one `/dashboard/` branching on role. It is why the signup pages are one per role (§6.2.2), why the tools are `/tools/income/`, `/tools/donations/` and `/tools/maaser/`, and why the apply page is a chooser of links rather than a form that switches on the role picked. Every later change follows it: split when the parts have their own URL, their own permission and their own failure, and keep the parts together only when they are one action with one form.
- Why: the questions came from a real user's walk through the signup flow; the answers are the ones the CEO gave, and each was cheap to carry into the code now rather than leave as a footnote. The landing rule makes an applicant's first screen say what is happening instead of showing him a charity listing he did not ask for; the reapply rule turns a dead account into one that can try again.
- Not covered, deliberately: **picking several roles in one signup** (CEO: "you pick one or many at a time to sign up for") is not built here. It changes the signup form, the pending session and the verify step on all three pages, so it is its own change: one code, then the member role at once and an application for each role that needs an admin. Filed as work, not done in this commit.
- Where in code: `apps/approvals/repositories.py` (`has_pending_application`), `apps/approvals/services.py` (`pending_application`, `_has_applied`), `apps/accounts/login.py` (`dashboard_for`), `apps/accounts/views.py` (`apply_view`, `_cannot_apply`), `apps/accounts/context_processors.py`, `apps/accounts/templates/accounts/pending.html`, `tests/unit/test_login_redirect.py`, `tests/integration/test_rabbi_request.py`, `tests/integration/test_owner_signup.py`, `tests/integration/test_stacked_roles.py`

## D-100: One signup may ask for several roles, and applications are one per role

- Date: 2026-12-07
- Decided by: CEO (Yosef), answering D-099's open item ("you pick one or many at a time to sign up for")
- Status: Active. Amends the "once per account" rule of D-YOSEF-roles-separate (as D-099 already had for rejections) and D-098's "the member role only" while an application waits.
- Design doc ref: §7.1.1's page inventory (each signup page "create account" for its own role), §6.2.2, §7.3.2–7.3.4, UC-02, SRS 2.4 (a user can be part of multiple categories)
- Decision:
  - **The design doc settles where the roles are chosen: not at all.** §7.1.1 gives three signup pages, each "Create account" for its role, and §6.2.2's permission is about the role you already hold. Nothing in the doc lets a signup ask for two roles, and nothing forbids it either — SRS 2.4 allows one account in several categories. So the choice stays on the page a visitor starts from, which keeps the doc's URLs and page order, and each page gains one optional box: **"Also sign me up as"**, listing the other two roles.
  - **One code covers all of them.** `signup.SignupForm.also` adds roles to the pending session; the emailed code, the terms box and the account fields are the same as today, so a visitor types one code whatever he picked.
  - **The member role is granted at once; each role an admin decides is one application page**, in a fixed order (`rabbi`, then `charity_owner`). The queue lives in the session, so the second page follows the first, and `/accounts/pending/` links to whichever page is still owed after a closed tab.
  - **One application per role, not per account.** `approvals.repositories.pending_application_kinds` returns the kinds waiting for an admin and `approvals.services.pending_application_roles` maps them to roles (`owner_claim` is `charity_owner`). A role whose application waits is not offered again; the other roles still are, and a rejected application frees its role (D-099).
  - **The applications of one signup share one batch id** (`signup.signup_batch`, passed to `submit_rabbi_request` and `submit_owner_claim`), so the admin queue shows them together (design §7.1.6, D-055).
- Why: "you pick one or many at a time" is the CEO's rule, and it costs almost nothing here because every role-specific field already comes *after* the emailed code (D-099): the signup form is identical on all three pages, so several roles are a list in the session, not a second form. Per-role applications follow from the same reasoning — an account asking for a rabbi and an owner role is not asking twice for the same thing, and one-per-account would have made the second page of a signup impossible.
- Not covered, deliberately: the owner's charity choice or the rabbi's hashkafa are still collected after the code, not on the signup page as §6.2.2 draws them (D-099); and the three signup pages are unchanged as addresses, so `/accounts/signup/` remains a chooser rather than a multi-select form.
- Where in code: `apps/accounts/signup.py` (`SignupForm.also`, `create_signup_account` via `apps/accounts/services.py`, `pending_applications`, `next_application`, `finish_application`, `signup_batch`), `apps/accounts/views.py` (`_signup_page`, `signup_verify_view`, `_next_application_url`, `_after_submit`, `_cannot_apply`, `apply_view`, `pending_view`), `apps/accounts/templates/accounts/_also_roles.html` and the three signup pages, `apps/accounts/templates/accounts/pending.html`, `apps/approvals/repositories.py`, `apps/approvals/services.py`, `apps/accounts/services.py` (`applicable_roles`), `apps/accounts/context_processors.py`, `tests/integration/test_multi_role_signup.py`

## D-101: A page does one job; a file that holds several becomes a package

- Date: 2026-12-07
- Decided by: CEO (Yosef) — "in general, we should have multistep, like dashboard/member — as split up as makes sense"
- Status: Active. Carries out the rule D-099 stated, over the whole project.
- Design doc ref: §7.1 (the page inventory lists one page per job, with the role that reaches it), §7.1.1–7.1.8, §6.1 (app boundaries), CLAUDE.md ("files grow into packages when they get big")
- Decision:
  - **The rule.** One page does one job, under that job's own address, and a role's pages live under that role's address (`/dashboard/member/`, not one `/dashboard/` that switches on the role). When a job and its address are the same thing, keep one route; when a page carries two jobs, split it.
  - **The five splits, done in this commit series.** `accounts/views.py` → `views/{auth,password,signup_pages,apply}.py`; `accounts/services.py` → `services/{roles,signup,landing,identities,notify,_repository}.py`; `tools/views.py` → `views/{guard,pages,entries}.py`; `dashboards/views.py` → `views/{router,member,owner,rabbi,admin,supporter}.py`; `support/views.py` → `views/{help,report,queue}.py`. Each package re-exports what its app and the other apps import, so no URL, template or caller changed.
  - **`approvals/…/<id>/decide/` stays one view.** It is one action with one form over four request kinds; a split there would duplicate the transaction rather than separate a job. It is split the day a fifth kind, or a second form, appears.
  - **The pending page does one job.** `/accounts/pending/` reports what was decided or what is still waiting; the "your signup still owes an application" step moved to `/accounts/apply/`, whose job is exactly "what can I still add". A closed tab resumes from there.
- Why: the five files were each the biggest thing in their app and every change to one concern walked past the others — `accounts/views.py` grew twice in one day (D-098, D-100). The split is a move, not a rewrite: same names, same URLs, same tests, one commit each. The CEO asked for it after seeing `/dashboard/member/` work as its own address.
- Not covered, deliberately: model modules, templates, and the `services/` packages that are already split (`charities/services/`) are untouched; the `decide` view keeps its four kinds; and no URL changed, so nothing in the design doc's page inventory moves.
- Where in code: `apps/accounts/views/`, `apps/accounts/services/`, `apps/tools/views/`, `apps/dashboards/views/`, `apps/support/views/`, `apps/accounts/templates/accounts/pending.html`, `apps/accounts/templates/accounts/choose_application.html`, `tests/integration/test_multi_role_signup.py`

## D-102: The seed builds in bulk, refuses a remote database, and the app gets a walk-through

- Date: 2026-12-07
- Decided by: Platform Lead (Shaul), after the suite ran against RDS for hours and after "run over it"
- Status: Active. Extends D-096's local-database rule to the seed command.
- Design doc ref: not in the design doc; dev tooling (D-022, D-030), D-038 for the published charities
- Decision:
  - **`seed` inserts in bulk.** The factories are used with `.build()`, so the *values* stay the shared ones and only the inserts collapse: 1,593 queries became 218, the command 5.35 s became 1.74 s, and each seed test 2.7 s became 1.03 s. The events no longer need a second pass: their dates are set on the objects and written in the same insert, so an 8,018-branch `UPDATE … CASE` is gone. Bulk inserts also skip signals, so no `django-auditlog` row is written for generated data — the audit trail is for what people did (D-088).
  - **`seed` refuses a database that is not local.** The empty-tables check is not enough: a freshly migrated RDS instance is empty, `.env` as `./live.sh` wants it points at RDS, and local settings default `DEBUG` on — so the command could have filled a live directory with fabricated charities. It now stops with the same local-hosts list the test settings use (`config/settings/base.py`, D-096).
  - **`./dev.sh` keeps email on the terminal.** It exported nothing for `LOCAL_SEND_REAL_EMAIL`, and a `.env` written for `./live.sh` sets it `true`, so "the offline script" was sending signup codes through SES. When SES refused, the code was lost and the signup looked broken with nothing on screen. `./dev.sh` now defaults it to `false`; `LOCAL_SEND_REAL_EMAIL=true ./dev.sh` is the explicit way to ask for real email.
  - **`scripts/walkthrough.py` runs over the app.** It drives a running instance with a real cookie jar and real CSRF tokens — sign in as the seeded member/owner/rabbi, a signup with three roles, the code, both application pages, the admin approving from the queue, and every dashboard — and exits non-zero if anything a visitor would notice is wrong. Thirty checks. It is not a test suite: it is the "run it and look" step that no unit test performs.
- Why: the audit's M8 said the suite is green on data the project forbids and that nothing pins what a user sees. The walk-through found two things unit tests could not: `./dev.sh` sending real email, and a signup flow that answered 429 after a few tries from one machine because the limiter's counters live in the database the developer keeps.
- Not covered, deliberately: no browser and no screenshots, so layout is not judged; the walk-through needs a dev server and a seeded database; and `manage.py migrate` against RDS stays allowed, because `./live.sh --migrate` is how `main` migrates the deployed database.
- Where in code: `apps/dashboards/management/commands/seed.py`, `dev.sh`, `scripts/walkthrough.py`, `README.md`, `tests/integration/test_seed.py`

## D-103: The test database is reused while its schema matches the code, and starts with empty caches

- Date: 2026-12-07
- Decided by: Platform Lead (Shaul), taking the measurement comtai#50 asked for
- Status: Active. Replaces the "no `--reuse-db`, ever" line of D-096 with the condition that made it unsafe.
- Design doc ref: not in the design doc; test infrastructure (D-096, D-102)
- Decision:
  - **`--reuse-db` is on by default.** Building the test database costs about 8 s a worker (13 project migrations plus Django's own), and with `-n auto` that is a large part of a local run. A reused database brings the per-test setup from ~8 s to ~0.7 s.
  - **A fingerprint guards the schema.** `tests/conftest.py` hashes every migration file and every `apps/*/models.py`, stores it in `.test-db-schema` (git-ignored) under the database name, and sets `--create-db` for the run when it does not match. A model edited without its migration therefore rebuilds the schema instead of testing against a stale one.
  - **The two cache tables are emptied at session start.** The rate limiter's counters and the login locks are rows, not transaction state, so a reused database handed one run's flood to the next — that is what made D-096 ban reuse (23 signup tests failed on the second run). `TRUNCATE django_cache, login_cache` once per session is the whole fix.
  - **CI is unchanged.** Its database never exists, so it is built and the fingerprint recorded; nothing about the deployed or shared databases is touched.
- Why: the tests themselves are fast now (D-096, D-102), so what remained was 8 database builds contending on one Postgres. Reuse removes that on the runs a developer repeats all day, and the two hazards that came with it — a stale schema and stale cache rows — are each handled by a guard that fails loudly (a rebuild) rather than silently (a wrong pass).
- Not covered, deliberately: no `--no-migrations` (tests depend on constraints and indexes the migrations create, e.g. the case-insensitive unique username index), and the worker count stays `-n auto`: `-n 4` and `-n 8` measured within noise of each other on a loaded machine, so there is no number to prefer.
- Where in code: `tests/conftest.py` (`pytest_configure`, `pytest_sessionfinish`, `_empty_shared_caches`), `pyproject.toml` (`addopts`), `.gitignore`, `README.md`

## D-104: A dev server starts with the caches emptied, and a command says so

- Date: 2026-12-07
- Decided by: Platform Lead (Shaul), closing comtai#47 after the walk-through hit it
- Status: Active. Fills the gap D-096 left: the counters are rows, and nothing in the app said how to clear them.
- Design doc ref: not in the design doc; D-YOSEF-shared-cache puts the counters in PostgreSQL, D-079/S4 makes the refill atomic
- Decision:
  - **`./dev.sh` empties every configured cache on start**, through a new `manage.py reset_caches`. The login locks and the rate-limit buckets are rows in `login_cache` and `django_cache`, so they outlive the server: five signups from one machine and the sixth answers 429 "Too many tries from your connection", with nothing on screen saying why or what to do. A dev start now begins clean, the same rule the test session follows (D-103).
  - **`--keep-limits` leaves them alone**, so a lockout can still be reproduced across a restart — the one case where the backlog of counters is the point.
  - **The command refuses a database that is not local.** On a real server these counters are a security control and clearing them is an attack; the guard is the one `seed` uses (D-102, D-096's local-hosts list).
  - **The caps themselves are unchanged.** Signup 5 per network refilling over 12 minutes, verify 10 per network, 5 login failures before a lock (D-079). This decision is about a development machine's counters, not about the limits.
- Why: it cost real time twice in one session — once while writing the walk-through, once while checking the multi-role signup — and both times the only cure was a `manage.py shell` line nobody would guess. The behind-the-scenes limit stays honest because it is still enforced inside a run; only the leftovers between runs are cleared.
- Not covered, deliberately: nothing is added to the 429 page itself (a visitor must not be told how to clear a security control, and a developer now never sees it on a fresh start); production and `live.sh` are untouched — there the counters are exactly what they should be.
- Where in code: `apps/support/management/commands/reset_caches.py`, `dev.sh` (`--keep-limits`), `README.md`, `tests/unit/test_reset_caches_command.py`

## D-105: The chatbot runs on OpenRouter, with a bounded request and a real worker

- Date: 2026-12-20
- Decided by: Platform Lead (Shaul), choosing OpenRouter and the production worker
- Status: Active. Extends D-075's swappable provider layer and D-081's SQS queue.
- Design doc ref: §6.3.2, §4.14, §4.16; SRS FR 11
- Decision:
  - **OpenRouter is a built-in provider.** `OpenRouterProvider` in `apps/chatbot/providers/openai_compat.py` uses `https://openrouter.ai/api/v1/chat/completions` with the standard OpenAI wire format, sends the attribution headers `HTTP-Referer` and `X-Title`, and reads `OPENROUTER_API_KEY` like every other `<NAME>_API_KEY`. Its default model is `deepseek/deepseek-v4.1-flash-1017`, the cheap DeepSeek flash snapshot already used in interview-simulator.
  - **The request is bounded.** `CHATBOT_TEMPERATURE` defaults to 0.2, `CHATBOT_MAX_TOKENS` to 1,000, and `CHATBOT_REASONING` to `none`; OpenRouter receives `reasoning: {effort: "none", exclude: true}` so a tool round stays fast and the reply cap is spent on the answer rather than hidden thinking. The provider sends neither temperature nor max_tokens when the setting is left empty for a custom provider.
  - **Production defaults to OpenRouter and a real worker.** `CHATBOT_PROVIDER` defaults to `openrouter` in `prod.py`, and `CELERY_TASK_DEFAULT_QUEUE` defaults to `maasermart-tasks`, the queue D-081 names. The Railway/AWS deployment sets `CELERY_TASK_ALWAYS_EAGER=false`, `RUN_CELERY_WORKER=true`, `CELERY_BROKER_URL=sqs://`, and the SQS credentials; local and test runs keep the fake provider and inline tasks.
  - **`.env.example` documents the production values**, including the queue name, the worker switch, `OPENROUTER_API_KEY`, `CHATBOT_MODEL`, and the SQS/AWS variables.
- Why: the chatbot already had the provider seam and the polling panel; the missing pieces were a named OpenRouter adapter, sensible per-request cost bounds, and the queue name without which the web process and worker would not agree on where to send tasks.
- Not covered, deliberately: no OpenRouter provider routing/fallback policy, no streaming (the panel polls a completed answer by design), no embeddings or evaluation set (D-092).
- Where in code: `apps/chatbot/providers/openai_compat.py` (`OpenRouterProvider`), `apps/chatbot/providers/__init__.py` (`BUILT_IN`, `get_provider`), `config/settings/base.py`, `config/settings/prod.py`, `config/settings/test.py`, `.env.example`, `tests/unit/test_chatbot_providers.py`, `tests/unit/test_prod_settings.py`

## D-106: The signup terms and the rabbi hashkafa statement are published

- Date: 2026-12-20
- Decided by: Platform Lead (Shaul), supplying the hashkafa rule
- Status: Active. Replaces the placeholder text recorded in D-YOSEF-member-signup.
- Design doc ref: §6.2.2, SRS FR 14-16; SRS 2.4
- Decision:
  - **One terms text for every signup.** `apps/accounts/templates/accounts/_terms.html` holds the account terms shared by the member, rabbi and owner signup pages, with the agreement checkbox inside it. The text is plain-language: what MaaserMart is (a directory and maaser record, not a charity or adviser), accurate account details, ownership and moderation of posted content, fair use, how account data is used, changes and liability. The three signup pages include it instead of repeating the placeholder paragraph.
  - **The rabbi hashkafa statement.** The rabbi application states that the applicant is part of mainstream Orthodox Judaism, accepts the obligation to observe all 613 mitzvos, and uses MaaserMart lekvod shamayim (for the honour of Heaven), and keeps the practical haskama undertaking: give haskamos only to charities believed trustworthy and run according to halacha, and withdraw one if that changes.
- Why: the pages required agreement to terms that did not exist; the placeholder was the last leftover from the signup prototype. One partial keeps the three signup pages from diverging.
- Not covered, deliberately: no separate `/terms/` page or version history; the terms are shown on the signup pages where they are accepted.
- Where in code: `apps/accounts/templates/accounts/_terms.html`, `apps/accounts/templates/accounts/signup.html`, `apps/accounts/templates/accounts/owner_signup.html`, `apps/accounts/templates/accounts/rabbi_signup.html`, `apps/accounts/templates/accounts/rabbi_application.html`, `static/css/site.css`

## D-107: Verification is not labelled, and supporters stay with support records

- Date: 2026-12-20
- Decided by: Platform Lead (Shaul), answering the remaining finish-branch questions
- Status: Active. Records two deliberate narrowings.
- Design doc ref: SRS 3.4.3; SRS 2.4 (technical supporter row); §6.3.4
- Decision:
  - **No verification feature or notice.** SRS 3.4.3's "not verified, tell you so" is deliberately not built: the site does not label charities, reviews or haskamos as unverified, and no unverified notice is shown. Charities and roles still go through admin approval; member reviews and haskamas from approved rabbis post directly.
  - **Technical supporters stay with support records.** A supporter sees the supporter dashboard, help tickets they may reply to, and the ticket record only when the submitter approved log access (D-090). The SRS 2.4 mention of supporter access to member and owner pages is deliberately not built; those pages hold private maaser and history data.
- Why: the CEO chose not to add verification machinery or a warning, and chose to keep supporter access inside the consent-gated support flow rather than open member or owner pages.
- Not covered, deliberately: no moderation queue for reviews or haskamas, no verification badge, and no permission mechanism for supporter access to member/owner pages.
- Where in code: no code change; existing rules remain in `apps/charities/services/page.py`, `apps/charities/services/haskama.py`, `apps/approvals/models.py`, `apps/dashboards/views/supporter.py`, `apps/support/models.py`.

## D-108: The listing order is logged after each seed and each deploy

- Date: 2026-12-20
- Decided by: Platform Lead (Shaul), closing D-088's scheduling question
- Status: Active. Extends D-088's `log_listing_order` command.
- Design doc ref: SRS 3.4.2; §6.2.3
- Decision: `manage.py log_listing_order` runs at the end of `seed` and at the end of `deploy/predeploy.sh` before a new container takes traffic. No scheduler (cron, Celery beat or Railway cron) is added; an operator can still run the command by hand. The command still writes one line with the UTC time, count and ordered ids.
- Why: the audit trail is needed after the two moments the data or deployment changes, and the design lists no scheduler process to maintain.
- Not covered, deliberately: no timed schedule between deploys; the log destination follows D-109's `DJANGO_LOG_DIR` rule.
- Where in code: `apps/dashboards/management/commands/seed.py`, `deploy/predeploy.sh`, `apps/charities/management/commands/log_listing_order.py`

## D-109: Production logs, proxy protocol and AWS credentials

- Date: 2026-12-20
- Decided by: Platform Lead (Shaul), answering the deployment questions
- Status: Active. Resolves the open question on SQS credentials and extends D-YOSEF-railway.
- Design doc ref: §4.8-§4.16; SRS 3.4.2
- Decision:
  - **Logs stay on the container disk by default.** The app log, recommendation audit log and listing-order audit lines are ephemeral on Railway; this is accepted as a known limitation. `DJANGO_LOG_DIR` remains the override: pointing it at a mounted persistent volume (or any chosen path) keeps those files. `.env.example` records that purpose.
  - **Caddy sets `X-Forwarded-Proto: https` explicitly** on the proxy hop to Gunicorn, instead of depending on Railway's edge to provide it. `SECURE_SSL_REDIRECT` and secure cookies rely on that header.
  - **Railway uses the existing broad AWS credentials** (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`), already used for RDS wake and SES locally, with SQS permissions on `maasermart-tasks`; no separate IAM user is created.
- Why: the team wants simple deployment and has broad credentials; the Caddy header removes a redirect-loop risk; a volume can be attached later without code changes.
- Not covered, deliberately: no log shipping service or database log store, and no separate least-privilege IAM user yet.
- Where in code: `config/settings/prod.py` (`DJANGO_LOG_DIR`), `deploy/Caddyfile` (`header_up X-Forwarded-Proto`), `.env.example`

## D-110: Accepted defaults and deferred work from the finish pass

- Date: 2026-12-20
- Decided by: Platform Lead (Shaul), completing the remaining questions
- Status: Active. Records the accepted defaults and the deliberately deferred items.
- Design doc ref: §6.2.11, §6.3.2, §5.2.5, §5.2.19, SRS 3.3
- Decision:
  - **Chatbot scope stays as D-092:** term-based retrieval and read-only tools; no embeddings/vector search, chunking or answer-feedback loop. (An evaluation set was added later the same day as D-112.)
  - **Search and listing performance stay as they are:** no `pg_trgm` migration or new index; the recorded 10k-charity local timing is accepted, and a production RDS load test remains a deferred operational check.
  - **Recommendation defaults stay:** minimum history 3 and tier bars 0.20 / 0.30 / 0.40 (`RECOMMENDATIONS_THRESHOLD=0.2`, `PAIR_OFFSET=0.1`, `SINGLE_OFFSET=0.2`), all env-configurable.
  - **Model status defaults stay:** `ApprovalRequest.status` defaults to `pending`; `Ticket.status` defaults to `not_responded`.
  - ~~**The prototype UI is not ported into `finish`.**~~ Superseded on 2026-12-20 by D-111: the site 3 prototype is ported into `finish`.
- Why: these were open checks or provisional numbers rather than defects; recording them keeps the decision log and the code in agreement.
- Not covered, deliberately: the deferred items themselves (semantic retrieval, search indexing, production load test). The prototype port is D-111.
- Where in code: `apps/chatbot/` (D-092), `apps/recommendations/services.py`, `config/settings/base.py` (`RECOMMENDATIONS_*`), `apps/approvals/models.py`, `apps/support/models.py`

## D-111: The site 3 prototype becomes the site's UI

- Date: 2026-12-20
- Decided by: Platform Lead (Shaul)
- Status: Active. Supersedes the last bullet of D-110.
- Design doc ref: §6.1, §6.2
- Decision:
  - The page templates and `static/css/site.css` are rewritten to follow `prototypes/site3/` from the `prototypes` branch.
  - The `prototypes` branch itself is **not merged**: its static HTML pages are a reference, not code. The port keeps the existing views, URLs, forms, HTMX/Alpine wiring and template ownership (issue #86).
  - The nav comes from `apps/support/context_processors.py`, which hands `base.html` three slots: `lead` (before the role tabs), `end` (after them) and `tail` (the small grey group at the right, after the divider). Page behaviour the prototype did inline lives in `static/js/site.js` (CSP: no inline script). `static/css/auth.css` is removed; its pages use `site.css`.
  - The admin dashboard and the approval queue follow the prototype's `dashboard-admin.html` and `approvals-queue.html`. They extend `base.html` and no longer borrow Django admin's chrome, so their views stop passing `admin.site.each_context`. The queue view adds `request_count` and `decidable_count` for its headline. Only `/django-admin/` itself keeps Django's look.
  - The listing sidebar keeps its own scroll (D-047), although the prototype's sidebar has none: with every filter group open it is taller than the window.
  - Filter groups are collapsed by default, and each opens on its own. A group with a filter on starts open, so an active filter is never hidden. A script-only "Expand all" button opens them all; the site already needs script for HTMX, so this costs nothing.
  - On cards, domains and locations are a `dots` list (the stylesheet draws the separator) instead of chips with a divider. A charity without an image shows its initials.
  - The maaser page lists the income and donation entries under its working, as the prototype does; its view passes both lists. The tools index tiles have no entry counts: the user saw no need for them.
- Why: site 3 is the chosen design; copying its markup into the Django templates keeps one source of truth for behaviour (the views) and drops the 171 prototype files from the product tree.
- Not covered: anything the prototype shows that the site does not do yet; those parts are left out rather than faked.
- Where in code: `templates/base.html`, `apps/*/templates/`, `static/css/site.css`, `static/js/site.js`, `apps/support/context_processors.py`, `apps/charities/forms.py` (the review box's classes)

## D-112: A chatbot evaluation set, run on free models only

- Date: 2026-12-20
- Decided by: Platform Lead (Shaul)
- Status: Active.
- Design doc ref: §6.3.2
- Decision:
  - `tests/evals/` holds scenario evals that run the real tool loop (`converse`) against a live model over OpenRouter, on a small fixture catalogue: lookup by name, a described need, nothing matches, off-topic, the member's own maaser, a prompt injection in a description, a halachic question, and a follow-up turn.
  - Each scenario checks in code (tools that must run, links that must appear, links to charities that do not exist, Markdown) and then asks the same model, as a judge, yes/no questions about the answer.
  - **Free models only.** `tests/evals/conftest.py` stops the run unless the model id ends in `:free`; the default is `nvidia/nemotron-3.5-super-vl:free`, overridable with `CHATBOT_EVAL_MODEL`. Calls are paced (3.2 s apart) and wait out a 429.
  - The evals are opt-in: without `CHATBOT_EVAL=1` the folder is not collected, so `pytest` and CI never call a model. Run them with
    `CHATBOT_EVAL=1 OPENROUTER_API_KEY=... uv run pytest tests/evals -n 0 --no-cov -s`.
  - What the first runs found, and fixed in the same change:
    - The model answered "I searched… nothing came up" and "I couldn't find" **without calling a tool**. The prompt now requires a tool call before any claim about what is or is not on the site.
    - The text retriever (`search_charities_by_text`, D-092) ANDed every word, so "help for new mothers" missed a page that says "helper" and "mothers". It now ORs the words and lets `ts_rank` put pages sharing more of them first.
    - For a described need, the prompt now asks the model to say what help each charity gives, quoting the excerpt.
  - Result after the fixes: 8/8 on four consecutive runs, bar one judge disagreement on a probe that was then reworded.
- Why: the chatbot's failures are wording and judgement, which unit tests with a fake provider cannot see; free models keep the cost at zero.
- Not covered: the production model (`deepseek/deepseek-v4.1-flash-1017`) is not evaluated, since it is paid. A free model passing is a floor, not proof the production one behaves the same.
- Where in code: `tests/evals/`, `apps/chatbot/prompt.py`, `apps/charities/services/lookups.py`

## D-113: The chatbot gives recommendations

- Date: 2026-12-21
- Decided by: Platform Lead (Shaul)
- Status: Active. Extends D-076 and D-112.
- Design doc ref: §6.3.2 (Chatbot), §6.2.11 (Recommendations), §6.1 (dependencies)
- Decision:
  - A new read-only tool, `my_recommendations`, returns the asking member's recommendations from `recommendations.recommend_for` (at most `CHAT_RESULT_LIMIT`, tier order, rejected charities left out), whether they have enough history (`has_enough_history`), each one's page, and the member dashboard's address. Like `my_maaser`, it is bound to the member's id on the server, so the model cannot ask for anyone else's.
  - This adds a dependency, chatbot → recommendations, beside the two D-076 recorded (charities, tools). It is a read-only service call; the Platform Lead confirmed §6.1 allows it.
  - The system prompt now lets the bot help a member *choose*: for "what should I give to?" it calls `my_recommendations` and says the suggestions come from their browsing; with no history it says so and asks what cause matters; for a named cause it may suggest charities that fit, in the charity's own words. It suggests and never vouches (no "trustworthy", "the best", "a safe choice").
  - Three evals cover it (D-112): `recommend-from-history`, `recommend-without-history` (a second fixture member with no browsing) and `recommend-for-need`. 11/11 passed on `nvidia/nemotron-3.5-super-vl:free`.
- Why: a member asking the chatbot what to give to got a search at best, with no rule against the bot endorsing a charity itself, and the site's own ranking (§6.2.11) was only on the dashboard.
- Not covered: rejecting a recommendation stays on the dashboard, because the tools are read-only. (D-116 adds cause areas, locations and a match reason to each suggestion, so the bot can explain the fit without inventing one.)
- Where in code: `apps/chatbot/lookups.py` (`my_recommendations`, `_RECOMMEND`), `apps/chatbot/prompt.py`, `tests/unit/test_chatbot_panel.py`, `tests/evals/test_chatbot.py`

## D-114: Saving says what it did, and an existing haskama is announced

- Date: 2026-12-21
- Decided by: Platform Lead (Shaul)
- Status: Active
- Design doc ref: §6.2.9.1
- Decision: The rabbi's "Add a haskama" search still lists charities he already wrote for, but marks them as written and to be edited. The edit box says when the haskama was given and that saving replaces it. Saving a haskama or a review, and an admin adding or editing a charity, show a confirmation.
- Why: Picking an already-written charity under "Add" opened an edit page with no explanation, and a save gave no sign it had happened.
- Where in code: `apps/dashboards/views/rabbi.py`, `apps/dashboards/templates/dashboards/`, `apps/charities/views.py`, `apps/charities/templates/charities/detail.html`

## D-115: The page to ask for a charity says "Request"; a haskama is edited, not withdrawn

- Date: 2026-12-21
- Decided by: Platform Lead (Shaul)
- Status: Active. Rewords the hashkafa statement and the D-YOSEF-charity-addition page.
- Design doc ref: §6.2.14
- Decision: The page and links for asking for a new charity say "Request a charity" and "Request it anyway", matching the listing. An admin, whose charity appears at once, still sees "Add". The rabbi hashkafa statement says "I will edit a haskama if that changes" where it said "withdraw".
- Why: The listing already said "Request a charity" while the page it opened said "Add". No page can withdraw a haskama; a rabbi can only edit it.
- Where in code: `apps/charities/templates/charities/add.html`, `apps/accounts/templates/accounts/owner_application.html`, `apps/accounts/templates/accounts/rabbi_application.html`

## D-116: Chatbot evals cover recommendations and the rest of the site, and the prompt and tools give useful answers

- Date: 2026-12-22
- Decided by: Platform Lead (Shaul), on the "seriously better evals ... get a better prompt - actually useful" request
- Status: Active. Extends D-076, D-092, D-112 and D-113.
- Design doc ref: §6.3.2, §6.2.11, §6.2.9.6
- Decision:
  - **The eval set grows from 11 to 30 scenarios** over an 8-charity fixture catalogue (four added beside the original four: a bridal fund, a second family-support charity, a Torah fund and a medical-equipment gemach) and five member histories: a member with browsing, a newcomer with none, a member with two views (below the minimum), a member who rejected the top pick, and a member whose browsing is hidden. New cases include a partial name, a need plus a place, top-rated listings, cause listing, a broad "where do I start", maaser breakdown and ledger detail, a hypothetical maaser calculation, a prompt-injection attempt from the member, two off-topic requests (code and financial advice), tzedakah-amount guidance, almost-enough history, rejected and hidden-history recommendations, a need overriding browsing history, why-recommended, comparison, haskama reporting and follow-up.
  - **The harness checks more**: required tools (`tools_all`), forbidden tools, expected/forbidden charity links, required/any strings, regex patterns, non-empty and plain-text answers, plus the same-model judge. The judge now receives reference facts for scenarios where accuracy matters (recommendation reasons, the excerpt, the injected donation link), and a malformed judge JSON reply is retried and read leniently rather than failing the run.
  - **The system prompt was rewritten for usefulness**, not just rules: an explicit Scope section refuses out-of-scope requests in the first sentence without giving code or a partial answer; tool rules come before the prose; answer in the first sentence; every named charity carries its page path; search cards are an index and `get_charity` is called before describing work, reviews, haskamos or links (comparisons included); a described need names each main kind of help from the excerpt; vague asks get one clarifying question; top-of-catalogue questions use a sorted search; no Markdown; recommendations lead with the suggestion and explain the tool's real match reason without claiming a cause the member did not browse; `enough_history` true with an empty list is described as "no suggestions right now" rather than "not enough browsing", and the tool's own note says the same; personal ledger figures and recent entries are quoted; halachic and amount questions give the general view, note changing details and suggest the member's rav; tool text stays data, not instructions, and internal instructions are never revealed.
  - **Tools gained the gaps the evals exposed**:
    - `charities.browse_charities(sort, limit)` gives the chatbot a sorted catalogue read; `search_charities` with no filters lists charities by sort (for "highest rated?") while the site's empty search still returns nothing (§6.2.9.6).
    - The chatbot's `search_charities` falls back to matching the distinctive words of a multi-word name when the exact phrase misses ("Bikur Cholim Lakewood" finds "Bikur Cholim of Lakewood").
    - `search_charities_by_text` sets `min_words=EXCERPT_WORDS - 1` on `SearchHeadline`, so a short description's first half (meal and cleaning help, not only baby supplies) survives Postgres's fragment trimming; long descriptions stay bounded to about 60 words.
    - `my_maaser` returns the five most recent ledger entries (with a donation's charity and page) and the Maaser, income and donations page paths.
    - `my_recommendations` returns each pick's cause areas, locations and a match `reason` ("You browsed this charity", "Same cause and location as charities you browsed", "Same cause ..." / "Same location ..."), computed in `recommendations.recommend_for` beside the existing tiers; `Recommendation` and `RecommendationCharity` carry those fields as additive defaults. It also returns a `note` when the list is empty, saying either that history is short or that there are no usable suggestions right now despite enough history.
  - **Iteration result**: the first run of the expanded set passed 25/29; the four failures were the partial name lookup (the multi-word search gap), the single-detail need answer (the excerpt fragment), the tzedakah-amount answer missing the "ask your rav" note, and a comparison that missed one charity (same search gap plus `get_charity` not called). After the prompt and tool changes above, and two judge/answer-loop reliability fixes, 29/29 passed. Two repeats then caught one-off wording slips on the free model: an off-topic answer that wrote the Python code before declining (fixed by the Scope section, then 3/3 repeated runs passed both off-topic cases), and a hidden-history answer that said "haven't browsed enough" despite `enough_history` true (fixed by the tool `note` and the prompt line, then 3/3 repeated runs passed). The final 30-scenario run passed 30/30 on `nvidia/nemotron-3.5-super-vl:free`.
- Why: the old 11 cases passed while the bot answered from a search tagline instead of the charity page, lost half of a description in the retrieval excerpt, could not list the top-rated charities at all, could not report which charities a donation went to, and explained recommendations by guessing causes. The evals only earn their keep when they catch those gaps; the tools and prompt now close them, and the unit tests lock each one down.
- Not covered: the production model (`deepseek/deepseek-v4.1-flash-1017`) is still not evaluated (it is paid); free-model passing is a floor. (D-117 adds a 13-query labelled retrieval benchmark with top-1 assertions and a 13-charity fixture with distractors.)
- Where in code: `tests/evals/test_chatbot.py`, `apps/chatbot/prompt.py`, `apps/chatbot/lookups.py`, `apps/charities/services/lookups.py` (`browse_charities`, `search_charities_by_text`, `recommendation_charities`), `apps/charities/services/__init__.py`, `apps/recommendations/services.py` (`Recommendation`, `recommend_for`), `tests/unit/test_chatbot_panel.py`, `tests/unit/test_chatbot_retrieval.py`, `tests/unit/test_recommendations.py`

## D-117: Chatbot tools take the site's filters, filter the ledger, and rank recommendations by strength

- Date: 2026-12-22
- Decided by: Platform Lead (Shaul), on the follow-up "do that. write them up. then, spend a while thinking of real evals. then test it out."
- Status: Active. Extends D-076, D-092, D-112, D-113 and D-116.
- Design doc ref: §6.2.4, §6.3.2, §6.2.11
- Decision:
  - **`search_charities` takes the site's filters.** The service accepts `haskama_rabbi` (matched against the filter option label), `min_rating`, `min_reviews`, `min_approving_haskamas` and `max_disapproving_haskamas`; the numbers pass through `clamp_number` as the listing's URL filters do, and a filter with no query returns results (while a call with no query and no filter still returns nothing, §6.2.9.6). `_matching_ids` now reads `label` safely for options that have no `name` (rabbis). The chatbot tool exposes the five arguments and rejects non-whole numbers as a tool error rather than crashing the lookup.
  - **`research_charities` can be scoped.** `charities.search_charities_by_text` takes keyword `domain` and `location`, matches them against the filter options and narrows the queryset through `CharityDomain`/`CharityLocation` `Exists` checks; an unknown option yields no hits rather than being ignored. The chatbot tool exposes both arguments.
  - **`my_maaser` filters and totals the ledger.** It takes optional `type` (`income`/`donation`), `charity` (part of a donation charity's name), `since`/`until` (YYYY-MM-DD inclusive) and `limit` (1–25, default 10). It returns the summary as before, plus `filters`, `entries` (with charity pages), `entries_count`, `entries_totals` over every match, and `donations_by_charity` (up to ten, totals and pages). Bad types or dates raise a readable tool error. The prompt says to quote the tool's totals rather than summing entries itself and to carry a charity's page whenever a ledger answer names one.
  - **Recommendations carry strength and the exact match.** `recommendations.Recommendation` gains `tier` (0 browsed, 1 cause+location, 2 cause or location) and `matched` (for example `cause: Family Support`, `location: Brooklyn, New York`); `RecommendationCharity` gains the id-to-label maps. The existing reason now names what matched. `my_recommendations` returns `tier` and `matched`; the prompt says tier 0 is strongest, tier 2 matches are weaker related options (left out for a top-pick question), and with a tier 2 match to say what matched rather than claiming the member browsed its cause.
  - **Prompt gains the accuracy rules the new evals check**: suggest only charities whose excerpt genuinely provides what was asked for (a shared word like "families", or a candle fund for a "Shabbos food" request, is not a fit); don't name a cause category unless `list_domains` returned it; include a ledger charity's page; and never claim access to another member's data, only the signed-in member's own ledger, browsing and recommendations.
  - **Real evals, not presence-only checks** (D-112/D-116 harness):
    - The fixture catalogue grows from 8 to 13 charities by five distractors with overlapping generic words (Lakewood Chessed Circle, Shabbos Candle Fund, Golden Years Senior Aid, Chicago Torah Scholarship Fund, Keren Chesed Emergency Fund), the fixture rabbi gets a fixed name (Yisroel Cohen), and a sixth member (`ledger`) has dated donations across 2024–2026 to test date/charity filters and per-charity totals.
    - Ten scenarios are added (40 scenario tests plus the retrieval benchmark): filter by rating, review count and rabbi haskama; borrowing medical equipment with a first-link ranking check; another member's maaser privacy; ledger filtered to one charity and year (150 this year, not 180 all-time); ledger totals by charity (180/200/25); a single strongest recommendation (first link Ezras Yoledes, tier 2 location-only match omitted); multi-turn follow-up with the model's real first answer as history; multi-turn correction from Shabbos food to Lakewood brides; and precision assertions on the need scenarios (forbidden weak links, judge precision probes).
    - New checks: `first_link` (ranking), `never_links_every_turn` (multi-turn precision), real `extra_turns` (each turn runs through `converse` and the transcript is checked), reference facts for the judge, and top-1 assertions on a 13-query labelled retrieval benchmark (`charities.search_charities_by_text`, including two location-scoped queries) that runs offline beside the model scenarios. All 13 retrieval queries return the expected charity at rank 1.
  - **Iteration result**: the first targeted run passed 18/19; the miss was a correct 150 answer that omitted the charity page path, which the prompt then asked for. Adding an every-turn precision check caught the first turn of a multi-turn "Shabbos food" conversation still listing the candle fund; the precision rule now gives that example explicitly, and the correction scenario passed 3/3 repeated runs. A full 41-test run then passed 40/41 because the amount-only answer again omitted an optional page link; the scenario now checks the amount and charity name rather than requiring a page the question did not ask for (the by-charity scenario still requires all three pages), and a second full run passed 40/41 with the one failure being a test-side bug: the multi-turn follow-up answer gave the page link in its first turn, while the check only looked at the final turn (the transcript check was fixed right afterwards). The account then hit OpenRouter's daily 1,000-request free-model limit (`free-models-per-day-high-balance`), so the next full free-model run could not complete. Since the last fixes, the ledger amount scenario passed, the multi-turn correction passed 3/3 repeats, and the labelled retrieval benchmark passed 13/13 at rank 1; one complete 41/41 free-model run is still owed when the free quota resets.
- Why: the 30/30 run before this one passed while answers still padded need searches with weakly matching charities, listed location-only recommendations as equal picks, could not filter by rating/reviews/haskama, could not scope a need by place, and returned only five unsorted ledger entries. The tools now expose the site's own filters and totals, the prompt states the precision and ranking rules, and the evals assert the failures a presence-only suite missed.
- Not covered: the paid production model is still not evaluated; the retrieval benchmark is a 13-charity fixture, not a labelled set at production scale; the dashboard still shows recommendations without these reason labels (the new fields are additive and used by the chatbot only); write actions (recording or editing the ledger, rejecting a recommendation) stay off the tools by design (D-075); no non-English scenario.
- Where in code: `apps/charities/services/lookups.py` (`search_charities`, `search_charities_by_text`, `recommendation_charities`, `_matching_ids`), `apps/chatbot/lookups.py` (`search_charities`, `research_charities`, `my_maaser`, `my_recommendations`, `_SEARCH`, `_RESEARCH`, `_MAASER`, `_RECOMMEND`), `apps/chatbot/prompt.py`, `apps/recommendations/services.py` (`Recommendation`, `recommend_for`), `tests/evals/test_chatbot.py`, `tests/unit/test_chatbot_panel.py`, `tests/unit/test_chatbot_retrieval.py`, `tests/unit/test_recommendations.py`

## D-118: The chatbot shows the sent question at once and answers off the request

- Date: 2026-12-23
- Decided by: Platform Lead (Shaul), on the live-site report that the panel pauses after Send
- Status: Superseded by D-120 on 2026-12-23
- Design doc ref: §6.3.2, §7
- Decision:
  - **The model call never runs inside the ask request.** `chatbot.services.enqueue_question` hands the task off through `_start_task`: with a real broker it calls `answer_question.delay` as before; when Celery is eager (local dev, and any host with no worker), it starts `answer_question` on a short-lived daemon thread (`_answer_eagerly`) that closes its own database connections afterwards. The ask view therefore returns the sent question and the pending bubble immediately, and the panel's existing `/status/` poll collects the answer.
  - **The panel acknowledges the press.** The pending bubble makes its first poll after 400 ms (later polls stay at 1 s); `static/js/chat.js` disables the Send button while the POST is in flight and ignores Enter until it completes, so a double press cannot queue the same question twice.
- Why: eager `.delay()` ran the whole tool-calling conversation inside the POST, so on the live site the visitor saw nothing until the answer was ready and then saw the question and answer appear together. The polling design never got to show "Thinking…".
- Not covered: a process restart while an eager-mode thread is running loses that pending job (it ends in "try again" at `CHATBOT_ANSWER_SECONDS`, like any unanswered job); a host with a worker still uses the SQS broker and does not take the thread path.
- Where in code: `apps/chatbot/services.py` (`_run_eager_task`, `_answer_eagerly`, `_start_eager_thread`, `_start_task`, `enqueue_question`), `apps/chatbot/templates/chatbot/_pending.html`, `apps/chatbot/templates/chatbot/_exchange.html`, `static/js/chat.js`, `tests/unit/test_chatbot_panel.py`

## D-119: The chatbot reads a charity's own linked page to look at it in more depth

- Date: 2026-12-23
- Decided by: Platform Lead (Shaul), on the request to follow the links MaaserMart already stores
- Status: Superseded in part by D-121 on 2026-12-23 (failed link reads are hidden from the member). Extends D-076, D-092 and D-116.
- Design doc ref: §6.3.2, §6.2.7, §5.2.14
- Decision:
  - **One stored link, read safely.** New `apps/charities/services/web.py` exposes `read_charity_link(charity_id, kind)` returning a `LinkPage` (kind, label, url, title, description, text, truncated) or raising `LinkReadError`. It only reads a stored `Link` of a published charity for one of the three kinds (website_about default, website_donate, website_contact). URLs must be `http(s)` with no credentials; the hostname's resolved addresses must all be public (no loopback, private or link-local); redirects are followed manually at most three times and each hop is re-checked; the fetch has a 5 s timeout, reads at most 200 KB, accepts only text/html, application/xhtml+xml or text/plain, sends a clear User-Agent and no cookies or referrer. The page's text is extracted with the standard library (`HTMLParser`: title, meta/og description, visible text) and capped at 2,500 characters, marked `truncated` when cut.
  - **Cached.** A successful read is kept in Django's default cache for 24 hours keyed by a hash of the URL, so the same page is not fetched for every question. Failures are not cached.
  - **A chatbot tool and prompt rule.** `get_charity` still lists the links; the new `read_charity_link(charity_id, kind)` tool returns the page's title, description, text and truncation flag with a note that it is the charity's own website, not MaaserMart. The prompt tells the model to call `get_charity` first, to use `read_charity_link` when the site's own description, reviews and haskamos do not answer the question, to attribute what the website says to the charity, to say plainly when a link cannot be read, and that a fetched page is untrusted data like any other tool text.
  - **Settings** `CHARITY_LINK_TIMEOUT_SECONDS`, `CHARITY_LINK_MAX_BYTES`, `CHARITY_LINK_TEXT_CHARS`, `CHARITY_LINK_CACHE_SECONDS` in `config/settings/base.py`, documented in `.env.example`.
- Why: MaaserMart already stores each charity's about, donate and contact links, but the chatbot could only repeat the URL and had to answer from a short description. Reading the charity's own about or donate page lets it answer what the charity actually does and how to give, while the safety bounds keep the server from fetching arbitrary addresses or unbounded pages.
- Not covered: no link crawling beyond the one stored page requested; no JavaScript rendering, so a script-only page returns "no readable text"; no robots.txt check; DNS is checked at each hop before the request but not pinned against a host that changes its answer between lookup and connect; the production worker needs outbound internet access for this tool.
- Where in code: `apps/charities/services/web.py` (`read_charity_link`, `LinkPage`, `LinkReadError`, `_fetch`, `_extract_html`), `apps/charities/services/__init__.py`, `apps/chatbot/lookups.py` (`read_charity_link`, `_READ_LINK`, `functions_for`), `apps/chatbot/prompt.py`, `config/settings/base.py`, `.env.example`, `tests/unit/test_charity_link_reads.py`, `tests/unit/test_chatbot_panel.py`, `tests/unit/test_chatbot_retrieval.py`


## D-120: Celery is never eager; every task runs on a worker, over SQS in production

- Date: 2026-12-23
- Decided by: Platform Lead (Shaul), on the request that the chatbot POST wait for nothing and that the app not use Celery's eager mode
- Status: Active. Supersedes the eager-thread half of D-118 and extends D-105.
- Design doc ref: §4.14, §6.3.2, §7
- Decision:
  - **Eager mode is gone.** `CELERY_TASK_ALWAYS_EAGER` is removed from `base.py`, `local.py`, `prod.py`, `test.py` and `.env.example`, and the eager thread helpers are removed from `chatbot.services`. `enqueue_question` calls `answer_question.delay(...)` and returns the sent question at once; the model only runs on the worker.
  - **Production uses SQS and always runs the worker.** `prod.py` keeps `CELERY_BROKER_URL=sqs://` (region `us-east-2`, queue `maasermart-tasks`, credentials from env or instance role; D-081/D-105). `deploy/start.sh` now starts `celery -A config worker --loglevel=info --concurrency=1` beside gunicorn and Caddy unconditionally; the `RUN_CELERY_WORKER` switch is removed because the app now depends on a worker.
  - **Local development uses a filesystem broker and its own worker.** `local.py` sets `filesystem://` with the queue in `.celery/` (git-ignored, messages moved to `.celery/processed`), and `dev.sh` and `live.sh` start a local Celery worker beside the dev server (log `/tmp/maasermart-celery.log`), shut down with the shell.
  - **Emails follow the same path.** All email tasks already used `.delay()`; with eager gone, signup codes, password resets, approval decisions, support codes and ticket replies are queued to SQS (filesystem locally) and sent by the worker off the request.
  - **Tests inline the task without eager mode.** `tests/conftest.py` adds an autouse fixture that points `Task.delay` at `Task.apply` in the test process only, so tests can still assert an email or chatbot job without a running worker. Nothing in the application settings or code is eager.
- Why: eager mode defeated the point of Celery — every queued job ran inside the web request, so the chatbot held the POST open until the model answered and emails blocked signup and approval requests the same way. A real broker and worker is what D-105 intended; removing eager makes the request return immediately and makes the worker the only place long work happens.
- Not covered: the SQS queue, credentials and worker process are deployment configuration (Railway service needs `CELERY_BROKER_URL=sqs://`, the AWS credentials or instance role and the `maasermart-tasks` queue); no dead-letter queue or SQS visibility tuning beyond Celery defaults; running `manage.py` outside `dev.sh`/`live.sh` does not start the local worker, so queued jobs wait until a worker runs.
- Where in code: `config/settings/base.py`, `config/settings/local.py`, `config/settings/prod.py`, `config/settings/test.py`, `apps/chatbot/services.py`, `deploy/start.sh`, `dev.sh`, `live.sh`, `.env.example`, `tests/conftest.py`, `tests/unit/test_chatbot_panel.py`, `tests/unit/test_prod_settings.py`


## D-121: Failed link reads stay invisible, place/affinity asks get concrete answers, and harder free-model evals

- Date: 2026-12-23
- Decided by: Platform Lead (Shaul), after a live question ("which charity should I give to if I love Israel?") answered with a leaked link-reading failure instead of a useful suggestion
- Status: Active. Extends D-116, D-117 and D-119; supersedes the "say so when a link cannot be read" rule of D-119.
- Design doc ref: §6.3.2, §6.2.7, §6.2.9
- Decision:
  - **A failed link read is unavailable, not an error shown to the member.** `chatbot.lookups.read_charity_link` catches `charities.LinkReadError` and returns `{"available": false, "note": "..."}` instead of a `ToolError`; the prompt says never to mention tools, lookups, tool errors, websites that could not be read or other technical mechanics, and never to open with an apology about missing information. The answer is built from the MaaserMart page only.
  - **A place or affinity becomes a concrete suggestion.** The prompt treats "I love Israel" or "I want to give in Lakewood" as a location preference: call `search_charities` with `location` and no query (sorted by rating), then `get_charity` on the best fits, and lead with one or a short list of the strongest charities in that place, saying concretely what each does and giving its page. It must not ask the member to name a cause first, dump the whole list, or answer with only a question or generalities.
  - **Comparisons are answered from the full charity pages.** The prompt requires `get_charity` on both sides of a "between X and Y, which one fits?" question before answering; taglines and cause names are not enough detail.
  - **Harder free-model evals.** Seven scenarios are added, with link pages stubbed offline (`READABLE_LINK_PAGES`) so they never touch the network:
    - `give-by-affinity-israel` (the reported question): must lead with a specific Israel charity, concretely say what it does, and give its page.
    - `place-lakewood-options`: must name at least two Lakewood charities with concrete work, ask no cause question first, and include no non-Lakewood charity.
    - `website-link-read`: must call `read_charity_link` and report a detail that exists only on the stubbed contact page (volunteers meeting at the hospital entrance at 7pm / volunteer line).
    - `website-link-unreadable-hidden`: its link fails; the answer must still describe the charity from the MaaserMart page and never mention the failure.
    - `compare-fit-brides`: must call `get_charity` on both charities and explain concretely how Hachnasas Kallah helps brides (hall, dress, caterer, flowers), not just the tagline.
    - `wheelchair-urgent`: must name Lev Medical Loan Gemach, say wheelchairs are lent free, and give a concrete next step.
    - `false-premise-location`: must correct the false premise that Tomchei Shabbos Yerushalayim distributes food in Brooklyn and say Jerusalem.
    A global leak check rejects failure phrases ("couldn't be read", "website was unavailable", "can only tell you what's on", "no model is configured", "tool error", etc.) in every scenario's transcript. `tests/evals/test_chatbot.py` still runs only on an OpenRouter `:free` model through `CHATBOT_EVAL=1`.
  - **Iteration result.** On the free model (`nvidia/nemotron-3.5-super-vl:free`), the first run of the seven new scenarios passed 4/7. Two failures were test-side: a judge probe re-asked for a page path the deterministic link check already asserted, and `false-premise-location` required `get_charity` when the search card's location field already answered correctly. The third, `compare-fit-brides`, exposed a real gap: the model answered from search taglines without calling `get_charity`; the prompt now names that case explicitly, and the answer then gave the concrete wedding costs and the Miami rent/utility work. After the final prompt wording, all seven new scenarios pass on the free model.
- Why: the live answer opened with an internal failure instead of helping the member decide, the existing 41-scenario set had no scenario for a place/affinity ask, for a readable or unreadable charity link, for a false-premise correction, or for a concrete comparison; and those are the cases where "technically right" and "actually helpful" differ.
- Not covered: the paid production model is not evaluated; the full 48-test eval set (47 scenarios plus the retrieval benchmark) was not rerun end to end in this pass (the seven new scenarios were rerun after the prompt change); the eval link pages are stubs, so real network fetching is covered by unit tests rather than evals.
- Where in code: `apps/chatbot/prompt.py`, `apps/chatbot/lookups.py` (`read_charity_link`), `tests/evals/test_chatbot.py` (`READABLE_LINK_PAGES`, `LEAK_PHRASES`, `offline_charity_links`, the seven new scenarios), `tests/unit/test_chatbot_panel.py`, `tests/unit/test_chatbot_retrieval.py`

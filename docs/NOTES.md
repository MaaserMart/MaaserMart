# Notes: observations that are not decisions

Where things go, so this file does not turn into a junk drawer:

- **A decision** goes in `docs/DECISIONS.md` as a `D-NNN` entry, with its date and who decided.
- **A question that needs a decision** goes in the Open questions list at the end of `docs/DECISIONS.md`.
- **Work to do** goes in `comtai` (`comtai add`), not here.
- **An observation** — something checked, noticed or measured, with no decision in it — goes here,
  newest first, with the date and how it was checked.

---

## 2026-11-17 (later) — Search checked against the dev database

Checked by running the repository, not by reading the operators: with 200 seeded charities,
"Chesed"/"chesed"/"CHESED" each return the same 29 rows, and the same holds in whole-word mode
(regex `~*`, not `ILIKE`). So both modes fold case, as UC-03 requires. Accents are **not** folded and
that is now a decision, not an open question — see D-069. `unaccent` 1.1 and `pg_trgm` 1.6 are both
available on the dev cluster and neither is installed.

## 2026-11-17 — Findings while building the §6.2.6 search (none decided except D-054)

**N9. The search cannot use an index, so it is a sequential scan.** `icontains`
compiles to `ILIKE` and the whole-word option to `~*`, and neither uses the
`charities_charity_name` btree index (a leading wildcard defeats a btree). On the
200-row dev database this is invisible; at real scale a `pg_trgm` GIN index on
`name` (and `tagline`, once more than a handful of searches use it) is the
standard fix, and it needs an extension, an index migration and a Platform Lead.
Not filed as a task because it is a performance choice, not a defect; raised here
so the first person to notice a slow listing search has the reason and the fix.

**N10. Search is case-insensitive but not accent-insensitive.** `ILIKE` and the
`~*` regex both fold case, not diacritics, so a reader typing "chesed" does not
find "Chésed". §6.2.6 asks only for case-insensitivity (UC-03: "case-insensitive
search"), so the built behaviour matches the doc; worth knowing before someone
files it as a bug. Postgres' `unaccent` extension would be the fix, and it has
the same cost as N9.

**N11. A whole-word search is Postgres regular-expression syntax.** `\y` (a word
boundary) is Postgres ARE, not Python `re` — Python has `\b`. Nothing outside
`DjangoCharityRepository` sees the pattern, and the project is Postgres-only
(`config/settings/base.py` reads `DATABASE_URL`), so this is a note, not a risk,
unless a SQLite or MySQL backend is ever added.

**N12. The local dev database is stale relative to D-049.** `maasermart_dev` on
port 5433 holds 200 charities but only 61 distinct names, so it was seeded before
D-049's distinct-name sample landed and still shows "Lev Chaim" five times per
page. `./dev.sh --fresh` reseeds it. Checked with `psql -c "select count(*),
count(distinct name) from charities_charity"` while smoke-testing the search.

## 2026-11-13 — Database schema checked against §5.2 of the design doc

Checked the models in `apps/*/models.py` and the live dev database (`.pgdata`, port 5433) against
§5.2.1–5.2.21 of `docs/design.docx`.

**Verdict: the schema matches the doc. No contradiction is undocumented.** All 19 tables exist.
Every column the doc lists exists with the same nullability and delete rule. All 8 indexes from
§5.2.20 exist in Postgres (`pg_indexes`). Every difference from the doc is a recording decision
already in `docs/DECISIONS.md`:

| Table | Difference from §5.2 | Decision |
| --- | --- | --- |
| CHARITY | `description`, `image` not unique (doc marks them unique) | D-013 |
| CHARITY | `created` required (doc says nullable) | D-017 |
| CHARITY | `is_visible` is an extra column, not in §5.2.9 | D-038 |
| USER | `AbstractUser` adds `first_name`, `last_name`, `is_staff`, `is_active`, `date_joined`, `last_login`; the doc lists only id, username, email, password | D-003 |
| USER, LOCATION | username/email unique ignoring case; LOCATION unique on (name, region, country) | D-032 |
| ROLE_ASSIGNMENT, CHARITY_OWNER, CHARITY_DOMAIN, CHARITY_LOCATION, HASKAMA, DOMAIN | uniqueness the doc does not state | D-019 |
| EDIT_REQUEST | `charity_id` nullable plus a target check; `user_id` cascades | D-014, D-015 |
| REVIEW, TICKET | `Review.body` empty string rather than null; `Ticket.body` required | D-020 |
| LINK | one link per kind | D-036 |

Apps that own no table: `chatbot`, `recommendations`, `dashboards` have no models, which matches
§6.1 — they own no table. Derived values (§5.2.21: average rating, last updated, visit and click
counts, trending, maaser owed) are stored nowhere, which is what §5.2.21 asks for.

## 2026-11-13 — Findings from that check, none of them decided yet

**N1. "One review per member per charity" is not enforced by the database.** §8.6 and UC-05 say a
member has one review per charity. REVIEW has no unique constraint on (charity, author); the rule
would be left to `save_review`, which does not exist yet. Adding the constraint after reviews are
written needs a cleanup migration, so it is cheaper to decide before the review form lands. Raised
as an open question in `docs/DECISIONS.md` and filed in `comtai`.

**N2. Two status columns have defaults the doc does not give.** `ApprovalRequest.status` defaults to
`pending`, `Ticket.status` to `not_responded`. Additive rather than contradictory, but they are
choices nobody wrote down.

**N3. An old seed run tried to store a rating of 6.** `.pgdata/server.log` holds a failed INSERT of
`charities_review.rating = 6`, rejected by the `review_rating_1_to_5` constraint. The current factory
clamps to 1–5 (`tests/factories/charities.py`), and the live table is min 1 / max 5 over 595 rows, so
this is history and the constraint did its job. Worth remembering only because it proves the range
check is load-bearing against dev data, not just against requests.

**N4. The listing now reads REVIEW on every page view.** Since D-044, `DjangoCharityRepository.page`
annotates `Count`/`Avg` over REVIEW. It costs no extra query and benefits from the existing
`charities_review_charity_id` index, but it does mean the charity listing — the site's front door —
cannot render if REVIEW is unavailable.

## 2026-11-13 — Findings while building the §6.2.4 filter (none decided yet)

**N5. The filter sidebar resets a page correctly, but only because the form omits `page`.** The doc says "setting a filter resets page to 1", and it works: the sidebar form has no `page` input, so a fresh Apply always lands on page 1. A URL that *does* carry `?page=3&domain=2` keeps page 3, which is the faithful reading of UC-03 ("everything is stored in URL parameters"). Both behaviours are tested in `tests/unit/test_views.py`.

**N6. Two separate "no results" states exist and should not be confused.** A filtered listing with no matches shows "No charities match those filters."; an empty database shows "No charities found.". They are the same template line conditionally worded. §6.2.4 asks only for the first; the second predates the filter.

**N7. `min_rating` on an unreviewed charity behaves exactly like the card reads it.** A charity with no reviews has no average (D-044 shows "No reviews yet", and `ReviewSummary.average` is `None`), so `min_rating` simply never matches it. The alternative — treating "no reviews" as a rating of 0 — was considered and rejected in D-045.

**N8. The seeded database has no rabbi rows to tick.** The Haskamos group's options are empty until `accounts.services.search_rabbis` exists, so it is wired but returns nothing (D-045). To see the group work in a browser, a developer must add `HASKAMA` rows by hand, which is why the unit tests create them directly.

## 2026-12-07 — Listing plan at 10,000 charities (audit P3, issue #31)

Measured with `EXPLAIN (ANALYZE, BUFFERS)` on the local PostgreSQL 16 database, on a rolled-back
transaction holding 10,000 published charities and 50,000 `view` events, for page 1 (20 cards) of
each order the audit named. These are local timings, not the deployed RDS instance, and the second
number is the buffer traffic:

| Order | Execution time | Buffers |
| --- | --- | --- |
| Most popular | 163 ms | 61,758 hit, 77 read |
| Trending | 172 ms | 92,932 hit, 54 read |

Both plans are a `Limit` over a sort of the whole published set: the window count, the three
correlated subqueries (event count, last change, trending) and the review aggregate are computed
for every charity before the top 20 are taken. At this size the cost is the sort, not I/O. The
SRS's 3-second page target is still met by a wide margin on this machine, so the query shape is
left alone; the numbers are recorded here so a future change can be compared against them. A real
load test against RDS is still missing (P5).

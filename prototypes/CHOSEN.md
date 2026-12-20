# What was chosen

Written at the end of the prototype pass, from the human's own picks. Everything
here lives on the `prototypes` branch as static HTML under `prototypes/`, wired
into nothing. Nothing in the app references these files.

## The two that were picked

| | File | What it is |
|---|---|---|
| **Listing** | `15-quiet-bar-name.html` | Prototype 08's listing behaviour with one change to the top bar: it carries the `MaaserMart` wordmark. |
| **Charity page** | `17-charity-split.html` | The same charity page content on the listing's own grid: 72rem, a 14rem aside, reading column beside it. |

### 15 — the listing

Copied from the templates and `static/css/site.css`: `base.html`'s skip link and
nav, the listing's search bar with its advanced options, the seven filter groups
in §6.2.4's order, the sort dropdown with its two direction buttons, the page
size and its Go, the cards, and the pagination.

Behaviour kept from 08 (all approved):

1. **The search bar hides when you scroll down and comes back on scroll up**,
   flush under the sticky bar.
2. **The filter panel has no scroll of its own.** No inner scrollbar, no fixed
   height, no clipped option lists. The page is the only thing that scrolls and
   the panel goes past with it.
3. **The panel's Go stays in view** while the panel passes, pinned at the
   panel's own top edge.
4. **The seven groups are a tree, closed by default**, `▸`/`▾`, with one control
   that opens or closes all of them and says which it will do.

Added on top, also approved:

- **The wordmark** in the bar. The only new thing in the chrome; no badge, no
  balance, no second bar, no new colour.
- **A gap in the page numbers**: `1 2 3 … 7`, the gap being a non-link span with
  `aria-hidden`, so a screen reader is not told about a page called ellipsis.
- **The corner assistant** from `base.html`: the pill, the `<details>` panel,
  and `panel.html`'s empty state.
- **One column width**: the bar's rail is 72rem, not 56rem, so it starts and
  ends on the same pixels as the listing.

Every piece of content is what the app renders. The nav's links are the four
`NAV_DESTINATIONS` a signed-in member gets, then "Add a role", then log out. No
name is shown anywhere in the nav because no template prints one.

### 17 — the charity page

`detail.html`'s markup and `site.css`'s classes, on the listing's grid so the
bar, the listing and this page all line up (page left edge 40px, width 1200px at
1280). The aside carries image, report link, chips, links and activity; the
reading column carries name, tagline, rating, About, Haskamos and Reviews.

- **The aside is sticky** under the bar, its offset measured from the bar rather
  than guessed, so a bar that wraps cannot overlap it. Static below 48rem.
- **The review form sits behind one button**: a `<details>` whose summary is the
  button — "Write a review" while closed, "Cancel" while open. It opens with no
  JavaScript; only the label swap needs the script.
- The page has **its own script**, measuring the bar and swapping that label. It
  no longer carries the listing's script, which queried elements this page does
  not have.

The organisation in 17 is **invented** (Keren Chesed of Monsey), as are the two
rabbis and the two reviews. `seed.py` deliberately creates no haskamas or
reviews for the real organisations, because they would be fake endorsements.

## Rejected, and why

| | Files | Why |
|---|---|---|
| Amazon grammar | `06`, `07` | Too close to Amazon to be distinctive. |
| Colour treatments | `09`, `10`, `11` | Sand, signal and midnight were "not really better" — the blandness was in the bar, not the palette. |
| Mastheads | `12`, `13` | "Well overdone" — a different site's design, not this one's. |
| Faithful single column | `16` | Correct to the pixel, but `detail.html`'s 56rem does not match the bar's 72rem, so the bar is 128px wider than the article on each side. |

## Open, and not started

1. **One width for the site.** The nav rail was 56rem, the listing 72rem and the
   charity page 56rem. 15 and 17 use 72rem throughout; the real templates still
   say what they said.
2. **The review box overflows a 390px screen** — Django's `Textarea` widget at
   `cols="40"` is 391px wide. Capped at `100%` in the prototype; `site.css`
   needs the same rule.
3. **`#777` secondary text is 4.29:1 on `#fafafa` and 4.48:1 on white**, just
   under 4.5. Pre-existing: haskama dates, review dates, rating counts, the
   "no limit" note and the assistant's footnote all use it.
4. **The charity page's other two states**: a visitor (no form, "Log in to write
   a review") and an owner ("Edit this charity"). `detail.html` renders all three
   from flags already passed to it.
5. **Porting.** Not started and not asked for. When it is: `base.html` takes the
   wordmark and the 72rem rail, `site.css` takes the tree and ellipsis rules, and
   the sticky-scroll and aside logic becomes `static/js/*.js` loaded with
   `defer`, because the CSP allows no inline script.

## Checking any of these

The behaviour was verified in a real headless browser, not by eye: tree open and
shut, search hide and return, no inner scroll, the Go staying visible, the aside
pinning across the full scroll range, the review fields opening and closing, no
JavaScript errors, and no horizontal scroll at 390px. Every text colour
introduced clears 4.5:1.

## Every page, in the same style (`prototypes/site/`)

Added after the picks above: a clickable static prototype of every route in the
app, built on 15 (quiet bar with the wordmark, 72rem rail) and 17 (charity page
on the same grid, sticky aside). `prototypes/site/index.html` lists all 47 pages
(46 site pages plus the chat panel shown open). All pages share `site.css` (assembled from 15
and 17 plus the app's own component rules) and `site.js`, so the bar's left
edge, the listing and every dashboard start on the same pixel. Nothing in the
app references them.

Notes for the port:

- The admin dashboard and approval queue extend Django admin's chrome today.
  The prototypes show them in the site's own style with the admin nav; that is
  a decision to take when they are ported.
- The charity page has its member, visitor and owner states as separate files.
  Other states that share a template (the add-charity "did you mean" warning,
  rejected/approved application, empty lists, the rabbi haskama button on the
  charity page, editing a haskama) are noted on the index and reuse the same
  markup.
- Still open, unchanged from the list above: the `#777` contrast, and the
  review textarea width fix lives in this prototype stylesheet only (already
  in 17), not yet in `static/css/site.css`.

Verified in headless Chrome: every page loads with no JavaScript errors, no
horizontal overflow at 390px or 1280px, the filter tree opens and closes all
seven groups, the search bar hides and returns, the review form opens and its
button becomes Cancel, the aside stays pinned under the bar, the six code boxes
are built on the verify page, and the password eye toggles.

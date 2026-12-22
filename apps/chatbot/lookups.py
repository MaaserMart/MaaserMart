"""What the model may look up, and how (D-076).

Each tool is read-only and calls another app's `services.py`. The model never
sends SQL and never sees a model row. The member's own figures come from a tool
bound to their user id here, so the model cannot ask for anyone else's.
"""

from __future__ import annotations

from django.urls import reverse

from apps.charities import services as charities
from apps.recommendations import services as recommendations
from apps.tools import services as tools

from .loop import ToolError, ToolFunction
from .providers import Tool

# Long text is cut so a lookup stays small; the page link has the rest.
DESCRIPTION_CHARS = 1200
REVIEW_CHARS = 300
REVIEWS_SHOWN = 3


def _cut(text: str | None, limit: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit].rstrip() + "…"


def _page_url(charity_id: int) -> str:
    return reverse("charities:detail", args=[charity_id])


def _card(card) -> dict:
    return {
        "id": card.id,
        "name": card.name,
        "tagline": card.tagline or "",
        "page": _page_url(card.id),
        "domains": [d.name for d in card.domains],
        "locations": [loc.label for loc in card.locations],
        "average_rating": card.reviews.average,
        "reviews": card.reviews.count,
        "approving_haskamos": card.activity.approving_haskamas,
    }


def _token_matches(term: str, domain: str, location: str, sort: str):
    """Name cards matching most of a multi-word name, best first.

    The site's search matches the typed term as one substring, which is right for
    a search bar but misses "Bikur Cholim Lakewood" for "Bikur Cholim of Lakewood".
    Trying each distinctive word and ranking by how many matched recovers that
    without changing the site's search (D-116).
    """
    found: dict[int, tuple[int, object]] = {}
    for word in dict.fromkeys(term.split()):
        if len(word) < 3:
            continue
        for card in charities.search_charities(
            word, domain=domain, location=location, sort=sort, limit=charities.CHAT_RESULT_LIMIT
        ):
            count, _ = found.get(card.id, (0, card))
            found[card.id] = (count + 1, card)
    ranked = sorted(
        found.values(), key=lambda pair: (-pair[0], pair[1].name.casefold(), pair[1].id)
    )
    return tuple(card for _, card in ranked[: charities.CHAT_RESULT_LIMIT])


def search_charities(query: str = "", domain: str = "", location: str = "", sort: str = "rating"):
    term = (query or "").strip()
    if not (term or (domain or "").strip() or (location or "").strip()):
        cards = charities.browse_charities(sort=sort, limit=charities.CHAT_RESULT_LIMIT)
    else:
        cards = charities.search_charities(
            term, domain=domain, location=location, sort=sort, limit=charities.CHAT_RESULT_LIMIT
        )
        if term and not cards and len(term.split()) > 1:
            cards = _token_matches(term, domain, location, sort)
    return [_card(card) for card in cards]


def get_charity(charity_id: int):
    page = charities.get_charity(charity_id)
    if page is None:
        raise ToolError(f"No charity has id {charity_id}.")
    return {
        "id": page.id,
        "name": page.name,
        "tagline": page.tagline or "",
        "description": _cut(page.description, DESCRIPTION_CHARS),
        "page": _page_url(page.id),
        "domains": [d.name for d in page.domains],
        "locations": [loc.label for loc in page.locations],
        "links": [{"label": link.label, "url": link.url} for link in page.links],
        "average_rating": page.review_summary.average,
        "review_count": page.review_summary.count,
        "recent_reviews": [
            {"rating": r.rating, "text": _cut(r.body, REVIEW_CHARS), "date": r.created.date()}
            for r in page.reviews[:REVIEWS_SHOWN]
        ],
        "haskamos": [
            {"rabbi": h.rabbi, "approves": h.approving, "text": _cut(h.body, REVIEW_CHARS)}
            for h in page.haskamas
        ],
    }


def research_charities(topic: str = ""):
    """Retrieve the catalogue's written text for a described need (D-092).

    The member's need is a topic, not a name: "help for new mothers", "food for
    a family in Jerusalem". Postgres ranks name, tagline and description, and
    each hit carries the words around the match plus the page it came from, so
    the model can quote and cite rather than paraphrase a page it never read.
    """
    topic = (topic or "").strip()
    if not topic:
        raise ToolError("Say what to look for, in a few words.")
    found = charities.search_charities_by_text(topic, limit=charities.CHAT_RESULT_LIMIT)
    return [
        {
            "id": hit.id,
            "name": hit.name,
            "page": _page_url(hit.id),
            "excerpt": _cut(hit.excerpt, REVIEW_CHARS * 4),
        }
        for hit in found
    ]


def list_domains():
    return list(charities.domain_names())


def _maaser_for(user_id: int):
    def my_maaser():
        summary = tools.maaser_summary(user_id)
        entries = tools.list_transactions(user_id, tools.INCOME)[:5]
        entries += tools.list_transactions(user_id, tools.DONATION)[:5]
        entries.sort(key=lambda entry: (entry.date, entry.id), reverse=True)
        return {
            "income_recorded": summary.income,
            "donations_recorded": summary.donations,
            "maaser_due": summary.due,
            "still_owed": summary.owed,
            "given_beyond_due": summary.given_beyond,
            "recent_entries": [
                {
                    "type": entry.type,
                    "amount": entry.amount,
                    "date": entry.date,
                    "note": entry.note,
                    "charity": entry.charity_name,
                    "charity_page": _page_url(entry.charity_id) if entry.charity_id else None,
                }
                for entry in entries[:5]
            ],
            "page": reverse("tools:maaser"),
            "income_page": reverse("tools:income"),
            "donations_page": reverse("tools:donations"),
        }

    return my_maaser


def _recommendations_for(user_id: int):
    def my_recommendations():
        picks = recommendations.recommend_for(user_id)[: charities.CHAT_RESULT_LIMIT]
        enough = recommendations.has_enough_history(user_id)
        if not enough:
            note = "Not enough browsing history yet."
        elif not picks:
            note = (
                "The member has browsed enough, but there are no usable personal "
                "suggestions right now (history may be hidden or suggestions turned down). "
                "Do not say they have not browsed enough."
            )
        else:
            note = ""
        return {
            "enough_history": enough,
            "note": note,
            "recommendations": [
                {
                    "id": pick.id,
                    "name": pick.name,
                    "tagline": pick.tagline or "",
                    "domains": list(pick.domains),
                    "locations": list(pick.locations),
                    "reason": pick.reason,
                    "page": _page_url(pick.id),
                }
                for pick in picks
            ],
            "dashboard": reverse("dashboards:member"),
        }

    return my_recommendations


SORTS = ["rating", "haskamos", "popular", "trending", "newest", "updated", "alphabetical"]

_SEARCH = Tool(
    "search_charities",
    "Find charities on MaaserMart. Every argument is optional and they combine; "
    "with no arguments it lists charities by `sort`, for example the highest rated. "
    "If the exact phrase is not a name match, it tries the distinctive words. "
    f"At most {charities.CHAT_RESULT_LIMIT} results come back, best first. Results are "
    "index cards only; call get_charity before describing the charity.",
    {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Part of the charity's name; use just the distinctive words.",
            },
            "domain": {
                "type": "string",
                "description": "A cause, such as 'Hachnasas Kallah'. See list_domains.",
            },
            "location": {"type": "string", "description": "A city, region or country."},
            "sort": {"type": "string", "enum": SORTS, "description": "Default: rating."},
        },
        "additionalProperties": False,
    },
)

_GET = Tool(
    "get_charity",
    "One charity in full: description, links, recent reviews and rabbis' haskamos. "
    "Call this before describing a charity's work, reviews, haskamos or links.",
    {
        "type": "object",
        "properties": {"charity_id": {"type": "integer"}},
        "required": ["charity_id"],
        "additionalProperties": False,
    },
)

_RESEARCH = Tool(
    "research_charities",
    "Search the written descriptions of every published charity. Use it when the "
    "member describes a need or a kind of help rather than a name; each result "
    "carries an excerpt and the page it came from. A name is better searched with "
    "search_charities. If nothing useful comes back, try a shorter topic or another "
    "word for the need. Nothing found means the catalogue does not mention it.",
    {
        "type": "object",
        "properties": {
            "topic": {
                "type": "string",
                "description": "The need or kind of help, in the member's own words.",
            }
        },
        "required": ["topic"],
        "additionalProperties": False,
    },
)

_DOMAINS = Tool("list_domains", "The causes charities on MaaserMart are grouped under.")

_MAASER = Tool(
    "my_maaser",
    "The signed-in member's own maaser figures from their Maaser Tools entries: "
    "income, donations, what is due (a tenth of income), what is still owed, their "
    "recent ledger entries, and the pages to add or edit them.",
)

_RECOMMEND = Tool(
    "my_recommendations",
    "Charities suggested for the signed-in member from their own browsing on "
    "MaaserMart, best match first; charities they rejected are left out. Each "
    "suggestion includes its cause areas, locations and why it matched. "
    "enough_history is false when they have not browsed enough for suggestions yet; "
    "if it is true and the list is empty, there are no usable suggestions right now; "
    "follow the note when present. The same list is on their dashboard page.",
)


def functions_for(user_id: int) -> list[ToolFunction]:
    """The tools offered when this member asks."""
    return [
        ToolFunction(_SEARCH, search_charities),
        ToolFunction(_RESEARCH, research_charities),
        ToolFunction(_GET, get_charity),
        ToolFunction(_DOMAINS, list_domains),
        ToolFunction(_MAASER, _maaser_for(user_id)),
        ToolFunction(_RECOMMEND, _recommendations_for(user_id)),
    ]

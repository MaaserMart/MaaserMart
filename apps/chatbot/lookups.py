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


def search_charities(query: str = "", domain: str = "", location: str = "", sort: str = "rating"):
    cards = charities.search_charities(
        query, domain=domain, location=location, sort=sort, limit=charities.CHAT_RESULT_LIMIT
    )
    return [
        {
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
        for card in cards
    ]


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
        return {
            "income_recorded": summary.income,
            "donations_recorded": summary.donations,
            "maaser_due": summary.due,
            "still_owed": summary.owed,
            "given_beyond_due": summary.given_beyond,
            "page": reverse("tools:maaser"),
        }

    return my_maaser


def _recommendations_for(user_id: int):
    def my_recommendations():
        picks = recommendations.recommend_for(user_id)[: charities.CHAT_RESULT_LIMIT]
        return {
            "enough_history": recommendations.has_enough_history(user_id),
            "recommendations": [
                {
                    "id": pick.id,
                    "name": pick.name,
                    "tagline": pick.tagline or "",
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
    f"at most {charities.CHAT_RESULT_LIMIT} results come back, best first.",
    {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Part of the charity's name."},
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
    "One charity in full: description, links, recent reviews and rabbis' haskamos.",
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
    "search_charities. Nothing found means the catalogue does not mention it.",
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
    "income, donations, what is due (a tenth of income) and what is still owed.",
)

_RECOMMEND = Tool(
    "my_recommendations",
    "Charities suggested for the signed-in member from their own browsing on "
    "MaaserMart, best match first; charities they rejected are left out. "
    "enough_history is false when they have not browsed enough for suggestions yet. "
    "The same list is on their dashboard page.",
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

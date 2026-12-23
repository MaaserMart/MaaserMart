"""Read a charity's own linked web page (D-118).

The chatbot can follow one of a charity's stored links (about, donate, contact)
to learn more than the site's short description holds. Only a stored link of a
published charity is fetched, never a URL the model invents, and the fetch is
bounded: public addresses only, at most a few redirects re-checked at each hop,
a short timeout, a byte cap and a text-only content type. The page text is
cached so the same site is not fetched for every question.
"""

from __future__ import annotations

import hashlib
import ipaddress
import re
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from django.conf import settings
from django.core.cache import caches

from ..models import Link

# A handful of redirects is normal on charity sites; more is a loop or a trap.
MAX_REDIRECTS = 3
ALLOWED_MEDIA_TYPES = ("text/html", "application/xhtml+xml", "text/plain")
USER_AGENT = "MaaserMart/1.0 (charity link reader; +https://maasermart.com)"
REDIRECT_CODES = (301, 302, 303, 307, 308)


class LinkReadError(ValueError):
    """A charity link that could not be read. The message is for the member/model."""


@dataclass(frozen=True)
class LinkPage:
    """The readable part of one of a charity's linked pages."""

    kind: str
    label: str
    url: str
    title: str
    description: str
    text: str
    truncated: bool


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse automatic redirects so every hop can be checked before it is fetched."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_opener = urllib.request.build_opener(_NoRedirect())

_SKIP_TAGS = {"script", "style", "noscript", "svg", "template"}
_BLOCK_TAGS = {
    "address",
    "article",
    "aside",
    "blockquote",
    "br",
    "dd",
    "div",
    "dl",
    "dt",
    "footer",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "header",
    "hr",
    "li",
    "main",
    "nav",
    "ol",
    "p",
    "pre",
    "section",
    "table",
    "td",
    "th",
    "tr",
    "ul",
}


class _PageText(HTMLParser):
    """Pull the title, description and readable text out of one HTML page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.description = ""
        self.parts: list[str] = []
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP_TAGS:
            self._skip += 1
            return
        if tag == "title":
            self._in_title = True
            return
        if tag == "meta":
            attributes = {key.lower(): (value or "") for key, value in attrs}
            name = attributes.get("name", "").lower()
            prop = attributes.get("property", "").lower()
            if name == "description" or prop == "og:description":
                content = " ".join(attributes.get("content", "").split())
                if content and not self.description:
                    self.description = content
            return
        if tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in _SKIP_TAGS:
            if self._skip:
                self._skip -= 1
            return
        if tag == "title":
            self._in_title = False
            return
        if tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._skip:
            return
        if self._in_title:
            self.title_parts.append(data)
            return
        self.parts.append(data)


def _clean_lines(raw: str) -> str:
    lines = [" ".join(line.split()) for line in raw.splitlines()]
    return "\n".join(line for line in lines if line)


def _extract_html(body: str, limit: int) -> tuple[str, str, str, bool]:
    parser = _PageText()
    parser.feed(body)
    parser.close()
    title = " ".join("".join(parser.title_parts).split())
    text = _clean_lines("".join(parser.parts))
    truncated = False
    if len(text) > limit:
        text = text[:limit].rstrip()
        truncated = True
    return title, parser.description, text, truncated


def _is_public_host(hostname: str, port: int) -> bool:
    """Whether every address `hostname` resolves to is a public internet address."""
    try:
        infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except OSError:
        return False
    if not infos:
        return False
    for info in infos:
        address = info[4][0].split("%", 1)[0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return False
        if not ip.is_global:
            return False
    return True


def _check_url(url: str) -> str:
    """Validate one URL to fetch (public http/https with a host), returning it."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise LinkReadError("That link is not a valid web address.") from exc
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https") or not parts.hostname:
        raise LinkReadError("That link is not a web page address.")
    if parts.username or parts.password:
        raise LinkReadError("That link has credentials in it and will not be read.")
    effective_port = port or (443 if scheme == "https" else 80)
    if not _is_public_host(parts.hostname, effective_port):
        raise LinkReadError("That link does not point to a public website.")
    return url


def _fetch(url: str) -> tuple[bytes, str, bool]:
    """Page body, content type and whether the body was cut, following safe redirects."""
    current = _check_url(url)
    timeout = settings.CHARITY_LINK_TIMEOUT_SECONDS
    max_bytes = settings.CHARITY_LINK_MAX_BYTES
    for _ in range(MAX_REDIRECTS + 1):
        request = urllib.request.Request(
            current,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9",
                "Accept-Language": "en",
            },
        )
        try:
            with _opener.open(request, timeout=timeout) as response:
                content_type = response.headers.get("Content-Type", "")
                body = response.read(max_bytes + 1)
                cut = len(body) > max_bytes
                break
        except urllib.error.HTTPError as exc:
            if exc.code in REDIRECT_CODES:
                location = exc.headers.get("Location")
                exc.close()
                if not location:
                    raise LinkReadError("That link redirected without a target.") from None
                current = _check_url(urljoin(current, location))
                continue
            exc.close()
            raise LinkReadError(f"That website answered with status {exc.code}.") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise LinkReadError("That website could not be reached.") from None
    else:
        raise LinkReadError("That link redirected too many times.")
    return body[:max_bytes], content_type, cut


def _decode(body: bytes, content_type: str) -> str:
    match = re.search(r"charset=([\w.-]+)", content_type, re.IGNORECASE)
    charset = match.group(1) if match else "utf-8"
    try:
        return body.decode(charset, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


def _read_page(url: str) -> tuple[str, str, str, bool]:
    """Fetch and extract one page: (title, description, text, truncated)."""
    body, content_type, truncated_by_size = _fetch(url)
    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type not in ALLOWED_MEDIA_TYPES:
        raise LinkReadError("That link is not a web page (it is not text or HTML).")
    decoded = _decode(body, content_type)
    if media_type == "text/plain":
        title, description = "", ""
        text = _clean_lines(decoded)
        truncated = False
        if len(text) > settings.CHARITY_LINK_TEXT_CHARS:
            text = text[: settings.CHARITY_LINK_TEXT_CHARS].rstrip()
            truncated = True
        return title, description, text, truncated or truncated_by_size
    title, description, text, truncated = _extract_html(decoded, settings.CHARITY_LINK_TEXT_CHARS)
    if not text and not description:
        raise LinkReadError("That page had no readable text.")
    return title, description, text, truncated or truncated_by_size


def _cache_key(url: str) -> str:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:32]
    return f"charities:link-page:{digest}"


def read_charity_link(charity_id, kind: str = "website_about") -> LinkPage:
    """Read one stored link of a published charity, cached, or raise LinkReadError."""
    try:
        charity_id = int(charity_id)
    except (TypeError, ValueError):
        raise LinkReadError("No charity has that id.") from None
    valid_kinds = dict(Link.Kind.choices)
    if kind not in valid_kinds:
        options = ", ".join(Link.Kind.values)
        raise LinkReadError(f"kind must be one of: {options}.")
    link = (
        Link.objects.filter(charity_id=charity_id, charity__is_visible=True, kind=kind)
        .only("url")
        .first()
    )
    if link is None:
        raise LinkReadError(f"That charity has no {valid_kinds[kind].lower()} link.")
    url = _check_url(link.url.strip())
    cache = caches["default"]
    key = _cache_key(url)
    cached = cache.get(key)
    if isinstance(cached, dict):
        title = cached.get("title", "")
        description = cached.get("description", "")
        text = cached.get("text", "")
        truncated = bool(cached.get("truncated"))
    else:
        title, description, text, truncated = _read_page(url)
        cache.set(
            key,
            {"title": title, "description": description, "text": text, "truncated": truncated},
            settings.CHARITY_LINK_CACHE_SECONDS,
        )
    return LinkPage(
        kind=kind,
        label=valid_kinds[kind],
        url=url,
        title=title,
        description=description,
        text=text,
        truncated=truncated,
    )

"""Reading a charity's own linked web page (§6.2.7, D-118).

The chatbot can follow one of a charity's stored links (about, donate, contact)
only: public http(s) addresses, checked at each redirect, bounded in time and
size, cached, and never a URL the model proposes.
"""

import io
import socket
import urllib.error
from unittest import mock

import pytest
from django.test import override_settings

from apps.charities.services import web
from tests.factories import CharityFactory
from tests.factories.charities import LinkFactory

pytestmark = pytest.mark.django_db

PUBLIC_IP = "93.184.216.34"


def _public_addrinfo(host, port, *args, **kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (PUBLIC_IP, port))]


class FakeResponse:
    def __init__(self, body, content_type):
        self._body = body
        self.headers = {"Content-Type": content_type}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, n=-1):
        return self._body if n is None or n < 0 else self._body[:n]

    def close(self):
        pass


def _redirect(location, code=302):
    return urllib.error.HTTPError(
        "https://example.org/", code, "Found", {"Location": location}, io.BytesIO(b"")
    )


def _charity_with_link(url="https://example.org/about", kind="website_about", **kwargs):
    charity = CharityFactory(**kwargs)
    LinkFactory(charity=charity, kind=kind, url=url)
    return charity


class TestReadCharityLink:
    def test_reads_and_caches_the_stored_page(self):
        charity = _charity_with_link()
        with mock.patch.object(
            web, "_read_page", return_value=("About Us", "We help families", "Body text", False)
        ) as read:
            first = web.read_charity_link(charity.id)
            second = web.read_charity_link(charity.id)

        assert (first.title, first.description, first.text) == (
            "About Us",
            "We help families",
            "Body text",
        )
        assert first.label == "About page"
        assert first.url == "https://example.org/about"
        assert first.kind == "website_about"
        assert second == first
        assert read.call_count == 1

    def test_missing_link_and_unknown_kind(self):
        charity = CharityFactory()
        with pytest.raises(web.LinkReadError, match="no about page link"):
            web.read_charity_link(charity.id)
        with pytest.raises(web.LinkReadError, match="kind must be one of"):
            web.read_charity_link(charity.id, "twitter")
        with pytest.raises(web.LinkReadError, match="No charity"):
            web.read_charity_link("nope")

    def test_hidden_charity_is_not_read(self):
        charity = _charity_with_link(is_visible=False)
        with pytest.raises(web.LinkReadError, match="no about page link"):
            web.read_charity_link(charity.id)

    def test_extracts_title_description_and_readable_html(self):
        html = (
            "<html><head><title>Our Work</title>"
            '<meta name="description" content="Help for families">'
            "</head><body><script>alert(1)</script>"
            "<p>We feed families.</p><p>Second &amp; last.</p></body></html>"
        )
        with mock.patch.object(web, "_fetch", return_value=(html.encode(), "text/html", False)):
            title, description, text, truncated = web._read_page("https://example.org/")

        assert title == "Our Work"
        assert description == "Help for families"
        assert "alert" not in text
        assert text.splitlines() == ["We feed families.", "Second & last."]
        assert truncated is False

    def test_plain_text_page_is_read(self):
        with mock.patch.object(
            web, "_fetch", return_value=(b"hello\n\nworld", "text/plain; charset=utf-8", False)
        ):
            title, description, text, truncated = web._read_page("https://example.org/")
        assert (title, description, text, truncated) == ("", "", "hello\nworld", False)

    def test_non_text_content_type_is_refused(self):
        with mock.patch.object(web, "_fetch", return_value=(b"%PDF-1.7", "application/pdf", False)):
            with pytest.raises(web.LinkReadError, match="not a web page"):
                web._read_page("https://example.org/")

    @override_settings(CHARITY_LINK_TEXT_CHARS=12)
    def test_long_text_is_cut_and_marked(self):
        with mock.patch.object(
            web, "_fetch", return_value=(b"<p>" + b"word " * 100 + b"</p>", "text/html", False)
        ):
            _, _, text, truncated = web._read_page("https://example.org/")
        assert len(text) <= 12
        assert truncated is True


class TestUrlSafety:
    def test_private_and_local_hosts_are_refused(self):
        for address in ("127.0.0.1", "10.0.0.5", "169.254.1.1", "::1"):
            with mock.patch.object(
                web.socket,
                "getaddrinfo",
                return_value=[(socket.AF_INET6, socket.SOCK_STREAM, 6, "", (address, 80))],
            ):
                with pytest.raises(web.LinkReadError, match="public website"):
                    web._check_url("http://rebind.example/page")

    def test_public_host_is_accepted(self):
        with mock.patch.object(web.socket, "getaddrinfo", side_effect=_public_addrinfo):
            assert web._check_url("https://example.org/about") == "https://example.org/about"

    def test_non_http_scheme_and_credentials_are_refused(self):
        with pytest.raises(web.LinkReadError, match="web page address"):
            web._check_url("ftp://example.org/file")
        with pytest.raises(web.LinkReadError, match="credentials"):
            web._check_url("https://user@example.org/")

    def test_redirect_to_a_private_address_is_refused(self):
        def addresses(host, port, *args, **kwargs):
            ip = "127.0.0.1" if host == "internal.example" else PUBLIC_IP
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))]

        with (
            mock.patch.object(web.socket, "getaddrinfo", side_effect=addresses),
            mock.patch.object(
                web._opener, "open", side_effect=[_redirect("http://internal.example/secret")]
            ),
        ):
            with pytest.raises(web.LinkReadError, match="public website"):
                web._fetch("https://example.org/")

    def test_public_redirect_is_followed(self):
        page = FakeResponse(b"<p>Hi</p>", "text/html")
        with (
            mock.patch.object(web.socket, "getaddrinfo", side_effect=_public_addrinfo),
            mock.patch.object(
                web._opener, "open", side_effect=[_redirect("https://example.org/about"), page]
            ) as opened,
        ):
            body, content_type, cut = web._fetch("https://example.org/")
        assert body == b"<p>Hi</p>"
        assert cut is False
        assert content_type == "text/html"
        assert opened.call_count == 2

    def test_too_many_redirects(self):
        def redirect_forever(*args, **kwargs):
            raise _redirect("/again")

        with (
            mock.patch.object(web.socket, "getaddrinfo", side_effect=_public_addrinfo),
            mock.patch.object(web._opener, "open", side_effect=redirect_forever),
        ):
            with pytest.raises(web.LinkReadError, match="too many times"):
                web._fetch("https://example.org/")

    def test_unreachable_site(self):
        with (
            mock.patch.object(web.socket, "getaddrinfo", side_effect=_public_addrinfo),
            mock.patch.object(web._opener, "open", side_effect=urllib.error.URLError("down")),
        ):
            with pytest.raises(web.LinkReadError, match="could not be reached"):
                web._fetch("https://example.org/")

    @override_settings(CHARITY_LINK_MAX_BYTES=20)
    def test_oversized_body_is_capped(self):
        page = FakeResponse(b"x" * 100, "text/html")
        with (
            mock.patch.object(web.socket, "getaddrinfo", side_effect=_public_addrinfo),
            mock.patch.object(web._opener, "open", return_value=page),
        ):
            body, _, cut = web._fetch("https://example.org/")
        assert len(body) == 20
        assert cut is True

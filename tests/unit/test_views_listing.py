"""Black-box page contracts: the listing, its page size and its pagination.

Split out of tests/unit/test_views.py (audit T3): one file per page feature, so
a reader finds the test for a behaviour without scanning 750 lines and feature
branches stop colliding on one file. The module docstring of test_views.py lists
what is where.
"""

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.charities.models import Charity, Domain, Location


class ListingPageTest(TestCase):
    def setUp(self) -> None:
        self.url = reverse("charities:listing")

    def test_the_listing_is_get_only(self) -> None:
        """C6: a read page accepted any method, including DELETE."""
        self.assertEqual(self.client.post(self.url).status_code, 405)

    def test_lists_charity_details(self) -> None:
        domain = Domain.objects.create(name="Free loans")
        location = Location.objects.create(name="Lakewood", region="NJ", country="USA")
        charity = Charity.objects.create(
            is_visible=True, name="Keren L'Dugma", tagline="Interest-free loans."
        )
        charity.domains.add(domain)
        charity.locations.add(location)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Keren L&#x27;Dugma")
        self.assertContains(response, "Interest-free loans.")
        self.assertContains(response, "Free loans")
        self.assertContains(response, "Lakewood")

    def test_empty_listing_explains_itself(self) -> None:
        response = self.client.get(self.url)

        self.assertContains(response, "No charities found.")

    def test_charity_without_tagline_still_renders(self) -> None:
        Charity.objects.create(is_visible=True, name="Adas Chessed")

        response = self.client.get(self.url)

        self.assertContains(response, "Adas Chessed")

    def test_root_redirects_to_the_listing(self) -> None:
        response = self.client.get("/")

        self.assertRedirects(response, self.url)

    def test_page_parameter_selects_a_page(self) -> None:
        for index in range(1, 26):
            Charity.objects.create(is_visible=True, name=f"Charity {index:02d}")

        response = self.client.get(self.url, {"page": 2, "page_size": 10})

        self.assertContains(response, "Charity 11")
        self.assertNotContains(response, "Charity 01")

    def test_nonsense_page_parameter_falls_back_to_the_first_page(self) -> None:
        Charity.objects.create(is_visible=True, name="Adas Chessed")

        response = self.client.get(self.url, {"page": "abc", "page_size": "lots"}, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Adas Chessed")
        # The address is corrected to the page actually served (issue #96).
        self.assertEqual(response.redirect_chain[0][0], "?page=1&page_size=20")

    def test_page_size_is_capped(self) -> None:
        Charity.objects.create(is_visible=True, name="Adas Chessed")

        response = self.client.get(self.url, {"page_size": 99999})

        self.assertEqual(response.context["page"].page_size, 100)

    def test_pagination_links_appear_only_when_needed(self) -> None:
        Charity.objects.create(is_visible=True, name="Adas Chessed")

        response = self.client.get(self.url)

        self.assertNotContains(response, "Pagination")

    def test_page_numbers_are_linked(self) -> None:
        for index in range(1, 26):
            Charity.objects.create(is_visible=True, name=f"Charity {index:02d}")

        response = self.client.get(self.url, {"page_size": 10})

        self.assertContains(response, 'href="?page=2&amp;page_size=10"')
        self.assertContains(response, 'aria-current="page"')

    def test_page_size_input_shows_the_current_size(self) -> None:
        Charity.objects.create(is_visible=True, name="Adas Chessed")

        response = self.client.get(self.url, {"page_size": 50})

        self.assertContains(response, 'id="page-size"')
        self.assertContains(response, 'value="50"')

    def test_page_size_accepts_an_arbitrary_number(self) -> None:
        for index in range(1, 13):
            Charity.objects.create(is_visible=True, name=f"Charity {index:02d}")

        response = self.client.get(self.url, {"page_size": 7})

        self.assertEqual(len(response.context["page"].items), 7)

    def test_jump_form_is_present(self) -> None:
        for index in range(1, 26):
            Charity.objects.create(is_visible=True, name=f"Charity {index:02d}")

        response = self.client.get(self.url, {"page_size": 10})

        self.assertContains(response, 'id="jump-page"')

    def test_domains_come_before_locations_as_separate_items(self) -> None:
        domain = Domain.objects.create(name="Free loans")
        location = Location.objects.create(name="Lakewood", region="NJ", country="USA")
        charity = Charity.objects.create(is_visible=True, name="Keren L'Dugma")
        charity.domains.add(domain)
        charity.locations.add(location)

        response = self.client.get(self.url)
        body = response.content.decode()

        # Locations are labelled with their full identity (D-045). The sidebar
        # offers the same strings, so look inside the card only.
        card = body[body.index("charity-card") :]
        card = card[: card.index("</a>")]
        # The meta line is a `dots` list: each item is its own span, and the
        # stylesheet draws the separator between items (D-111).
        self.assertLess(
            card.index("<span>Free loans</span>"), card.index("<span>Lakewood, NJ, USA</span>")
        )

    def test_no_empty_domain_item_when_a_charity_has_no_domains(self) -> None:
        location = Location.objects.create(name="Lakewood", region="NJ", country="USA")
        charity = Charity.objects.create(is_visible=True, name="Keren L'Dugma")
        charity.locations.add(location)

        body = self.client.get(self.url).content.decode()

        card = body[body.index("charity-card") :]
        card = card[: card.index("</a>")]
        self.assertIn("<span>Lakewood, NJ, USA</span>", card)
        self.assertNotIn("<span></span>", card)

    def test_image_is_served_from_static(self) -> None:
        Charity.objects.create(
            is_visible=True, name="Keren L'Dugma", image="charities/img/charity-01.svg"
        )

        response = self.client.get(self.url)

        self.assertContains(response, "/static/charities/img/charity-01.svg")

    @override_settings(CHARITY_IMAGE_HOSTS=["placehold.co"])
    def test_allowed_absolute_image_url_is_not_wrapped_in_static(self) -> None:
        # An allowlisted host is used verbatim; {% static %} would mangle it into a 404 (B8).
        Charity.objects.create(
            is_visible=True, name="Keren L'Dugma", image="https://placehold.co/600x400.png"
        )

        response = self.client.get(self.url)

        self.assertContains(response, 'src="https://placehold.co/600x400.png"')
        self.assertNotContains(response, "/static/https")

    def test_unlisted_image_host_renders_no_image(self) -> None:
        """A card never loads an arbitrary third-party image (B8)."""
        Charity.objects.create(
            is_visible=True, name="Keren L'Dugma", image="https://tracker.example/pixel.png"
        )

        response = self.client.get(self.url)

        self.assertContains(response, "charity-card__image--empty")
        self.assertNotContains(response, "tracker.example")

    def test_path_that_leaves_static_renders_no_image(self) -> None:
        Charity.objects.create(
            is_visible=True, name="Keren L'Dugma", image="../../secret/pixel.png"
        )

        response = self.client.get(self.url)

        self.assertContains(response, "charity-card__image--empty")
        self.assertNotContains(response, "secret")

    def test_next_link_is_html_escaped(self) -> None:
        for index in range(1, 4):
            Charity.objects.create(is_visible=True, name=f"Charity {index:02d}")

        response = self.client.get(self.url, {"page_size": 2})

        self.assertContains(response, "?page=2&amp;page_size=2")
        self.assertNotContains(response, "?page=2&amp;amp;page_size=2")

    def test_first_page_has_next_but_no_previous_link(self) -> None:
        for index in range(1, 4):
            Charity.objects.create(is_visible=True, name=f"Charity {index:02d}")

        response = self.client.get(self.url, {"page_size": 2})

        self.assertContains(response, "Next")
        # A disabled step is not a control: no aria-disabled, just dimmed (A2).
        self.assertContains(response, 'pagination__step--disabled">&larr; Prev</span>')
        self.assertNotContains(response, "aria-disabled")
        self.assertNotContains(response, 'rel="prev"')

    def test_last_page_has_previous_but_no_next_link(self) -> None:
        for index in range(1, 4):
            Charity.objects.create(is_visible=True, name=f"Charity {index:02d}")

        response = self.client.get(self.url, {"page": 2, "page_size": 2})

        self.assertContains(response, "Prev")
        self.assertContains(response, 'pagination__step--disabled">Next &rarr;</span>')
        self.assertNotContains(response, "aria-disabled")
        self.assertNotContains(response, 'rel="next"')


class CanonicalPageAddressTest(TestCase):
    """A clamped page sends the reader to the address of what he is looking at (#96).

    Before this, `?page=99` rendered page 3 while the address bar still said 99, so
    the address a reader copied did not name the page he read.
    """

    def setUp(self) -> None:
        from apps.charities.models import Charity

        self.url = reverse("charities:listing")
        for index in range(1, 26):  # three pages of ten
            Charity.objects.create(is_visible=True, name=f"Charity {index:02d}")

    def test_a_page_past_the_end_is_redirected_to_the_last_page(self) -> None:
        response = self.client.get(self.url, {"page": 99, "page_size": 10})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "?page=3&page_size=10")

    def test_following_that_redirect_shows_the_last_page(self) -> None:
        response = self.client.get(self.url, {"page": 99, "page_size": 10}, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page"].number, 3)
        self.assertContains(response, "Charity 25")

    def test_zero_negative_and_junk_are_redirected_to_the_first_page(self) -> None:
        for junk in (0, -5, "abc"):
            with self.subTest(page=junk):
                response = self.client.get(self.url, {"page": junk, "page_size": 10})

                self.assertEqual(response.status_code, 302)
                self.assertEqual(response["Location"], "?page=1&page_size=10")

    def test_the_right_page_and_no_page_are_served_without_a_redirect(self) -> None:
        for page in (None, "1", 2, 3):
            with self.subTest(page=page):
                query = {"page_size": 10}
                if page is not None:
                    query["page"] = page
                response = self.client.get(self.url, query)

                self.assertEqual(response.status_code, 200)

    def test_the_redirect_keeps_the_search_and_the_filters(self) -> None:
        """The corrected address still describes the same result set, one page over."""
        response = self.client.get(
            self.url,
            {"page": 99, "page_size": 10, "q": "charity", "min_reviews": 0},
        )

        self.assertEqual(response.status_code, 302)
        location = response["Location"]
        for part in ("page=3", "q=charity", "min_reviews=0"):
            self.assertIn(part, location)

"""Forms for the charity page."""

from django import forms
from django.core.exceptions import ValidationError

# A review is a few sentences, and a description is a page: both are bounded so a
# single row cannot grow without limit (issue #19, D-093).
REVIEW_BODY_MAX_LENGTH = 2000
DESCRIPTION_MAX_LENGTH = 5000


class ReviewForm(forms.Form):
    """A rating is required; a written explanation is optional (D-020)."""

    rating = forms.TypedChoiceField(
        label="Rating",
        choices=[(i, f"{i} out of 5") for i in range(1, 6)],
        widget=forms.RadioSelect,
        coerce=int,
        empty_value=None,
    )
    body = forms.CharField(
        label="Your review (optional)",
        max_length=REVIEW_BODY_MAX_LENGTH,
        required=False,
        widget=forms.Textarea(
            attrs={"rows": 4, "class": "in", "placeholder": "Your review (optional)"}
        ),
    )


def one_line(value):
    """A name or tagline is one line: no line breaks, tabs or other control characters."""
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValidationError("Keep this on one line.")


class CharityDetailsForm(forms.Form):
    """A charity's own details: a name, and optional tagline, description and links."""

    name = forms.CharField(label="Charity name", max_length=200, validators=[one_line])
    tagline = forms.CharField(
        label="Tagline (optional)", max_length=300, required=False, validators=[one_line]
    )
    description = forms.CharField(
        label="Description (optional)",
        max_length=DESCRIPTION_MAX_LENGTH,
        required=False,
        widget=forms.Textarea(attrs={"rows": 5}),
    )
    website_donate = forms.URLField(
        label="Donate page (optional)", max_length=500, required=False, assume_scheme="https"
    )
    website_about = forms.URLField(
        label="About page (optional)", max_length=500, required=False, assume_scheme="https"
    )
    website_contact = forms.URLField(
        label="Contact page (optional)", max_length=500, required=False, assume_scheme="https"
    )
    LINK_FIELDS = ("website_donate", "website_about", "website_contact")

    def links(self):
        return {kind: self.cleaned_data[kind] for kind in self.LINK_FIELDS}


class CharityEditForm(CharityDetailsForm):
    """§6.2.15: the same fields as adding, filled in with what the charity has now."""


class CharityRequestForm(CharityDetailsForm):
    """§6.2.14's request to add a charity."""

    # Only a visitor is asked; the decision is emailed here (D-YOSEF-new-charity-email).
    contact_email = forms.EmailField(
        label="Your email, for the decision", max_length=254, required=False
    )
    claim = forms.BooleanField(
        label="I run this charity, and I'm asking to be its owner on MaaserMart", required=False
    )

    def __init__(self, *args, visitor=False, **kwargs):
        super().__init__(*args, **kwargs)
        if visitor:
            self.fields["contact_email"].required = True
        else:
            del self.fields["contact_email"]

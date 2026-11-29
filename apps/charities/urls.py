"""URL table for the charities app."""

from django.urls import path

from . import views

app_name = "charities"

urlpatterns = [
    path("", views.listing, name="listing"),
    # §6.2.7: the charity page is /charity/<id>/, settled as D-057.
    # §6.2.14 says /charity-add/; D-027 puts it under the app's prefix.
    path("add/", views.add, name="add"),
    path("add/sent/", views.add_sent, name="add_sent"),
    path("<int:charity_id>/", views.detail, name="detail"),
    path("<int:charity_id>/review/", views.review, name="review"),
    path("<int:charity_id>/link/<int:link_id>/", views.link_redirect, name="link"),
]

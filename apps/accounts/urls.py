from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    # SRS FR 14-16: a forgotten password is reset through an emailed link.
    path("password-reset/", views.password_reset_view, name="password_reset"),
    path("password-reset/done/", views.password_reset_done_view, name="password_reset_done"),
    path(
        "password-reset/<uidb64>/<token>/",
        views.password_reset_confirm_view,
        name="password_reset_confirm",
    ),
    # §6.2.2 / §7.1.1: `/signup/` is the chooser; each kind has its own page.
    path("signup/", views.signup_choice_view, name="signup"),
    path("member-signup/", views.signup_view, name="member_signup"),
    path("signup/verify/", views.signup_verify_view, name="signup_verify"),
    path("rabbi-signup/", views.rabbi_signup_view, name="rabbi_signup"),
    path("rabbi-application/", views.rabbi_application_view, name="rabbi_application"),
    path("owner-signup/", views.owner_signup_view, name="owner_signup"),
    path("owner-application/", views.owner_application_view, name="owner_application"),
    path("apply/", views.apply_view, name="apply"),
    path("pending/", views.pending_view, name="pending"),
    path("choose-dashboard/", views.choose_dashboard_view, name="choose_dashboard"),
]

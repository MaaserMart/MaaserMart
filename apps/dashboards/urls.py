"""Role dashboards and the member dashboard (§6.2.1, D-YOSEF-dashboard-router).

`/dashboard/` is the router the nav and login point at; each role's own page sits
beside it. The member's page keeps its history and recommendation actions.
"""

from django.urls import path

from . import views

app_name = "dashboards"

urlpatterns = [
    # The nav's "Dashboard": sends each user to their own page (D-YOSEF-dashboard-router).
    path("", views.dashboard_view, name="dashboard"),
    # The member's own dashboard, which the router sends a member to (§6.2.7-6.2.11).
    path("member/", views.dashboard, name="member"),
    path("owner/", views.owner_dashboard_view, name="charity_owner"),
    # §6.2.12.2: one owned charity's engagement and feedback.
    path("owner/<int:charity_id>/", views.owner_charity_view, name="owner_charity"),
    path("admin/", views.admin_dashboard_view, name="admin"),
    # §6.3.4: a technical supporter's read-only help-ticket view (D-089, D-090).
    path("supporter/", views.supporter_dashboard_view, name="technical_supporter"),
    path("supporter/<int:ticket_id>/logs/", views.supporter_logs_view, name="supporter_logs"),
    # §6.2.9.2: haskama writing lives on the rabbi's dashboard.
    path("rabbi/", views.rabbi_dashboard_view, name="rabbi"),
    path("rabbi/haskama/<int:charity_id>/", views.rabbi_haskama_view, name="rabbi_haskama"),
    # Actions on the current member's own activity history and recommendations (D-077).
    path("history/<int:event_id>/hide/", views.hide, name="hide"),
    path("history/clear/", views.clear_history, name="clear-history"),
    path("recommendations/<int:charity_id>/reject/", views.reject, name="reject"),
]

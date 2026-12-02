from django.urls import path

from . import views

urlpatterns = [
    path("", views.inbox, name="inbox"),
    path("assigned/", views.inbox, {"section": "assigned"}, name="assigned"),
    path("submitted/", views.inbox, {"section": "submitted"}, name="submitted"),
    path("teams/", views.teams, name="teams"),
    path("requests/new/", views.new_request, name="request-new"),
    path("requests/<int:pk>/", views.request_detail, name="request-detail"),
    path("requests/<int:pk>/edit/", views.edit_request, name="request-edit"),
    path("requests/<int:pk>/updates/", views.post_update, name="request-update"),
]

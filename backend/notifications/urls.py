
from django.urls import path

from .views import (
    AdminSendMessageView,
    AdminCreateOwnerInvitationView,
    PlayerNotificationListView,
    PlayerNotificationReadView,
    AdminNotificationListView,
    AdminInvitationListView,
)


urlpatterns = [
    # Player notification APIs
    path(
        "",
        PlayerNotificationListView.as_view(),
        name="notification-list",
    ),
    path(
        "<int:notification_id>/read/",
        PlayerNotificationReadView.as_view(),
        name="notification-read",
    ),

    # Admin messaging APIs
    path(
        "admin/send-message/",
        AdminSendMessageView.as_view(),
        name="admin-send-message",
    ),
    path(
        "admin/history/",
        AdminNotificationListView.as_view(),
        name="admin-notification-history",
    ),

    # Admin owner-match invitation APIs
    path(
        "admin/create-invitation/",
        AdminCreateOwnerInvitationView.as_view(),
        name="admin-create-owner-invitation",
    ),
    path(
        "admin/invitations/",
        AdminInvitationListView.as_view(),
        name="admin-invitation-list",
    ),
]

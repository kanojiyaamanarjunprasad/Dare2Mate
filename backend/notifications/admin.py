
from django.contrib import admin

from .models import Notification, OwnerMatchInvitation


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "recipient",
        "sender",
        "notification_type",
        "subject",
        "is_read",
        "created_at",
    )

    list_filter = (
        "notification_type",
        "is_read",
        "created_at",
    )

    search_fields = (
        "recipient__username",
        "sender__username",
        "subject",
        "message",
    )

    readonly_fields = (
        "sender",
        "recipient",
        "notification_type",
        "subject",
        "message",
        "link_url",
        "invitation",
        "is_read",
        "read_at",
        "created_at",
    )

    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    list_per_page = 25

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OwnerMatchInvitation)
class OwnerMatchInvitationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "owner",
        "invited_player",
        "status",
        "expires_at",
        "accepted_at",
        "created_at",
    )

    list_filter = (
        "status",
        "created_at",
        "expires_at",
    )

    search_fields = (
        "owner__username",
        "invited_player__username",
    )

    readonly_fields = (
        "owner",
        "invited_player",
        "token",
        "status",
        "expires_at",
        "accepted_at",
        "created_at",
    )

    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    list_per_page = 25

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

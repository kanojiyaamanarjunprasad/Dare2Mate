
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class Dare2MateUserAdmin(UserAdmin):
    list_display = (
        "username",
        "display_name",
        "is_staff",
        "is_active",
        "current_win_streak",
        "best_win_streak",
        "owner_challenge_unlocked",
        "date_joined",
    )

    list_filter = (
        "is_staff",
        "is_active",
        "owner_challenge_unlocked",
        "owner_challenge_completed",
    )

    search_fields = (
        "username",
        "display_name",
    )

    ordering = ("-date_joined",)

    fieldsets = UserAdmin.fieldsets + (
        (
            "Dare2Mate Profile",
            {
                "fields": (
                    "display_name",
                    "current_win_streak",
                    "best_win_streak",
                    "owner_challenge_unlocked",
                    "owner_challenge_completed",
                )
            },
        ),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Dare2Mate Profile",
            {
                "fields": ("display_name",)
            },
        ),
    )


from django.contrib import admin

from .models import ChessGame, GameMove


class GameMoveInline(admin.TabularInline):
    model = GameMove
    extra = 0
    can_delete = False
    show_change_link = False
    ordering = ("ply_number",)

    readonly_fields = (
        "ply_number",
        "move_number",
        "mover",
        "san",
        "uci",
        "fen_before",
        "fen_after",
        "played_at",
    )

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(ChessGame)
class ChessGameAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "player",
        "opponent_type",
        "player_color",
        "time_control_minutes",
        "status",
        "result",
        "started_at",
        "completed_at",
    )

    list_filter = (
        "opponent_type",
        "player_color",
        "time_control_minutes",
        "status",
        "result",
        "end_reason",
        "created_at",
    )

    search_fields = (
        "player__username",
        "player__display_name",
        "pgn",
    )

    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    list_per_page = 25

    readonly_fields = (
        "player",
        "opponent_type",
        "player_color",
        "time_control_minutes",
        "status",
        "result",
        "end_reason",
        "initial_fen",
        "current_fen",
        "pgn",
        "player_time_remaining_ms",
        "opponent_time_remaining_ms",
        "last_clock_update_at",
        "started_at",
        "completed_at",
        "created_at",
        "updated_at",
    )

    fieldsets = (
        (
            "Game Information",
            {
                "fields": (
                    "player",
                    "opponent_type",
                    "player_color",
                    "time_control_minutes",
                    "status",
                    "result",
                    "end_reason",
                )
            },
        ),
        (
            "Chess Position and PGN",
            {
                "fields": (
                    "initial_fen",
                    "current_fen",
                    "pgn",
                )
            },
        ),
        (
            "Clock Information",
            {
                "fields": (
                    "player_time_remaining_ms",
                    "opponent_time_remaining_ms",
                    "last_clock_update_at",
                )
            },
        ),
        (
            "Timestamps",
            {
                "fields": (
                    "started_at",
                    "completed_at",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    inlines = (GameMoveInline,)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return True

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return self.readonly_fields
        return self.readonly_fields


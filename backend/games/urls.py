
from django.urls import path

from .views import CreateGameView, SubmitMoveView
from .history_views import (
    GameListView,
    GameDetailView,
    AdminGameListView,
    AdminGameDetailView,
)
from .lifecycle_views import ResignGameView


urlpatterns = [
    path("", CreateGameView.as_view(), name="create-game"),

    # Player game history
    path("history/", GameListView.as_view(), name="game-list"),

    # Admin game management
    path(
        "admin/",
        AdminGameListView.as_view(),
        name="admin-game-list",
    ),
    path(
        "admin/<int:game_id>/",
        AdminGameDetailView.as_view(),
        name="admin-game-detail",
    ),

    # Existing game routes
    path(
        "<int:game_id>/resign/",
        ResignGameView.as_view(),
        name="resign-game",
    ),
    path(
        "<int:game_id>/",
        GameDetailView.as_view(),
        name="game-detail",
    ),
    path(
        "<int:game_id>/move/",
        SubmitMoveView.as_view(),
        name="submit-move",
    ),
]

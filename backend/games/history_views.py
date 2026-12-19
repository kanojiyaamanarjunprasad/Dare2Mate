
from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated, IsAdminUser

from .models import ChessGame
from .serializers import ChessGameSerializer


class GameListSerializer(serializers.ModelSerializer):
    """Return a compact summary of a player's games."""

    class Meta:
        model = ChessGame
        fields = (
            "id",
            "opponent_type",
            "player_color",
            "time_control_minutes",
            "status",
            "result",
            "end_reason",
            "started_at",
            "completed_at",
            "created_at",
        )
        read_only_fields = fields


class AdminGameListSerializer(serializers.ModelSerializer):
    """Return game summaries with player information for administrators."""

    player_username = serializers.CharField(
        source="player.username",
        read_only=True,
    )
    player_display_name = serializers.CharField(
        source="player.display_name",
        read_only=True,
    )

    class Meta:
        model = ChessGame
        fields = (
            "id",
            "player",
            "player_username",
            "player_display_name",
            "opponent_type",
            "player_color",
            "time_control_minutes",
            "status",
            "result",
            "end_reason",
            "started_at",
            "completed_at",
            "created_at",
        )
        read_only_fields = fields


class GameListView(generics.ListAPIView):
    """List only games belonging to the authenticated player."""

    serializer_class = GameListSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            ChessGame.objects
            .filter(player=self.request.user)
            .order_by("-created_at")
        )


class GameDetailView(generics.RetrieveAPIView):
    """Retrieve one game, including its complete move history."""

    serializer_class = ChessGameSerializer
    permission_classes = [IsAuthenticated]
    lookup_url_kwarg = "game_id"

    def get_queryset(self):
        return (
            ChessGame.objects
            .filter(player=self.request.user)
            .select_related("player")
            .prefetch_related("moves")
        )


class AdminGameListView(generics.ListAPIView):
    """
    List games across all players.
    Only authenticated staff users can access this endpoint.

    Optional query parameters:
    - player: filter by exact player username
    - result: filter by game result
    - opponent_type: filter by opponent type
    """

    serializer_class = AdminGameListSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        queryset = (
            ChessGame.objects
            .select_related("player")
            .order_by("-created_at")
        )

        player = self.request.query_params.get("player")
        result = self.request.query_params.get("result")
        opponent_type = self.request.query_params.get("opponent_type")

        if player:
            queryset = queryset.filter(
                player__username__iexact=player.strip()
            )

        if result:
            queryset = queryset.filter(result=result.strip().upper())

        if opponent_type:
            queryset = queryset.filter(
                opponent_type=opponent_type.strip().upper()
            )

        return queryset


class AdminGameDetailView(generics.RetrieveAPIView):
    """
    Retrieve any player's game and complete move history.
    Only authenticated staff users can access this endpoint.
    """

    serializer_class = ChessGameSerializer
    permission_classes = [IsAdminUser]
    lookup_url_kwarg = "game_id"

    def get_queryset(self):
        return (
            ChessGame.objects
            .select_related("player")
            .prefetch_related("moves")
        )
    
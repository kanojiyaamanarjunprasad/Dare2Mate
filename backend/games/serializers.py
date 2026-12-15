from rest_framework import serializers

from .models import ChessGame, GameMove


class CreateGameSerializer(serializers.Serializer):
    """Validate a new AI game request."""

    time_control_minutes = serializers.ChoiceField(
        choices=(5, 10, 20)
    )


class SubmitMoveSerializer(serializers.Serializer):
    """Validate the player's submitted chess move."""

    uci = serializers.CharField(
        min_length=4,
        max_length=5,
        trim_whitespace=True,
    )


class GameMoveSerializer(serializers.ModelSerializer):
    """Return one recorded chess move."""

    class Meta:
        model = GameMove
        fields = (
            "ply_number",
            "move_number",
            "mover",
            "san",
            "uci",
            "fen_before",
            "fen_after",
            "played_at",
        )
        read_only_fields = fields


class ChessGameSerializer(serializers.ModelSerializer):
    """Return game details and its complete move history."""

    player_username = serializers.CharField(
        source="player.username",
        read_only=True,
    )

    moves = GameMoveSerializer(
        many=True,
        read_only=True,
    )

    class Meta:
        model = ChessGame
        fields = (
            "id",
            "player_username",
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
            "started_at",
            "completed_at",
            "created_at",
            "moves",
        )
        read_only_fields = fields

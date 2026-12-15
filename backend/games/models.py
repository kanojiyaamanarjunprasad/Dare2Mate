
from django.conf import settings
from django.db import models
from django.utils import timezone


STANDARD_STARTING_FEN = (
    "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/"
    "RNBQKBNR w KQkq - 0 1"
)


class ChessGame(models.Model):

    class OpponentType(models.TextChoices):
        AI = "AI", "Dare2Mate AI"
        OWNER = "OWNER", "Owner"

    class PlayerColor(models.TextChoices):
        WHITE = "WHITE", "White"
        BLACK = "BLACK", "Black"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"
        ABANDONED = "ABANDONED", "Abandoned"

    class Result(models.TextChoices):
        PENDING = "PENDING", "Pending"
        WIN = "WIN", "Win"
        LOSS = "LOSS", "Loss"
        DRAW = "DRAW", "Draw"

    class EndReason(models.TextChoices):
        CHECKMATE = "CHECKMATE", "Checkmate"
        RESIGNATION = "RESIGNATION", "Resignation"
        TIMEOUT = "TIMEOUT", "Timeout"
        STALEMATE = "STALEMATE", "Stalemate"
        DRAW_AGREEMENT = "DRAW_AGREEMENT", "Draw agreement"
        REPETITION = "REPETITION", "Threefold repetition"
        INSUFFICIENT_MATERIAL = (
            "INSUFFICIENT_MATERIAL",
            "Insufficient material",
        )
        FIFTY_MOVE_RULE = "FIFTY_MOVE_RULE", "Fifty-move rule"
        ABANDONED = "ABANDONED", "Abandoned"
        OTHER = "OTHER", "Other"

    player = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="chess_games",
    )

    opponent_type = models.CharField(
        max_length=10,
        choices=OpponentType.choices,
        default=OpponentType.AI,
    )

    player_color = models.CharField(
        max_length=5,
        choices=PlayerColor.choices,
        default=PlayerColor.WHITE,
    )

    time_control_minutes = models.PositiveSmallIntegerField(
        choices=[
            (5, "5 minutes"),
            (10, "10 minutes"),
            (20, "20 minutes"),
        ],
    )

    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    result = models.CharField(
        max_length=10,
        choices=Result.choices,
        default=Result.PENDING,
    )

    end_reason = models.CharField(
        max_length=30,
        choices=EndReason.choices,
        blank=True,
    )

    # Position and complete game notation
    initial_fen = models.TextField(
        default=STANDARD_STARTING_FEN,
    )

    current_fen = models.TextField(
        default=STANDARD_STARTING_FEN,
    )

    pgn = models.TextField(blank=True)

    # Server-managed clock values, stored in milliseconds
    player_time_remaining_ms = models.PositiveBigIntegerField(
        default=0,
    )

    opponent_time_remaining_ms = models.PositiveBigIntegerField(
        default=0,
    )

    last_clock_update_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # Game timestamps
    started_at = models.DateTimeField(
        default=timezone.now,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["player", "created_at"]),
            models.Index(fields=["player", "status"]),
            models.Index(fields=["opponent_type", "created_at"]),
        ]

    def __str__(self):
        return (
            f"Game {self.pk} - {self.player.username} "
            f"vs {self.get_opponent_type_display()}"
        )


class GameMove(models.Model):

    class Mover(models.TextChoices):
        PLAYER = "PLAYER", "Player"
        OPPONENT = "OPPONENT", "Opponent"

    game = models.ForeignKey(
        ChessGame,
        on_delete=models.CASCADE,
        related_name="moves",
    )

    ply_number = models.PositiveIntegerField()

    move_number = models.PositiveIntegerField()

    mover = models.CharField(
        max_length=10,
        choices=Mover.choices,
    )

    san = models.CharField(max_length=20)

    uci = models.CharField(max_length=10)

    fen_before = models.TextField()

    fen_after = models.TextField()

    played_at = models.DateTimeField(
        default=timezone.now,
    )

    class Meta:
        ordering = ["ply_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["game", "ply_number"],
                name="unique_ply_per_game",
            ),
        ]

    def __str__(self):
        return (
            f"Game {self.game_id}, "
            f"ply {self.ply_number}: {self.san}"
        )

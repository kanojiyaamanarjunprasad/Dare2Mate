
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Custom Dare2Mate user.

    Registration requires username and password only.
    Email and phone number are not required.
    """

    display_name = models.CharField(
        max_length=80,
        blank=True,
    )

    # AI-game winning streaks
    current_win_streak = models.PositiveIntegerField(
        default=0,
    )

    best_win_streak = models.PositiveIntegerField(
        default=0,
    )

    # Unlock the opportunity to challenge the owner
    owner_challenge_unlocked = models.BooleanField(
        default=False,
    )

    owner_challenge_completed = models.BooleanField(
        default=False,
    )

    def __str__(self):
        return self.username

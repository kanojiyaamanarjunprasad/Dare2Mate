
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


def generate_invitation_token():
    """Generate a cryptographically secure invitation token."""
    return secrets.token_urlsafe(32)


def default_invitation_expiry():
    """Set invitation expiry to seven days after creation."""
    return timezone.now() + timedelta(days=7)


class OwnerMatchInvitation(models.Model):
    """Invitation for a player to challenge the owner on Dare2Mate."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        EXPIRED = "EXPIRED", "Expired"
        CANCELLED = "CANCELLED", "Cancelled"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owner_match_invitations_sent",
    )

    invited_player = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="owner_match_invitations_received",
    )

    token = models.CharField(
        max_length=100,
        unique=True,
        default=generate_invitation_token,
        editable=False,
    )

    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
    )

    expires_at = models.DateTimeField(
        default=default_invitation_expiry,
    )

    accepted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["invited_player", "status"]),
            models.Index(fields=["owner", "created_at"]),
        ]

    def __str__(self):
        return (
            f"Owner invitation {self.pk}: "
            f"{self.owner.username} to "
            f"{self.invited_player.username}"
        )

    @property
    def is_expired(self):
        return (
            self.status == self.Status.PENDING
            and timezone.now() >= self.expires_at
        )


class Notification(models.Model):
    """A message or owner-match invitation sent to a player."""

    class NotificationType(models.TextChoices):
        MESSAGE = "MESSAGE", "Admin Message"
        OWNER_MATCH_INVITATION = (
            "OWNER_MATCH_INVITATION",
            "Owner Match Invitation",
        )

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications_sent",
    )

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications_received",
    )

    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
        default=NotificationType.MESSAGE,
    )

    subject = models.CharField(
        max_length=150,
        blank=True,
    )

    message = models.TextField()

    link_url = models.URLField(
        max_length=500,
        blank=True,
    )

    invitation = models.ForeignKey(
        OwnerMatchInvitation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
    )

    is_read = models.BooleanField(default=False)

    read_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read"]),
            models.Index(fields=["recipient", "created_at"]),
        ]

    def __str__(self):
        return (
            f"Notification for {self.recipient.username}: "
            f"{self.subject or self.notification_type}"
        )

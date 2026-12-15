
from django.contrib.auth import get_user_model

from rest_framework import serializers

from .models import Notification, OwnerMatchInvitation


User = get_user_model()


class NotificationCreateSerializer(serializers.ModelSerializer):
    """Validate an admin message sent to a selected player."""

    recipient_id = serializers.PrimaryKeyRelatedField(
        source="recipient",
        queryset=User.objects.filter(is_active=True),
    )

    class Meta:
        model = Notification
        fields = (
            "recipient_id",
            "subject",
            "message",
            "link_url",
        )

    def validate_message(self, value):
        if not value.strip():
            raise serializers.ValidationError(
                "Message cannot be empty."
            )
        return value.strip()

    def validate_subject(self, value):
        return value.strip()


class OwnerMatchInvitationCreateSerializer(serializers.Serializer):
    """Validate the player selected for an owner-match invitation."""

    invited_player_id = serializers.PrimaryKeyRelatedField(
        source="invited_player",
        queryset=User.objects.filter(is_active=True),
    )


class NotificationSerializer(serializers.ModelSerializer):
    """Display notification details to the recipient or authorized admin."""

    sender_username = serializers.CharField(
        source="sender.username",
        read_only=True,
        allow_null=True,
    )

    recipient_username = serializers.CharField(
        source="recipient.username",
        read_only=True,
    )

    invitation_status = serializers.SerializerMethodField()

    invitation_expires_at = serializers.SerializerMethodField()

    invitation_id = serializers.IntegerField(
        source="invitation.id",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Notification
        fields = (
            "id",
            "sender_username",
            "recipient_username",
            "notification_type",
            "subject",
            "message",
            "link_url",
            "invitation_id",
            "invitation_status",
            "invitation_expires_at",
            "is_read",
            "read_at",
            "created_at",
        )
        read_only_fields = fields

    def get_invitation_status(self, obj):
        if obj.invitation is None:
            return None

        if obj.invitation.is_expired:
            return OwnerMatchInvitation.Status.EXPIRED

        return obj.invitation.status

    def get_invitation_expires_at(self, obj):
        if obj.invitation is None:
            return None

        return obj.invitation.expires_at


class OwnerMatchInvitationSerializer(serializers.ModelSerializer):
    """Display invitation information without exposing its secret token."""

    owner_username = serializers.CharField(
        source="owner.username",
        read_only=True,
    )

    invited_player_username = serializers.CharField(
        source="invited_player.username",
        read_only=True,
    )

    class Meta:
        model = OwnerMatchInvitation
        fields = (
            "id",
            "owner_username",
            "invited_player_username",
            "status",
            "expires_at",
            "accepted_at",
            "created_at",
        )
        read_only_fields = fields

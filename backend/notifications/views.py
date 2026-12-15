
import os

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.permissions import (
    BasePermission,
    IsAuthenticated,
    IsAdminUser,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification, OwnerMatchInvitation
from .serializers import (
    NotificationCreateSerializer,
    NotificationSerializer,
    OwnerMatchInvitationCreateSerializer,
    OwnerMatchInvitationSerializer,
)


# =========================================
# PLATFORM OWNER PERMISSION
# =========================================

class IsPlatformOwner(BasePermission):
    """
    Only the platform superuser can create
    owner-match invitations.
    """

    message = "Only the platform owner can create owner-match invitations."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_superuser
        )


# =========================================
# FRONTEND URL
# =========================================

def _frontend_base_url():
    """Return the configured Dare2Mate frontend URL."""

    return getattr(
        settings,
        "DARE2MATE_FRONTEND_URL",
        os.environ.get(
            "DARE2MATE_FRONTEND_URL",
            "http://127.0.0.1:5500",
        ),
    ).rstrip("/")


# =========================================
# ADMIN - SEND PLAYER MESSAGE
# =========================================

class AdminSendMessageView(APIView):
    """Allow staff users to send messages to registered players."""

    permission_classes = [IsAuthenticated, IsAdminUser]

    def post(self, request):

        serializer = NotificationCreateSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        notification = serializer.save(
            sender=request.user,
            notification_type=Notification.NotificationType.MESSAGE,
        )

        return Response(
            {
                "message": "Notification sent successfully.",
                "notification": NotificationSerializer(
                    notification
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )


# =========================================
# OWNER - CREATE OWNER MATCH INVITATION
# =========================================

class AdminCreateOwnerInvitationView(APIView):
    """
    Only the platform superuser can create
    a one-to-one owner-match invitation.
    """

    permission_classes = [IsPlatformOwner]

    def post(self, request):

        serializer = OwnerMatchInvitationCreateSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        invited_player = serializer.validated_data[
            "invited_player"
        ]

        if invited_player.pk == request.user.pk:
            return Response(
                {
                    "message": (
                        "You cannot invite yourself to an owner match."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():

            existing_invitation = (
                OwnerMatchInvitation.objects
                .select_for_update()
                .filter(
                    owner=request.user,
                    invited_player=invited_player,
                    status=OwnerMatchInvitation.Status.PENDING,
                )
                .first()
            )

            if existing_invitation is not None:

                if existing_invitation.is_expired:

                    existing_invitation.status = (
                        OwnerMatchInvitation.Status.EXPIRED
                    )

                    existing_invitation.save(
                        update_fields=["status"]
                    )

                else:

                    return Response(
                        {
                            "message": (
                                "A pending invitation already exists "
                                "for this player."
                            ),
                            "invitation": (
                                OwnerMatchInvitationSerializer(
                                    existing_invitation
                                ).data
                            ),
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

            invitation = OwnerMatchInvitation.objects.create(
                owner=request.user,
                invited_player=invited_player,
            )

            # The invitation token is included in the URL.
            # It is not exposed as a separate serializer field.

            invitation_url = (
                f"{_frontend_base_url()}/owner-match.html"
                f"?token={invitation.token}"
            )

            notification = Notification.objects.create(
                sender=request.user,
                recipient=invited_player,
                notification_type=(
                    Notification.NotificationType.OWNER_MATCH_INVITATION
                ),
                subject="One-to-One Chess Challenge",
                message=(
                    f"{request.user.username} has invited you "
                    "to play a one-to-one chess match on Dare2Mate. "
                    "Open the invitation link to continue."
                ),
                link_url=invitation_url,
                invitation=invitation,
            )

        return Response(
            {
                "message": (
                    "Owner-match invitation created and sent."
                ),
                "invitation": OwnerMatchInvitationSerializer(
                    invitation
                ).data,
                "notification": NotificationSerializer(
                    notification
                ).data,
                "invitation_url": invitation_url,
            },
            status=status.HTTP_201_CREATED,
        )


# =========================================
# PLAYER - VIEW OWN NOTIFICATIONS
# =========================================

class PlayerNotificationListView(APIView):
    """Return notifications belonging only to the logged-in player."""

    permission_classes = [IsAuthenticated]

    def get(self, request):

        notifications = (
            Notification.objects
            .filter(recipient=request.user)
            .select_related(
                "sender",
                "recipient",
                "invitation",
            )
            .order_by("-created_at")
        )

        serializer = NotificationSerializer(
            notifications,
            many=True,
        )

        unread_count = notifications.filter(
            is_read=False
        ).count()

        return Response(
            {
                "unread_count": unread_count,
                "notifications": serializer.data,
            },
            status=status.HTTP_200_OK,
        )


# =========================================
# PLAYER - MARK NOTIFICATION AS READ
# =========================================

class PlayerNotificationReadView(APIView):
    """Allow a player to mark only their own notification as read."""

    permission_classes = [IsAuthenticated]

    def post(self, request, notification_id):

        notification = get_object_or_404(
            Notification,
            pk=notification_id,
            recipient=request.user,
        )

        if not notification.is_read:

            notification.is_read = True
            notification.read_at = timezone.now()

            notification.save(
                update_fields=["is_read", "read_at"]
            )

        return Response(
            {
                "message": "Notification marked as read.",
                "notification": NotificationSerializer(
                    notification
                ).data,
            },
            status=status.HTTP_200_OK,
        )


# =========================================
# ADMIN - VIEW NOTIFICATION HISTORY
# =========================================

class AdminNotificationListView(APIView):
    """Allow staff users to view notification and message history."""

    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):

        notifications = (
            Notification.objects
            .select_related(
                "sender",
                "recipient",
                "invitation",
            )
            .order_by("-created_at")
        )

        recipient_id = request.query_params.get("recipient_id")

        if recipient_id:
            notifications = notifications.filter(
                recipient_id=recipient_id
            )

        serializer = NotificationSerializer(
            notifications,
            many=True,
        )

        return Response(
            {
                "total_notifications": notifications.count(),
                "notifications": serializer.data,
            },
            status=status.HTTP_200_OK,
        )


# =========================================
# ADMIN - VIEW OWNER INVITATION HISTORY
# =========================================

class AdminInvitationListView(APIView):
    """Allow staff users to view owner-match invitation history."""

    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):

        invitations = (
            OwnerMatchInvitation.objects
            .select_related(
                "owner",
                "invited_player",
            )
            .order_by("-created_at")
        )

        serializer = OwnerMatchInvitationSerializer(
            invitations,
            many=True,
        )

        return Response(
            {
                "total_invitations": invitations.count(),
                "invitations": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

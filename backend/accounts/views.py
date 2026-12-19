
from django.contrib.auth import authenticate, get_user_model

from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    RegistrationSerializer,
    LoginSerializer,
    UserProfileSerializer,
    AdminPlayerSerializer,
)


User = get_user_model()


class RegisterView(APIView):
    """Create a new Dare2Mate account."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.save()
        token, _ = Token.objects.get_or_create(user=user)

        return Response(
            {
                "message": "Registration successful.",
                "token": token.key,
                "user": UserProfileSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """Authenticate a user and return an authentication token."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        username = serializer.validated_data["username"]
        password = serializer.validated_data["password"]

        user = authenticate(
            request=request,
            username=username,
            password=password,
        )

        if user is None:
            return Response(
                {"detail": "Invalid username or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        token, _ = Token.objects.get_or_create(user=user)

        return Response(
            {
                "message": "Login successful.",
                "token": token.key,
                "user": UserProfileSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """Delete the current user's authentication token."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if hasattr(request.auth, "delete"):
            request.auth.delete()

        return Response(
            {"message": "Logout successful."},
            status=status.HTTP_200_OK,
        )


class ProfileView(APIView):
    """Retrieve or update the authenticated user's profile."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserProfileSerializer(request.user)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

    def patch(self, request):
        serializer = UserProfileSerializer(
            request.user,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


class AdminPlayerListView(APIView):
    """
    Return registered non-staff players for the Admin Dashboard.
    Only authenticated staff users can access this endpoint.
    """

    permission_classes = [IsAdminUser]

    def get(self, request):
        players = User.objects.filter(
            is_staff=False,
            is_superuser=False,
        ).order_by("-date_joined", "username")

        serializer = AdminPlayerSerializer(
            players,
            many=True,
        )

        return Response(
            {
                "total_players": players.count(),
                "players": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    
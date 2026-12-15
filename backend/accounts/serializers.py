
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import serializers


User = get_user_model()


class RegistrationSerializer(serializers.ModelSerializer):
    """
    Register a user with username and password only.
    Email and phone number are not required.
    """

    password = serializers.CharField(
        write_only=True,
        min_length=8,
        style={"input_type": "password"},
    )

    class Meta:
        model = User
        fields = ("username", "password", "display_name")

    def validate_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)

        return value

    def create(self, validated_data):
        password = validated_data.pop("password")

        user = User.objects.create_user(
            password=password,
            **validated_data,
        )

        return user


class LoginSerializer(serializers.Serializer):
    """Accept username and password for login."""

    username = serializers.CharField()
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={"input_type": "password"},
    )


class UserProfileSerializer(serializers.ModelSerializer):
    """Expose safe profile and account-role information."""

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "display_name",
            "is_staff",
            "is_superuser",
            "current_win_streak",
            "best_win_streak",
            "owner_challenge_unlocked",
            "owner_challenge_completed",
            "date_joined",
        )

        read_only_fields = (
            "id",
            "username",
            "is_staff",
            "is_superuser",
            "current_win_streak",
            "best_win_streak",
            "owner_challenge_unlocked",
            "owner_challenge_completed",
            "date_joined",
        )


class AdminPlayerSerializer(serializers.ModelSerializer):
    """
    Read-only player information for the Admin Dashboard.
    Never expose passwords, tokens, or authentication secrets.
    """

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "display_name",
            "date_joined",
            "is_active",
            "current_win_streak",
            "best_win_streak",
            "owner_challenge_unlocked",
            "owner_challenge_completed",
        )

        read_only_fields = fields

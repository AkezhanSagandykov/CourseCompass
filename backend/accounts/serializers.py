from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .validators import is_kbtu_email

User = get_user_model()


def kbtu_email_error(action):
    return f"Use your @{settings.ALLOWED_EMAIL_DOMAIN} email to {action}."


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)

    def validate_email(self, value):
        email = value.lower().strip()
        if not is_kbtu_email(email):
            raise serializers.ValidationError(kbtu_email_error("sign up"))
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        return User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            is_active=False,  # becomes active after email verification
        )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate_email(self, value):
        email = value.lower().strip()
        if not is_kbtu_email(email):
            raise serializers.ValidationError(kbtu_email_error("log in"))
        return email


class ResendSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        email = value.lower().strip()
        if not is_kbtu_email(email):
            raise serializers.ValidationError(kbtu_email_error("confirm an account"))
        return email


class UserSerializer(serializers.ModelSerializer):
    # {"id", "full_name"} when a moderator linked this account to a professor, so they can reply to reviews
    professor = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "is_staff", "professor"]

    def get_professor(self, user):
        profile = getattr(user, "professor_profile", None)
        return {"id": profile.id, "full_name": profile.full_name} if profile else None

from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import permissions, status
from rest_framework.authtoken.models import Token
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import LoginSerializer, RegisterSerializer, ResendSerializer, UserSerializer
from .verification import EmailNotSent, read_token, send_verification_email, sent_recently

User = get_user_model()

# The frontend shows a "Send the link again" button when it gets this code
NOT_CONFIRMED = "email_not_confirmed"


def email_failed():
    return Response(
        {"detail": "We could not send the confirmation email right now. Try again in a few minutes."},
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


class RegisterView(APIView):
    """POST /api/auth/register/ — sign up with a KBTU email; sends a verification link."""

    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        if email and User.objects.filter(email=email, is_active=False).exists():
            return Response(
                {
                    "detail": "This email is already signed up but not confirmed. We can send the link again.",
                    "code": NOT_CONFIRMED,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            # If the email cannot be sent, the account is not kept, so the student can simply sign up again
            with transaction.atomic():
                send_verification_email(serializer.save())
        except EmailNotSent:
            return email_failed()
        return Response(
            {"detail": "Check your KBTU email and open the link to activate your account."},
            status=status.HTTP_201_CREATED,
        )


class VerifyEmailView(APIView):
    """GET /api/auth/verify/?token=... — activates the account."""

    def get(self, request):
        user_id = read_token(request.query_params.get("token", ""))
        if user_id is None:
            return Response(
                {"detail": "This link is invalid or has expired. Log in with your email to get a new one."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = User.objects.filter(pk=user_id).first()
        if user is None:
            return Response({"detail": "Account not found."}, status=status.HTTP_404_NOT_FOUND)
        if not user.is_active:
            user.is_active = True
            user.save(update_fields=["is_active"])
        return Response({"detail": "Email confirmed. You can log in now."})


class LoginView(APIView):
    """POST /api/auth/login/ — returns an API token for the React app."""

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].lower()
        user = User.objects.filter(email=email).first()

        if user is None or not user.check_password(serializer.validated_data["password"]):
            return Response({"detail": "Wrong email or password."}, status=status.HTTP_400_BAD_REQUEST)
        if not user.is_active:
            return Response(
                {"detail": "Confirm your email first: open the link we sent to your KBTU inbox.", "code": NOT_CONFIRMED},
                status=status.HTTP_403_FORBIDDEN,
            )

        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "user": UserSerializer(user).data})


class ResendVerificationView(APIView):
    """
    POST /api/auth/resend-verification/ {"email"} — a new confirmation link for an unconfirmed account.
    The answer is the same whether or not such an account exists.
    """

    def post(self, request):
        serializer = ResendSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email=serializer.validated_data["email"], is_active=False).first()
        if user:
            if sent_recently(user):
                return Response(
                    {"detail": "We sent a link less than a minute ago. Check your inbox and the Junk folder."},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            try:
                send_verification_email(user)
            except EmailNotSent:
                return email_failed()
        return Response(
            {"detail": "If this email has an unconfirmed account, we sent a new link. Check your inbox and the Junk folder."}
        )


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

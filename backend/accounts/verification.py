"""Email verification with signed tokens: no extra database table is needed."""
import logging
import smtplib

from django.conf import settings
from django.core import signing
from django.core.cache import cache
from django.core.mail import send_mail

logger = logging.getLogger(__name__)

SALT = "coursecompass-email-verification"


def make_token(user):
    return signing.dumps({"user_id": user.pk}, salt=SALT)


def read_token(token):
    """Returns the user id, or None if the token is invalid or expired."""
    try:
        data = signing.loads(token, salt=SALT, max_age=settings.EMAIL_VERIFICATION_MAX_AGE)
    except signing.BadSignature:  # also covers SignatureExpired
        return None
    return data.get("user_id")


class EmailNotSent(Exception):
    """The mail server refused the email or did not answer in time (EMAIL_TIMEOUT)."""


def send_verification_email(user):
    link = f"{settings.FRONTEND_URL}/verify?token={make_token(user)}"
    try:
        send_mail(
            subject="Confirm your CourseCompass account",
            message=(
                "Hi!\n\nOpen this link to confirm your KBTU email and start rating courses:\n"
                f"{link}\n\nThe link works for 48 hours. If you did not sign up, ignore this email."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
        )
    except (smtplib.SMTPException, OSError) as error:  # OSError covers timeouts and refused connections
        logger.exception("Could not send the verification email to %s", user.email)
        raise EmailNotSent from error
    cache.set(cooldown_key(user), True, settings.VERIFICATION_RESEND_COOLDOWN)


def cooldown_key(user):
    return f"verification-email-sent:{user.pk}"


def sent_recently(user):
    """True for a minute after a link was sent, so nobody can flood an inbox with links."""
    return bool(cache.get(cooldown_key(user)))

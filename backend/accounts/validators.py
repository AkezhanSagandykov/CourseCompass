"""Only KBTU addresses (name@kbtu.kz) can have an account on CourseCompass."""
from django.conf import settings
from django.core.exceptions import ValidationError


def allowed_domain():
    return settings.ALLOWED_EMAIL_DOMAIN


def is_kbtu_email(email):
    """True only for an exact @kbtu.kz address: subdomains and look-alikes such as kbtu.kz.com are refused."""
    if not email or email.count("@") != 1:
        return False
    domain = email.strip().rsplit("@", 1)[1].lower()
    return domain == allowed_domain()


def validate_kbtu_email(value):
    if not is_kbtu_email(value):
        raise ValidationError(
            "Only @%(domain)s emails can be used on CourseCompass.",
            code="not_kbtu_email",
            params={"domain": allowed_domain()},
        )

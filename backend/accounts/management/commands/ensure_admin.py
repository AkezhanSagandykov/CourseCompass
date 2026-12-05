"""Creates the site's first administrator from ADMIN_EMAIL and ADMIN_PASSWORD (Render has no shell on the free plan).

Runs on every deploy (build.sh). It only creates the account when it does not exist yet: changing ADMIN_PASSWORD
later does not change the password of an existing account, use the admin site for that.
"""
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

User = get_user_model()


class Command(BaseCommand):
    help = "Create the administrator from ADMIN_EMAIL and ADMIN_PASSWORD if that account does not exist yet."

    def handle(self, *args, **options):
        email = os.getenv("ADMIN_EMAIL", "").strip().lower()
        password = os.getenv("ADMIN_PASSWORD", "")
        if not email or not password:
            self.stdout.write("ADMIN_EMAIL or ADMIN_PASSWORD is not set: no administrator created.")
            return
        if User.objects.filter(email=email).exists():
            self.stdout.write(f"Administrator {email} already exists.")
            return
        try:
            validate_password(password)
            User.objects.create_superuser(email=email, password=password)
        except (ValidationError, ValueError) as error:
            messages = error.messages if isinstance(error, ValidationError) else [str(error)]
            raise CommandError(f"Cannot create the administrator: {' '.join(messages)}")
        self.stdout.write(self.style.SUCCESS(f"Administrator {email} created."))

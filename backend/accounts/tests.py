import smtplib
import os
from io import StringIO
from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.test import TestCase
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APITestCase

from .models import User
from .validators import is_kbtu_email
from .verification import make_token


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class RegistrationTests(APITestCase):
    def test_only_kbtu_emails_can_sign_up(self):
        response = self.client.post("/api/auth/register/", {"email": "someone@gmail.com", "password": "Str0ng-pass-123"})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.exists())

    def test_sign_up_sends_verification_link_and_account_is_inactive(self):
        response = self.client.post("/api/auth/register/", {"email": "a_student@kbtu.kz", "password": "Str0ng-pass-123"})
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email="a_student@kbtu.kz")
        self.assertFalse(user.is_active)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/verify?token=", mail.outbox[0].body)

    def test_login_is_blocked_until_email_is_verified(self):
        User.objects.create_user(email="a_student@kbtu.kz", password="Str0ng-pass-123", is_active=False)
        response = self.client.post("/api/auth/login/", {"email": "a_student@kbtu.kz", "password": "Str0ng-pass-123"})
        self.assertEqual(response.status_code, 403)

    def test_verification_activates_account_and_login_returns_token(self):
        user = User.objects.create_user(email="a_student@kbtu.kz", password="Str0ng-pass-123", is_active=False)
        response = self.client.get("/api/auth/verify/", {"token": make_token(user)})
        self.assertEqual(response.status_code, 200)

        response = self.client.post("/api/auth/login/", {"email": "a_student@kbtu.kz", "password": "Str0ng-pass-123"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("token", response.data)

    def test_broken_verification_token_is_rejected(self):
        response = self.client.get("/api/auth/verify/", {"token": "not-a-real-token"})
        self.assertEqual(response.status_code, 400)

    def test_look_alike_domains_cannot_sign_up(self):
        for email in ["a@notkbtu.kz", "a@kbtu.kz.com", "a@mail.kbtu.kz", "a@kbtu.com"]:
            response = self.client.post("/api/auth/register/", {"email": email, "password": "Str0ng-pass-123"})
            self.assertEqual(response.status_code, 400, email)
        self.assertFalse(User.objects.exists())


class KbtuOnlyLoginTests(APITestCase):
    def test_non_kbtu_email_cannot_log_in(self):
        response = self.client.post("/api/auth/login/", {"email": "someone@gmail.com", "password": "Str0ng-pass-123"})
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("token", response.data)
        self.assertIn("kbtu.kz", str(response.data["email"]))

    def test_old_non_kbtu_account_cannot_log_in(self):
        # An account saved before the rule existed, bypassing the manager
        user = User(email="old_admin@gmail.com", is_active=True)
        user.set_password("Str0ng-pass-123")
        user.save()
        response = self.client.post("/api/auth/login/", {"email": "old_admin@gmail.com", "password": "Str0ng-pass-123"})
        self.assertEqual(response.status_code, 400)

    def test_email_is_case_insensitive(self):
        User.objects.create_user(email="a_student@kbtu.kz", password="Str0ng-pass-123", is_active=True)
        response = self.client.post("/api/auth/login/", {"email": "A_Student@KBTU.kz", "password": "Str0ng-pass-123"})
        self.assertEqual(response.status_code, 200)

    def test_manager_refuses_non_kbtu_accounts_and_superusers(self):
        with self.assertRaises(ValidationError):
            User.objects.create_user(email="someone@gmail.com", password="Str0ng-pass-123")
        with self.assertRaises(ValidationError):
            User.objects.create_superuser(email="admin@gmail.com", password="Str0ng-pass-123")
        self.assertFalse(User.objects.exists())

    def test_model_validation_refuses_non_kbtu_email(self):
        user = User(email="someone@gmail.com")
        user.set_password("Str0ng-pass-123")
        with self.assertRaises(ValidationError):
            user.full_clean()


class IsKbtuEmailTests(SimpleTestCase):
    def test_exact_domain_only(self):
        self.assertTrue(is_kbtu_email("name_surname@kbtu.kz"))
        self.assertTrue(is_kbtu_email("Name@KBTU.KZ"))
        for email in ["", "kbtu.kz", "a@b@kbtu.kz", "a@kbtu.kz.com", "a@mail.kbtu.kz", "a@notkbtu.kz"]:
            self.assertFalse(is_kbtu_email(email), email)



@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class ResendAndMailFailureTests(APITestCase):
    def setUp(self):
        cache.clear()

    def register(self, email="a_student@kbtu.kz"):
        return self.client.post("/api/auth/register/", {"email": email, "password": "Str0ng-pass-123"})

    def resend(self, email="a_student@kbtu.kz"):
        return self.client.post("/api/auth/resend-verification/", {"email": email})

    def test_if_the_email_cannot_be_sent_no_account_is_left_behind(self):
        for error in [smtplib.SMTPAuthenticationError(535, b"bad login"), TimeoutError("no answer")]:
            with mock.patch("accounts.verification.send_mail", side_effect=error):
                response = self.register()
            self.assertEqual(response.status_code, 503)
            self.assertIn("could not send", response.data["detail"])
            self.assertFalse(User.objects.exists())
        # The mail server works again: signing up again simply works
        self.assertEqual(self.register().status_code, 201)

    def test_signing_up_twice_offers_a_new_link(self):
        self.register()
        response = self.register()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "email_not_confirmed")

    def test_login_before_confirming_says_so_with_a_code(self):
        self.register()
        response = self.client.post("/api/auth/login/", {"email": "a_student@kbtu.kz", "password": "Str0ng-pass-123"})
        self.assertEqual((response.status_code, response.data["code"]), (403, "email_not_confirmed"))

    def test_new_link_is_sent_and_it_works(self):
        self.register()
        cache.clear()  # the minute after sign-up has passed
        response = self.resend()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 2)
        token = mail.outbox[1].body.split("token=")[1].split()[0]
        self.assertEqual(self.client.get(f"/api/auth/verify/?token={token}").status_code, 200)
        self.assertTrue(User.objects.get().is_active)

    def test_only_once_a_minute(self):
        self.register()
        self.assertEqual(self.resend().status_code, 429)  # sign-up just sent one
        cache.clear()
        self.assertEqual(self.resend().status_code, 200)
        self.assertEqual(self.resend().status_code, 429)
        self.assertEqual(len(mail.outbox), 2)

    def test_same_answer_for_unknown_and_confirmed_emails_and_nothing_is_sent(self):
        User.objects.create_user(email="done@kbtu.kz", password="Str0ng-pass-123", is_active=True)
        unknown, confirmed = self.resend("nobody@kbtu.kz"), self.resend("done@kbtu.kz")
        self.assertEqual((unknown.status_code, confirmed.status_code), (200, 200))
        self.assertEqual(unknown.data, confirmed.data)
        self.assertEqual(len(mail.outbox), 0)

    def test_resend_needs_a_kbtu_email(self):
        self.assertEqual(self.resend("someone@gmail.com").status_code, 400)

    def test_resend_reports_a_mail_failure(self):
        User.objects.create_user(email="a_student@kbtu.kz", password="Str0ng-pass-123", is_active=False)
        with mock.patch("accounts.verification.send_mail", side_effect=ConnectionRefusedError()):
            self.assertEqual(self.resend().status_code, 503)
        self.assertEqual(self.resend().status_code, 200)  # a failed send does not start the one-minute wait



class EnsureAdminTests(TestCase):
    def run_command(self, **env):
        with mock.patch.dict(os.environ, env, clear=False):
            out = StringIO()
            call_command("ensure_admin", stdout=out)
            return out.getvalue()

    def test_creates_the_administrator_once(self):
        output = self.run_command(ADMIN_EMAIL="Boss@KBTU.kz", ADMIN_PASSWORD="Long-admin-pass-2026")
        self.assertIn("created", output)
        admin = User.objects.get(email="boss@kbtu.kz")
        self.assertTrue(admin.is_superuser and admin.is_staff and admin.is_active)
        self.assertNotIn("Long-admin-pass-2026", output)
        # The next deploy leaves the account and its password alone
        self.assertIn("already exists", self.run_command(ADMIN_EMAIL="boss@kbtu.kz", ADMIN_PASSWORD="Other-pass-2026-x"))
        self.assertTrue(User.objects.get(email="boss@kbtu.kz").check_password("Long-admin-pass-2026"))

    def test_does_nothing_without_the_variables(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            out = StringIO()
            call_command("ensure_admin", stdout=out)
        self.assertIn("not set", out.getvalue())
        self.assertFalse(User.objects.exists())

    def test_refuses_weak_passwords_and_other_domains(self):
        with self.assertRaises(CommandError):
            self.run_command(ADMIN_EMAIL="boss@kbtu.kz", ADMIN_PASSWORD="12345678")
        with self.assertRaises(CommandError):
            self.run_command(ADMIN_EMAIL="boss@gmail.com", ADMIN_PASSWORD="Long-admin-pass-2026")
        self.assertFalse(User.objects.exists())

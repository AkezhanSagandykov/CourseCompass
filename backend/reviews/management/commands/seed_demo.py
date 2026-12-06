"""Fills the database with the real KBTU schools and teaching staff, the course list and demo accounts.

Demo accounts (moderator@kbtu.kz, student1..5@kbtu.kz) have passwords written in the README, so they are
made only with DEBUG=True. On the public site (DEBUG=False) they are never created, and any left over are
switched off.

Professors come from reviews/data/kbtu_teaching_staff.json (copied from https://kbtu.edu.kz/ru/shkoly, names
in English from the English pages of the same site; professors saved under the Russian name are renamed),
courses from reviews/data/kbtu_courses.json (KBTU curricula 2025-2026 and the SITE elective catalog 2026-2027).
The command creates no reviews: ratings of real people must come from real students.
It also removes the fictional professors (and their sample reviews) that earlier versions created.
Safe to run again. Run: python manage.py seed_demo
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from reviews.models import Course, Professor
from reviews.schools import load_courses, load_schools

User = get_user_model()

# Course codes that earlier versions made up; KBTU uses other codes for these subjects.
# They are removed unless somebody already reviewed them.
OLD_MADE_UP_COURSES = ["MGMT2101", "FIN2201", "MKT2301", "MATH1101", "MATH2201", "STAT2301"]

# Earlier versions of this command made up 128 names from these lists. They are deleted on every run.
OLD_FICTIONAL_FIRST_MALE = ["Daniyar", "Nurlan", "Yerlan", "Timur", "Arman", "Bauyrzhan", "Sanzhar", "Ruslan"]
OLD_FICTIONAL_FIRST_FEMALE = ["Aigerim", "Madina", "Zhanna", "Dana", "Saule", "Aruzhan", "Kamila", "Assel"]
OLD_FICTIONAL_SURNAMES = ["Akhmetov", "Bekov", "Zhumabayev", "Sarsenov", "Omarov", "Nurpeisov", "Kassymov", "Tulegenov"]


def old_fictional_names():
    names = [f"{first} {last}" for first in OLD_FICTIONAL_FIRST_MALE for last in OLD_FICTIONAL_SURNAMES]
    names += [f"{first} {last}a" for first in OLD_FICTIONAL_FIRST_FEMALE for last in OLD_FICTIONAL_SURNAMES]
    return names


DEMO_EMAILS = ["moderator@kbtu.kz"] + [f"student{number}@kbtu.kz" for number in range(1, 6)]


class Command(BaseCommand):
    help = "Load the real KBTU schools and teaching staff, the course list and (with DEBUG=True) demo accounts."

    def add_arguments(self, parser):
        parser.add_argument("--no-demo-accounts", action="store_true", help="Do not create the demo accounts.")

    @transaction.atomic
    def handle(self, *args, **options):
        # Deleting a professor also deletes the sample reviews written about them (ON DELETE CASCADE)
        fictional = Professor.objects.filter(full_name__in=old_fictional_names())
        removed = fictional.count()
        fictional.delete()

        added = moved = renamed = 0
        for school in load_schools():
            for person in school["professors"]:
                # Earlier versions saved the Russian name; renaming keeps the reviews and the linked account
                professor = (
                    Professor.objects.filter(full_name=person["name"]).first()
                    or Professor.objects.filter(full_name=person["name_ru"]).first()
                )
                if professor is None:
                    Professor.objects.create(full_name=person["name"], faculty=school["code"])
                    added += 1
                    continue
                changed = []
                if professor.full_name != person["name"]:
                    professor.full_name = person["name"]
                    changed.append("full_name")
                    renamed += 1
                if professor.faculty != school["code"]:
                    professor.faculty = school["code"]
                    changed.append("faculty")
                    moved += 1
                if changed:
                    professor.save(update_fields=changed)

        courses_added = 0
        for course in load_courses():
            _, created = Course.objects.update_or_create(
                code=course["code"], defaults={"title": course["title"], "schools": course["schools"]}
            )
            courses_added += created
        made_up = Course.objects.filter(code__in=OLD_MADE_UP_COURSES)
        kept_made_up = list(made_up.filter(reviews__isnull=False).distinct().values_list("code", flat=True))
        made_up.exclude(code__in=kept_made_up).delete()

        make_demo_accounts = settings.DEBUG and not options["no_demo_accounts"]
        if make_demo_accounts:
            self.create_demo_accounts()
        elif not settings.DEBUG:
            # Their passwords are public: on the live site they must not work
            switched_off = User.objects.filter(email__in=DEMO_EMAILS, is_active=True).update(is_active=False)
            if switched_off:
                self.stdout.write(self.style.WARNING(f"Switched off {switched_off} demo account(s) on the public site."))

        schools = load_schools()
        self.stdout.write(self.style.SUCCESS(
            f"Data ready: {len(schools)} schools, {Professor.objects.count()} professors "
            f"({added} added, {renamed} renamed to English, {moved} moved to another school), {Course.objects.count()} courses "
            f"({courses_added} added)."
        ))
        if kept_made_up:
            self.stdout.write(self.style.WARNING(
                f"Kept old made-up courses that already have reviews: {', '.join(kept_made_up)}. "
                "Move their reviews to the right course in the admin, then run seed_demo again."
            ))
        if removed:
            self.stdout.write(f"Removed {removed} fictional professors from the old demo data, with their sample reviews.")
        if make_demo_accounts:
            self.stdout.write("Admin / moderator: moderator@kbtu.kz / moderator-demo-2026")
            self.stdout.write("Students: student1@kbtu.kz ... student5@kbtu.kz / student-demo-2026")
        else:
            self.stdout.write("No demo accounts. Create the admin with: python manage.py ensure_admin")

    def create_demo_accounts(self):
        moderator, created = User.objects.get_or_create(
            email="moderator@kbtu.kz", defaults={"is_staff": True, "is_superuser": True, "is_active": True}
        )
        if created:
            moderator.set_password("moderator-demo-2026")
            moderator.save()

        for number in range(1, 6):
            student, created = User.objects.get_or_create(email=f"student{number}@kbtu.kz", defaults={"is_active": True})
            if created:
                student.set_password("student-demo-2026")
                student.save()

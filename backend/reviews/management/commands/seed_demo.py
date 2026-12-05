"""Fills the database with the real KBTU schools and teaching staff, the course list and demo accounts.

Professors come from reviews/data/kbtu_teaching_staff.json (copied from https://kbtu.edu.kz/ru/shkoly).
The command creates no reviews: ratings of real people must come from real students.
It also removes the fictional professors (and their sample reviews) that earlier versions created.
Safe to run again. Run: python manage.py seed_demo
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from reviews.models import Course, Professor
from reviews.schools import load_schools

User = get_user_model()

COURSES = [
    ("INFT3108", "IT Project Management"),
    ("INFT3107", "Fundamentals of Information Systems"),
    ("INFT4245", "Application Development in Go"),
    ("CSCI2208", "Software Engineering"),
    ("CSCI2105", "Data Structures and Algorithms"),
    ("MGMT2101", "Principles of Management"),
    ("FIN2201", "Corporate Finance"),
    ("MKT2301", "Marketing"),
    ("MATH1101", "Calculus I"),
    ("MATH2201", "Linear Algebra"),
    ("STAT2301", "Probability and Statistics"),
]

# Earlier versions of this command made up 128 names from these lists. They are deleted on every run.
OLD_FICTIONAL_FIRST_MALE = ["Daniyar", "Nurlan", "Yerlan", "Timur", "Arman", "Bauyrzhan", "Sanzhar", "Ruslan"]
OLD_FICTIONAL_FIRST_FEMALE = ["Aigerim", "Madina", "Zhanna", "Dana", "Saule", "Aruzhan", "Kamila", "Assel"]
OLD_FICTIONAL_SURNAMES = ["Akhmetov", "Bekov", "Zhumabayev", "Sarsenov", "Omarov", "Nurpeisov", "Kassymov", "Tulegenov"]


def old_fictional_names():
    names = [f"{first} {last}" for first in OLD_FICTIONAL_FIRST_MALE for last in OLD_FICTIONAL_SURNAMES]
    names += [f"{first} {last}a" for first in OLD_FICTIONAL_FIRST_FEMALE for last in OLD_FICTIONAL_SURNAMES]
    return names


class Command(BaseCommand):
    help = "Load the real KBTU schools and teaching staff, the course list and demo accounts."

    @transaction.atomic
    def handle(self, *args, **options):
        # Deleting a professor also deletes the sample reviews written about them (ON DELETE CASCADE)
        fictional = Professor.objects.filter(full_name__in=old_fictional_names())
        removed = fictional.count()
        fictional.delete()

        added = moved = 0
        for school in load_schools():
            for full_name in school["professors"]:
                professor, created = Professor.objects.get_or_create(
                    full_name=full_name, defaults={"faculty": school["code"]}
                )
                if created:
                    added += 1
                elif professor.faculty != school["code"]:
                    professor.faculty = school["code"]
                    professor.save(update_fields=["faculty"])
                    moved += 1

        for code, title in COURSES:
            Course.objects.get_or_create(code=code, defaults={"title": title})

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

        schools = load_schools()
        self.stdout.write(self.style.SUCCESS(
            f"Data ready: {len(schools)} schools, {Professor.objects.count()} professors "
            f"({added} added, {moved} moved to another school), {Course.objects.count()} courses."
        ))
        if removed:
            self.stdout.write(f"Removed {removed} fictional professors from the old demo data, with their sample reviews.")
        self.stdout.write("Admin / moderator: moderator@kbtu.kz / moderator-demo-2026")
        self.stdout.write("Students: student1@kbtu.kz ... student5@kbtu.kz / student-demo-2026")

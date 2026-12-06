"""Four tables from the team README: users (accounts app), professors, courses, reviews."""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from .criteria import CRITERIA, CRITERIA_FIELDS


def score_field(label, help_text):
    # NULL only for reviews written before the five criteria existed; the API requires them for new reviews
    return models.PositiveSmallIntegerField(
        label, null=True, blank=True, help_text=help_text, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )


class Professor(models.Model):
    full_name = models.CharField(max_length=200)
    faculty = models.CharField(max_length=100, help_text='Faculty code, for example "SITE"')
    # Set by a moderator after checking the person: this account can then reply to reviews about the professor
    account = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="professor_profile",
        help_text="The professor's own KBTU account. Set it only after checking who they are.",
    )

    class Meta:
        ordering = ["full_name"]

    def __str__(self):
        return self.full_name


class Course(models.Model):
    code = models.CharField(max_length=20, unique=True)
    title = models.CharField(max_length=200)
    # School codes ("SITE", "BS", ...) whose students take the course; filled from data/kbtu_courses.json
    schools = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} {self.title}"


class Review(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    professor = models.ForeignKey(Professor, on_delete=models.CASCADE, related_name="reviews")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(
        "overall rating", validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    clarity = score_field(*CRITERIA[0][1:])
    workload = score_field(*CRITERIA[1][1:])
    difficulty = score_field(*CRITERIA[2][1:])
    grading_fairness = score_field(*CRITERIA[3][1:])
    usefulness = score_field(*CRITERIA[4][1:])
    # "Fall 2026": when the student took the course. Empty only for reviews written before semesters existed
    semester = models.CharField(max_length=11, blank=True, default="")
    comment = models.TextField(max_length=500, blank=True)
    # Every review starts as pending and appears on the site only after an admin approves it
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    # Words the banned-word filter found in the comment; such a review always waits for a moderator
    flagged_words = models.CharField(max_length=200, blank=True)
    # True when reports took the review off the site; a moderator then keeps or removes it
    hidden_by_reports = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # One review per student for a professor and course in each semester (a retake can be rated again)
            models.UniqueConstraint(
                fields=["user", "professor", "course", "semester"], name="one_review_per_course_and_semester"
            ),
            models.CheckConstraint(condition=Q(rating__gte=1, rating__lte=5), name="review_rating_between_1_and_5"),
            *[
                models.CheckConstraint(
                    condition=Q(**{f"{field}__isnull": True}) | Q(**{f"{field}__gte": 1, f"{field}__lte": 5}),
                    name=f"review_{field}_between_1_and_5",
                )
                for field in CRITERIA_FIELDS
            ],
        ]

    def __str__(self):
        return f"{self.rating}/5 for {self.professor} ({self.course.code}, {self.status})"


class Report(models.Model):
    """A student flags a published review; moderators see open reports in the admin (Reports)."""

    class Reason(models.TextChoices):
        OFFENSIVE = "offensive", "Offensive or rude language"
        PERSONAL = "personal", "Personal attack, not about the teaching"
        FALSE = "false", "False or misleading"
        SPAM = "spam", "Spam or off-topic"
        OTHER = "other", "Other"

    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="reports")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reports")
    reason = models.CharField(max_length=20, choices=Reason.choices)
    comment = models.TextField(max_length=300, blank=True)
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["review", "user"], name="one_report_per_user_and_review"),
        ]

    def __str__(self):
        return f"Report on review #{self.review_id}: {self.get_reason_display()}"


class ReviewReply(models.Model):
    """The professor's one public answer to a review about them (feature "Instructor reply")."""

    review = models.OneToOneField(Review, on_delete=models.CASCADE, related_name="reply")
    text = models.TextField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "review replies"

    def __str__(self):
        return f"Reply to review #{self.review_id}"


class ReviewVote(models.Model):
    """A student marks a review as helpful (feature "Helpful votes"); one vote per student per review."""

    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="review_votes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["review", "user"], name="one_helpful_vote_per_user_and_review")]

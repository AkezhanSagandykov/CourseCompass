from django.db.models import Avg, Count
from rest_framework import serializers

from .criteria import CRITERIA_FIELDS
from .models import Course, Professor, Report, Review, ReviewReply
from .semesters import recent_semesters
from .schools import school_name


def rounded(value):
    return round(value, 1) if value is not None else None


def criteria_averages(reviews):
    """Average of each criterion over approved reviews; None for a criterion nobody rated yet."""
    approved = reviews.filter(status=Review.Status.APPROVED)
    averages = approved.aggregate(**{field: Avg(field) for field in CRITERIA_FIELDS})
    return {field: rounded(value) for field, value in averages.items()}


def rating_distribution(reviews):
    """How many approved reviews gave 1, 2, 3, 4 and 5."""
    counts = {str(stars): 0 for stars in range(1, 6)}
    for rating in reviews.filter(status=Review.Status.APPROVED).values_list("rating", flat=True):
        counts[str(rating)] += 1
    return counts


class ProfessorSerializer(serializers.ModelSerializer):
    """List item: average rating and count use approved reviews only."""

    average_rating = serializers.SerializerMethodField()
    review_count = serializers.IntegerField(read_only=True)
    faculty_name = serializers.SerializerMethodField()

    class Meta:
        model = Professor
        fields = ["id", "full_name", "faculty", "faculty_name", "average_rating", "review_count"]

    def get_average_rating(self, obj):
        return rounded(getattr(obj, "average_rating", None))

    def get_faculty_name(self, obj):
        return school_name(obj.faculty)


class ProfessorDetailSerializer(ProfessorSerializer):
    """One professor: adds how many approved reviews gave 1, 2, 3, 4 and 5."""

    rating_distribution = serializers.SerializerMethodField()
    criteria_averages = serializers.SerializerMethodField()

    class Meta(ProfessorSerializer.Meta):
        fields = ProfessorSerializer.Meta.fields + ["rating_distribution", "criteria_averages"]

    def get_rating_distribution(self, obj):
        return rating_distribution(obj.reviews)

    def get_criteria_averages(self, obj):
        return criteria_averages(obj.reviews)


class CourseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Course
        fields = ["id", "code", "title"]


class CourseListSerializer(serializers.ModelSerializer):
    """List item: average rating and count use approved reviews only."""

    average_rating = serializers.SerializerMethodField()
    review_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Course
        fields = ["id", "code", "title", "schools", "average_rating", "review_count"]

    def get_average_rating(self, obj):
        return rounded(getattr(obj, "average_rating", None))


class CourseDetailSerializer(CourseListSerializer):
    """One course: rating distribution and the professors students rated for this course."""

    rating_distribution = serializers.SerializerMethodField()
    criteria_averages = serializers.SerializerMethodField()
    professors = serializers.SerializerMethodField()

    school_names = serializers.SerializerMethodField()

    class Meta(CourseListSerializer.Meta):
        fields = CourseListSerializer.Meta.fields + [
            "school_names", "rating_distribution", "criteria_averages", "professors",
        ]

    def get_school_names(self, obj):
        return [school_name(code) for code in obj.schools]

    def get_rating_distribution(self, obj):
        return rating_distribution(obj.reviews)

    def get_criteria_averages(self, obj):
        return criteria_averages(obj.reviews)

    def get_professors(self, obj):
        rows = (
            obj.reviews.filter(status=Review.Status.APPROVED)
            .values("professor_id", "professor__full_name", "professor__faculty")
            .annotate(average_rating=Avg("rating"), review_count=Count("id"))
            .order_by("-review_count", "professor__full_name")
        )
        return [
            {
                "id": row["professor_id"],
                "full_name": row["professor__full_name"],
                "faculty": row["professor__faculty"],
                "average_rating": rounded(row["average_rating"]),
                "review_count": row["review_count"],
            }
            for row in rows
        ]


class ProfessorShortSerializer(serializers.ModelSerializer):
    class Meta:
        model = Professor
        fields = ["id", "full_name"]


class ReviewSerializer(serializers.ModelSerializer):
    """Public review: the author is never returned, reviews are anonymous."""

    course = CourseSerializer()
    professor = ProfessorShortSerializer()
    criteria = serializers.SerializerMethodField()
    reply = serializers.SerializerMethodField()
    helpful_count = serializers.SerializerMethodField()
    # Only about the person asking: never reveals who wrote a review to anyone else
    is_mine = serializers.SerializerMethodField()
    reported_by_me = serializers.SerializerMethodField()
    voted_helpful = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = [
            "id", "professor", "course", "semester", "rating", "criteria", "comment", "created_at",
            "reply", "helpful_count", "is_mine", "reported_by_me", "voted_helpful",
        ]

    def get_reply(self, obj):
        reply = getattr(obj, "reply", None)
        return {"text": reply.text, "created_at": reply.created_at} if reply else None

    def get_helpful_count(self, obj):
        count = getattr(obj, "helpful_count", None)
        return count if count is not None else obj.votes.count()

    def get_voted_helpful(self, obj):
        return bool(getattr(obj, "voted_helpful", False))

    def current_user(self):
        request = self.context.get("request")
        return request.user if request and request.user.is_authenticated else None

    def get_is_mine(self, obj):
        user = self.current_user()
        return bool(user and obj.user_id == user.id)

    def get_reported_by_me(self, obj):
        return bool(getattr(obj, "reported_by_me", False))

    def get_criteria(self, obj):
        """{"clarity": 4, ...}, or null for a review written before the five criteria existed."""
        values = {field: getattr(obj, field) for field in CRITERIA_FIELDS}
        return values if any(value is not None for value in values.values()) else None


class ReviewCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ["id", "professor", "course", "semester", "rating", *CRITERIA_FIELDS, "comment", "status"]
        read_only_fields = ["id", "status"]
        # The model allows NULL only for old reviews; every new review must rate all five criteria
        extra_kwargs = {
            **{field: {"required": True, "allow_null": False} for field in CRITERIA_FIELDS},
            "semester": {"required": True, "allow_blank": False},
        }
        validators = []  # the one-review rule is checked below with a clear message

    def validate_semester(self, value):
        if value not in recent_semesters():
            raise serializers.ValidationError("Choose a semester from the list, for example “Fall 2026”.")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        same = Review.objects.filter(
            user=user, professor=attrs["professor"], course=attrs["course"], semester=attrs["semester"]
        )
        if same.exists():
            raise serializers.ValidationError({"non_field_errors": [already_reviewed_message(attrs["semester"])]})
        return attrs


def already_reviewed_message(semester):
    return f"You have already reviewed this professor for this course in {semester}."


class ReportCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Report
        fields = ["reason", "comment"]


class ReplyCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewReply
        fields = ["text"]

    def validate_text(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Write a reply.")
        return value

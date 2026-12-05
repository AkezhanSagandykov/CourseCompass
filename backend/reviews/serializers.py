from django.db.models import Avg, Count
from rest_framework import serializers

from .models import Course, Professor, Review
from .schools import school_name


def rounded(value):
    return round(value, 1) if value is not None else None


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

    class Meta(ProfessorSerializer.Meta):
        fields = ProfessorSerializer.Meta.fields + ["rating_distribution"]

    def get_rating_distribution(self, obj):
        return rating_distribution(obj.reviews)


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
        fields = ["id", "code", "title", "average_rating", "review_count"]

    def get_average_rating(self, obj):
        return rounded(getattr(obj, "average_rating", None))


class CourseDetailSerializer(CourseListSerializer):
    """One course: rating distribution and the professors students rated for this course."""

    rating_distribution = serializers.SerializerMethodField()
    professors = serializers.SerializerMethodField()

    class Meta(CourseListSerializer.Meta):
        fields = CourseListSerializer.Meta.fields + ["rating_distribution", "professors"]

    def get_rating_distribution(self, obj):
        return rating_distribution(obj.reviews)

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

    class Meta:
        model = Review
        fields = ["id", "professor", "course", "rating", "comment", "created_at"]


class ReviewCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ["id", "professor", "course", "rating", "comment", "status"]
        read_only_fields = ["id", "status"]
        validators = []  # the one-review rule is checked below with a clear message

    def validate(self, attrs):
        user = self.context["request"].user
        if Review.objects.filter(user=user, professor=attrs["professor"], course=attrs["course"]).exists():
            raise serializers.ValidationError(
                {"non_field_errors": ["You have already reviewed this professor for this course."]}
            )
        return attrs

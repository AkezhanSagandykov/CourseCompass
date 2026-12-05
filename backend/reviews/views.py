from django.conf import settings
from django.db import IntegrityError
from django.db.models import Avg, Count, Exists, F, OuterRef, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from .models import Course, Professor, Report, Review
from .moderation import report_review, status_for_new_review
from .schools import school_name, school_order
from .serializers import (
    CourseDetailSerializer,
    CourseListSerializer,
    ProfessorDetailSerializer,
    ProfessorSerializer,
    ReportCreateSerializer,
    ReviewCreateSerializer,
    ReviewSerializer,
    already_reviewed_message,
)
from .semesters import recent_semesters

APPROVED = Q(reviews__status=Review.Status.APPROVED)
ORDERINGS = {
    "rating": F("average_rating").desc(nulls_last=True),
    "reviews": F("review_count").desc(),
    "name": F("full_name").asc(),
}
COURSE_ORDERINGS = {**ORDERINGS, "name": F("code").asc(), "code": F("code").asc()}


def with_scores(queryset, semester=""):
    """
    Average rating and number of reviews, counting approved reviews only.
    With a semester, only reviews from that semester count, and items without such reviews are left out.
    """
    approved = APPROVED & Q(reviews__semester=semester) if semester else APPROVED
    queryset = queryset.annotate(
        average_rating=Avg("reviews__rating", filter=approved),
        review_count=Count("reviews", filter=approved),
    )
    return queryset.filter(review_count__gt=0) if semester else queryset


def list_semester(view):
    """?semester= narrows the list only; a detail page and its reviews must open for any semester."""
    return view.request.query_params.get("semester", "").strip() if view.action == "list" else ""


def approved_reviews(reviews, request):
    """Approved reviews, newest first, optionally of one semester (?semester=Fall 2026)."""
    queryset = reviews.filter(status=Review.Status.APPROVED).select_related("course", "professor")
    if semester := request.query_params.get("semester", "").strip():
        queryset = queryset.filter(semester=semester)
    if request.user.is_authenticated:
        queryset = queryset.annotate(
            reported_by_me=Exists(Report.objects.filter(review=OuterRef("pk"), user=request.user))
        )
    return queryset


class ProfessorViewSet(viewsets.ReadOnlyModelViewSet):
    """
    GET /api/professors/?search=&faculty=&semester=&ordering=rating|reviews|name
    GET /api/professors/<id>/
    GET /api/professors/<id>/reviews/?semester=
    GET /api/professors/faculties/
    """

    def get_queryset(self):
        params = self.request.query_params
        queryset = with_scores(Professor.objects.all(), list_semester(self))
        if search := params.get("search", "").strip():
            queryset = queryset.filter(full_name__icontains=search)
        if faculty := params.get("faculty", "").strip():
            queryset = queryset.filter(faculty__iexact=faculty)
        return queryset.order_by(ORDERINGS.get(params.get("ordering"), ORDERINGS["name"]))

    def get_serializer_class(self):
        return ProfessorDetailSerializer if self.action == "retrieve" else ProfessorSerializer

    @action(detail=True)
    def reviews(self, request, pk=None):
        page = self.paginate_queryset(approved_reviews(self.get_object().reviews, request))
        return self.get_paginated_response(ReviewSerializer(page, many=True, context={"request": request}).data)

    @action(detail=False, pagination_class=None)
    def faculties(self, request):
        """Schools that have professors, in the order the KBTU site lists them: [{"code", "name"}]."""
        codes = Professor.objects.order_by().values_list("faculty", flat=True).distinct()
        codes = sorted(codes, key=lambda code: (school_order(code), code))
        return Response([{"code": code, "name": school_name(code)} for code in codes])


class CourseViewSet(viewsets.ReadOnlyModelViewSet):
    """
    GET /api/courses/?search=&semester=&ordering=code|rating|reviews — all courses (no pages: the review form needs the full list)
    GET /api/courses/<id>/ — one course: scores and the professors students rated for it
    GET /api/courses/<id>/reviews/ — approved reviews of the course, with the professor of each
    """

    pagination_class = None

    def get_queryset(self):
        params = self.request.query_params
        queryset = with_scores(Course.objects.all(), list_semester(self))
        if search := params.get("search", "").strip():
            queryset = queryset.filter(Q(code__icontains=search) | Q(title__icontains=search))
        return queryset.order_by(COURSE_ORDERINGS.get(params.get("ordering"), COURSE_ORDERINGS["code"]))

    def get_serializer_class(self):
        return CourseDetailSerializer if self.action == "retrieve" else CourseListSerializer

    @action(detail=True, pagination_class=PageNumberPagination)
    def reviews(self, request, pk=None):
        page = self.paginate_queryset(approved_reviews(self.get_object().reviews, request))
        return self.get_paginated_response(ReviewSerializer(page, many=True, context={"request": request}).data)


class ReviewCreateView(generics.CreateAPIView):
    """
    POST /api/reviews/ — waits for a moderator when REVIEWS_REQUIRE_APPROVAL is on or the word filter
    catches the comment; otherwise it is published at once.
    """

    serializer_class = ReviewCreateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        status_, flagged = status_for_new_review(serializer.validated_data.get("comment", ""))
        try:
            serializer.save(user=self.request.user, status=status_, flagged_words=", ".join(flagged)[:200])
        except IntegrityError:  # two identical requests at the same moment
            raise ValidationError(
                {"non_field_errors": [already_reviewed_message(serializer.validated_data["semester"])]}
            )

    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)
        review = Review.objects.get(pk=response.data["id"])
        if review.status == Review.Status.APPROVED:
            response.data["detail"] = "Thanks! Your review is published."
        elif review.flagged_words:
            response.data["detail"] = (
                "Thanks! Your comment has words the site does not allow, "
                "so it will appear only after a moderator checks it."
            )
        else:
            response.data["detail"] = "Thanks! Your review will appear after a moderator approves it."
        return response


class SemesterListView(generics.GenericAPIView):
    """GET /api/semesters/ — semesters a review can name, the current one first."""

    def get(self, request):
        return Response(recent_semesters())


class ReviewReportView(generics.CreateAPIView):
    """POST /api/reviews/<id>/report/ — flag a published review for the moderators ({"reason", "comment"})."""

    serializer_class = ReportCreateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def create(self, request, *args, **kwargs):
        review = get_object_or_404(Review, pk=kwargs["pk"], status=Review.Status.APPROVED)
        if review.user_id == request.user.id:
            raise ValidationError({"non_field_errors": ["You cannot report your own review."]})
        if review.reports.filter(user=request.user).exists():
            raise ValidationError({"non_field_errors": ["You have already reported this review."]})
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            report_review(review, request.user, **serializer.validated_data)
        except IntegrityError:  # two identical requests at the same moment
            raise ValidationError({"non_field_errors": ["You have already reported this review."]})
        return Response({"detail": "Thanks. A moderator will check this review."}, status=status.HTTP_201_CREATED)


class SiteInfoView(generics.GenericAPIView):
    """GET /api/site-info/ — moderation rules the frontend shows to students."""

    def get(self, request):
        return Response({
            "reviews_require_approval": settings.REVIEWS_REQUIRE_APPROVAL,
            "reports_to_hide": settings.REVIEW_REPORTS_TO_HIDE,
        })

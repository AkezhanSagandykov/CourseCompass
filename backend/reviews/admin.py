from django.contrib import admin
from django.db.models import Count, Q
from django.urls import reverse
from django.utils.html import format_html

from .models import Course, Professor, Report, Review, ReviewReply
from .moderation import keep_reviews, remove_reviews


@admin.register(Professor)
class ProfessorAdmin(admin.ModelAdmin):
    """To let a professor reply to reviews: open them here and choose their KBTU account in "Account"."""

    list_display = ["full_name", "faculty", "account"]
    list_filter = ["faculty"]
    search_fields = ["full_name", "account__email"]
    autocomplete_fields = ["account"]


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ["code", "title", "schools"]
    search_fields = ["code", "title"]


class OpenReportsFilter(admin.SimpleListFilter):
    title = "reports"
    parameter_name = "reported"

    def lookups(self, request, model_admin):
        return [("yes", "Has open reports"), ("no", "No open reports")]

    def queryset(self, request, queryset):
        if self.value() == "yes":
            return queryset.filter(open_reports__gt=0)
        if self.value() == "no":
            return queryset.filter(open_reports=0)
        return queryset


class WordFilterFilter(admin.SimpleListFilter):
    title = "word filter"
    parameter_name = "flagged"

    def lookups(self, request, model_admin):
        return [("yes", "Caught by the word filter"), ("no", "Clean")]

    def queryset(self, request, queryset):
        if self.value() == "yes":
            return queryset.exclude(flagged_words="")
        if self.value() == "no":
            return queryset.filter(flagged_words="")
        return queryset


class ReplyInline(admin.StackedInline):
    model = ReviewReply
    extra = 0
    readonly_fields = ["created_at"]


class ReportInline(admin.TabularInline):
    model = Report
    extra = 0
    can_delete = False
    fields = ["reason", "comment", "resolved", "created_at"]
    readonly_fields = ["reason", "comment", "created_at"]


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    """
    Moderation happens here: filter by Pending (new reviews), Caught by the word filter or Has open reports,
    select reviews, then run Approve or Reject. Both actions also close the reports of those reviews.
    """

    list_display = [
        "id", "professor", "course", "semester", "rating", "short_comment", "status", "flagged_words", "open_reports",
    ]
    list_filter = ["status", WordFilterFilter, OpenReportsFilter, "hidden_by_reports", "semester", "rating"]
    search_fields = ["comment", "professor__full_name", "course__code"]
    actions = ["approve", "reject"]
    inlines = [ReplyInline, ReportInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(open_reports=Count("reports", filter=Q(reports__resolved=False)))

    @admin.display(description="Comment")
    def short_comment(self, obj):
        return obj.comment[:60] + ("…" if len(obj.comment) > 60 else "")

    @admin.display(description="Open reports", ordering="open_reports")
    def open_reports(self, obj):
        return obj.open_reports or ""

    @admin.action(description="Approve selected reviews")
    def approve(self, request, queryset):
        self.message_user(request, f"Approved {keep_reviews(queryset)} review(s).")

    @admin.action(description="Reject selected reviews")
    def reject(self, request, queryset):
        self.message_user(request, f"Rejected {remove_reviews(queryset)} review(s).")


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    """The report queue: open reports first. Keep or remove the reported reviews from here."""

    list_display = ["created_at", "review_link", "reason", "comment", "review_status", "resolved"]
    list_filter = ["resolved", "reason"]
    search_fields = ["comment", "review__comment", "review__professor__full_name"]
    readonly_fields = ["review", "user", "reason", "comment", "created_at"]
    actions = ["keep", "remove"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("review", "review__professor").order_by("resolved", "-created_at")

    @admin.display(description="Review")
    def review_link(self, obj):
        url = reverse("admin:reviews_review_change", args=[obj.review_id])
        text = obj.review.comment[:60] or f"{obj.review.rating}/5, no comment"
        return format_html('<a href="{}">#{} {}</a> <small>about {}</small>', url, obj.review_id, text, obj.review.professor)

    @admin.display(description="Review status")
    def review_status(self, obj):
        hidden = " (hidden by reports)" if obj.review.hidden_by_reports else ""
        return f"{obj.review.get_status_display()}{hidden}"

    def reviews_of(self, queryset):
        return Review.objects.filter(pk__in=queryset.values_list("review_id", flat=True))

    @admin.action(description="Keep the reviews and close the reports")
    def keep(self, request, queryset):
        self.message_user(request, f"Kept {keep_reviews(self.reviews_of(queryset))} review(s); their reports are closed.")

    @admin.action(description="Remove the reported reviews")
    def remove(self, request, queryset):
        self.message_user(request, f"Removed {remove_reviews(self.reviews_of(queryset))} review(s); their reports are closed.")

"""What happens to a review when students report it or a moderator decides."""
from django.conf import settings

from .models import Report, Review


def report_review(review, user, reason, comment=""):
    """Saves the report; enough open reports take the review off the site until a moderator decides."""
    report = Report.objects.create(review=review, user=user, reason=reason, comment=comment)
    open_reports = review.reports.filter(resolved=False).count()
    if review.status == Review.Status.APPROVED and open_reports >= settings.REVIEW_REPORTS_TO_HIDE:
        review.status = Review.Status.PENDING
        review.hidden_by_reports = True
        review.save(update_fields=["status", "hidden_by_reports"])
    return report


def keep_reviews(reviews):
    """Moderator keeps the reviews: they are published and their reports are closed."""
    return _decide(reviews, Review.Status.APPROVED)


def remove_reviews(reviews):
    """Moderator removes the reviews: they are rejected and their reports are closed."""
    return _decide(reviews, Review.Status.REJECTED)


def _decide(reviews, status):
    # Take the ids first: the admin's queryset can be filtered by status and would match nothing after the update
    ids = list(reviews.values_list("pk", flat=True))
    Review.objects.filter(pk__in=ids).update(status=status, hidden_by_reports=False)
    Report.objects.filter(review_id__in=ids, resolved=False).update(resolved=True)
    return len(ids)

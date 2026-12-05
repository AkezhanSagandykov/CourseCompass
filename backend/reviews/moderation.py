"""What happens to a review when it is written, when students report it and when a moderator decides."""
import re
from functools import lru_cache
from pathlib import Path

from django.conf import settings

from .models import Report, Review


BANNED_WORDS_FILE = Path(__file__).resolve().parent / "data" / "banned_words.txt"
WORD_RE = re.compile(r"[^\W\d_]+")  # runs of letters


def normalize(text):
    return text.lower().replace("ё", "е")


@lru_cache(maxsize=1)
def banned_word_starts():
    lines = BANNED_WORDS_FILE.read_text(encoding="utf-8").splitlines()
    return tuple(normalize(line.strip()) for line in lines if line.strip() and not line.startswith("#"))


def find_banned_words(text):
    """Words of the text that start like a banned word, in order, without repeats."""
    found = []
    for word in WORD_RE.findall(normalize(text or "")):
        if word.startswith(banned_word_starts()) and word not in found:
            found.append(word)
    return found


def status_for_new_review(comment):
    """(status, flagged words) for a new review, following REVIEWS_REQUIRE_APPROVAL and the word filter."""
    flagged = find_banned_words(comment)
    if flagged or settings.REVIEWS_REQUIRE_APPROVAL:
        return Review.Status.PENDING, flagged
    return Review.Status.APPROVED, flagged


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

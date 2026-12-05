"""Semesters a student can pick when rating a course: "Fall 2026", "Summer 2026", "Spring 2026", ...

KBTU terms: Spring (January to May), Summer (June and July), Fall (August to December).
"""
import re
from datetime import date

TERMS = ["Spring", "Summer", "Fall"]
SEMESTER_RE = re.compile(r"^(Spring|Summer|Fall) (\d{4})$")
HOW_MANY = 12  # four years back: enough for a 4th-year student


def term_for_month(month):
    if month <= 5:
        return "Spring"
    if month <= 7:
        return "Summer"
    return "Fall"


def recent_semesters(today=None, count=HOW_MANY):
    """The current semester first, then older ones."""
    today = today or date.today()
    year, index = today.year, TERMS.index(term_for_month(today.month))
    semesters = []
    for _ in range(count):
        semesters.append(f"{TERMS[index]} {year}")
        index -= 1
        if index < 0:
            index, year = len(TERMS) - 1, year - 1
    return semesters


def semester_sort_key(value):
    """Newest first when used with reverse=True; unknown text sorts last."""
    match = SEMESTER_RE.match(value or "")
    return (int(match[2]), TERMS.index(match[1])) if match else (0, -1)

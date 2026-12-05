"""The five things students rate besides the overall score (TSIS 1+2, feature "Structured rating form").

Workload and difficulty describe the course rather than judge it: 5 means heavy or hard, not good.
"""

CRITERIA = [
    ("clarity", "Clarity", "1 unclear, 5 very clear"),
    ("workload", "Workload", "1 light, 5 heavy"),
    ("difficulty", "Difficulty", "1 easy, 5 very hard"),
    ("grading_fairness", "Grading fairness", "1 unfair, 5 very fair"),
    ("usefulness", "Usefulness", "1 not useful, 5 very useful"),
]

CRITERIA_FIELDS = [name for name, _, _ in CRITERIA]

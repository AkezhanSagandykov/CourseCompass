// The five criteria every review rates besides the overall score (same list as backend/reviews/criteria.py).
// Workload and difficulty describe the course: 5 means heavy or hard, not good.
export const CRITERIA = [
  { key: "clarity", label: "Clarity", hint: "1 unclear, 5 very clear" },
  { key: "workload", label: "Workload", hint: "1 light, 5 heavy" },
  { key: "difficulty", label: "Difficulty", hint: "1 easy, 5 very hard" },
  { key: "grading_fairness", label: "Grading fairness", hint: "1 unfair, 5 very fair" },
  { key: "usefulness", label: "Usefulness", hint: "1 not useful, 5 very useful" },
];

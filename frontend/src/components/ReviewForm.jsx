import { useEffect, useState } from "react";
import { api } from "../api.js";
import { CRITERIA } from "../criteria.js";
import { useSiteInfo } from "../semesters.js";

const MAX_COMMENT = 500;
const NO_SCORES = Object.fromEntries(CRITERIA.map(({ key }) => [key, null]));

// One row of five buttons, 1 to 5
function ScoreField({ name, label, hint, value, onChange }) {
  return (
    <fieldset className="rating-field">
      <legend>{label} <small>{hint}</small></legend>
      <div className="rating-options">
        {[1, 2, 3, 4, 5].map((option) => (
          <label key={option} className={value === option ? "selected" : ""}>
            <input type="radio" name={name} value={option} checked={value === option} onChange={() => onChange(option)} />
            {option}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

// Courses of the professor's school go first, so the student does not scroll through all of KBTU
function courseGroups(courses, school, schoolName) {
  const own = courses.filter((item) => item.schools.includes(school));
  if (own.length === 0 || own.length === courses.length) return [{ label: "", items: courses }];
  return [
    { label: `${schoolName} courses`, items: own },
    { label: "Other KBTU courses", items: courses.filter((item) => !item.schools.includes(school)) },
  ];
}

function CourseOption({ item }) {
  return <option value={item.id}>{item.code} {item.title}</option>;
}

export default function ReviewForm({ professorId, school, schoolName, semesters, onSaved }) {
  const [courses, setCourses] = useState([]);
  const [course, setCourse] = useState("");
  const [semester, setSemester] = useState("");
  const [rating, setRating] = useState(null);
  const [scores, setScores] = useState(NO_SCORES);
  const [comment, setComment] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const { reviews_require_approval: needsApproval } = useSiteInfo();

  useEffect(() => {
    api("/courses/")
      .then(setCourses)
      .catch((apiError) => setError(apiError.message));
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    if (!course) {
      setError("Choose the course you took with this professor.");
      return;
    }
    if (!semester) {
      setError("Choose the semester when you took the course.");
      return;
    }
    const missing = [
      ...(rating === null ? ["overall"] : []),
      ...CRITERIA.filter(({ key }) => scores[key] === null).map(({ label }) => label.toLowerCase()),
    ];
    if (missing.length) {
      setError(`Rate every line from 1 to 5. Missing: ${missing.join(", ")}.`);
      return;
    }
    setSaving(true);
    setError("");
    try {
      const data = await api("/reviews/", {
        method: "POST",
        body: { professor: Number(professorId), course: Number(course), semester, rating, ...scores, comment },
      });
      onSaved(data);
    } catch (apiError) {
      setError(apiError.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="review-form" onSubmit={handleSubmit}>
      <h2>Rate this professor</h2>
      <p className="form-note">
        Your review is anonymous.{" "}
        {needsApproval
          ? "It appears on the site after a moderator approves it."
          : "It appears on the site right away; comments with rude words wait for a moderator."}
      </p>

      <label>
        Course you took with this professor
        <select value={course} onChange={(event) => setCourse(event.target.value)}>
          <option value="">Choose a course</option>
          {courseGroups(courses, school, schoolName).map(({ label, items }) =>
            label ? (
              <optgroup key={label} label={label}>
                {items.map((item) => <CourseOption key={item.id} item={item} />)}
              </optgroup>
            ) : (
              items.map((item) => <CourseOption key={item.id} item={item} />)
            ),
          )}
        </select>
      </label>

      <label>
        Semester when you took it
        <select value={semester} onChange={(event) => setSemester(event.target.value)}>
          <option value="">Choose a semester</option>
          {semesters.map((value) => (
            <option key={value} value={value}>{value}</option>
          ))}
        </select>
      </label>

      <ScoreField name="rating" label="Overall" hint="1 poor, 5 excellent" value={rating} onChange={setRating} />

      <div className="criteria-fields">
        {CRITERIA.map(({ key, label, hint }) => (
          <ScoreField
            key={key}
            name={key}
            label={label}
            hint={hint}
            value={scores[key]}
            onChange={(value) => setScores((current) => ({ ...current, [key]: value }))}
          />
        ))}
      </div>

      <label className="comment-field">
        Comment (optional)
        <textarea
          rows={4}
          maxLength={MAX_COMMENT}
          value={comment}
          placeholder="What should the next student know about this professor?"
          onChange={(event) => setComment(event.target.value)}
        />
        <span className="counter">{comment.length} / {MAX_COMMENT}</span>
      </label>

      {error && <p className="error" role="alert">{error}</p>}
      <button type="submit" className="button-primary" disabled={saving}>
        {saving ? "Sending…" : "Send review"}
      </button>
    </form>
  );
}

import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api.js";
import RatingSummary from "../components/RatingSummary.jsx";
import ReviewSection from "../components/ReviewSection.jsx";
import ScoreCell from "../components/ScoreCell.jsx";
import { useSemesters } from "../semesters.js";

export default function CoursePage() {
  const { id } = useParams();
  const semesters = useSemesters();
  const [course, setCourse] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api(`/courses/${id}/`)
      .then(setCourse)
      .catch((apiError) => setError(apiError.status === 404 ? "This course is not in the list." : apiError.message));
  }, [id]);

  if (error) return <p className="error" role="alert">{error}</p>;
  if (!course) return <p className="notice">Loading…</p>;

  return (
    <article className="detail">
      <header className="detail-head">
        <p className="detail-code">{course.code}</p>
        <h1>{course.title}</h1>
        {course.school_names.length > 0 && (
          <p className="detail-schools">
            In the study plan of: {course.school_names.join(", ")}
          </p>
        )}
      </header>

      <RatingSummary item={course} emptyText="No approved reviews of this course yet." />

      {course.professors.length > 0 && (
        <section>
          <h2>Professors students rated for this course</h2>
          <ul className="results">
            {course.professors.map((professor) => (
              <li key={professor.id}>
                <Link to={`/professors/${professor.id}`} className="result">
                  <span className="result-main">
                    <span className="result-title">{professor.full_name}</span>
                    <span className="result-meta">{professor.faculty}</span>
                  </span>
                  <ScoreCell score={professor.average_rating} count={professor.review_count} />
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <ReviewSection endpoint={`/courses/${id}/reviews/`} show="professor" semesters={semesters} />

      <p className="notice">
        Took this course? <Link to="/">Find your professor</Link> and rate the course on their page.
      </p>
    </article>
  );
}

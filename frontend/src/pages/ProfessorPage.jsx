import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import RatingSummary from "../components/RatingSummary.jsx";
import ReviewForm from "../components/ReviewForm.jsx";
import ReviewSection from "../components/ReviewSection.jsx";
import { useSemesters } from "../semesters.js";

export default function ProfessorPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const semesters = useSemesters();
  const [professor, setProfessor] = useState(null);
  const [error, setError] = useState("");
  const [savedMessage, setSavedMessage] = useState("");

  useEffect(() => {
    api(`/professors/${id}/`)
      .then(setProfessor)
      .catch((apiError) => setError(apiError.status === 404 ? "This professor is not in the list." : apiError.message));
  }, [id]);

  if (error) return <p className="error" role="alert">{error}</p>;
  if (!professor) return <p className="notice">Loading…</p>;

  return (
    <article className="detail">
      <header className="detail-head">
        <p className="detail-code">{professor.faculty_name}</p>
        <h1>{professor.full_name}</h1>
      </header>

      <RatingSummary
        item={professor}
        emptyText="No approved reviews yet. If you studied with this professor, yours can be the first."
      />

      <ReviewSection endpoint={`/professors/${id}/reviews/`} show="course" semesters={semesters} />

      <section className="detail-form">
        {savedMessage ? (
          <p className="success">{savedMessage}</p>
        ) : user ? (
          <ReviewForm professorId={id} semesters={semesters} onSaved={setSavedMessage} />
        ) : (
          <p className="notice">
            <Link to="/login">Log in</Link> with your KBTU email to rate this professor.
          </p>
        )}
      </section>
    </article>
  );
}

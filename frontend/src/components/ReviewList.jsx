import { Link } from "react-router-dom";
import { CRITERIA } from "../criteria.js";
import ReportButton from "./ReportButton.jsx";

function formatDate(isoString) {
  return new Date(isoString).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
}

export default function ReviewList({ reviews, show = "course" }) {
  if (reviews.length === 0) return null;

  return (
    <ul className="review-list">
      {reviews.map((review) => (
        <li key={review.id} className="review">
          <div className="review-head">
            <span className="review-rating">
              <strong>{review.rating}</strong> / 5
            </span>
            {show === "course" ? (
              <Link to={`/courses/${review.course.id}`} className="badge">{review.course.code} {review.course.title}</Link>
            ) : (
              <Link to={`/professors/${review.professor.id}`} className="badge">{review.professor.full_name}</Link>
            )}
            {review.semester && <span className="badge badge-quiet">Took it in {review.semester}</span>}
            <span className="review-date">{formatDate(review.created_at)}</span>
          </div>
          {review.criteria && (
            <ul className="review-scores" aria-label="Scores">
              {CRITERIA.map(({ key, label }) => (
                <li key={key}>{label} <strong>{review.criteria[key]}</strong></li>
              ))}
            </ul>
          )}
          {review.comment && <p className="review-comment">{review.comment}</p>}
          <div className="review-actions">
            <ReportButton review={review} />
          </div>
        </li>
      ))}
    </ul>
  );
}

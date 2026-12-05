import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth.jsx";
import { CRITERIA } from "../criteria.js";
import HelpfulButton from "./HelpfulButton.jsx";
import ReplyForm from "./ReplyForm.jsx";
import ReportButton from "./ReportButton.jsx";

function formatDate(isoString) {
  return new Date(isoString).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
}

function Review({ review, show }) {
  const { user } = useAuth();
  const [reply, setReply] = useState(review.reply);
  const canReply = !reply && user?.professor?.id === review.professor.id;

  return (
    <li className="review">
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
      {reply && (
        <div className="review-reply">
          <p className="review-reply-head">Reply from {review.professor.full_name} · {formatDate(reply.created_at)}</p>
          <p>{reply.text}</p>
        </div>
      )}
      <div className="review-actions">
        <HelpfulButton review={review} />
        {canReply && <ReplyForm review={review} onReplied={setReply} />}
        <ReportButton review={review} />
      </div>
    </li>
  );
}

// On a professor page each review names the course; on a course page it names the professor.
export default function ReviewList({ reviews, show = "course" }) {
  if (reviews.length === 0) return null;
  return (
    <ul className="review-list">
      {reviews.map((review) => (
        <Review key={review.id} review={review} show={show} />
      ))}
    </ul>
  );
}

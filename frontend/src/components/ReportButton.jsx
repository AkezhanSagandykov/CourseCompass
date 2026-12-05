import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";

const REASONS = [
  ["offensive", "Offensive or rude language"],
  ["personal", "Personal attack, not about the teaching"],
  ["false", "False or misleading"],
  ["spam", "Spam or off-topic"],
  ["other", "Other"],
];

// "Report" under a review: a short form that sends the review to the moderators.
export default function ReportButton({ review }) {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState(REASONS[0][0]);
  const [comment, setComment] = useState("");
  const [sent, setSent] = useState(review.reported_by_me ? "You reported this review." : "");
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  if (review.is_mine) return <span className="review-action-note">Your review</span>;
  if (sent) return <span className="review-action-note">{sent}</span>;
  if (!open) {
    return (
      <button type="button" className="link-button" onClick={() => setOpen(true)}>Report</button>
    );
  }
  if (!user) {
    return (
      <span className="review-action-note">
        <Link to="/login">Log in</Link> to report a review.
      </span>
    );
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSending(true);
    setError("");
    try {
      const data = await api(`/reviews/${review.id}/report/`, { method: "POST", body: { reason, comment } });
      setSent(data.detail);
    } catch (apiError) {
      setError(apiError.message);
    } finally {
      setSending(false);
    }
  }

  return (
    <form className="report-form" onSubmit={handleSubmit}>
      <label>
        What is wrong with this review?
        <select value={reason} onChange={(event) => setReason(event.target.value)}>
          {REASONS.map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
      </label>
      <label>
        Details (optional)
        <textarea rows={2} maxLength={300} value={comment} onChange={(event) => setComment(event.target.value)} />
      </label>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="report-buttons">
        <button type="submit" className="button-primary" disabled={sending}>{sending ? "Sending…" : "Send report"}</button>
        <button type="button" className="link-button" onClick={() => setOpen(false)}>Cancel</button>
      </div>
    </form>
  );
}

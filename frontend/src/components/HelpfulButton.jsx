import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";

// "Helpful · 3": students mark useful reviews, and the most helpful ones come first.
export default function HelpfulButton({ review }) {
  const { user } = useAuth();
  const [count, setCount] = useState(review.helpful_count);
  const [voted, setVoted] = useState(review.voted_helpful);
  const [needLogin, setNeedLogin] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (review.is_mine) return count > 0 ? <span className="review-action-note">Helpful to {count}</span> : null;
  if (needLogin) {
    return (
      <span className="review-action-note">
        <Link to="/login">Log in</Link> to vote.
      </span>
    );
  }

  async function toggle() {
    if (!user) {
      setNeedLogin(true);
      return;
    }
    setBusy(true);
    setError("");
    try {
      const data = await api(`/reviews/${review.id}/helpful/`, { method: voted ? "DELETE" : "POST" });
      setCount(data.helpful_count);
      setVoted(data.voted_helpful);
    } catch (apiError) {
      setError(apiError.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button
        type="button"
        className={voted ? "helpful-button voted" : "helpful-button"}
        aria-pressed={voted}
        onClick={toggle}
        disabled={busy}
      >
        Helpful{count > 0 && <span className="helpful-count"> · {count}</span>}
      </button>
      {error && <span className="error">{error}</span>}
    </>
  );
}

import { useState } from "react";
import { api } from "../api.js";

// The professor answers a review about them; one public reply per review.
export default function ReplyForm({ review, onReplied }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  if (!open) {
    return <button type="button" className="link-button" onClick={() => setOpen(true)}>Reply as the professor</button>;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSending(true);
    setError("");
    try {
      onReplied(await api(`/reviews/${review.id}/reply/`, { method: "POST", body: { text } }));
    } catch (apiError) {
      setError(apiError.message);
    } finally {
      setSending(false);
    }
  }

  return (
    <form className="report-form" onSubmit={handleSubmit}>
      <label>
        Your public reply
        <textarea rows={3} maxLength={500} value={text} onChange={(event) => setText(event.target.value)} />
      </label>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="report-buttons">
        <button type="submit" className="button-primary" disabled={sending}>{sending ? "Sending…" : "Publish reply"}</button>
        <button type="button" className="link-button" onClick={() => setOpen(false)}>Cancel</button>
      </div>
    </form>
  );
}

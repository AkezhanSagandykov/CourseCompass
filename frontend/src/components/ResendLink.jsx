import { useState } from "react";
import { api } from "../api.js";

// "Send the link again": a new confirmation email for an account that is not confirmed yet.
export default function ResendLink({ email, label = "Send the link again" }) {
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  async function resend() {
    setSending(true);
    setError("");
    try {
      const data = await api("/auth/resend-verification/", { method: "POST", body: { email } });
      setMessage(data.detail);
    } catch (apiError) {
      setError(apiError.message);
    } finally {
      setSending(false);
    }
  }

  if (message) return <p className="success" role="status">{message}</p>;
  return (
    <div className="resend">
      <button type="button" className="button-secondary" onClick={resend} disabled={sending}>
        {sending ? "Sending…" : label}
      </button>
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  );
}

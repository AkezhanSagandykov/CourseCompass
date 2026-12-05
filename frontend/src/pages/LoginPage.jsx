import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../auth.jsx";
import ResendLink from "../components/ResendLink.jsx";
import { KBTU_DOMAIN, isKbtuEmail, normalizeEmail } from "../email.js";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [notConfirmed, setNotConfirmed] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setNotConfirmed(false);
    if (!isKbtuEmail(email)) {
      setError(`Use your @${KBTU_DOMAIN} email to log in.`);
      return;
    }
    try {
      await login(normalizeEmail(email), password);
      navigate("/");
    } catch (apiError) {
      setError(apiError.message);
      setNotConfirmed(apiError.data?.code === "email_not_confirmed");
    }
  }

  return (
    <form className="auth-form" onSubmit={handleSubmit}>
      <h1>Log in</h1>
      <label>
        KBTU email
        <input type="email" autoComplete="email" placeholder={`name_surname@${KBTU_DOMAIN}`} value={email} onChange={(e) => setEmail(e.target.value)} required />
      </label>
      <label>
        Password
        <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
      </label>
      {error && <p className="error" role="alert">{error}</p>}
      {notConfirmed && <ResendLink email={normalizeEmail(email)} label="Send the confirmation link again" />}
      <button type="submit" className="button-primary">Log in</button>
      <p className="form-note">No account yet? <Link to="/register">Sign up with your KBTU email</Link>.</p>
    </form>
  );
}

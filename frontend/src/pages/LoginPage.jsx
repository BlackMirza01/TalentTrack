import { useState } from "react";
import { api } from "../api/client";

export default function LoginPage({ onLogin }) {
  const [email, setEmail] = useState("recruiter@talent.local");
  const [password, setPassword] = useState("password123");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await api.login(email, password);
      onLogin(data);
    } catch (err) {
      setError(err.message || "Login failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="hero-login">
      <form className="hero-panel" onSubmit={submit}>
        <h1>TalentTrack</h1>
        <p className="tagline">
          Hire with a clear trail — matching suggests, people decide.
        </p>
        <div className="field">
          <label htmlFor="email">Email</label>
          <input
            id="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="username"
          />
        </div>
        <div className="field">
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
          />
        </div>
        {error && <p className="error">{error}</p>}
        <button className="btn" disabled={busy} type="submit">
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <p className="meta" style={{ marginTop: "1rem" }}>
          Demo: recruiter@talent.local / password123
        </p>
      </form>
    </div>
  );
}

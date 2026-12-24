import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";

export default function BookingPage() {
  const { token } = useParams();
  const [preview, setPreview] = useState(null);
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [done, setDone] = useState(null);

  useEffect(() => {
    api
      .bookingPreview(token)
      .then(setPreview)
      .catch((e) => setError(e.message));
  }, [token]);

  async function book(e) {
    e.preventDefault();
    setError("");
    try {
      const res = await api.book(token, email || undefined);
      setDone(res);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="hero-login">
      <div className="hero-panel">
        <Link to="/login" className="brand">
          TalentTrack
        </Link>
        <h1 style={{ fontSize: "2rem", marginTop: "1rem" }}>Book interview</h1>
        {preview && !done && (
          <>
            <p className="tagline">
              {new Date(preview.starts_at).toLocaleString()} –{" "}
              {new Date(preview.ends_at).toLocaleTimeString()}
              <br />
              {preview.location}
              {preview.interviewer ? ` · ${preview.interviewer}` : ""}
            </p>
            {preview.is_booked ? (
              <p className="error">This slot is already taken.</p>
            ) : (
              <form onSubmit={book}>
                <div className="field">
                  <label>Confirm your email (optional)</label>
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                  />
                </div>
                {error && <p className="error">{error}</p>}
                <button className="btn" type="submit">
                  Confirm booking
                </button>
              </form>
            )}
          </>
        )}
        {done && (
          <p className="success">
            Booked. Confirmation email landed in the server outbox with a calendar invite.
          </p>
        )}
        {error && !preview && <p className="error">{error}</p>}
      </div>
    </div>
  );
}

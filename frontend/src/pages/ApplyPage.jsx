import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";

export default function ApplyPage() {
  const { jobId } = useParams();
  const [jobs, setJobs] = useState([]);
  const [selected, setSelected] = useState(jobId || "");
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  useEffect(() => {
    api
      .publicJobs()
      .then((j) => {
        setJobs(j);
        if (!selected && j[0]) setSelected(String(j[0].id));
      })
      .catch((e) => setError(e.message));
  }, []);

  async function submit(e) {
    e.preventDefault();
    setError("");
    const form = e.target;
    const fd = new FormData(form);
    fd.set("job_id", selected);
    fd.set("consent_given", form.consent_given.checked ? "true" : "false");
    fd.set("ai_notice_ack", form.ai_notice_ack.checked ? "true" : "false");
    if (!form.consent_given.checked || !form.ai_notice_ack.checked) {
      setError("Please tick both consent boxes.");
      return;
    }
    try {
      await api.apply(fd);
      setDone(true);
      form.reset();
    } catch (err) {
      setError(err.message);
    }
  }

  const job = jobs.find((j) => String(j.id) === String(selected));

  return (
    <div className="app-shell">
      <header className="topnav">
        <Link to="/login" className="brand">
          TalentTrack
        </Link>
        <nav>
          <span className="meta">Public application</span>
        </nav>
      </header>

      <div className="page-head">
        <div>
          <h1>Apply</h1>
          <p>Demo Talent srl — we keep your data only with consent.</p>
        </div>
      </div>

      {done && (
        <p className="success">
          Application received. Matching will suggest a rank — a recruiter decides next steps.
        </p>
      )}
      {error && <p className="error">{error}</p>}

      <form className="panel" onSubmit={submit} style={{ maxWidth: 640 }}>
        <div className="field">
          <label>Role</label>
          <select value={selected} onChange={(e) => setSelected(e.target.value)} required>
            {jobs.map((j) => (
              <option key={j.id} value={j.id}>
                {j.title} — {j.location}
              </option>
            ))}
          </select>
        </div>
        {job && (
          <p className="meta" style={{ marginBottom: "1rem" }}>
            Must-haves: {job.must_haves || "—"}
          </p>
        )}
        <div className="field">
          <label>Full name</label>
          <input name="full_name" required />
        </div>
        <div className="field">
          <label>Email</label>
          <input name="email" type="email" required />
        </div>
        <div className="field">
          <label>Phone</label>
          <input name="phone" />
        </div>
        <div className="field">
          <label>Cover letter</label>
          <textarea name="cover_letter" />
        </div>
        <div className="field">
          <label>CV file (pdf / docx / txt)</label>
          <input name="file" type="file" accept=".txt,.pdf,.docx" />
        </div>
        <div className="field">
          <label>Or paste CV text</label>
          <textarea name="cv_text" placeholder="Paste if you don't have a file handy" />
        </div>
        <div className="field">
          <label>
            <input name="consent_given" type="checkbox" /> I consent to Demo Talent srl
            processing my application data (retention ~1 year).
          </label>
        </div>
        <div className="field">
          <label>
            <input name="ai_notice_ack" type="checkbox" /> I understand AI may suggest a match
            score; a human makes hiring decisions (no auto-reject).
          </label>
        </div>
        <button className="btn" type="submit">
          Submit application
        </button>
      </form>
    </div>
  );
}

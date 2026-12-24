import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";

const empty = {
  title: "",
  department: "",
  location: "",
  description: "",
  must_haves: "",
  nice_to_haves: "",
  min_years_experience: 0,
};

export default function JobsPage() {
  const [jobs, setJobs] = useState([]);
  const [form, setForm] = useState(empty);
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState("");
  const [ranking, setRanking] = useState(null);

  async function load() {
    setJobs(await api.jobs());
  }

  useEffect(() => {
    load().catch((e) => setError(e.message));
  }, []);

  async function createJob(e) {
    e.preventDefault();
    setError("");
    try {
      await api.createJob({
        ...form,
        min_years_experience: Number(form.min_years_experience) || 0,
      });
      setForm(empty);
      setShowForm(false);
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function rank(jobId) {
    setError("");
    try {
      const results = await api.rankJob(jobId);
      setRanking({ jobId, results });
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Open roles</h1>
          <p>Must-haves filter hard; nice-to-haves nudge the score.</p>
        </div>
        <button className="btn" onClick={() => setShowForm((s) => !s)}>
          {showForm ? "Cancel" : "New job"}
        </button>
      </div>

      {error && <p className="error">{error}</p>}

      {showForm && (
        <form className="panel" onSubmit={createJob} style={{ marginBottom: "1rem" }}>
          <div className="split">
            <div>
              <div className="field">
                <label>Title</label>
                <input
                  required
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                />
              </div>
              <div className="field">
                <label>Department</label>
                <input
                  value={form.department}
                  onChange={(e) => setForm({ ...form, department: e.target.value })}
                />
              </div>
              <div className="field">
                <label>Location</label>
                <input
                  value={form.location}
                  onChange={(e) => setForm({ ...form, location: e.target.value })}
                />
              </div>
              <div className="field">
                <label>Min years</label>
                <input
                  type="number"
                  min="0"
                  value={form.min_years_experience}
                  onChange={(e) =>
                    setForm({ ...form, min_years_experience: e.target.value })
                  }
                />
              </div>
            </div>
            <div>
              <div className="field">
                <label>Must-haves (comma-separated)</label>
                <input
                  value={form.must_haves}
                  onChange={(e) => setForm({ ...form, must_haves: e.target.value })}
                  placeholder="python, sql"
                />
              </div>
              <div className="field">
                <label>Nice-to-haves</label>
                <input
                  value={form.nice_to_haves}
                  onChange={(e) => setForm({ ...form, nice_to_haves: e.target.value })}
                />
              </div>
              <div className="field">
                <label>Description</label>
                <textarea
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                />
              </div>
            </div>
          </div>
          <button className="btn" type="submit">
            Save job
          </button>
        </form>
      )}

      <div className="grid jobs">
        {jobs.map((job) => (
          <article key={job.id} className="job-row">
            <h3>{job.title}</h3>
            <p className="meta">
              {job.department} · {job.location} · {job.min_years_experience}+ yrs
            </p>
            <p style={{ margin: "0.6rem 0", lineHeight: 1.4 }}>{job.description}</p>
            <div>
              {job.must_haves
                .split(",")
                .filter(Boolean)
                .map((s) => (
                  <span className="chip" key={s}>
                    {s.trim()}
                  </span>
                ))}
              {job.nice_to_haves
                .split(",")
                .filter(Boolean)
                .map((s) => (
                  <span className="chip warn" key={s}>
                    {s.trim()}
                  </span>
                ))}
            </div>
            <div className="row-actions">
              <Link className="btn secondary" to={`/apply/${job.id}`}>
                Apply link
              </Link>
              <button className="btn secondary" onClick={() => rank(job.id)}>
                Rank matches
              </button>
            </div>
            {ranking?.jobId === job.id && (
              <div style={{ marginTop: "0.75rem" }}>
                <p className="meta">Top suggestions (human decides next):</p>
                {ranking.results.slice(0, 5).map((r) => (
                  <div key={r.application_id} style={{ fontSize: "0.85rem", marginTop: 4 }}>
                    <strong>{r.score}</strong> · {r.candidate_name}{" "}
                    {r.must_haves_met ? "✓" : `(missing ${r.missing_must_haves.join(", ")})`}
                  </div>
                ))}
              </div>
            )}
          </article>
        ))}
      </div>
    </div>
  );
}

import { useEffect, useState } from "react";
import { api } from "../api/client";

const STAGES = ["applied", "screening", "interview", "offer", "hired", "rejected"];

export default function PipelinePage() {
  const [jobs, setJobs] = useState([]);
  const [jobId, setJobId] = useState("");
  const [board, setBoard] = useState(null);
  const [error, setError] = useState("");
  const [noteApp, setNoteApp] = useState(null);
  const [noteBody, setNoteBody] = useState("");
  const [slots, setSlots] = useState([]);

  async function loadBoard(id) {
    const data = await api.pipeline(id || undefined);
    setBoard(data);
  }

  useEffect(() => {
    api
      .jobs()
      .then((j) => {
        setJobs(j);
        if (j[0]) setJobId(String(j[0].id));
      })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (!jobId) return;
    loadBoard(jobId).catch((e) => setError(e.message));
    api.slots(jobId).then(setSlots).catch(() => {});
  }, [jobId]);

  async function move(appId, stage) {
    try {
      await api.setStage(appId, stage);
      await loadBoard(jobId);
    } catch (e) {
      setError(e.message);
    }
  }

  async function saveNote(e) {
    e.preventDefault();
    try {
      await api.addNote(noteApp, noteBody);
      setNoteBody("");
      setNoteApp(null);
    } catch (err) {
      setError(err.message);
    }
  }

  async function addSlot(e) {
    e.preventDefault();
    const fd = new FormData(e.target);
    const starts = fd.get("starts_at");
    const ends = fd.get("ends_at");
    try {
      await api.createSlot({
        job_id: Number(jobId),
        starts_at: new Date(starts).toISOString(),
        ends_at: new Date(ends).toISOString(),
        interviewer: fd.get("interviewer") || "",
        location: fd.get("location") || "Video call",
        application_id: fd.get("application_id")
          ? Number(fd.get("application_id"))
          : null,
      });
      setSlots(await api.slots(jobId));
      e.target.reset();
    } catch (err) {
      setError(err.message);
    }
  }

  async function addScore(appId) {
    try {
      await api.addScorecard(appId, {
        technical: 4,
        communication: 4,
        culture: 3,
        overall: 4,
        comments: "Solid interview — quick scorecard from board.",
      });
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Pipeline</h1>
          <p>Kanban stages are human-only. Rejected never comes from matching.</p>
        </div>
        <select value={jobId} onChange={(e) => setJobId(e.target.value)} style={{ maxWidth: 280 }}>
          {jobs.map((j) => (
            <option key={j.id} value={j.id}>
              {j.title}
            </option>
          ))}
        </select>
      </div>

      {error && <p className="error">{error}</p>}

      {board && (
        <div className="kanban">
          {STAGES.map((stage) => (
            <div className="column" key={stage} style={{ background: `var(--stage-${stage})` }}>
              <h3>
                {stage} ({board[stage]?.length || 0})
              </h3>
              {(board[stage] || []).map((app) => (
                <div className="card-app" key={app.id}>
                  <div>
                    <strong>{app.candidate?.full_name || `Candidate #${app.candidate_id}`}</strong>
                  </div>
                  <div className="score">{app.match_score ?? "—"} pts</div>
                  <div className="explain">{app.match_explanation}</div>
                  <select
                    value={app.stage}
                    onChange={(e) => move(app.id, e.target.value)}
                  >
                    {STAGES.map((s) => (
                      <option key={s} value={s}>
                        Move to {s}
                      </option>
                    ))}
                  </select>
                  <div className="row-actions">
                    <button className="btn ghost" onClick={() => setNoteApp(app.id)}>
                      Note
                    </button>
                    <button className="btn ghost" onClick={() => addScore(app.id)}>
                      Scorecard
                    </button>
                  </div>
                </div>
              ))}
            </div>
          ))}
        </div>
      )}

      {noteApp && (
        <form className="panel" style={{ marginTop: "1rem" }} onSubmit={saveNote}>
          <h3 style={{ marginTop: 0 }}>Note on application #{noteApp}</h3>
          <textarea
            value={noteBody}
            onChange={(e) => setNoteBody(e.target.value)}
            required
          />
          <div className="row-actions">
            <button className="btn" type="submit">
              Save note
            </button>
            <button className="btn secondary" type="button" onClick={() => setNoteApp(null)}>
              Cancel
            </button>
          </div>
        </form>
      )}

      <div className="panel" style={{ marginTop: "1.25rem" }}>
        <h3 style={{ marginTop: 0, fontFamily: "var(--display)" }}>Interview slots</h3>
        <ul className="meta">
          {slots.map((s) => (
            <li key={s.id}>
              #{s.id} {new Date(s.starts_at).toLocaleString()} –{" "}
              {s.is_booked ? "booked" : "open"} · {s.location}
              {s.booking_url ? ` · invite path ${s.booking_url}` : ""}
            </li>
          ))}
        </ul>
        <form onSubmit={addSlot} className="split">
          <div>
            <div className="field">
              <label>Starts</label>
              <input name="starts_at" type="datetime-local" required />
            </div>
            <div className="field">
              <label>Ends</label>
              <input name="ends_at" type="datetime-local" required />
            </div>
          </div>
          <div>
            <div className="field">
              <label>Interviewer</label>
              <input name="interviewer" placeholder="Hugo Manager" />
            </div>
            <div className="field">
              <label>Location</label>
              <input name="location" defaultValue="Zoom" />
            </div>
            <div className="field">
              <label>Application id (optional — emails booking link)</label>
              <input name="application_id" type="number" />
            </div>
            <button className="btn" type="submit">
              Create slot
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

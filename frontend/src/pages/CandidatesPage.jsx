import { useEffect, useState } from "react";
import { api } from "../api/client";

export default function CandidatesPage() {
  const [cands, setCands] = useState([]);
  const [selected, setSelected] = useState(null);
  const [edit, setEdit] = useState(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const [exportJson, setExportJson] = useState(null);

  async function load() {
    const data = await api.candidates();
    setCands(data);
  }

  useEffect(() => {
    load().catch((e) => setError(e.message));
  }, []);

  function openEdit(c) {
    setSelected(c);
    setEdit({
      full_name: c.full_name,
      phone: c.phone,
      location: c.location,
      summary: c.summary,
      skills: c.skills,
      years_experience: c.years_experience,
      education: c.education,
    });
    setExportJson(null);
    setMsg("");
  }

  async function save() {
    try {
      const updated = await api.updateCandidate(selected.id, {
        ...edit,
        years_experience: Number(edit.years_experience) || 0,
      });
      setMsg("Saved profile");
      setSelected(updated);
      await load();
    } catch (e) {
      setError(e.message);
    }
  }

  async function doExport() {
    try {
      const data = await api.exportCandidate(selected.id);
      setExportJson(data);
      setMsg("Export ready");
    } catch (e) {
      setError(e.message);
    }
  }

  async function doErase() {
    if (!confirm("Erase personal data for this candidate? This cannot be undone.")) return;
    try {
      await api.eraseCandidate(selected.id);
      setSelected(null);
      setEdit(null);
      setMsg("Candidate erased");
      await load();
    } catch (e) {
      setError(e.message);
    }
  }

  async function onParse(e) {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await api.parseCv(fd);
      setMsg(`Parsed ${res.candidate.full_name}`);
      await load();
      openEdit(res.candidate);
      e.target.reset();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Candidates</h1>
          <p>Profiles from CV parse — edit freely. Dupes merge on email.</p>
        </div>
      </div>
      {error && <p className="error">{error}</p>}
      {msg && <p className="success">{msg}</p>}

      <div className="split">
        <div>
          <form className="panel" onSubmit={onParse} style={{ marginBottom: "1rem" }}>
            <h3 style={{ marginTop: 0, fontFamily: "var(--display)" }}>Upload CV</h3>
            <div className="field">
              <label>File</label>
              <input name="file" type="file" accept=".txt,.pdf,.docx" required />
            </div>
            <div className="field">
              <label>Email override (optional)</label>
              <input name="email" type="email" />
            </div>
            <div className="field">
              <label>Name override (optional)</label>
              <input name="full_name" />
            </div>
            <button className="btn" type="submit">
              Parse & save
            </button>
          </form>

          {cands.map((c) => (
            <button
              key={c.id}
              className="cand-row"
              style={{
                display: "block",
                width: "100%",
                textAlign: "left",
                marginBottom: "0.6rem",
                borderColor: selected?.id === c.id ? "var(--accent)" : undefined,
              }}
              onClick={() => openEdit(c)}
            >
              <h3>{c.full_name}</h3>
              <p className="meta">
                {c.email} · {c.years_experience}y · retention {c.retention_until || "—"}
              </p>
              <div>
                {c.skills
                  .split(",")
                  .filter(Boolean)
                  .slice(0, 6)
                  .map((s) => (
                    <span className="chip" key={s}>
                      {s.trim()}
                    </span>
                  ))}
              </div>
            </button>
          ))}
        </div>

        <div>
          {edit && selected ? (
            <div className="panel">
              <h3 style={{ marginTop: 0, fontFamily: "var(--display)" }}>Edit profile</h3>
              {["full_name", "phone", "location", "skills", "education"].map((k) => (
                <div className="field" key={k}>
                  <label>{k.replace("_", " ")}</label>
                  <input
                    value={edit[k] ?? ""}
                    onChange={(e) => setEdit({ ...edit, [k]: e.target.value })}
                  />
                </div>
              ))}
              <div className="field">
                <label>years experience</label>
                <input
                  type="number"
                  step="0.5"
                  value={edit.years_experience}
                  onChange={(e) => setEdit({ ...edit, years_experience: e.target.value })}
                />
              </div>
              <div className="field">
                <label>summary</label>
                <textarea
                  value={edit.summary}
                  onChange={(e) => setEdit({ ...edit, summary: e.target.value })}
                />
              </div>
              <div className="row-actions">
                <button className="btn" onClick={save}>
                  Save
                </button>
                <button className="btn secondary" onClick={doExport}>
                  GDPR export
                </button>
                <button className="btn danger" onClick={doErase}>
                  Erase
                </button>
              </div>
              {exportJson && (
                <pre
                  style={{
                    marginTop: "1rem",
                    maxHeight: 240,
                    overflow: "auto",
                    fontSize: 12,
                    background: "#f7f3ea",
                    padding: 10,
                    borderRadius: 8,
                  }}
                >
                  {JSON.stringify(exportJson, null, 2)}
                </pre>
              )}
            </div>
          ) : (
            <div className="panel meta">Select a candidate to edit.</div>
          )}
        </div>
      </div>
    </div>
  );
}

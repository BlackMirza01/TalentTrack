import { useEffect, useState } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { api } from "./api/client";
import ApplyPage from "./pages/ApplyPage";
import BookingPage from "./pages/BookingPage";
import CandidatesPage from "./pages/CandidatesPage";
import JobsPage from "./pages/JobsPage";
import LoginPage from "./pages/LoginPage";
import PipelinePage from "./pages/PipelinePage";

function Shell({ user, onLogout, children }) {
  const loc = useLocation();
  const link = (to, label) => (
    <Link to={to} className={loc.pathname.startsWith(to) ? "active" : ""}>
      {label}
    </Link>
  );
  return (
    <div className="app-shell">
      <header className="topnav">
        <Link to="/jobs" className="brand">
          TalentTrack
        </Link>
        <nav>
          {link("/jobs", "Jobs")}
          {link("/candidates", "Candidates")}
          {link("/pipeline", "Pipeline")}
          {link("/apply", "Public apply")}
        </nav>
        <div className="user">
          {user.full_name} · {user.role}{" "}
          <button className="btn ghost" onClick={onLogout}>
            Log out
          </button>
        </div>
      </header>
      {children}
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [booting, setBooting] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    const token = localStorage.getItem("tt_token");
    if (!token) {
      setBooting(false);
      return;
    }
    api
      .me()
      .then(setUser)
      .catch(() => localStorage.removeItem("tt_token"))
      .finally(() => setBooting(false));
  }, []);

  function onLogin(data) {
    localStorage.setItem("tt_token", data.access_token);
    setUser({
      email: data.email,
      full_name: data.full_name,
      role: data.role,
    });
    navigate("/jobs");
  }

  function onLogout() {
    localStorage.removeItem("tt_token");
    setUser(null);
    navigate("/login");
  }

  if (booting) return <div className="app-shell">Loading…</div>;

  return (
    <Routes>
      <Route path="/apply" element={<ApplyPage />} />
      <Route path="/apply/:jobId" element={<ApplyPage />} />
      <Route path="/book/:token" element={<BookingPage />} />
      <Route
        path="/login"
        element={user ? <Navigate to="/jobs" replace /> : <LoginPage onLogin={onLogin} />}
      />
      <Route
        path="/*"
        element={
          user ? (
            <Shell user={user} onLogout={onLogout}>
              <Routes>
                <Route path="/jobs" element={<JobsPage />} />
                <Route path="/candidates" element={<CandidatesPage />} />
                <Route path="/pipeline" element={<PipelinePage />} />
                <Route path="*" element={<Navigate to="/jobs" replace />} />
              </Routes>
            </Shell>
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
    </Routes>
  );
}

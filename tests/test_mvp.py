from pathlib import Path

from app.services.cv_parse import parse_cv_text
from app.services.matching import score_candidate


def test_parse_creates_profile(client, auth_header, tmp_path):
    cv = tmp_path / "cv.txt"
    cv.write_text(
        "Nina Conti\nnina.conti@example.com\n+39 333 1112233\n"
        "5 years of experience\nSkills: python, fastapi, sql, docker\n"
        "Education: University of Milan BSc\n",
        encoding="utf-8",
    )
    with cv.open("rb") as f:
        r = client.post(
            "/api/candidates/parse-cv",
            headers=auth_header,
            files={"file": ("cv.txt", f, "text/plain")},
            data={"email": "nina.conti@example.com", "full_name": "Nina Conti"},
        )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["candidate"]["email"] == "nina.conti@example.com"
    assert "python" in body["candidate"]["skills"]
    assert body["candidate"]["years_experience"] >= 5

    # merge by email on second upload
    with cv.open("rb") as f:
        r2 = client.post(
            "/api/candidates/parse-cv",
            headers=auth_header,
            files={"file": ("cv.txt", f, "text/plain")},
            data={"email": "nina.conti@example.com"},
        )
    assert r2.status_code == 200
    assert r2.json()["candidate"]["id"] == body["candidate"]["id"]


def test_matching_ranks_must_haves():
    strong = score_candidate(
        job_must_haves="python, fastapi, sql",
        job_nice_to_haves="docker",
        job_description="Backend engineer python fastapi sql",
        job_min_years=3,
        candidate_skills="python, fastapi, sql, docker",
        candidate_years=5,
        candidate_summary="backend python",
        candidate_raw_text="python fastapi sql docker 5 years of experience",
        candidate_name="Alice",
    )
    weak = score_candidate(
        job_must_haves="python, fastapi, sql",
        job_nice_to_haves="docker",
        job_description="Backend engineer python fastapi sql",
        job_min_years=3,
        candidate_skills="excel, sales",
        candidate_years=1,
        candidate_summary="sales",
        candidate_raw_text="sales excel crm",
        candidate_name="Bob",
    )
    assert strong["must_haves_met"] is True
    assert weak["must_haves_met"] is False
    assert strong["score"] > weak["score"]
    assert weak["score"] <= 49


def test_no_auto_reject_path(client, auth_header):
    # apply someone who fails must-haves — should stay in applied, never rejected
    jobs = client.get("/api/jobs/public").json()
    job = next(j for j in jobs if "Backend" in j["title"])
    r = client.post(
        "/api/candidates/apply",
        data={
            "job_id": job["id"],
            "email": "weak.match@example.com",
            "full_name": "Weak Match",
            "phone": "",
            "cover_letter": "hi",
            "consent_given": True,
            "ai_notice_ack": True,
            "cv_text": "Weak Match\nweak.match@example.com\nSkills: excel, sales\n1 years of experience",
        },
    )
    assert r.status_code == 200, r.text

    apps = client.get(f"/api/applications?job_id={job['id']}", headers=auth_header).json()
    mine = [a for a in apps if a["candidate_id"] == r.json()["id"]]
    assert mine
    assert mine[0]["stage"] == "applied"
    assert mine[0]["must_haves_met"] is False

    logs = client.get(f"/api/applications/{mine[0]['id']}/ai-logs", headers=auth_header).json()
    assert logs
    assert all(log["auto_rejected"] is False for log in logs)
    assert all(log["action"] != "auto_reject" for log in logs)


def test_double_book_blocked(client, auth_header):
    from app.auth import create_booking_token

    slots = client.get("/api/interviews/slots?available_only=true", headers=auth_header).json()
    assert slots, "seed should create open slots"
    slot = slots[0]

    apps = client.get(f"/api/applications?job_id={slot['job_id']}", headers=auth_header).json()
    app = apps[0]
    token = create_booking_token(slot["id"], app["id"])

    r1 = client.post("/api/interviews/book", json={"token": token})
    assert r1.status_code == 200, r1.text

    # same slot again (different or same app) must 409
    app2 = apps[1] if len(apps) > 1 else apps[0]
    token2 = create_booking_token(slot["id"], app2["id"])
    r2 = client.post("/api/interviews/book", json={"token": token2})
    assert r2.status_code == 409


def test_erase_removes_data(client, auth_header):
    cands = client.get("/api/candidates", headers=auth_header).json()
    cand = cands[0]
    cid = cand["id"]
    original_email = cand["email"]

    exp = client.get(f"/api/gdpr/export/{cid}", headers=auth_header)
    assert exp.status_code == 200
    assert exp.json()["candidate"]["email"] == original_email

    erased = client.post(f"/api/gdpr/erase/{cid}", headers=auth_header)
    assert erased.status_code == 200
    assert erased.json()["erased"] is True

    # gone from default list
    listed = client.get("/api/candidates", headers=auth_header).json()
    assert all(c["id"] != cid for c in listed)

    # PII wiped
    exp2 = client.get(f"/api/gdpr/export/{cid}", headers=auth_header).json()
    assert exp2["candidate"]["email"].startswith("erased-")
    assert exp2["candidate"]["full_name"] == "Erased Candidate"
    assert exp2["candidate"]["raw_cv_text"] == ""
    assert exp2["candidate"]["phone"] == ""


def test_fairness_score_ignores_name():
    kwargs = dict(
        job_must_haves="python, sql",
        job_nice_to_haves="docker",
        job_description="python sql backend",
        job_min_years=2,
        candidate_skills="python, sql, docker",
        candidate_years=4,
        candidate_summary="backend engineer python sql",
        candidate_raw_text="python sql docker 4 years of experience backend",
    )
    a = score_candidate(**kwargs, candidate_name="Alice Wonderland")
    b = score_candidate(**kwargs, candidate_name="Zzz Qqq")
    assert a["score"] == b["score"]
    assert a["components"] == b["components"]


def test_parse_cv_text_helper():
    parsed = parse_cv_text(
        "Marco Rossi\nmarco@example.com\nSkills: react, typescript, javascript\n3 years of experience"
    )
    assert parsed["email"] == "marco@example.com"
    assert "react" in parsed["skills"]

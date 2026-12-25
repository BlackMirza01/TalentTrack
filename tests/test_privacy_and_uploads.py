import pytest
from app import config
from app.ratelimit import AttemptLimiter
from app.services.email_outbox import write_email

CV = b"Nina Conti\nnina.conti@example.com\n+39 333 1112233\n5 years of experience\nSkills: python, fastapi, sql\n"


def _upload_cv(client, headers, email="nina.conti@example.com"):
    r = client.post(
        "/api/candidates/parse-cv",
        headers=headers,
        files={"file": ("cv.txt", CV, "text/plain")},
        data={"email": email, "full_name": "Nina Conti"},
    )
    assert r.status_code == 200, r.text
    return r.json()["candidate"]


def _backend_job(client):
    jobs = client.get("/api/jobs/public").json()
    return next(j for j in jobs if "Backend" in j["title"])


def _apply(client, job_id, email, **extra):
    data = {
        "job_id": job_id,
        "email": email,
        "full_name": extra.pop("full_name", "Someone Else"),
        "phone": extra.pop("phone", ""),
        "cover_letter": "hi",
        "consent_given": True,
        "ai_notice_ack": True,
        "cv_text": "Skills: excel",
    }
    data.update(extra)
    return client.post("/api/candidates/apply", data=data)


def test_recruiter_upload_does_not_record_consent(client, auth_header):
    cand = _upload_cv(client, auth_header)
    assert cand["consent_given"] is False
    assert cand["ai_notice_ack"] is False
    assert cand["retention_until"] is not None


def test_public_apply_cannot_overwrite_an_existing_profile(client, auth_header):
    cand = _upload_cv(client, auth_header)
    job = _backend_job(client)

    r = _apply(client, job["id"], cand["email"], full_name="Mallory", phone="000")
    assert r.status_code == 200, r.text

    after = client.get(f"/api/candidates/{cand['id']}", headers=auth_header).json()
    assert after["full_name"] == "Nina Conti"


def test_erase_deletes_uploaded_cv_and_ai_log_text(client, auth_header):
    cand = _upload_cv(client, auth_header)
    stored = config.UPLOADS_DIR / str(cand["id"])
    assert stored.is_dir() and any(stored.iterdir())

    job = _backend_job(client)
    applied = _apply(client, job["id"], cand["email"])
    assert applied.status_code == 200, applied.text
    apps = client.get(f"/api/applications?job_id={job['id']}", headers=auth_header).json()
    mine = next(a for a in apps if a["candidate_id"] == cand["id"])
    assert client.get(f"/api/applications/{mine['id']}/ai-logs", headers=auth_header).json()

    assert client.post(f"/api/gdpr/erase/{cand['id']}", headers=auth_header).status_code == 200

    assert not stored.exists()
    logs = client.get(f"/api/applications/{mine['id']}/ai-logs", headers=auth_header).json()
    assert logs and all(entry["explanation"] == "[erased]" for entry in logs)


def test_apply_rejects_malformed_email(client):
    job = _backend_job(client)
    r = _apply(client, job["id"], "a@b.com\nBcc: attacker@example.com")
    assert r.status_code == 422


def test_apply_rejects_unsupported_and_oversized_files(client, monkeypatch):
    job = _backend_job(client)
    base = {
        "job_id": job["id"],
        "email": "upload.test@example.com",
        "full_name": "Upload Test",
        "consent_given": True,
        "ai_notice_ack": True,
    }
    bad_type = client.post(
        "/api/candidates/apply", data=base, files={"file": ("cv.exe", b"MZ", "application/octet-stream")}
    )
    assert bad_type.status_code == 415

    monkeypatch.setattr(config.get_settings(), "max_upload_bytes", 100)
    too_big = client.post(
        "/api/candidates/apply", data=base, files={"file": ("cv.txt", b"x" * 500, "text/plain")}
    )
    assert too_big.status_code == 413


def test_apply_is_rate_limited(client, monkeypatch):
    monkeypatch.setattr("app.routers.candidates._apply_limiter", AttemptLimiter(2, 3600))
    job = _backend_job(client)
    statuses = [
        client.post("/api/candidates/apply", data={"job_id": job["id"], "email": "x@example.com", "full_name": "X",
                                                    "consent_given": False, "ai_notice_ack": False}).status_code
        for _ in range(3)
    ]
    assert statuses == [400, 400, 429]


@pytest.mark.parametrize("field", ["to", "subject"])
def test_outbox_headers_cannot_be_injected(client, field):
    kwargs = {"to": "a@example.com", "subject": "Hello", "body": "Body"}
    kwargs[field] = kwargs[field] + "\nBcc: attacker@example.com"
    path = write_email(**kwargs)
    header_block = path.read_text().split("\n\n", 1)[0]
    assert "\nBcc:" not in header_block

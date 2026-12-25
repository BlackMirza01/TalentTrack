from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..config import get_settings
from ..database import get_db
from ..models import AIDecisionLog, Application, Candidate, Job, PipelineStage, Role, User
from ..ratelimit import AttemptLimiter
from ..schemas import ApplyForm, CandidateOut, CandidateUpdate
from ..services import cv_storage
from ..services.cv_parse import parse_cv_file, parse_cv_text
from ..services.matching import score_candidate
from ..uploads import read_limited

router = APIRouter(prefix="/api/candidates", tags=["candidates"])


def _retention_date() -> date:
    return (datetime.utcnow() + timedelta(days=get_settings().retention_days_default)).date()


_apply_limiter = AttemptLimiter(get_settings().apply_max_per_hour, 3600)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


async def _stage_upload(file: UploadFile) -> Path:
    """Validate an uploaded CV and write it to a scratch path."""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in cv_storage.ALLOWED_CV_EXTENSIONS:
        raise HTTPException(415, "Unsupported file type; upload a PDF, DOCX or TXT file")
    data = await read_limited(file, get_settings().max_upload_bytes)
    if not data:
        raise HTTPException(400, "Empty file")
    path = cv_storage.incoming_path(suffix)
    path.write_bytes(data)
    return path


def _upsert_candidate_from_parse(
    db: Session,
    *,
    email: str,
    full_name: str,
    phone: str,
    parsed: dict,
    consent: bool,
    ai_notice: bool,
    cv_filename: str,
    overwrite: bool = True,
) -> Candidate:
    """Create or update a candidate from a parsed CV.

    With overwrite=False (public submissions) an existing profile is only topped up
    where fields are blank, so nobody can replace another person's data by typing
    their email address.
    """
    email = email.lower().strip()
    cand = db.query(Candidate).filter(Candidate.email == email).first()
    created = cand is None
    if cand is None:
        cand = Candidate(email=email, full_name=full_name)
        db.add(cand)

    if created or overwrite:
        cand.full_name = full_name or parsed.get("full_name") or cand.full_name
        cand.phone = phone or parsed.get("phone") or cand.phone
        cand.summary = parsed.get("summary") or cand.summary
        cand.skills = parsed.get("skills") or cand.skills
        cand.years_experience = parsed.get("years_experience") or cand.years_experience
        cand.education = parsed.get("education") or cand.education
        cand.raw_cv_text = parsed.get("raw_cv_text") or cand.raw_cv_text
        cand.cv_filename = cv_filename or cand.cv_filename
    else:
        cand.full_name = cand.full_name or full_name
        cand.phone = cand.phone or phone or parsed.get("phone") or ""
        cand.summary = cand.summary or parsed.get("summary") or ""
        cand.skills = cand.skills or parsed.get("skills") or ""
        cand.years_experience = cand.years_experience or parsed.get("years_experience") or 0.0
        cand.education = cand.education or parsed.get("education") or ""
        cand.raw_cv_text = cand.raw_cv_text or parsed.get("raw_cv_text") or ""
        cand.cv_filename = cand.cv_filename or cv_filename

    # Consent is recorded once, when the candidate gives it; later uploads never rewrite it.
    if consent and not cand.consent_given:
        cand.consent_given = True
        cand.consent_at = datetime.utcnow()
    if ai_notice and not cand.ai_notice_ack:
        cand.ai_notice_ack = True
    if cand.retention_until is None:
        cand.retention_until = _retention_date()
    cand.updated_at = datetime.utcnow()
    db.flush()
    return cand


@router.get("", response_model=list[CandidateOut])
def list_candidates(
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
    include_erased: bool = False,
):
    q = db.query(Candidate)
    if not include_erased:
        q = q.filter(Candidate.erased.is_(False))
    return q.order_by(Candidate.created_at.desc()).all()


@router.get("/{candidate_id}", response_model=CandidateOut)
def get_candidate(
    candidate_id: int,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
):
    cand = db.get(Candidate, candidate_id)
    if not cand or cand.erased:
        raise HTTPException(404, "Candidate not found")
    return cand


@router.patch("/{candidate_id}", response_model=CandidateOut)
def update_candidate(
    candidate_id: int,
    payload: CandidateUpdate,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(require_roles(Role.recruiter, Role.admin))],
):
    cand = db.get(Candidate, candidate_id)
    if not cand or cand.erased:
        raise HTTPException(404, "Candidate not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(cand, k, v)
    cand.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(cand)
    return cand


@router.post("/parse-cv")
async def parse_cv_endpoint(
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(require_roles(Role.recruiter, Role.admin))],
    file: UploadFile = File(...),
    email: str = Form(""),
    full_name: str = Form(""),
):
    """Upload a CV, parse it, create/merge candidate profile (editable afterwards).

    A recruiter uploading a CV does not record the candidate's consent: consent is
    only stored when the candidate submits the public application form.
    """
    tmp = await _stage_upload(file)
    try:
        parsed = parse_cv_file(tmp, fallback_email=email or None, fallback_name=full_name or None)
        if not parsed.get("email") and not email:
            raise HTTPException(400, "Could not find an email in the CV — please provide one")
        use_email = (email or parsed["email"]).lower()
        use_name = full_name or parsed.get("full_name") or "Candidate"

        cand = _upsert_candidate_from_parse(
            db,
            email=use_email,
            full_name=use_name,
            phone=parsed.get("phone") or "",
            parsed=parsed,
            consent=False,
            ai_notice=False,
            cv_filename=file.filename or tmp.name,
        )
        cv_storage.attach(tmp, cand.id)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    db.commit()
    db.refresh(cand)
    return {"candidate": CandidateOut.model_validate(cand), "parsed": parsed}


@router.post("/apply", response_model=CandidateOut)
async def public_apply(
    db: Annotated[Session, Depends(get_db)],
    request: Request,
    job_id: int = Form(...),
    email: str = Form(...),
    full_name: str = Form(...),
    phone: str = Form(""),
    cover_letter: str = Form(""),
    consent_given: str = Form(...),
    ai_notice_ack: str = Form(...),
    cv_text: str = Form(""),
    file: UploadFile | None = File(None),
):
    """Public apply form. Consent + AI notice required."""
    client_ip = request.client.host if request.client else "unknown"
    _apply_limiter.check(client_ip)
    _apply_limiter.record(client_ip)

    # FormData sends strings; accept a few truthy spellings
    def _truthy(v: str) -> bool:
        return str(v).strip().lower() in {"1", "true", "yes", "on"}

    if not _truthy(consent_given):
        raise HTTPException(400, "Consent is required to process your application")
    if not _truthy(ai_notice_ack):
        raise HTTPException(400, "Please acknowledge AI-assisted screening")
    if not _EMAIL_RE.match(email.strip()):
        raise HTTPException(422, "Please enter a valid email address")

    job = db.get(Job, job_id)
    if not job or not job.is_open:
        raise HTTPException(404, "Job not open")

    cv_filename = ""
    tmp: Path | None = None
    try:
        if file and file.filename:
            tmp = await _stage_upload(file)
            parsed = parse_cv_file(tmp, fallback_email=email, fallback_name=full_name)
            cv_filename = file.filename
        else:
            text = cv_text or f"{full_name}\n{email}\n{cover_letter}"
            parsed = parse_cv_text(text, fallback_email=email, fallback_name=full_name)

        cand = _upsert_candidate_from_parse(
            db,
            email=email,
            full_name=full_name,
            phone=phone,
            parsed=parsed,
            consent=True,
            ai_notice=True,
            cv_filename=cv_filename,
            overwrite=False,
        )
        if tmp is not None:
            cv_storage.attach(tmp, cand.id)
    except Exception:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
        raise

    existing = (
        db.query(Application)
        .filter(Application.job_id == job_id, Application.candidate_id == cand.id)
        .first()
    )
    if existing:
        db.commit()
        db.refresh(cand)
        return cand

    result = score_candidate(
        job_must_haves=job.must_haves,
        job_nice_to_haves=job.nice_to_haves,
        job_description=job.description,
        job_min_years=job.min_years_experience,
        candidate_skills=cand.skills,
        candidate_years=cand.years_experience,
        candidate_summary=cand.summary,
        candidate_raw_text=cand.raw_cv_text,
        candidate_name=cand.full_name,
    )
    app = Application(
        job_id=job.id,
        candidate_id=cand.id,
        stage=PipelineStage.applied,  # human moves stages — never auto-reject
        match_score=result["score"],
        match_explanation=result["explanation"],
        must_haves_met=result["must_haves_met"],
        cover_letter=cover_letter,
    )
    db.add(app)
    db.flush()
    db.add(
        AIDecisionLog(
            application_id=app.id,
            action="suggest_rank",
            score=result["score"],
            explanation=result["explanation"],
            auto_rejected=False,
        )
    )
    db.commit()
    db.refresh(cand)
    return cand


# keep ApplyForm import used for OpenAPI docs elsewhere
_ = ApplyForm

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from ..auth import require_roles
from ..database import get_db
from ..models import (
    AIDecisionLog,
    Application,
    Candidate,
    InterviewBooking,
    Note,
    Role,
    Scorecard,
    User,
)
from ..schemas import EraseResult, ExportPayload
from ..services import cv_storage

router = APIRouter(prefix="/api/gdpr", tags=["gdpr"])


@router.get("/export/{candidate_id}", response_model=ExportPayload)
def export_candidate(
    candidate_id: int,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(require_roles(Role.recruiter, Role.admin))],
):
    cand = db.get(Candidate, candidate_id)
    if not cand:
        raise HTTPException(404, "Candidate not found")

    apps = (
        db.query(Application)
        .options(joinedload(Application.notes), joinedload(Application.scorecards))
        .filter(Application.candidate_id == candidate_id)
        .all()
    )
    notes: list[dict[str, Any]] = []
    scorecards: list[dict[str, Any]] = []
    app_payload = []
    for a in apps:
        app_payload.append(
            {
                "id": a.id,
                "job_id": a.job_id,
                "stage": a.stage.value,
                "match_score": a.match_score,
                "match_explanation": a.match_explanation,
                "cover_letter": a.cover_letter,
                "created_at": a.created_at.isoformat(),
            }
        )
        for n in a.notes:
            notes.append(
                {"id": n.id, "application_id": a.id, "body": n.body, "created_at": n.created_at.isoformat()}
            )
        for s in a.scorecards:
            scorecards.append(
                {
                    "id": s.id,
                    "application_id": a.id,
                    "technical": s.technical,
                    "communication": s.communication,
                    "culture": s.culture,
                    "overall": s.overall,
                    "comments": s.comments,
                }
            )

    bookings = (
        db.query(InterviewBooking)
        .filter(InterviewBooking.application_id.in_([a.id for a in apps] or [-1]))
        .all()
    )
    return ExportPayload(
        candidate={
            "id": cand.id,
            "email": cand.email,
            "full_name": cand.full_name,
            "phone": cand.phone,
            "location": cand.location,
            "summary": cand.summary,
            "skills": cand.skills,
            "years_experience": cand.years_experience,
            "education": cand.education,
            "consent_given": cand.consent_given,
            "consent_at": cand.consent_at.isoformat() if cand.consent_at else None,
            "retention_until": cand.retention_until.isoformat() if cand.retention_until else None,
            "raw_cv_text": cand.raw_cv_text,
        },
        applications=app_payload,
        notes=notes,
        scorecards=scorecards,
        bookings=[
            {
                "id": b.id,
                "slot_id": b.slot_id,
                "application_id": b.application_id,
                "booked_at": b.booked_at.isoformat(),
            }
            for b in bookings
        ],
    )


@router.post("/erase/{candidate_id}", response_model=EraseResult)
def erase_candidate(
    candidate_id: int,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(require_roles(Role.admin, Role.recruiter))],
):
    """Soft-erase PII + wipe CV text / notes content. Keeps anonymous shell for audit."""
    cand = db.get(Candidate, candidate_id)
    if not cand:
        raise HTTPException(404, "Candidate not found")

    apps = db.query(Application).filter(Application.candidate_id == candidate_id).all()
    app_ids = [a.id for a in apps]

    if app_ids:
        for note in db.query(Note).filter(Note.application_id.in_(app_ids)).all():
            note.body = "[erased]"
        for sc in db.query(Scorecard).filter(Scorecard.application_id.in_(app_ids)).all():
            sc.comments = "[erased]"
        for b in db.query(InterviewBooking).filter(InterviewBooking.application_id.in_(app_ids)).all():
            b.candidate_email = "erased@erased.local"
        for a in apps:
            a.cover_letter = ""
            a.match_explanation = "[erased]"
        for entry in db.query(AIDecisionLog).filter(AIDecisionLog.application_id.in_(app_ids)).all():
            entry.explanation = "[erased]"

    cand.full_name = "Erased Candidate"
    cand.email = f"erased-{cand.id}@erased.local"
    cand.phone = ""
    cand.location = ""
    cand.summary = ""
    cand.skills = ""
    cand.education = ""
    cand.raw_cv_text = ""
    cand.cv_filename = ""
    cand.erased = True
    cand.updated_at = datetime.utcnow()

    db.commit()
    cv_storage.delete_all(candidate_id)
    return EraseResult(
        candidate_id=candidate_id,
        erased=True,
        message="Personal data wiped. Application shells retained for audit.",
    )

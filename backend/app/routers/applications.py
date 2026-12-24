from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import (
    AIDecisionLog,
    Application,
    Note,
    PipelineStage,
    Role,
    Scorecard,
    User,
)
from ..schemas import (
    AILogOut,
    ApplicationOut,
    NoteCreate,
    NoteOut,
    ScorecardCreate,
    ScorecardOut,
    StageUpdate,
)
from ..services.matching import score_candidate

router = APIRouter(prefix="/api/applications", tags=["applications"])


@router.get("", response_model=list[ApplicationOut])
def list_applications(
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
    job_id: int | None = None,
    stage: PipelineStage | None = None,
):
    q = db.query(Application).options(
        joinedload(Application.candidate),
        joinedload(Application.job),
    )
    if job_id is not None:
        q = q.filter(Application.job_id == job_id)
    if stage is not None:
        q = q.filter(Application.stage == stage)
    return q.order_by(Application.created_at.desc()).all()


@router.get("/pipeline")
def pipeline_board(
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
    job_id: int | None = None,
):
    """Kanban-ish grouping by stage."""
    q = db.query(Application).options(
        joinedload(Application.candidate),
        joinedload(Application.job),
    )
    if job_id is not None:
        q = q.filter(Application.job_id == job_id)
    apps = q.all()
    board: dict[str, list] = {s.value: [] for s in PipelineStage}
    for app in apps:
        if app.candidate and app.candidate.erased:
            continue
        board[app.stage.value].append(ApplicationOut.model_validate(app).model_dump())
    return board


@router.get("/{app_id}", response_model=ApplicationOut)
def get_application(
    app_id: int,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
):
    app = (
        db.query(Application)
        .options(joinedload(Application.candidate), joinedload(Application.job))
        .filter(Application.id == app_id)
        .first()
    )
    if not app:
        raise HTTPException(404, "Application not found")
    return app


@router.patch("/{app_id}/stage", response_model=ApplicationOut)
def update_stage(
    app_id: int,
    payload: StageUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(Role.recruiter, Role.hiring_manager, Role.admin))],
):
    """Human-only stage moves. Rejected is never set by AI."""
    app = db.get(Application, app_id)
    if not app:
        raise HTTPException(404, "Application not found")
    app.stage = payload.stage
    db.add(
        AIDecisionLog(
            application_id=app.id,
            action="human_stage_change",
            score=app.match_score or 0,
            explanation=f"{user.email} moved to {payload.stage.value}",
            auto_rejected=False,
        )
    )
    db.commit()
    db.refresh(app)
    return app


@router.post("/{app_id}/rescore", response_model=ApplicationOut)
def rescore(
    app_id: int,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(require_roles(Role.recruiter, Role.admin))],
):
    app = (
        db.query(Application)
        .options(joinedload(Application.candidate), joinedload(Application.job))
        .filter(Application.id == app_id)
        .first()
    )
    if not app or not app.candidate or not app.job:
        raise HTTPException(404, "Application not found")
    result = score_candidate(
        job_must_haves=app.job.must_haves,
        job_nice_to_haves=app.job.nice_to_haves,
        job_description=app.job.description,
        job_min_years=app.job.min_years_experience,
        candidate_skills=app.candidate.skills,
        candidate_years=app.candidate.years_experience,
        candidate_summary=app.candidate.summary,
        candidate_raw_text=app.candidate.raw_cv_text,
        candidate_name=app.candidate.full_name,
    )
    app.match_score = result["score"]
    app.match_explanation = result["explanation"]
    app.must_haves_met = result["must_haves_met"]
    # still Applied/whatever — never flip to rejected from scoring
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
    db.refresh(app)
    return app


@router.get("/{app_id}/notes", response_model=list[NoteOut])
def list_notes(
    app_id: int,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
):
    return db.query(Note).filter(Note.application_id == app_id).order_by(Note.created_at.desc()).all()


@router.post("/{app_id}/notes", response_model=NoteOut)
def add_note(
    app_id: int,
    payload: NoteCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(Role.recruiter, Role.hiring_manager, Role.admin))],
):
    if not db.get(Application, app_id):
        raise HTTPException(404, "Application not found")
    note = Note(application_id=app_id, author_id=user.id, body=payload.body)
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@router.get("/{app_id}/scorecards", response_model=list[ScorecardOut])
def list_scorecards(
    app_id: int,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
):
    return (
        db.query(Scorecard)
        .filter(Scorecard.application_id == app_id)
        .order_by(Scorecard.created_at.desc())
        .all()
    )


@router.post("/{app_id}/scorecards", response_model=ScorecardOut)
def add_scorecard(
    app_id: int,
    payload: ScorecardCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(Role.recruiter, Role.hiring_manager, Role.admin))],
):
    if not db.get(Application, app_id):
        raise HTTPException(404, "Application not found")
    sc = Scorecard(application_id=app_id, author_id=user.id, **payload.model_dump())
    db.add(sc)
    db.commit()
    db.refresh(sc)
    return sc


@router.get("/{app_id}/ai-logs", response_model=list[AILogOut])
def ai_logs(
    app_id: int,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
):
    return (
        db.query(AIDecisionLog)
        .filter(AIDecisionLog.application_id == app_id)
        .order_by(AIDecisionLog.created_at.desc())
        .all()
    )

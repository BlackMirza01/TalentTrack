from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import AIDecisionLog, Application, Job, Role, User
from ..schemas import MatchResult
from ..services.matching import score_candidate

router = APIRouter(prefix="/api/matching", tags=["matching"])


@router.post("/rank/{job_id}", response_model=list[MatchResult])
def rank_job(
    job_id: int,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(require_roles(Role.recruiter, Role.hiring_manager, Role.admin))],
):
    """Re-score everyone for a job. Filters must-haves into the explanation;
    does NOT auto-reject anyone."""
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    apps = (
        db.query(Application)
        .options(joinedload(Application.candidate))
        .filter(Application.job_id == job_id)
        .all()
    )
    results: list[MatchResult] = []
    for app in apps:
        cand = app.candidate
        if not cand or cand.erased:
            continue
        scored = score_candidate(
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
        app.match_score = scored["score"]
        app.match_explanation = scored["explanation"]
        app.must_haves_met = scored["must_haves_met"]
        # leave stage alone — AI suggests, humans decide
        db.add(
            AIDecisionLog(
                application_id=app.id,
                action="suggest_rank",
                score=scored["score"],
                explanation=scored["explanation"],
                auto_rejected=False,
            )
        )
        results.append(
            MatchResult(
                application_id=app.id,
                candidate_id=cand.id,
                candidate_name=cand.full_name,
                score=scored["score"],
                must_haves_met=scored["must_haves_met"],
                explanation=scored["explanation"],
                missing_must_haves=scored["missing_must_haves"],
            )
        )
    db.commit()
    results.sort(key=lambda r: (-r.must_haves_met, -r.score))
    return results

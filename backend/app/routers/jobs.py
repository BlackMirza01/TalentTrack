from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import Job, Role, User
from ..schemas import JobCreate, JobOut, JobUpdate

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("", response_model=list[JobOut])
def list_jobs(
    db: Annotated[Session, Depends(get_db)],
    open_only: bool = False,
    _user: User | None = Depends(get_current_user),
):
    q = db.query(Job)
    if open_only:
        q = q.filter(Job.is_open.is_(True))
    return q.order_by(Job.created_at.desc()).all()


@router.get("/public", response_model=list[JobOut])
def list_public_jobs(db: Annotated[Session, Depends(get_db)]):
    return db.query(Job).filter(Job.is_open.is_(True)).order_by(Job.title).all()


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Annotated[Session, Depends(get_db)]):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return job


@router.post("", response_model=JobOut)
def create_job(
    payload: JobCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(Role.recruiter, Role.admin))],
):
    job = Job(**payload.model_dump(), created_by_id=user.id)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.patch("/{job_id}", response_model=JobOut)
def update_job(
    job_id: int,
    payload: JobUpdate,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(require_roles(Role.recruiter, Role.hiring_manager, Role.admin))],
):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(job, k, v)
    db.commit()
    db.refresh(job)
    return job


@router.delete("/{job_id}")
def delete_job(
    job_id: int,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(require_roles(Role.admin))],
):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    db.delete(job)
    db.commit()
    return {"ok": True}

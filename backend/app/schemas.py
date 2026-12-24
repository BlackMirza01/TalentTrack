from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

from .models import PipelineStage, Role


# --- auth ---
class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Role
    full_name: str
    email: str  # allow *.local demo addresses


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: Role

    model_config = {"from_attributes": True}


# --- jobs ---
class JobCreate(BaseModel):
    title: str
    department: str = ""
    location: str = ""
    description: str = ""
    must_haves: str = ""  # "Python, SQL, FastAPI"
    nice_to_haves: str = ""
    min_years_experience: int = 0
    is_open: bool = True


class JobUpdate(BaseModel):
    title: str | None = None
    department: str | None = None
    location: str | None = None
    description: str | None = None
    must_haves: str | None = None
    nice_to_haves: str | None = None
    min_years_experience: int | None = None
    is_open: bool | None = None


class JobOut(BaseModel):
    id: int
    title: str
    department: str
    location: str
    description: str
    must_haves: str
    nice_to_haves: str
    min_years_experience: int
    is_open: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# --- candidates ---
class CandidateUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    location: str | None = None
    summary: str | None = None
    skills: str | None = None
    years_experience: float | None = None
    education: str | None = None


class CandidateOut(BaseModel):
    id: int
    email: str
    full_name: str
    phone: str
    location: str
    summary: str
    skills: str
    years_experience: float
    education: str
    cv_filename: str
    consent_given: bool
    ai_notice_ack: bool
    retention_until: date | None
    erased: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ApplyForm(BaseModel):
    job_id: int
    email: str
    full_name: str
    phone: str = ""
    cover_letter: str = ""
    consent_given: bool = Field(..., description="GDPR consent required")
    ai_notice_ack: bool = Field(..., description="Applicant acknowledges AI-assisted screening")


# --- applications / pipeline ---
class ApplicationOut(BaseModel):
    id: int
    job_id: int
    candidate_id: int
    stage: PipelineStage
    match_score: float | None
    match_explanation: str
    must_haves_met: bool
    cover_letter: str
    created_at: datetime
    candidate: CandidateOut | None = None
    job: JobOut | None = None

    model_config = {"from_attributes": True}


class StageUpdate(BaseModel):
    stage: PipelineStage


class NoteCreate(BaseModel):
    body: str


class NoteOut(BaseModel):
    id: int
    application_id: int
    author_id: int | None
    body: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ScorecardCreate(BaseModel):
    technical: int = Field(ge=1, le=5)
    communication: int = Field(ge=1, le=5)
    culture: int = Field(ge=1, le=5)
    overall: int = Field(ge=1, le=5)
    comments: str = ""


class ScorecardOut(BaseModel):
    id: int
    application_id: int
    author_id: int | None
    technical: int
    communication: int
    culture: int
    overall: int
    comments: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MatchResult(BaseModel):
    application_id: int
    candidate_id: int
    candidate_name: str
    score: float
    must_haves_met: bool
    explanation: str
    missing_must_haves: list[str]


class AILogOut(BaseModel):
    id: int
    application_id: int
    action: str
    score: float
    explanation: str
    auto_rejected: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# --- interviews ---
class SlotCreate(BaseModel):
    job_id: int
    starts_at: datetime
    ends_at: datetime
    interviewer: str = ""
    location: str = "Video call"
    application_id: int | None = None  # if set, mint a signed booking link for this app


class SlotOut(BaseModel):
    id: int
    job_id: int
    starts_at: datetime
    ends_at: datetime
    interviewer: str
    location: str
    is_booked: bool
    booking_token: str
    booking_url: str | None = None

    model_config = {"from_attributes": True}


class BookingRequest(BaseModel):
    token: str
    # optional: candidate confirms email matches
    email: str | None = None


class BookingOut(BaseModel):
    id: int
    slot_id: int
    application_id: int
    candidate_email: str
    booked_at: datetime
    confirmation_sent: bool
    starts_at: datetime | None = None
    ends_at: datetime | None = None

    model_config = {"from_attributes": True}


# --- GDPR ---
class ExportPayload(BaseModel):
    candidate: dict[str, Any]
    applications: list[dict[str, Any]]
    notes: list[dict[str, Any]]
    scorecards: list[dict[str, Any]]
    bookings: list[dict[str, Any]]


class EraseResult(BaseModel):
    candidate_id: int
    erased: bool
    message: str

"""Seed Demo Talent srl — ~8 jobs, ~40 candidates. Idempotent-ish."""

from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from .auth import hash_password
from .config import get_settings
from .models import (
    AIDecisionLog,
    Application,
    Candidate,
    InterviewSlot,
    Job,
    PipelineStage,
    Role,
    User,
)
from .services.matching import score_candidate

FIRST = [
    "Alex", "Sam", "Jordan", "Casey", "Riley", "Morgan", "Quinn", "Avery",
    "Jamie", "Taylor", "Cameron", "Drew", "Blake", "Reese", "Skyler",
    "Parker", "Rowan", "Sage", "Finley", "Hayden",
]
LAST = [
    "Rossi", "Bianchi", "Romano", "Ferrari", "Esposito", "Colombo", "Ricci",
    "Marino", "Greco", "Bruno", "Gallo", "Conti", "De Luca", "Costa", "Fontana",
    "Moretti", "Barbieri", "Lombardi", "Giordano", "Rizzo",
]

SKILL_POOLS = {
    "backend": ["python", "fastapi", "django", "sql", "postgresql", "docker", "redis", "git"],
    "frontend": ["javascript", "typescript", "react", "html", "css", "figma", "git"],
    "fullstack": ["python", "javascript", "react", "fastapi", "sql", "docker", "git"],
    "data": ["python", "sql", "pandas", "numpy", "machine learning", "tableau", "excel"],
    "devops": ["docker", "kubernetes", "aws", "terraform", "linux", "ci/cd", "python"],
    "mobile": ["swift", "kotlin", "java", "react", "git"],
    "hr": ["recruiting", "hr", "communication", "excel", "crm"],
    "sales": ["sales", "crm", "communication", "excel", "leadership"],
}

JOB_SPECS = [
    {
        "title": "Senior Backend Engineer",
        "department": "Engineering",
        "location": "Milan / Remote",
        "must_haves": "python, fastapi, sql",
        "nice_to_haves": "docker, redis, postgresql",
        "min_years_experience": 4,
        "description": "Build APIs and services for our ATS platform. Python, FastAPI, SQL.",
        "pool": "backend",
    },
    {
        "title": "Frontend Engineer",
        "department": "Engineering",
        "location": "Rome",
        "must_haves": "javascript, react, typescript",
        "nice_to_haves": "figma, css, html",
        "min_years_experience": 2,
        "description": "Ship polished React UIs. TypeScript preferred.",
        "pool": "frontend",
    },
    {
        "title": "Full-Stack Developer",
        "department": "Engineering",
        "location": "Remote EU",
        "must_haves": "python, react, sql",
        "nice_to_haves": "fastapi, docker, git",
        "min_years_experience": 3,
        "description": "Own features end-to-end across API and UI.",
        "pool": "fullstack",
    },
    {
        "title": "Data Analyst",
        "department": "Data",
        "location": "Milan",
        "must_haves": "sql, python, excel",
        "nice_to_haves": "tableau, pandas, communication",
        "min_years_experience": 2,
        "description": "Turn hiring funnel data into clear dashboards.",
        "pool": "data",
    },
    {
        "title": "DevOps Engineer",
        "department": "Platform",
        "location": "Turin / Hybrid",
        "must_haves": "docker, kubernetes, kubernetes",
        "nice_to_haves": "terraform, python, ci/cd",
        "min_years_experience": 3,
        "description": "Keep staging and prod boring. Containers + cloud.",
        "pool": "devops",
    },
    {
        "title": "Mobile Engineer",
        "department": "Engineering",
        "location": "Remote",
        "must_haves": "kotlin, java",
        "nice_to_haves": "swift, react, git",
        "min_years_experience": 2,
        "description": "Android-first mobile apps for candidates on the go.",
        "pool": "mobile",
    },
    {
        "title": "Talent Partner",
        "department": "People",
        "location": "Milan",
        "must_haves": "recruiting, communication",
        "nice_to_haves": "hr, excel, crm",
        "min_years_experience": 3,
        "description": "Run recruiting cycles with hiring managers.",
        "pool": "hr",
    },
    {
        "title": "Account Executive",
        "department": "Sales",
        "location": "Milan",
        "must_haves": "sales, communication",
        "nice_to_haves": "crm, leadership, excel",
        "min_years_experience": 2,
        "description": "Sell TalentTrack to mid-market HR teams.",
        "pool": "sales",
    },
]


def _cv_blob(name: str, email: str, skills: list[str], years: float, pool: str) -> str:
    return (
        f"{name}\n{email}\n+39 333 {1000000 + hash(email) % 9000000}\n\n"
        f"Summary: {pool} professional with {years:.0f} years of experience.\n"
        f"Skills: {', '.join(skills)}\n"
        f"Experience: {years:.0f} years of experience in {pool}.\n"
        f"Education: BSc Computer Science / related field\n"
        f"Worked on projects involving {', '.join(skills[:4])}.\n"
    )


def seed_all(db: Session, demo_password: str | None = None) -> None:
    settings = get_settings()
    if db.query(User).filter(User.email == "recruiter@talent.local").first():
        return  # already seeded

    demo_password = demo_password or os.environ.get("TALENT_DEMO_PASSWORD") or secrets.token_urlsafe(12)
    pw_hash = hash_password(demo_password)

    users = [
        User(
            email="recruiter@talent.local",
            full_name="Rita Recruiter",
            hashed_password=pw_hash,
            role=Role.recruiter,
        ),
        User(
            email="hm@talent.local",
            full_name="Hugo Manager",
            hashed_password=pw_hash,
            role=Role.hiring_manager,
        ),
        User(
            email="admin@talent.local",
            full_name="Ada Admin",
            hashed_password=pw_hash,
            role=Role.admin,
        ),
    ]
    db.add_all(users)
    db.flush()

    jobs: list[Job] = []
    for spec in JOB_SPECS:
        job = Job(
            title=spec["title"],
            department=spec["department"],
            location=spec["location"],
            description=spec["description"],
            must_haves=spec["must_haves"],
            nice_to_haves=spec["nice_to_haves"],
            min_years_experience=spec["min_years_experience"],
            is_open=True,
            created_by_id=users[0].id,
        )
        jobs.append(job)
    db.add_all(jobs)
    db.flush()

    # 40 synthetic candidates — 5 per job pool, with varying fit
    candidates: list[Candidate] = []
    for i in range(40):
        first = FIRST[i % len(FIRST)]
        last = LAST[i % len(LAST)]
        name = f"{first} {last}"
        email = f"{first.lower()}.{last.lower()}{i}@example.com"
        pool_key = JOB_SPECS[i % len(JOB_SPECS)]["pool"]
        base_skills = list(SKILL_POOLS[pool_key])
        # every 5th candidate is a weak match (drop must-haves)
        if i % 5 == 4:
            skills = base_skills[2:]  # drop first two
            years = 1.0
        elif i % 5 == 0:
            skills = base_skills + ["leadership", "agile"]
            years = 6.0 + (i % 3)
        else:
            skills = base_skills[:-1] if len(base_skills) > 3 else base_skills
            years = 2.0 + (i % 5)

        retention = (datetime.utcnow() + timedelta(days=settings.retention_days_default)).date()
        raw = _cv_blob(name, email, skills, years, pool_key)
        cand = Candidate(
            email=email,
            full_name=name,
            phone=f"+39 333 {1000000 + i}",
            location=["Milan", "Rome", "Turin", "Remote"][i % 4],
            summary=f"{pool_key} professional with {years:.0f}y experience.",
            skills=", ".join(skills),
            years_experience=years,
            education="BSc related field",
            raw_cv_text=raw,
            cv_filename=f"{first.lower()}_cv.txt",
            consent_given=True,
            consent_at=datetime.utcnow(),
            ai_notice_ack=True,
            retention_until=retention,
        )
        candidates.append(cand)
    db.add_all(candidates)
    db.flush()

    stages_cycle = [
        PipelineStage.applied,
        PipelineStage.screening,
        PipelineStage.interview,
        PipelineStage.applied,
        PipelineStage.offer,
    ]

    for i, cand in enumerate(candidates):
        job = jobs[i % len(jobs)]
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
        stage = stages_cycle[i % len(stages_cycle)]
        # never seed as rejected from AI — one human-rejected for demo variety
        if i == 39:
            stage = PipelineStage.rejected
        app = Application(
            job_id=job.id,
            candidate_id=cand.id,
            stage=stage,
            match_score=scored["score"],
            match_explanation=scored["explanation"],
            must_haves_met=scored["must_haves_met"],
            cover_letter=f"Excited to apply for {job.title}.",
        )
        db.add(app)
        db.flush()
        db.add(
            AIDecisionLog(
                application_id=app.id,
                action="suggest_rank",
                score=scored["score"],
                explanation=scored["explanation"],
                auto_rejected=False,
            )
        )

    # a few open interview slots on the first two jobs
    now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
    for j, job in enumerate(jobs[:2]):
        for k in range(3):
            start = now + timedelta(days=2 + j, hours=10 + k)
            db.add(
                InterviewSlot(
                    job_id=job.id,
                    starts_at=start,
                    ends_at=start + timedelta(hours=1),
                    interviewer="Hugo Manager",
                    location="Zoom",
                    booking_token=f"seed-slot-{j}-{k}",
                )
            )

    db.commit()

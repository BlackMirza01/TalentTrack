from __future__ import annotations

import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..auth import create_booking_token, decode_token, get_current_user, require_roles
from ..database import get_db
from ..models import Application, InterviewBooking, InterviewSlot, Role, User
from ..schemas import BookingOut, BookingRequest, SlotCreate, SlotOut
from ..services.email_outbox import write_email
from ..services.ics_util import build_ics

router = APIRouter(prefix="/api/interviews", tags=["interviews"])


def _slot_out(slot: InterviewSlot, application_id: int | None = None) -> SlotOut:
    url = None
    # booking_token on the slot is a random opaque id; JWT is minted per invite
    if application_id is not None:
        jwt_tok = create_booking_token(slot.id, application_id)
        url = f"/book/{jwt_tok}"
    return SlotOut(
        id=slot.id,
        job_id=slot.job_id,
        starts_at=slot.starts_at,
        ends_at=slot.ends_at,
        interviewer=slot.interviewer,
        location=slot.location,
        is_booked=slot.is_booked,
        booking_token=slot.booking_token,
        booking_url=url,
    )


@router.get("/slots", response_model=list[SlotOut])
def list_slots(
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
    job_id: int | None = None,
    available_only: bool = False,
):
    q = db.query(InterviewSlot)
    if job_id is not None:
        q = q.filter(InterviewSlot.job_id == job_id)
    if available_only:
        q = q.filter(InterviewSlot.is_booked.is_(False))
    return [_slot_out(s) for s in q.order_by(InterviewSlot.starts_at).all()]


@router.post("/slots", response_model=SlotOut)
def create_slot(
    payload: SlotCreate,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(require_roles(Role.recruiter, Role.admin))],
):
    if payload.ends_at <= payload.starts_at:
        raise HTTPException(400, "ends_at must be after starts_at")
    slot = InterviewSlot(
        job_id=payload.job_id,
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
        interviewer=payload.interviewer,
        location=payload.location,
        booking_token=secrets.token_urlsafe(16),
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)

    # optional: email a signed booking link to the candidate on this application
    if payload.application_id:
        app = (
            db.query(Application)
            .options(joinedload(Application.candidate))
            .filter(Application.id == payload.application_id)
            .first()
        )
        if app and app.candidate:
            jwt_tok = create_booking_token(slot.id, app.id)
            link = f"http://127.0.0.1:5204/book/{jwt_tok}"
            write_email(
                to=app.candidate.email,
                subject=f"Book your interview — slot #{slot.id}",
                body=(
                    f"Hi {app.candidate.full_name},\n\n"
                    f"Please pick this interview slot using the secure link below:\n{link}\n\n"
                    f"When: {slot.starts_at.isoformat()} – {slot.ends_at.isoformat()}\n"
                    f"Where: {slot.location}\n"
                ),
            )
            return _slot_out(slot, application_id=app.id)
    return _slot_out(slot)


@router.get("/booking/preview")
def preview_booking(token: str, db: Annotated[Session, Depends(get_db)]):
    """Public: decode signed link and show slot details if still free."""
    payload = decode_token(token)
    if payload.get("typ") != "booking":
        raise HTTPException(400, "Not a booking token")
    slot = db.get(InterviewSlot, int(payload["slot_id"]))
    app = db.get(Application, int(payload["application_id"]))
    if not slot or not app:
        raise HTTPException(404, "Invite not found")
    return {
        "slot_id": slot.id,
        "application_id": app.id,
        "starts_at": slot.starts_at,
        "ends_at": slot.ends_at,
        "location": slot.location,
        "interviewer": slot.interviewer,
        "is_booked": slot.is_booked,
        "job_id": slot.job_id,
    }


@router.post("/book", response_model=BookingOut)
def book_slot(
    payload: BookingRequest,
    db: Annotated[Session, Depends(get_db)],
):
    """Self-booking via signed link. Blocks double-booking."""
    data = decode_token(payload.token)
    if data.get("typ") != "booking":
        raise HTTPException(400, "Not a booking token")

    slot_id = int(data["slot_id"])
    application_id = int(data["application_id"])

    # lock-ish: re-read and check
    slot = db.get(InterviewSlot, slot_id)
    app = (
        db.query(Application)
        .options(joinedload(Application.candidate))
        .filter(Application.id == application_id)
        .first()
    )
    if not slot or not app or not app.candidate:
        raise HTTPException(404, "Invite not found")

    if payload.email and payload.email.lower() != app.candidate.email.lower():
        raise HTTPException(400, "Email does not match the invitation")

    if slot.is_booked or slot.booking is not None:
        raise HTTPException(409, "This slot is already booked")

    # also block if this application already booked another slot for same job
    existing = (
        db.query(InterviewBooking)
        .join(InterviewSlot)
        .filter(
            InterviewBooking.application_id == application_id,
            InterviewSlot.job_id == slot.job_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(409, "You already booked a slot for this job")

    booking = InterviewBooking(
        slot_id=slot.id,
        application_id=app.id,
        candidate_email=app.candidate.email,
    )
    slot.is_booked = True
    db.add(booking)
    try:
        db.flush()
    except IntegrityError:
        # Another request took the slot between our check and the insert.
        db.rollback()
        raise HTTPException(409, "This slot is already booked") from None

    ics = build_ics(
        uid=f"interview-{slot.id}-{booking.id}@talenttrack.local",
        summary=f"Interview — job #{slot.job_id}",
        description=f"Interview with {slot.interviewer or 'hiring team'}",
        starts_at=slot.starts_at,
        ends_at=slot.ends_at,
        location=slot.location,
        attendee=app.candidate.email,
    )
    write_email(
        to=app.candidate.email,
        subject="Interview confirmed",
        body=(
            f"Hi {app.candidate.full_name},\n\n"
            f"Your interview is confirmed.\n"
            f"When: {slot.starts_at.isoformat()} – {slot.ends_at.isoformat()}\n"
            f"Where: {slot.location}\n"
            f"Interviewer: {slot.interviewer or 'TBD'}\n\n"
            "A calendar invite is attached below.\n"
        ),
        attachment_name="interview.ics",
        attachment=ics,
    )
    booking.confirmation_sent = True
    db.commit()
    db.refresh(booking)

    return BookingOut(
        id=booking.id,
        slot_id=booking.slot_id,
        application_id=booking.application_id,
        candidate_email=booking.candidate_email,
        booked_at=booking.booked_at,
        confirmation_sent=booking.confirmation_sent,
        starts_at=slot.starts_at,
        ends_at=slot.ends_at,
    )

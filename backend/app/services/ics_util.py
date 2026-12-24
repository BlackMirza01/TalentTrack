"""Build a simple .ics invite. Prefer icalendar lib, else hand-roll."""

from __future__ import annotations

from datetime import datetime


def build_ics(
    *,
    uid: str,
    summary: str,
    description: str,
    starts_at: datetime,
    ends_at: datetime,
    location: str,
    organizer: str = "noreply@talent.local",
    attendee: str | None = None,
) -> str:
    try:
        from icalendar import Calendar, Event
        from icalendar import vCalAddress, vText

        cal = Calendar()
        cal.add("prodid", "-//TalentTrack//Interview//EN")
        cal.add("version", "2.0")
        event = Event()
        event.add("uid", uid)
        event.add("summary", summary)
        event.add("description", description)
        event.add("dtstart", starts_at)
        event.add("dtend", ends_at)
        event.add("location", location)
        event.add("dtstamp", datetime.utcnow())
        org = vCalAddress(f"MAILTO:{organizer}")
        org.params["cn"] = vText("TalentTrack")
        event["organizer"] = org
        if attendee:
            att = vCalAddress(f"MAILTO:{attendee}")
            att.params["ROLE"] = vText("REQ-PARTICIPANT")
            event.add("attendee", att, encode=0)
        cal.add_component(event)
        return cal.to_ical().decode("utf-8")
    except Exception:
        # minimal RFC5545-ish fallback
        def fmt(dt: datetime) -> str:
            return dt.strftime("%Y%m%dT%H%M%SZ")

        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//TalentTrack//Interview//EN",
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{fmt(datetime.utcnow())}",
            f"DTSTART:{fmt(starts_at)}",
            f"DTEND:{fmt(ends_at)}",
            f"SUMMARY:{summary}",
            f"DESCRIPTION:{description}",
            f"LOCATION:{location}",
            f"ORGANIZER:MAILTO:{organizer}",
        ]
        if attendee:
            lines.append(f"ATTENDEE:MAILTO:{attendee}")
        lines += ["END:VEVENT", "END:VCALENDAR", ""]
        return "\r\n".join(lines)

"""iCalendar export (RFC 5545). Google, Apple and Outlook calendars all import it."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from ..models import Item
from .schedule import item_leads


def _escape(value: str) -> str:
    return (value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", ""))


def _fold(line: str) -> str:
    """Lines may be at most 75 bytes; longer ones continue after a space."""
    chunks, current = [], ""
    for char in line:
        if len((current + char).encode()) > (75 if not chunks else 74):
            chunks.append(current)
            current = ""
        current += char
    return "\r\n ".join(chunks + [current])


def _utc(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def build(items: list[Item], tz: str) -> str:
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//SnapPlan//EN", "CALSCALE:GREGORIAN",
             "X-WR-CALNAME:SnapPlan"]
    stamp = _utc(datetime.now(timezone.utc))
    zone = ZoneInfo(tz)
    for item in items:
        lines += ["BEGIN:VEVENT", f"UID:item-{item.id}@snapplan", f"DTSTAMP:{stamp}"]
        if item.start_time:
            start = datetime.combine(item.date, item.start_time, zone)
            end = (datetime.combine(item.date, item.end_time, zone) if item.end_time
                   else start.astimezone(timezone.utc) + timedelta(hours=1))
            lines += [f"DTSTART:{_utc(start)}", f"DTEND:{_utc(end)}"]
        else:
            lines += [f"DTSTART;VALUE=DATE:{item.date:%Y%m%d}",
                      f"DTEND;VALUE=DATE:{item.date + timedelta(days=1):%Y%m%d}"]
        lines += [f"SUMMARY:{_escape(item.title)}", f"CATEGORIES:{item.category.upper()}"]
        if item.location:
            lines.append(f"LOCATION:{_escape(item.location)}")
        if item.description:
            lines.append(f"DESCRIPTION:{_escape(item.description)}")
        for lead in item_leads(item):
            lines += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_escape(item.title)}",
                      f"TRIGGER:-PT{lead}M", "END:VALARM"]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"

"""Fallback reader: Tesseract OCR plus plain rules. Works offline, reads one item per image."""
import io
import re
from dataclasses import dataclass
from datetime import date, time, timedelta

import pytesseract
from PIL import Image, ImageOps, ImageStat

MONTHS = {
    name: number
    for number, names in enumerate(
        ("jan january", "feb february", "mar march", "apr april", "may", "jun june", "jul july",
         "aug august", "sep sept september", "oct october", "nov november", "dec december"), 1)
    for name in names.split()
}
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_MONTH = "(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b\.?"

ISO = re.compile(r"\b(20\d\d)-(\d{1,2})-(\d{1,2})\b")
NUMERIC = re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](20\d\d|\d\d)\b")
DAY_MONTH = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?(?:\s+of)?\s+" + _MONTH + r"(?:,?\s+(20\d\d))?", re.I)
MONTH_DAY = re.compile(r"\b" + _MONTH + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!:)(?:,?\s+(20\d\d))?", re.I)
RELATIVE = re.compile(r"\b(today|tonight|tomorrow)\b", re.I)
WEEKDAY = re.compile(r"\b(" + "|".join(WEEKDAYS) + r")\b", re.I)

CLOCK = r"(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?"
TIME_RANGE = re.compile(r"\b" + CLOCK + r"\s*(?:-|–|—|to|until)\s*" + CLOCK + r"\b", re.I)
TIME_24 = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\s*(am|pm)?\b", re.I)
TIME_12 = re.compile(r"\b(1[0-2]|0?[1-9])\s*(am|pm)\b", re.I)

LOCATION_LABEL = re.compile(r"^\W*(?:location|venue|where|place|room)\s*[:\-]\s*(.+)$", re.I)
LOCATION_WORD = re.compile(r"\b(room|hall|auditorium|building|campus|library|cafe|lab|street|avenue|zoom|floor)\b", re.I)
CATEGORY_WORDS = (
    ("exam", r"\b(exam|examination|midterm|quiz|test)\b"),
    ("deadline", r"\b(due|deadline|submit|submission|assignment|homework|closes)\b"),
    ("event", r"\b(event|workshop|concert|party|festival|seminar|meetup|lecture|conference|club|"
              r"ticket|doors|live|join us|show|match|hackathon|night)\b"),
    ("task", r"\b(buy|call|pay|return|pick up|remember|don't forget|to-?do|appointment|book|read|watch)\b"),
)


@dataclass
class Line:
    text: str
    height: float


def read_lines(image_bytes: bytes) -> list[Line]:
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes))).convert("L")
    if image.width < 1400:
        ratio = 1400 / image.width
        image = image.resize((1400, round(image.height * ratio)))
    if ImageStat.Stat(image).mean[0] < 110:  # dark mode screenshot
        image = ImageOps.invert(image)
    data = pytesseract.image_to_data(
        ImageOps.autocontrast(image), config="--psm 4", timeout=40,
        output_type=pytesseract.Output.DICT,
    )
    rows: dict[tuple, list[tuple[str, int]]] = {}
    for i, word in enumerate(data["text"]):
        if word.strip() and float(data["conf"][i]) >= 35:
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            rows.setdefault(key, []).append((word.strip(), data["height"][i]))
    lines = []
    for words in rows.values():
        text = " ".join(w for w, _ in words)
        if len(re.sub(r"[\W_]", "", text)) >= 2:
            heights = sorted(h for _, h in words)
            lines.append(Line(text, heights[len(heights) // 2]))
    return lines


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _future(month: int, day: int, year: str | None, today: date) -> date | None:
    """No year printed means the next time that day comes round."""
    if year:
        return _safe_date(int(year), month, day)
    found = _safe_date(today.year, month, day)
    if found and found < today - timedelta(days=30):
        found = _safe_date(today.year + 1, month, day)
    return found


def find_date(text: str, today: date) -> date | None:
    if m := ISO.search(text):
        return _safe_date(int(m[1]), int(m[2]), int(m[3]))
    if m := NUMERIC.search(text):  # day first, as written in Azerbaijan and Europe
        year = int(m[3]) if len(m[3]) == 4 else 2000 + int(m[3])
        return _safe_date(year, int(m[2]), int(m[1]))
    if m := DAY_MONTH.search(text):
        return _future(MONTHS[m[2].lower()], int(m[1]), m[3], today)
    if m := MONTH_DAY.search(text):
        return _future(MONTHS[m[1].lower()], int(m[2]), m[3], today)
    if m := RELATIVE.search(text):
        return today + timedelta(days=1 if m[1].lower() == "tomorrow" else 0)
    if m := WEEKDAY.search(text):
        ahead = (WEEKDAYS.index(m[1].lower()) - today.weekday()) % 7
        return today + timedelta(days=ahead or 7)
    return None


def _clock(hour: str, minute: str | None, half: str | None) -> time | None:
    h, m = int(hour), int(minute or 0)
    if half:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if half.lower() == "pm" else 0)
    return time(h, m) if h < 24 and m < 60 else None


def find_times(text: str) -> tuple[time | None, time | None]:
    # Dates look like times ("20.12"), so take them out first.
    for pattern in (ISO, NUMERIC, DAY_MONTH, MONTH_DAY):
        text = pattern.sub(" ", text)
    for m in TIME_RANGE.finditer(text):
        if not (m[2] or m[3] or m[5] or m[6]):
            continue  # "5-10" alone is not a time
        start, end = _clock(m[1], m[2], m[3] or m[6]), _clock(m[4], m[5], m[6])
        if start and end and end > start:
            return start, end
    if m := TIME_24.search(text):
        return _clock(m[1], m[2], m[3]), None
    if m := TIME_12.search(text):
        return _clock(m[1], None, m[2]), None
    return None, None


def categorize(title: str, text: str) -> str:
    for source in (title, text):
        for category, pattern in CATEGORY_WORDS:
            if re.search(pattern, source, re.I):
                return category
    return "other"


def parse(lines: list[Line], today: date) -> dict:
    """Turns OCR lines into the same shape Gemini returns for one item."""
    has_date = [find_date(line.text, today) for line in lines]
    # A bare clock at the very top is the phone's status bar.
    if lines and not has_date[0] and re.match(r"^\W*\d{1,2}:\d{2}\b.{0,14}$", lines[0].text):
        lines, has_date = lines[1:], has_date[1:]

    index = next((i for i, d in enumerate(has_date) if d), None)
    start = end = None
    # The time is usually on the date's line or near it.
    order = sorted(range(len(lines)), key=lambda i: abs(i - (index or 0)))
    for i in order:
        start, end = find_times(lines[i].text)
        if start:
            break

    location = ""
    for line in lines:
        if m := LOCATION_LABEL.match(line.text):
            location = m[1].strip()
            break

    def is_detail(i: int) -> bool:
        return bool(has_date[i] or find_times(lines[i].text)[0] or lines[i].text == location
                    or LOCATION_LABEL.match(lines[i].text))

    # The biggest text that is not a date, time or labelled place is the title.
    pool = [i for i in range(len(lines)) if not is_detail(i)] or list(range(len(lines)))
    title = max((lines[i] for i in pool), key=lambda x: x.height).text if pool else ""
    if not location:  # no label: settle for a line that names a room or building
        location = next((line.text for line in lines if len(line.text) < 80 and line.text != title
                         and LOCATION_WORD.search(line.text) and not find_date(line.text, today)), "")
    text = "\n".join(line.text for line in lines)
    category = categorize(title, text)
    found = has_date[index] if index is not None else None
    days = (found - today).days if found else None
    if days is None:
        urgency = "high" if re.search(r"\b(urgent|asap|important)\b", text, re.I) else "low"
    elif days <= 3 or (days <= 7 and category in ("exam", "deadline")):
        urgency = "high"
    else:
        urgency = "medium" if days <= 14 or category in ("exam", "deadline") else "low"

    rest = " ".join(line.text for i, line in enumerate(lines) if line.text != title and not is_detail(i))
    return {
        "title": title, "category": category, "urgency": urgency,
        "date": found.isoformat() if found else None,
        "start_time": start.strftime("%H:%M") if start else None,
        "end_time": end.strftime("%H:%M") if end else None,
        "location": location, "description": rest[:300],
    }

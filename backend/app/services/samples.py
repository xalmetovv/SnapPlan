"""Example screenshots, drawn on request so their dates are always in the future."""
import io
from datetime import date, timedelta

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1500


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size)


def _day(value: date) -> str:
    return f"{value:%A}, {value.day} {value:%B} {value.year}"


def _canvas(background: str) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (W, H), background)
    return image, ImageDraw.Draw(image)


def _poster(today: date) -> Image.Image:
    image, d = _canvas("#3b1d8f")
    d.ellipse((680, -340, 1300, 280), fill="#ff7a59")
    d.ellipse((-220, 1120, 420, 1760), fill="#ffd166")
    d.text((80, 330), "STUDENT CLUB PRESENTS", font=_font(40), fill="#ffd166")
    d.text((76, 410), "Winter Jazz Night", font=_font(116), fill="white")
    d.text((80, 660), _day(today + timedelta(days=5)), font=_font(52), fill="white")
    d.text((80, 750), "19:00 - 22:00", font=_font(52), fill="white")
    d.text((80, 860), "Venue: Main Campus Auditorium", font=_font(46), fill="white")
    d.text((440, 1290), "Free entry with student card", font=_font(40), fill="white")
    return image


def _exam(today: date) -> Image.Image:
    image, d = _canvas("#f4f6f8")
    d.rectangle((0, 0, W, 170), fill="#0b4f6c")
    d.text((60, 58), "Course Portal", font=_font(48), fill="white")
    d.rounded_rectangle((50, 230, W - 50, 1130), 28, fill="white", outline="#d5dce2", width=3)
    d.text((100, 290), "Announcement", font=_font(36), fill="#6b7a86")
    d.text((100, 360), "Calculus II Midterm Exam", font=_font(68), fill="#14212b")
    d.text((100, 510), f"Date: {_day(today + timedelta(days=12))}", font=_font(44), fill="#14212b")
    d.text((100, 590), "Time: 10:00 - 12:00", font=_font(44), fill="#14212b")
    d.text((100, 670), "Room: B 204", font=_font(44), fill="#14212b")
    d.text((100, 800), "The exam covers integration techniques,", font=_font(40), fill="#3a4852")
    d.text((100, 860), "series and parametric curves.", font=_font(40), fill="#3a4852")
    d.text((100, 960), "Bring your student ID.", font=_font(40), fill="#3a4852")
    return image


def _deadline(today: date) -> Image.Image:
    image, d = _canvas("#ffffff")
    d.rectangle((0, 0, 18, H), fill="#c2410c")
    d.text((80, 120), "Software Engineering", font=_font(40), fill="#6b7280")
    d.text((80, 200), "Assignment 3: UML Diagrams", font=_font(66), fill="#111827")
    d.line((80, 320, W - 80, 320), fill="#e5e7eb", width=3)
    d.text((80, 380), f"Due {_day(today + timedelta(days=3))}", font=_font(46), fill="#c2410c")
    d.text((80, 460), "at 23:59", font=_font(46), fill="#c2410c")
    d.text((80, 600), "Submit one PDF with the class diagram", font=_font(40), fill="#374151")
    d.text((80, 660), "and two sequence diagrams.", font=_font(40), fill="#374151")
    d.text((80, 760), "Late work loses 10 points per day.", font=_font(40), fill="#374151")
    return image


def _chat(today: date) -> Image.Image:
    image, d = _canvas("#101418")
    d.text((60, 80), "Study group", font=_font(44), fill="#e6edf3")
    d.rounded_rectangle((60, 220, 960, 480), 36, fill="#26313b")
    d.text((110, 260), "Pick up the lab report", font=_font(60), fill="white")
    d.text((110, 360), "tomorrow at 15:30, Chemistry lab", font=_font(44), fill="white")
    d.rounded_rectangle((520, 560, 1020, 680), 36, fill="#1f6f54")
    d.text((570, 594), "ok, I will do it", font=_font(44), fill="white")
    return image


def _undated(today: date) -> Image.Image:
    image, d = _canvas("#fbf3e4")
    d.rounded_rectangle((300, 180, 780, 820), 16, fill="#1d3557")
    d.rectangle((300, 180, 340, 820), fill="#f1c453")
    d.text((90, 940), "Read Deep Work by Cal Newport", font=_font(62), fill="#22252b")
    d.text((90, 1050), "Recommended by our professor.", font=_font(42), fill="#444444")
    d.text((90, 1110), "Two copies are left to borrow.", font=_font(42), fill="#444444")
    return image


SAMPLES = {
    "event-poster": _poster, "exam-announcement": _exam, "assignment-deadline": _deadline,
    "chat-task": _chat, "book-without-date": _undated,
}


def render(name: str, today: date) -> bytes:
    buffer = io.BytesIO()
    SAMPLES[name](today).save(buffer, "PNG")
    return buffer.getvalue()

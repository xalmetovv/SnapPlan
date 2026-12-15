"""30 labelled test screenshots, drawn by code so that everybody measures the same images.

Each case: name, look, lines (size, text), and what a person would read from it.
"Today" is fixed, so "tomorrow" always means the same day.
"""
import io
from dataclasses import dataclass
from datetime import date

from PIL import Image, ImageDraw, ImageFilter, ImageFont

TODAY = date(2026, 12, 14)  # a Monday


@dataclass
class Case:
    name: str
    look: str
    lines: list[tuple[int, str]]
    category: str
    date: str | None
    time: str | None


CASES = [
    # Posters
    Case("poster-film", "poster", [(40, "FILM CLUB"), (110, "Open Air Cinema"), (52, "Saturday, 19 December 2026"), (52, "20:00"), (44, "Venue: Central Courtyard")], "event", "2026-12-19", "20:00"),
    Case("poster-hackathon", "poster", [(110, "Campus Hackathon"), (50, "January 16, 2027"), (50, "9:00 AM - 9:00 PM"), (44, "Building A, 3rd floor")], "event", "2027-01-16", "09:00"),
    Case("poster-career-fair", "poster", [(44, "Meet 40 employers"), (116, "Career Fair"), (52, "22.12.2026"), (52, "11:00 - 16:00"), (44, "Main Hall")], "event", "2026-12-22", "11:00"),
    Case("poster-no-year", "poster", [(110, "Debate Night"), (54, "18 December"), (54, "Doors open 18:30"), (40, "Free for students")], "event", "2026-12-18", "18:30"),
    Case("poster-charity-run", "poster", [(110, "Charity Run 5K"), (48, "Sunday 10 January 2027"), (48, "Start at 8:30"), (44, "Seaside Boulevard")], "event", "2027-01-10", "08:30"),
    Case("poster-two-times", "poster", [(40, "Registration from 17:00"), (110, "Robotics Workshop"), (50, "17 December 2026"), (50, "Starts 18:00, ends 20:00"), (40, "Lab 2")], "event", "2026-12-17", "18:00"),
    # Course portal
    Case("exam-physics", "portal", [(36, "Announcement"), (66, "Physics I Final Exam"), (44, "Date: Friday, 8 January 2027"), (44, "Time: 14:00 - 16:00"), (44, "Room: A 101")], "exam", "2027-01-08", "14:00"),
    Case("exam-quiz", "portal", [(60, "Quiz 4: Databases"), (42, "Wednesday, 23 December 2026, 09:30"), (40, "Covers normal forms and joins.")], "exam", "2026-12-23", "09:30"),
    Case("exam-us-date", "portal", [(60, "English Placement Test"), (42, "Dec 21, 2026 at 1:15 PM"), (40, "Language Center")], "exam", "2026-12-21", "13:15"),
    Case("exam-iso", "portal", [(36, "Schedule update"), (60, "Statistics midterm"), (42, "2027-01-12 10:00"), (40, "Bring a calculator.")], "exam", "2027-01-12", "10:00"),
    Case("exam-moved", "portal", [(60, "Chemistry exam moved"), (40, "Old date: 20 December 2026"), (40, "New date: 27 December 2026, 12:00"), (40, "Room C 12")], "exam", "2026-12-27", "12:00"),
    Case("exam-posted-date", "portal", [(32, "Posted 10 December 2026"), (60, "History oral exam"), (42, "Thursday, 24 December 2026"), (42, "From 11:30")], "exam", "2026-12-24", "11:30"),
    # Deadlines
    Case("deadline-essay", "page", [(60, "Essay 2: Globalisation"), (44, "Due Sunday, 20 December 2026 at 23:59"), (38, "Submit a PDF, 1500 words.")], "deadline", "2026-12-20", "23:59"),
    Case("deadline-scholarship", "page", [(60, "Spring Scholarship"), (44, "Applications close on 31 December 2026"), (38, "Send your transcript and one letter.")], "deadline", "2026-12-31", None),
    Case("deadline-homework", "page", [(60, "Homework 7"), (44, "Deadline: 16/12/2026 18:00"), (38, "Problems 4 to 12 on page 88.")], "deadline", "2026-12-16", "18:00"),
    Case("deadline-project", "page", [(38, "Software Engineering"), (60, "Term project report"), (44, "Submission closes Jan 5 at 5 PM")], "deadline", "2027-01-05", "17:00"),
    Case("deadline-fee", "page", [(60, "Tuition payment"), (44, "Pay by 15 January 2027"), (38, "Late payments are charged 2%.")], "deadline", "2027-01-15", None),
    # Chats, dark mode, with a phone status bar
    Case("chat-tomorrow", "chat", [(48, "Call the dentist"), (44, "tomorrow at 10:00")], "task", "2026-12-15", "10:00"),
    Case("chat-weekday", "chat", [(48, "Return the projector"), (44, "on Thursday before 16:00")], "task", "2026-12-17", "16:00"),
    Case("chat-meeting", "chat", [(48, "Team meeting"), (44, "Friday 15:00 on Zoom")], "event", "2026-12-18", "15:00"),
    Case("chat-birthday", "chat", [(48, "Birthday party for Leyla"), (44, "19 Dec, 7 pm, her place")], "event", "2026-12-19", "19:00"),
    Case("chat-tonight", "chat", [(48, "Study group tonight"), (44, "19:30 in the library")], "event", "2026-12-14", "19:30"),
    # Nothing to date: inventing one would be the worst mistake
    Case("note-book", "note", [(60, "Read Clean Code"), (40, "Recommended in the lecture.")], "task", None, None),
    Case("note-course", "note", [(60, "Free Python course"), (40, "12 lessons, 4.8 stars, beginner level")], "other", None, None),
    Case("note-gift", "note", [(60, "Buy a gift for Mum"), (40, "She liked the blue scarf.")], "task", None, None),
    # Photos of a noticeboard: tilted, soft, noisy
    Case("photo-concert", "photo", [(90, "Piano Concert"), (54, "20 December 2026"), (54, "19:00"), (44, "City Library Hall")], "event", "2026-12-20", "19:00"),
    Case("photo-exam", "photo", [(76, "Biology Exam"), (50, "Tuesday, 5 January 2027"), (50, "09:00 - 11:00"), (44, "Room 305")], "exam", "2027-01-05", "09:00"),
    # Azerbaijani: the OCR rules only know English words
    Case("az-exam", "portal", [(60, "Riyaziyyat imtahanı"), (44, "25 dekabr 2026, saat 10:00"), (40, "Otaq 204")], "exam", "2026-12-25", "10:00"),
    Case("az-event", "poster", [(100, "Yeni il konserti"), (50, "28 dekabr 2026"), (50, "18:00"), (44, "Filarmoniya")], "event", "2026-12-28", "18:00"),
    Case("az-deadline", "page", [(60, "Kurs işi"), (44, "Son tarix: 30.12.2026"), (38, "PDF formatında göndərin.")], "deadline", "2026-12-30", None),
]

LOOKS = {  # background, text, first line's y
    "poster": ("#3b1d8f", "#ffffff", 300), "portal": ("#ffffff", "#14212b", 260),
    "page": ("#fbfaf7", "#1f2937", 180), "chat": ("#101418", "#f3f6f9", 260),
    "note": ("#fff4c7", "#22252b", 420), "photo": ("#efe6d2", "#2a2320", 260),
}


def render(case: Case) -> bytes:
    background, ink, y = LOOKS[case.look]
    image = Image.new("RGB", (1080, 1350), background)
    draw = ImageDraw.Draw(image)
    if case.look == "portal":
        draw.rectangle((0, 0, 1080, 150), fill="#0b4f6c")
        draw.text((60, 50), "Course Portal", font=ImageFont.load_default(44), fill="white")
    if case.look == "chat":
        draw.text((60, 30), "21:47", font=ImageFont.load_default(34), fill=ink)
        draw.rounded_rectangle((40, 220, 1000, 440), 34, fill="#26313b")
    for size, text in case.lines:
        # Pillow's own font has no ə, ı or ş.
        font = ImageFont.truetype("DejaVuSans.ttf", size) if case.name.startswith("az-") else ImageFont.load_default(size)
        draw.text((80, y), text, font=font, fill=ink)
        y += round(size * 1.75)
    if case.look == "photo":
        image = image.rotate(2.5, expand=True, fillcolor="#6b5a45", resample=Image.BICUBIC)
        image = image.filter(ImageFilter.GaussianBlur(1.6))
        image = Image.blend(image, Image.effect_noise(image.size, 60).convert("RGB"), 0.18)
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()

"""The AI layer: content rules, fallbacks and the offline reader. No network is used."""
import json
from datetime import date, datetime, time, timedelta

import httpx
import pytest

from app.ai import features, gemini, ocr
from app.services import samples

TODAY = date(2026, 12, 15)  # a Tuesday
NOW = datetime(2026, 12, 15, 12, 0)


@pytest.fixture
def gemini_says(settings, monkeypatch):
    """Switches Gemini on and replaces the network with canned answers."""
    calls = []
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)

    def install(*answers):
        queue = list(answers)

        def post(url, **kwargs):
            calls.append(kwargs)
            answer = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(answer, int):
                return httpx.Response(answer, text="error")
            if isinstance(answer, Exception):
                raise answer
            text = answer if isinstance(answer, str) else json.dumps(answer)
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]})

        monkeypatch.setattr(gemini.httpx, "post", post)
        return calls

    return install


def raw(**changes) -> dict:
    return {"title": "Algebra exam", "category": "exam", "urgency": "high", "date": "2026-12-20",
            "start_time": "10:00", "end_time": "12:00", "location": "B 204", "description": "",
            "suggested_date": None, "suggestion_reason": "", **changes}


IMAGE = samples.render("exam-announcement", TODAY)


def test_gemini_answer_is_used(gemini_says):
    calls = gemini_says({"items": [raw(), raw(title="Physics exam", date="2026-12-22")]})
    items, provider, _ = features.extract(IMAGE, "image/png", TODAY, "Asia/Baku")
    assert provider == "gemini"
    assert [(i.title, i.date) for i in items] == [
        ("Algebra exam", date(2026, 12, 20)), ("Physics exam", date(2026, 12, 22))]
    assert "2026-12-15" in json.dumps(calls[0]["json"])
    assert calls[0]["headers"]["x-goog-api-key"] == "test-key"


@pytest.mark.parametrize("failure, attempts", [
    (429, 1), (500, 2), (400, 1), (httpx.ReadTimeout("slow"), 2), ("not json", 2),
    ({"items": [{"title": "half an answer"}]}, 2),
])
def test_every_failure_falls_back_to_ocr(gemini_says, failure, attempts):
    calls = gemini_says(failure)
    items, provider, stored = features.extract(IMAGE, "image/png", TODAY, "Asia/Baku")
    assert provider == "tesseract" and items[0].category == "exam"
    assert len(calls) == attempts
    assert stored["fallback_reason"] in ("quota", "error", "invalid")


def test_second_attempt_can_succeed(gemini_says):
    gemini_says(503, {"items": [raw()]})
    assert features.extract(IMAGE, "image/png", TODAY, "UTC")[1] == "gemini"


@pytest.mark.parametrize("change, field, expected", [
    ({"date": "2026-02-31"}, "date", None),
    ({"date": "1999-01-01"}, "date", None),
    ({"start_time": "25:00"}, "start_time", None),
    ({"end_time": "09:00"}, "end_time", None),
    ({"title": "  Algebra   exam "}, "title", "Algebra exam"),
    ({"date": None, "suggested_date": "2020-01-01", "suggestion_reason": "x"}, "suggested_date", date(2026, 12, 16)),
    ({"date": None, "suggested_date": "2026-12-18", "suggestion_reason": "Free day"}, "suggested_date", date(2026, 12, 18)),
])
def test_content_rules(change, field, expected):
    assert getattr(features.clean(raw(**change), TODAY), field) == expected


def test_item_without_title_is_dropped():
    assert features.clean(raw(title=" "), TODAY) is None


@pytest.mark.parametrize("text, expected", [
    ("20 December 2026", date(2026, 12, 20)), ("Dec 20th", date(2026, 12, 20)), ("December 20, 2027", date(2027, 12, 20)),
    ("5 January", date(2027, 1, 5)), ("05.12.2026", date(2026, 12, 5)), ("2026-12-31", date(2026, 12, 31)),
    ("see you tomorrow", date(2026, 12, 16)), ("next Friday", date(2026, 12, 18)), ("31 February 2027", None),
    ("chapter 5", None),
])
def test_find_date(text, expected):
    assert ocr.find_date(text, TODAY) == expected


@pytest.mark.parametrize("text, expected", [
    ("10:00 - 12:00", (time(10), time(12))), ("2:30 PM", (time(14, 30), None)), ("6-8 pm", (time(18), time(20))),
    ("12 AM", (time(0), None)), ("at 23:59", (time(23, 59), None)), ("20.12.2026", (None, None)), ("pages 5-10", (None, None)),
])
def test_find_times(text, expected):
    assert ocr.find_times(text) == expected


@pytest.mark.parametrize("name, title, category, days, start", [
    ("event-poster", "Winter Jazz Night", "event", 5, time(19)),
    ("exam-announcement", "Calculus II Midterm Exam", "exam", 12, time(10)),
    ("assignment-deadline", "Assignment 3: UML Diagrams", "deadline", 3, time(23, 59)),
    ("chat-task", "Pick up the lab report", "task", 1, time(15, 30)),
    ("book-without-date", "Read Deep Work by Cal Newport", "task", None, None),
])
def test_ocr_reads_the_samples(name, title, category, days, start):
    items, provider, _ = features.extract(samples.render(name, TODAY), "image/png", TODAY, "UTC")
    item = items[0]
    assert provider == "tesseract" and item.title == title
    assert item.category == category and item.start_time == start
    assert item.date == (TODAY + timedelta(days=days) if days else None)


def test_plan_from_gemini_is_checked(gemini_says):
    def session(day, start):
        return {"date": day, "start_time": start, "title": "Practice", "focus": "Solve problems"}
    gemini_says({"sessions": [session("2026-12-01", "18:00"), session("2026-12-20", "18:00"),
                              session("2026-12-17", "18:00"), session("2026-12-17", "18:30")]})
    busy = [(datetime(2026, 12, 17, 18), datetime(2026, 12, 17, 19))]
    sessions, provider = features.plan_exam("Exam", "", date(2026, 12, 20), [], 60, time(18), busy, NOW)
    assert provider == "gemini"
    # Past and exam-day sessions are dropped; clashes move to the next free slot.
    assert [(s.date.day, s.start) for s in sessions] == [(17, time(19)), (17, time(20))]


@pytest.mark.parametrize("days_left", [1, 2, 5, 30])
def test_rule_based_plan(days_left):
    exam_day = TODAY + timedelta(days=days_left)
    sessions, provider = features.plan_exam("Exam", "", exam_day, ["A", "B"], 60, time(18), [], NOW)
    assert provider == "rules"
    assert [s.title for s in sessions] == ["Study: A", "Study: B", "Practice problems", "Final review"]
    assert sessions[-1].date == exam_day - timedelta(days=1)
    assert len({(s.date, s.start) for s in sessions}) == 4


def test_plan_on_a_late_evening_before_the_exam():
    late = datetime(2026, 12, 15, 22, 50)
    assert features.plan_exam("Exam", "", date(2026, 12, 16), [], 60, time(18), [], late)[0] == []


def test_suggestion_must_be_in_range(gemini_says):
    gemini_says({"date": "2030-01-01", "reason": "Why not"})
    day, reason, provider = features.suggest_date("Book", "", "low", {date(2026, 12, 16): 3}, TODAY, None)
    assert provider == "rules" and TODAY < day <= TODAY + timedelta(days=14)

"""The functional requirements, checked through the REST API."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import app
from app.models import Item, Notification, Reminder, Screenshot
from app.services import samples, scheduler

from .conftest import PASSWORD, new_client

TODAY = datetime.now(ZoneInfo("Asia/Baku")).date()


def day(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


def add(client, **fields) -> dict:
    body = {"title": "Dentist", "date": day(5), "start_time": "10:00", **fields}
    response = client.post("/api/items", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def upload(client, *names):
    files = [("files", (f"{n}.png", samples.render(n, TODAY), "image/png")) for n in names]
    return client.post("/api/screenshots", files=files)


def fields(item: dict, **changes) -> dict:
    keys = ("title", "category", "urgency", "description", "location", "date", "start_time", "end_time")
    return {**{k: item[k] for k in keys}, **changes}


# FR-01

def test_register_login_logout(client):
    assert client.get("/api/auth/me").json()["email"] == "student@example.com"
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401
    wrong = client.post("/api/auth/login", json={"email": "student@example.com", "password": "nope"})
    assert wrong.status_code == 401
    right = client.post("/api/auth/login", json={"email": "Student@Example.com", "password": PASSWORD})
    assert right.status_code == 200
    assert "httponly" in right.headers["set-cookie"].lower()
    assert "password" not in right.text


def test_register_rejects_bad_input(client):
    again = {"email": "STUDENT@example.com", "name": "X", "password": PASSWORD}
    assert client.post("/api/auth/register", json=again).status_code == 409
    for bad in ({"email": "nope"}, {"password": "short"}, {"name": "  "}, {"timezone": "Mars/Base"}):
        body = {"email": "new@example.com", "name": "X", "password": PASSWORD, **bad}
        assert client.post("/api/auth/register", json=body).status_code == 422, bad


def test_ten_failed_logins_lock_the_account(client):
    body = {"email": "student@example.com", "password": "wrong"}
    codes = [client.post("/api/auth/login", json=body).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
    assert client.post("/api/auth/login", json={**body, "password": PASSWORD}).status_code == 429


# FR-02, FR-03, FR-04, FR-05, FR-06

def test_upload_review_confirm(client):
    result = upload(client, "exam-announcement", "event-poster").json()
    assert len(result["accepted"]) == 2 and result["rejected"] == []
    exam = result["accepted"][0]["items"][0]
    assert exam["status"] == "draft"
    assert (exam["category"], exam["date"], exam["start_time"]) == ("exam", day(12), "10:00:00")
    assert "Calculus II" in exam["title"] and "204" in exam["location"]

    assert client.get("/api/items?status=scheduled").json() == []  # nothing saved before review
    saved = client.post(f"/api/items/{exam['id']}/confirm", json=fields(exam, title="Calculus exam")).json()
    assert saved["status"] == "scheduled" and saved["title"] == "Calculus exam"

    poster = result["accepted"][1]["items"][0]
    assert client.post(f"/api/items/{poster['id']}/reject").json()["status"] == "rejected"
    assert [i["title"] for i in client.get("/api/items?status=scheduled").json()] == ["Calculus exam"]


def test_upload_refuses_bad_files(client):
    image = samples.render("chat-task", TODAY)
    files = [("files", ("a.png", image, "image/png")), ("files", ("again.png", image, "image/png")),
             ("files", ("fake.png", b"<script>alert(1)</script>", "image/png"))]
    result = client.post("/api/screenshots", files=files).json()
    assert len(result["accepted"]) == 1
    assert [r["reason"] for r in result["rejected"]] == ["Already uploaded", "Not a readable PNG or JPG image"]


def test_items_are_sorted_by_date(client):
    add(client, title="later", date=day(9))
    add(client, title="soon", date=day(2), start_time="15:00")
    add(client, title="sooner", date=day(2), start_time="09:00")
    assert [i["title"] for i in client.get("/api/items").json()] == ["sooner", "soon", "later"]


@pytest.mark.parametrize("bad", [
    {"title": " "}, {"date": None}, {"end_time": "09:00"}, {"category": "party"}, {"date": "2026-02-31"},
    {"leads": [-5]},
])
def test_item_input_is_validated(client, bad):
    body = {"title": "Dentist", "date": day(5), "start_time": "10:00", **bad}
    assert client.post("/api/items", json=body).status_code == 422


# FR-07, FR-08

def test_lead_times_set_the_reminders(client):
    item = add(client, leads=[1440, 60, 15])
    start = datetime.fromisoformat(item["starts_at"])
    assert start.astimezone(ZoneInfo("Asia/Baku")).hour == 10
    gaps = [(start - datetime.fromisoformat(r["due_at"])).total_seconds() / 60 for r in item["reminders"]]
    assert gaps == [1440, 60, 15]
    assert [r["lead_minutes"] for r in add(client, title="Default")["reminders"]] == [1440, 60]


def make_due(db, item_id, minutes_ago=0):
    reminder = db.scalar(select(Reminder).where(Reminder.item_id == item_id, Reminder.status == "pending"))
    reminder.due_at = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    db.commit()


def test_reminder_is_sent_exactly_once(client, db):
    item = add(client, location="Room 5", leads=[60])
    assert scheduler.send_due_reminders() == 0
    make_due(db, item["id"])
    assert scheduler.send_due_reminders() == 1
    assert scheduler.send_due_reminders() == 0
    inbox = client.get("/api/notifications").json()
    assert inbox["unread"] == 1
    assert inbox["notifications"][0]["title"] == "Dentist"
    assert "at 10:00 · Room 5" in inbox["notifications"][0]["body"]
    # An edit that does not move the item must not send it again.
    client.put(f"/api/items/{item['id']}", json=fields(item, title="Dentist visit"))
    assert scheduler.send_due_reminders() == 0
    client.post("/api/notifications/read")
    assert client.get("/api/notifications").json()["unread"] == 0


def test_moving_an_item_moves_its_reminder(client):
    item = add(client, leads=[60])
    moved = client.put(f"/api/items/{item['id']}", json=fields(item, date=day(8))).json()
    assert [r["lead_minutes"] for r in moved["reminders"]] == [60]
    assert moved["reminders"][0]["due_at"][:10] == day(8)


def test_item_added_late_still_gets_a_reminder(client):
    soon = datetime.now(ZoneInfo("Asia/Baku")) + timedelta(minutes=20)
    add(client, date=soon.date().isoformat(), start_time=soon.strftime("%H:%M"))
    assert scheduler.send_due_reminders() == 1


# FR-11

def test_done_stops_reminders_and_reopen_restores_them(client, db):
    item = add(client, leads=[60])
    done = client.post(f"/api/items/{item['id']}/done").json()
    assert done["status"] == "done" and done["reminders"][0]["status"] == "skipped"
    assert client.post(f"/api/items/{item['id']}/reopen").json()["reminders"][0]["status"] == "pending"


def test_snooze_holds_back_and_sends_later(client, db):
    item = add(client, leads=[60])
    make_due(db, item["id"])
    snoozed = client.post(f"/api/items/{item['id']}/snooze", json={"minutes": 30}).json()
    assert [(r["kind"], r["status"]) for r in snoozed["reminders"]] == [("lead", "skipped"), ("snooze", "pending")]
    assert scheduler.send_due_reminders() == 0
    db.expire_all()
    make_due(db, item["id"])
    assert scheduler.send_due_reminders() == 1


def test_delete_item(client):
    item = add(client)
    assert client.delete(f"/api/items/{item['id']}").status_code == 204
    assert client.get(f"/api/items/{item['id']}").status_code == 404


# FR-09

def test_exam_plan(client):
    exam = add(client, title="Physics exam", category="exam", date=day(10))
    add(client, title="Gym", date=day(3), start_time="18:00", end_time="19:30")
    plan = client.post(f"/api/items/{exam['id']}/plan", json={
        "topics": ["Waves", "Optics"], "session_minutes": 60, "preferred_time": "18:00"})
    assert plan.status_code == 201, plan.text
    sessions = plan.json()["sessions"]
    assert len(sessions) == 4
    assert all(day(0) <= s["date"] < exam["date"] for s in sessions)
    assert {"Study: Waves", "Study: Optics"} <= {s["title"] for s in sessions}
    for s in sessions:
        assert not (s["date"] == day(3) and s["start_time"] < "19:30" and s["end_time"] > "18:00")
    assert len(client.get("/api/items?category=study&status=scheduled").json()) == 4
    client.post(f"/api/items/{exam['id']}/plan", json={})  # a new plan replaces the old one
    assert len(client.get(f"/api/items?exam_id={exam['id']}").json()) == 5
    client.delete(f"/api/items/{exam['id']}")
    assert client.get("/api/items?category=study").json() == []


def test_plan_needs_a_future_exam(client):
    assert client.post(f"/api/items/{add(client)['id']}/plan", json={}).status_code == 422
    today = add(client, category="exam", date=day(0), start_time="23:59")
    assert client.post(f"/api/items/{today['id']}/plan", json={}).status_code == 422


# FR-10

def test_undated_screenshot_waits_in_the_inbox(client):
    item = upload(client, "book-without-date").json()["accepted"][0]["items"][0]
    assert item["status"] == "inbox" and item["date"] is None
    assert item["suggested_date"] >= day(0) and item["suggestion_reason"]
    other = client.post(f"/api/items/{item['id']}/suggest").json()
    assert other["suggested_date"] != item["suggested_date"]
    still = client.post(f"/api/items/{item['id']}/confirm", json=fields(item)).json()
    assert still["status"] == "inbox"
    saved = client.post(f"/api/items/{item['id']}/confirm", json=fields(item, date=other["suggested_date"])).json()
    assert saved["status"] == "scheduled"


# FR-12

def test_search_and_filter(client):
    upload(client, "event-poster")
    add(client, title="Maths homework", category="deadline", date=day(1))
    add(client, title="100% attendance", category="task", date=day(6))

    def titles(query):
        return [i["title"] for i in client.get(f"/api/items?{query}").json()]

    assert titles("q=MATHS") == ["Maths homework"]
    assert titles("q=100%25") == ["100% attendance"]
    assert titles("category=task") == ["100% attendance"]
    assert titles(f"status=scheduled&date_from={day(0)}&date_to={day(2)}") == ["Maths homework"]
    assert len(client.get("/api/screenshots?q=jazz&category=event&status=draft").json()) == 1
    assert client.get("/api/screenshots?category=exam").json() == []
    assert client.get(f"/api/screenshots?date_to={day(-1)}").json() == []
    assert len(client.get(f"/api/screenshots?date_from={day(0)}").json()) == 1


# FR-13

def test_deleting_a_screenshot_removes_everything(client, db, settings):
    shot = upload(client, "exam-announcement").json()["accepted"][0]
    exam = client.post(f"/api/items/{shot['items'][0]['id']}/confirm", json=fields(shot["items"][0])).json()
    client.post(f"/api/items/{exam['id']}/plan", json={})
    make_due(db, exam["id"])
    scheduler.send_due_reminders()
    path = settings.upload_dir / db.get(Screenshot, shot["id"]).file_path
    assert path.exists()
    assert client.delete(f"/api/screenshots/{shot['id']}").status_code == 204
    assert not path.exists()
    for table in (Screenshot, Item, Reminder, Notification):
        assert db.scalar(select(func.count()).select_from(table)) == 0, table


# FR-14

def test_users_cannot_reach_each_others_data(client, stranger):
    shot = upload(client, "exam-announcement").json()["accepted"][0]
    item = shot["items"][0]
    for method, path, body in [
        ("GET", f"/api/screenshots/{shot['id']}", None),
        ("GET", f"/api/screenshots/{shot['id']}/image", None),
        ("POST", f"/api/screenshots/{shot['id']}/retry", None),
        ("DELETE", f"/api/screenshots/{shot['id']}", None),
        ("GET", f"/api/items/{item['id']}", None),
        ("PUT", f"/api/items/{item['id']}", fields(item)),
        ("POST", f"/api/items/{item['id']}/confirm", fields(item)),
        ("POST", f"/api/items/{item['id']}/reject", None),
        ("POST", f"/api/items/{item['id']}/done", None),
        ("POST", f"/api/items/{item['id']}/snooze", {"minutes": 5}),
        ("POST", f"/api/items/{item['id']}/plan", {}),
        ("DELETE", f"/api/items/{item['id']}", None),
        ("POST", "/api/items", {"title": "x", "date": day(1), "screenshot_id": shot["id"]}),
    ]:
        assert stranger.request(method, path, json=body).status_code == 404, (method, path)
    assert stranger.get("/api/items").json() == []
    assert stranger.get("/api/screenshots").json() == []
    assert client.get(f"/api/items/{item['id']}").status_code == 200


# FR-15

def test_every_route_is_documented_and_needs_a_login():
    anonymous = TestClient(app)
    public = {"/api/auth/register", "/api/auth/login", "/api/auth/logout", "/health"}
    paths = anonymous.get("/api/openapi.json").json()["paths"]
    assert len(paths) > 20
    for path, methods in paths.items():
        if path in public:
            continue
        for method in methods:
            url = path.replace("{name}", "x")
            for name in ("item_id", "screenshot_id"):
                url = url.replace("{" + name + "}", "1")
            assert anonymous.request(method, url).status_code == 401, (method, path)


# FR-16

def test_daily_summary(client, db):
    assert client.get("/api/summary").json() is None
    add(client, title="Lab report", date=day(0), start_time="23:50")
    add(client, title="Chess club", date=day(2))
    add(client, title="Far away", date=day(9))
    text = client.post("/api/summary").json()["content"]
    assert "Lab report" in text and "Chess club" in text and "Far away" not in text


def test_daily_summary_is_sent_once_at_the_chosen_hour(client):
    add(client, title="Lab report", date=day(1))
    hour = datetime.now(ZoneInfo("Asia/Baku")).hour
    client.patch("/api/auth/me", json={"summary_hour": (hour + 5) % 24})
    scheduler.send_daily_summaries()
    if (hour + 5) < 24:
        assert client.get("/api/notifications").json()["unread"] == 0
    client.patch("/api/auth/me", json={"summary_hour": hour})
    scheduler.send_daily_summaries()
    scheduler.send_daily_summaries()
    kinds = [n["kind"] for n in client.get("/api/notifications").json()["notifications"]]
    assert kinds == ["summary"]


# FR-17

def test_calendar_export(client):
    add(client, title="Review; chapters 1, 2", location="Room 5", end_time="11:30", leads=[60])
    add(client, title="Whole day", start_time=None)
    response = client.get("/api/items/export.ics")
    assert response.headers["content-type"].startswith("text/calendar")
    text = response.text
    stamp = day(5).replace("-", "")
    assert f"DTSTART:{stamp}T060000Z" in text and f"DTEND:{stamp}T073000Z" in text  # Baku is UTC+4
    assert f"DTSTART;VALUE=DATE:{stamp}" in text
    assert "SUMMARY:Review\\; chapters 1\\, 2" in text and "TRIGGER:-PT60M" in text
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))


# Account and system

def test_timezone_change_keeps_wall_clock_times(client):
    item = add(client)
    client.patch("/api/auth/me", json={"timezone": "UTC"})
    after = client.get(f"/api/items/{item['id']}").json()
    assert after["start_time"] == item["start_time"]
    moved = datetime.fromisoformat(after["starts_at"]) - datetime.fromisoformat(item["starts_at"])
    assert moved == timedelta(hours=4)


def test_push_only_accepts_real_push_services(client):
    keys = {"p256dh": "B" * 87, "auth": "a" * 22}
    for url, code in [("https://fcm.googleapis.com/fcm/send/abc", 204), ("http://fcm.googleapis.com/x", 422),
                      ("https://backend:8000/", 422), ("https://evil.com/fcm.googleapis.com", 422)]:
        assert client.post("/api/push/subscribe", json={"endpoint": url, "keys": keys}).status_code == code


def test_health_and_metrics(client):
    scheduler.check_health()
    assert client.get("/health").json()["database"] == "up"
    text = client.get("/metrics").text
    assert "snapplan_db_consecutive_failures 0.0" in text
    assert 'route="/api/auth/register"' in text

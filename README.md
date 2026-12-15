# SnapPlan

SnapPlan turns screenshots of deadlines, exams, meetings and notes into a calendar with reminders.
Upload a screenshot, check what was read from it, confirm, and SnapPlan reminds you in time.

Team Snap Squad: Nazim Aliyev, Abdulaziz Khalmetov, Nihat Abdullayev. CSCI 3509.

## Run it

You need Docker Desktop, and it has to be running. In this folder:

```powershell
docker-compose up -d --build
```

The first build takes several minutes. Then open:

| What | Address | Login |
| --- | --- | --- |
| SnapPlan | http://localhost:3000 | create an account |
| API documentation | http://localhost:3000/api/docs | |
| Grafana (dashboard and alerts) | http://localhost:3001 | `admin` / `snapplan-local` |
| Prometheus | http://localhost:9090 | |

Stop it with `docker-compose down`. Accounts and screenshots are kept; `docker-compose down -v` deletes them for good.

If `docker-compose` is not found, use `docker compose` (with a space).

## Gemini and Telegram

The app runs without any keys. To switch these on, copy `.env.example` to `.env`, fill in the values and run
`docker-compose up -d` again. `.env` is ignored by Git.

- **`GEMINI_API_KEY`** (from [Google AI Studio](https://aistudio.google.com/apikey)): Gemini reads the screenshots and
  writes the exam plans and daily summary. Without it, Tesseract OCR reads the text and fixed rules do the rest.
  OCR is clearly less accurate, especially on photos and chat screenshots.
- **`TELEGRAM_BOT_TOKEN`** and **`TELEGRAM_CHAT_ID`**: Grafana sends its alerts there. Create the bot with
  @BotFather and add it to your group or channel.

With a Gemini key, the screenshots you upload are sent to Google. Without one, they stay on this computer.

## Where each requirement is

| Requirement | In the app |
| --- | --- |
| FR-01 Register, log in | Start page |
| FR-02 Upload one or more PNG/JPG | Add, on every page |
| FR-03, FR-04 Read, classify, rate urgency | After each upload, `backend/app/ai` |
| FR-05 Review, edit, confirm, reject | Review |
| FR-06 Calendar and upcoming list | Schedule |
| FR-07, FR-08 Reminders and lead times | Each item; default times in Settings |
| FR-09 Exam preparation plan | Open an exam |
| FR-10 Inbox with suggested dates | Inbox |
| FR-11 Done, snooze, delete | Each item |
| FR-12 Search and filter | Library |
| FR-13 Delete a screenshot and its data | Library |
| FR-14 Private to each user | Every query; tested in `backend/tests/test_api.py` |
| FR-15 Documented REST API | `/api/docs` |
| FR-16 Daily summary | Home |
| FR-17 .ics and Google Calendar | Settings and each item |

Reminders show up in the app while it is open. Turn on notifications in Settings to also get them when it is closed.

## Monitoring

Prometheus collects the numbers, Grafana checks them against ten rules and sends messages to Telegram.
The rules and the reason for each limit are in `monitoring/grafana/provisioning/alerting/rules.yml`.

To see a live alert:

| Do this | Alert | After about |
| --- | --- | --- |
| `docker-compose stop backend` | backend is DOWN | 2 minutes |
| `docker-compose stop db` | Cannot connect to PostgreSQL | 1 minute |
| Enter a wrong password 10 times for one account | Possible password attack | 30 seconds |

Start the service again with `docker-compose up -d` and a `[RESOLVED]` message follows.

## Tests

```powershell
docker-compose run --rm backend pytest
```

They use a separate database, `snapplan_test`, and never touch your data. GitHub Actions runs the same tests, builds
the web app and starts the whole stack on every pull request.

## How well the AI reads

`backend/eval` holds 30 labelled test screenshots (posters, course portal, deadlines, chats, photos, undated notes,
three in Azerbaijani). They are drawn by code, so everybody measures the same images.

```powershell
docker-compose run --rm backend python -m eval.run
```

This measures Gemini when a key is set. Add `--ocr` to measure the fallback alone, and `--pause 7` if the free tier
refuses calls. The fallback, measured on 15 December 2026: date 26/30, time 28/30, category 21/30, all three right
19/30, no invented dates, 0.3 s per screenshot (median).

## Structure

```
backend/      FastAPI, database models, AI and OCR, reminder scheduler, tests
frontend/     React app (Vite, Tailwind, shadcn/ui), installable as a PWA
monitoring/   Prometheus settings, Grafana dashboard and alert rules
```

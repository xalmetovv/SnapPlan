"""Everything Prometheus scrapes from /metrics. The alert rules live in monitoring/."""
from prometheus_client import Counter, Gauge, Histogram

# System
HTTP_REQUESTS = Counter("snapplan_http_requests_total", "API responses", ["method", "route", "status"])
HTTP_SECONDS = Histogram(
    "snapplan_http_request_seconds", "API response time", ["method", "route"],
    buckets=(.01, .025, .05, .1, .25, .5, 1, 2, 3, 5, 10, 30),
)
DB_FAILURES = Gauge("snapplan_db_consecutive_failures", "Database checks failed in a row")
DISK_FREE = Gauge("snapplan_disk_free_ratio", "Free share of the screenshot disk (0-1)")
HEARTBEAT = Gauge("snapplan_scheduler_heartbeat_timestamp", "Unix time of the last scheduler tick")
OVERDUE = Gauge("snapplan_reminders_overdue", "Reminders unsent 5+ minutes after their due time")
FAILED_LOGINS = Gauge("snapplan_failed_logins_5m", "Failed logins in the last 5 minutes", ["user_id"])

# Business
SCREENSHOTS = Counter("snapplan_screenshots_uploaded_total", "Screenshots accepted")
ITEMS_CONFIRMED = Counter("snapplan_items_confirmed_total", "Items added to a schedule")
REMINDERS_SENT = Counter("snapplan_reminders_sent_total", "Reminders delivered")

# AI
AI_CALLS = Counter("snapplan_ai_calls_total", "Gemini calls", ["operation", "outcome"])
AI_SECONDS = Histogram(
    "snapplan_ai_call_seconds", "Gemini response time", ["operation"],
    buckets=(.5, 1, 2, 3, 5, 8, 13, 20, 30, 45, 60),
)
AI_FALLBACKS = Counter("snapplan_ai_fallbacks_total", "Work done without Gemini", ["operation", "reason"])

# Series must exist at zero, or Prometheus misses the first increase.
for _op in ("extract", "plan", "suggest", "summary"):
    for _outcome in ("ok", "error", "invalid", "quota"):
        AI_CALLS.labels(_op, _outcome)

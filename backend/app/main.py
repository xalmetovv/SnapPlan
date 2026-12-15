import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy.exc import OperationalError

from . import metrics
from .config import get_settings
from .routers import auth, items, notifications, screenshots
from .services import extraction, scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("apscheduler").setLevel(logging.WARNING)
log = logging.getLogger("snapplan")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    log.info("starting; screenshots are read by %s",
             settings.gemini_model if settings.gemini_api_key else "Tesseract (no GEMINI_API_KEY set)")
    jobs = None
    if settings.run_scheduler:
        extraction.resume_unfinished()
        jobs = scheduler.start()
    yield
    if jobs:
        jobs.shutdown(wait=False)


app = FastAPI(
    title="SnapPlan API", version="1.0.0", lifespan=lifespan,
    description="Turns screenshots into a schedule. Log in with `/api/auth/login` first; "
                "the session cookie then works for every request on this page.",
    docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json",
)
for module in (auth, screenshots, items, notifications):
    app.include_router(module.router)


@app.middleware("http")
async def observe(request: Request, call_next):
    """Times and counts every API response, and turns crashes into a clean 500."""
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except OperationalError:
        log.error("%s %s: database unavailable", request.method, request.url.path)
        response = JSONResponse({"detail": "The database is not available. Try again shortly."}, 503)
    except Exception:
        log.exception("%s %s failed", request.method, request.url.path)
        response = JSONResponse({"detail": "Something went wrong on our side."}, 500)
    if request.url.path.startswith("/api"):
        route = getattr(request.scope.get("route"), "path", "unmatched")
        seconds = time.perf_counter() - started
        metrics.HTTP_REQUESTS.labels(request.method, route, str(response.status_code)).inc()
        metrics.HTTP_SECONDS.labels(request.method, route).observe(seconds)
        log.info("%s %s %s %.0fms", request.method, request.url.path, response.status_code, seconds * 1000)
    return response


@app.get("/health", tags=["System"])
def health():
    """Answers 200 while the backend runs; the body says how its parts are doing."""
    parts = {"database": scheduler.state["database"], "scheduler": scheduler.scheduler_alive()}
    return {"status": "ok" if all(parts.values()) else "degraded",
            **{name: "up" if ok else "down" for name, ok in parts.items()}}


@app.get("/metrics", include_in_schema=False)
def prometheus():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

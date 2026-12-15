import secrets
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://snapplan:snapplan-local@localhost:5432/snapplan"
    data_dir: Path = Path("/data")
    jwt_secret: str = ""
    jwt_hours: int = 24 * 7
    cookie_secure: bool = False

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_timeout_seconds: float = 45

    max_upload_mb: int = 15
    max_files_per_upload: int = 20
    login_max_failures: int = 10
    login_window_minutes: int = 5
    vapid_subject: str = "mailto:snapplan@example.com"

    run_scheduler: bool = True
    # Tests set this to run AI jobs inline instead of in the background pool.
    inline_jobs: bool = False

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "screenshots"

    @property
    def secret_dir(self) -> Path:
        return self.data_dir / "secrets"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.secret_dir.mkdir(parents=True, exist_ok=True)
    if not settings.jwt_secret:
        path = settings.secret_dir / "jwt.key"
        if not path.exists():
            path.write_text(secrets.token_urlsafe(48))
            path.chmod(0o600)
        settings.jwt_secret = path.read_text().strip()
    return settings

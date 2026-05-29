import os
from pathlib import Path


def _path_from_env(name: str, default: Path) -> Path:
    value = os.getenv(name)
    if not value:
        return default
    return Path(value).expanduser().resolve()


def _list_from_env(name: str, default: list[str]) -> list[str]:
    value = os.getenv(name)
    if not value:
        return default
    return [item.strip() for item in value.split(",") if item.strip()]


BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BASE_DIR.parent
RUNTIME_DIR = PROJECT_DIR / "runtime"
DATA_DIR = _path_from_env("DATA_DIR", RUNTIME_DIR / "data")
STORAGE_DIR = _path_from_env("STORAGE_DIR", RUNTIME_DIR / "storage")
AUDIO_DIR = STORAGE_DIR / "audio"
REPORT_DIR = STORAGE_DIR / "reports"
LOG_DIR = STORAGE_DIR / "logs"
DB_PATH = _path_from_env("DB_PATH", DATA_DIR / "app.db")
SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-key-in-production")
TOKEN_EXPIRE_HOURS = int(os.getenv("TOKEN_EXPIRE_HOURS", "24"))
CORS_ORIGINS = _list_from_env(
    "CORS_ORIGINS",
    [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8080",
        "http://localhost:8080",
    ],
)

for path in [DATA_DIR, STORAGE_DIR, AUDIO_DIR, REPORT_DIR, LOG_DIR, DB_PATH.parent]:
    path.mkdir(parents=True, exist_ok=True)

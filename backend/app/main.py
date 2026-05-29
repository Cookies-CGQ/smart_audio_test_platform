import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import audio, auth, devices, reports, serial_debug, test_cases, test_plans, test_runs, users
from .database import Base, SessionLocal, engine
from .runtime import ws_hub
from .models import TestRun
from datetime import datetime
from .config import CORS_ORIGINS

Base.metadata.create_all(bind=engine)


def _column_names(table_name: str) -> set[str]:
    with engine.begin() as conn:
        rows = conn.exec_driver_sql(f"PRAGMA table_info({table_name})").fetchall()
    return {row[1] for row in rows}


def _apply_lightweight_sqlite_migrations() -> None:
    """Keep existing V1 SQLite databases usable after adding small fields.

    This is intentionally conservative. A future production release can replace it
    with Alembic migrations, but this keeps Docker one-click upgrades practical.
    """
    with engine.begin() as conn:
        conn.exec_driver_sql("PRAGMA journal_mode=WAL")
        conn.exec_driver_sql("PRAGMA busy_timeout=5000")
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")

    test_case_columns = _column_names("test_cases")
    with engine.begin() as conn:
        if "record_mode" not in test_case_columns:
            conn.exec_driver_sql("ALTER TABLE test_cases ADD COLUMN record_mode VARCHAR(30) NOT NULL DEFAULT 'before_play'")
        if "require_audio" not in test_case_columns:
            conn.exec_driver_sql("ALTER TABLE test_cases ADD COLUMN require_audio BOOLEAN NOT NULL DEFAULT 1")
        if "trial_count" not in test_case_columns:
            conn.exec_driver_sql("ALTER TABLE test_cases ADD COLUMN trial_count INTEGER NOT NULL DEFAULT 20")
        if "kws_expectation" not in test_case_columns:
            conn.exec_driver_sql("ALTER TABLE test_cases ADD COLUMN kws_expectation VARCHAR(20) NOT NULL DEFAULT 'wake'")
        if "pass_threshold_pct" not in test_case_columns:
            conn.exec_driver_sql("ALTER TABLE test_cases ADD COLUMN pass_threshold_pct FLOAT NOT NULL DEFAULT 90")
        if "max_false_accept_rate_pct" not in test_case_columns:
            conn.exec_driver_sql("ALTER TABLE test_cases ADD COLUMN max_false_accept_rate_pct FLOAT NOT NULL DEFAULT 5")
        if "inter_trial_gap_sec" not in test_case_columns:
            conn.exec_driver_sql("ALTER TABLE test_cases ADD COLUMN inter_trial_gap_sec FLOAT NOT NULL DEFAULT 1")
        if "judge_window_sec" not in test_case_columns:
            conn.exec_driver_sql("ALTER TABLE test_cases ADD COLUMN judge_window_sec FLOAT NOT NULL DEFAULT 3")

    test_run_columns = _column_names("test_runs")
    with engine.begin() as conn:
        if "log_source" not in test_run_columns:
            conn.exec_driver_sql("ALTER TABLE test_runs ADD COLUMN log_source VARCHAR(30) NOT NULL DEFAULT 'serial'")
        if "imported_log_file" not in test_run_columns:
            conn.exec_driver_sql("ALTER TABLE test_runs ADD COLUMN imported_log_file VARCHAR(500)")
        if "selected_case_ids" not in test_run_columns:
            conn.exec_driver_sql("ALTER TABLE test_runs ADD COLUMN selected_case_ids TEXT")

    result_columns = _column_names("test_case_results")
    with engine.begin() as conn:
        if "trial_count" not in result_columns:
            conn.exec_driver_sql("ALTER TABLE test_case_results ADD COLUMN trial_count INTEGER")
        if "kws_expectation" not in result_columns:
            conn.exec_driver_sql("ALTER TABLE test_case_results ADD COLUMN kws_expectation VARCHAR(20)")
        if "success_count" not in result_columns:
            conn.exec_driver_sql("ALTER TABLE test_case_results ADD COLUMN success_count INTEGER")
        if "fail_count" not in result_columns:
            conn.exec_driver_sql("ALTER TABLE test_case_results ADD COLUMN fail_count INTEGER")
        if "timeout_count" not in result_columns:
            conn.exec_driver_sql("ALTER TABLE test_case_results ADD COLUMN timeout_count INTEGER")
        if "wake_rate" not in result_columns:
            conn.exec_driver_sql("ALTER TABLE test_case_results ADD COLUMN wake_rate FLOAT")
        if "false_accept_count" not in result_columns:
            conn.exec_driver_sql("ALTER TABLE test_case_results ADD COLUMN false_accept_count INTEGER")
        if "false_accept_rate" not in result_columns:
            conn.exec_driver_sql("ALTER TABLE test_case_results ADD COLUMN false_accept_rate FLOAT")
        if "avg_latency_ms" not in result_columns:
            conn.exec_driver_sql("ALTER TABLE test_case_results ADD COLUMN avg_latency_ms FLOAT")
        if "p95_latency_ms" not in result_columns:
            conn.exec_driver_sql("ALTER TABLE test_case_results ADD COLUMN p95_latency_ms FLOAT")
        if "trial_details_json" not in result_columns:
            conn.exec_driver_sql("ALTER TABLE test_case_results ADD COLUMN trial_details_json TEXT")



def _abort_stale_active_runs() -> None:
    active_states = {"CREATED", "RUNNING", "PAUSED", "WAITING", "WAITING_POSITION_CONFIRM", "WAITING_MANUAL_JUDGE", "CASE_RUNNING"}
    db = SessionLocal()
    try:
        rows = db.query(TestRun).filter(TestRun.overall_result.in_(active_states)).all()
        now = datetime.utcnow()
        for row in rows:
            row.overall_result = "ABORT"
            row.end_time = row.end_time or now
            marker = "服务启动时检测到旧的未完成任务，已自动标记为 ABORT"
            row.remark = f"{row.remark or ''}\n{marker}".strip()
        if rows:
            db.commit()
    finally:
        db.close()

_apply_lightweight_sqlite_migrations()
_abort_stale_active_runs()


@asynccontextmanager
async def lifespan(app: FastAPI):
    ws_hub.set_loop(asyncio.get_running_loop())
    yield


app = FastAPI(title="智能硬件音频系统自动测试软件", version="1.0.3", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(devices.router)
app.include_router(audio.router)
app.include_router(test_plans.router)
app.include_router(test_cases.router)
app.include_router(test_runs.router)
app.include_router(serial_debug.router)
app.include_router(reports.router)


@app.get("/api/health")
def health():
    return {"ok": True, "service": "smart-audio-test-platform"}

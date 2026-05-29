from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="user", nullable=False)  # admin / user
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class AudioFile(Base):
    __tablename__ = "audio_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    duration_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    sample_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    channels: Mapped[int | None] = mapped_column(Integer, nullable=True)
    format: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class TestPlan(Base):
    __tablename__ = "test_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    cases: Mapped[list["TestPlanCase"]] = relationship(back_populates="plan", cascade="all, delete-orphan")


class TestCase(Base):
    __tablename__ = "test_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_file_id: Mapped[int | None] = mapped_column(ForeignKey("audio_files.id"), nullable=True)
    require_audio: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    play_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    play_volume: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    pre_delay_sec: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    post_delay_sec: Mapped[float] = mapped_column(Float, default=5, nullable=False)
    record_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    record_duration_sec: Mapped[float] = mapped_column(Float, default=5, nullable=False)
    record_mode: Mapped[str] = mapped_column(String(30), default="before_play", nullable=False)  # before_play / simultaneous
    distance: Mapped[str | None] = mapped_column(String(80), nullable=True)
    angle: Mapped[str | None] = mapped_column(String(80), nullable=True)
    require_position_confirm: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    judge_mode: Mapped[str] = mapped_column(String(30), default="serial_keyword", nullable=False)
    expected_keywords: Mapped[str | None] = mapped_column(Text, nullable=True)
    fail_keywords: Mapped[str | None] = mapped_column(Text, nullable=True)
    match_rule: Mapped[str] = mapped_column(String(30), default="contains", nullable=False)
    timeout_sec: Mapped[float] = mapped_column(Float, default=5, nullable=False)
    trial_count: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    kws_expectation: Mapped[str] = mapped_column(String(20), default="wake", nullable=False)
    pass_threshold_pct: Mapped[float] = mapped_column(Float, default=90, nullable=False)
    max_false_accept_rate_pct: Mapped[float] = mapped_column(Float, default=5, nullable=False)
    inter_trial_gap_sec: Mapped[float] = mapped_column(Float, default=1, nullable=False)
    judge_window_sec: Mapped[float] = mapped_column(Float, default=3, nullable=False)
    fail_action: Mapped[str] = mapped_column(String(30), default="continue", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    audio_file: Mapped[AudioFile | None] = relationship()


class TestPlanCase(Base):
    __tablename__ = "test_plan_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    test_plan_id: Mapped[int] = mapped_column(ForeignKey("test_plans.id"), nullable=False)
    test_case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id"), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    plan: Mapped[TestPlan] = relationship(back_populates="cases")
    case: Mapped[TestCase] = relationship()


class TestRun(Base):
    __tablename__ = "test_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    sn: Mapped[str] = mapped_column(String(120), nullable=False)
    test_plan_id: Mapped[int | None] = mapped_column(ForeignKey("test_plans.id"), nullable=True)
    operator: Mapped[str] = mapped_column(String(120), nullable=False)
    default_distance: Mapped[str | None] = mapped_column(String(80), nullable=True)
    default_angle: Mapped[str | None] = mapped_column(String(80), nullable=True)
    serial_port: Mapped[str | None] = mapped_column(String(80), nullable=True)
    baudrate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    audio_output_device: Mapped[str | None] = mapped_column(String(200), nullable=True)
    audio_input_device: Mapped[str | None] = mapped_column(String(200), nullable=True)
    log_source: Mapped[str] = mapped_column(String(30), default="serial", nullable=False)  # serial / imported
    imported_log_file: Mapped[str | None] = mapped_column(String(500), nullable=True)
    selected_case_ids: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array of case ids for ad-hoc or subset execution
    start_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    end_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    overall_result: Mapped[str] = mapped_column(String(30), default="RUNNING", nullable=False)
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)
    data_dir: Mapped[str | None] = mapped_column(String(500), nullable=True)


class TestCaseResult(Base):
    __tablename__ = "test_case_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("test_runs.id"), nullable=False)
    case_id: Mapped[int | None] = mapped_column(ForeignKey("test_cases.id"), nullable=True)
    case_name: Mapped[str] = mapped_column(String(200), nullable=False)
    audio_file: Mapped[str | None] = mapped_column(String(500), nullable=True)
    distance: Mapped[str | None] = mapped_column(String(80), nullable=True)
    angle: Mapped[str | None] = mapped_column(String(80), nullable=True)
    judge_mode: Mapped[str] = mapped_column(String(30), nullable=False)
    kws_expectation: Mapped[str | None] = mapped_column(String(20), nullable=True)
    expected_keywords: Mapped[str | None] = mapped_column(Text, nullable=True)
    fail_keywords: Mapped[str | None] = mapped_column(Text, nullable=True)
    match_rule: Mapped[str | None] = mapped_column(String(30), nullable=True)
    timeout_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    result: Mapped[str] = mapped_column(String(30), default="NEED_REVIEW", nullable=False)
    fail_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    matched_log: Mapped[str | None] = mapped_column(Text, nullable=True)
    serial_log_file: Mapped[str | None] = mapped_column(String(500), nullable=True)
    record_file: Mapped[str | None] = mapped_column(String(500), nullable=True)
    trial_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    success_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fail_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    timeout_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    wake_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    false_accept_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    false_accept_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    p95_latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    trial_details_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    confirmed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

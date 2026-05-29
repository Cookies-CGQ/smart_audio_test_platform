from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class UserOut(BaseModel):
    id: int
    username: str
    display_name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    display_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=6, max_length=128)


class LoginIn(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserUpdateIn(BaseModel):
    display_name: str | None = None
    role: str | None = None
    is_active: bool | None = None


class AudioFileOut(BaseModel):
    id: int
    filename: str
    stored_path: str
    duration_sec: float | None = None
    sample_rate: int | None = None
    channels: int | None = None
    format: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AudioWaveformOut(BaseModel):
    id: int
    filename: str
    duration_sec: float | None = None
    sample_rate: int | None = None
    channels: int | None = None
    format: str | None = None
    subtype: str | None = None
    frames: int | None = None
    file_size_bytes: int | None = None
    peaks: list[float] = Field(default_factory=list)


class TestPlanIn(BaseModel):
    name: str
    description: str | None = None
    is_active: bool = True


class TestPlanOut(TestPlanIn):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TestCaseIn(BaseModel):
    name: str
    description: str | None = None
    audio_file_id: int | None = None
    require_audio: bool = True
    play_count: int = Field(default=1, ge=1)
    play_volume: int = Field(default=80, ge=0, le=100)
    pre_delay_sec: float = Field(default=0, ge=0)
    post_delay_sec: float = Field(default=5, ge=0)
    record_enabled: bool = False
    record_duration_sec: float = Field(default=5, ge=0)
    record_mode: Literal["before_play", "simultaneous"] = "before_play"
    distance: str | None = None
    angle: str | None = None
    require_position_confirm: bool = False
    judge_mode: Literal["serial_keyword", "manual", "record_only", "kws_rate"] = "serial_keyword"
    expected_keywords: str | None = None
    fail_keywords: str | None = None
    match_rule: Literal["contains", "all", "any", "regex"] = "contains"
    timeout_sec: float = Field(default=5, ge=0)
    trial_count: int = Field(default=20, ge=1)
    kws_expectation: Literal["wake", "no_wake"] = "wake"
    pass_threshold_pct: float = Field(default=90, ge=0, le=100)
    max_false_accept_rate_pct: float = Field(default=5, ge=0, le=100)
    inter_trial_gap_sec: float = Field(default=1, ge=0)
    judge_window_sec: float = Field(default=3, ge=0)
    fail_action: Literal["continue", "stop"] = "continue"


class TestCaseOut(TestCaseIn):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TestRunStartIn(BaseModel):
    sn: str
    test_plan_id: int | None = None
    selected_case_ids: list[int] = Field(default_factory=list)
    operator: str | None = None
    default_distance: str | None = None
    default_angle: str | None = None
    serial_port: str | None = None
    baudrate: int | None = 115200
    audio_output_device: str | None = None
    audio_input_device: str | None = None
    log_source: Literal["serial", "imported"] = "serial"
    imported_log_file: str | None = None
    remark: str | None = None


class TestRunOut(BaseModel):
    id: int
    sn: str
    test_plan_id: int | None = None
    operator: str
    default_distance: str | None = None
    default_angle: str | None = None
    serial_port: str | None = None
    baudrate: int | None = None
    audio_output_device: str | None = None
    audio_input_device: str | None = None
    log_source: str = "serial"
    imported_log_file: str | None = None
    selected_case_ids: str | None = None
    start_time: datetime
    end_time: datetime | None = None
    overall_result: str
    remark: str | None = None
    data_dir: str | None = None

    model_config = {"from_attributes": True}


class PlanCaseItemIn(BaseModel):
    test_case_id: int
    sort_order: int = 0
    enabled: bool = True


class PlanCasesUpdateIn(BaseModel):
    items: list[PlanCaseItemIn]


class PlanCaseOut(BaseModel):
    id: int
    test_plan_id: int
    test_case_id: int
    sort_order: int
    enabled: bool
    case: TestCaseOut | None = None

    model_config = {"from_attributes": True}


class TestCaseResultOut(BaseModel):
    id: int
    run_id: int
    case_id: int | None = None
    case_name: str
    audio_file: str | None = None
    distance: str | None = None
    angle: str | None = None
    judge_mode: str
    kws_expectation: str | None = None
    expected_keywords: str | None = None
    fail_keywords: str | None = None
    match_rule: str | None = None
    timeout_sec: float | None = None
    result: str
    fail_reason: str | None = None
    matched_log: str | None = None
    serial_log_file: str | None = None
    record_file: str | None = None
    trial_count: int | None = None
    success_count: int | None = None
    fail_count: int | None = None
    timeout_count: int | None = None
    wake_rate: float | None = None
    false_accept_count: int | None = None
    false_accept_rate: float | None = None
    avg_latency_ms: float | None = None
    p95_latency_ms: float | None = None
    trial_details_json: str | None = None
    started_at: datetime
    ended_at: datetime | None = None
    confirmed_by: str | None = None
    confirmed_at: datetime | None = None

    model_config = {"from_attributes": True}


class ManualJudgeIn(BaseModel):
    result: str
    fail_reason: str | None = None


class PositionConfirmIn(BaseModel):
    confirmed: bool = True


class TestPlanImportCaseIn(TestCaseIn):
    sort_order: int = 0
    enabled: bool = True
    audio_filename: str | None = None


class TestPlanImportIn(BaseModel):
    name: str
    description: str | None = None
    is_active: bool = True
    cases: list[TestPlanImportCaseIn] = Field(default_factory=list)


class ResultOverrideIn(BaseModel):
    result: str
    fail_reason: str | None = None


class RerunFailedIn(BaseModel):
    operator: str | None = None
    include_need_review: bool = True

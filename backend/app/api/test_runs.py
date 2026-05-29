import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..auth import decode_token
from ..config import DATA_DIR, LOG_DIR
from ..database import get_db
from ..deps import get_current_user
from ..models import TestCase, TestCaseResult, TestPlan, TestPlanCase, TestRun, User
from ..runtime import ws_hub
from ..runner.test_runner import runner_manager
from ..schemas import (
    ManualJudgeIn,
    PositionConfirmIn,
    RerunFailedIn,
    ResultOverrideIn,
    TestCaseResultOut,
    TestRunOut,
    TestRunStartIn,
)
from ..services.report_service import generate_reports

router = APIRouter(prefix="/api/test-runs", tags=["test-runs"])


ACTIVE_RUN_RESULTS = {"CREATED", "RUNNING", "PAUSED", "WAITING", "WAITING_POSITION_CONFIRM", "WAITING_MANUAL_JUDGE", "CASE_RUNNING"}


def _ensure_no_active_run(db: Session) -> None:
    active = (
        db.query(TestRun)
        .filter(TestRun.overall_result.in_(ACTIVE_RUN_RESULTS))
        .order_by(TestRun.id.desc())
        .first()
    )
    if active or runner_manager.has_active_runner():
        run_id = active.id if active else "当前"
        raise HTTPException(status_code=409, detail=f"当前已有测试任务正在执行（Run #{run_id}），请先停止或等待完成")




def _resolve_cases_for_start(db: Session, test_plan_id: int | None, selected_case_ids: list[int]) -> list[TestCase]:
    """Return the exact execution list used by Runner.

    Plan mode: selected_case_ids is treated as a filter, while plan sort_order
    remains the source of execution order. Temporary mode: selected_case_ids
    order is preserved.
    """
    selected_case_ids = list(dict.fromkeys(selected_case_ids or []))
    if test_plan_id:
        links = (
            db.query(TestPlanCase)
            .filter(TestPlanCase.test_plan_id == test_plan_id, TestPlanCase.enabled.is_(True))
            .order_by(TestPlanCase.sort_order.asc(), TestPlanCase.id.asc())
            .all()
        )
        plan_case_ids = [link.test_case_id for link in links if link.case]
        if selected_case_ids:
            plan_set = set(plan_case_ids)
            not_in_plan = [item for item in selected_case_ids if item not in plan_set]
            if not_in_plan:
                raise HTTPException(status_code=400, detail=f"以下测试用例不属于当前测试计划：{not_in_plan}")
            selected_set = set(selected_case_ids)
            return [link.case for link in links if link.case and link.test_case_id in selected_set]
        return [link.case for link in links if link.case]

    if not selected_case_ids:
        return []
    rows = db.query(TestCase).filter(TestCase.id.in_(selected_case_ids)).all()
    by_id = {row.id: row for row in rows}
    missing = [item for item in selected_case_ids if item not in by_id]
    if missing:
        raise HTTPException(status_code=400, detail=f"测试用例不存在：{missing}")
    return [by_id[item] for item in selected_case_ids]


def _preflight_cases(cases: list[TestCase]) -> None:
    if not cases:
        raise HTTPException(status_code=400, detail="本次没有可执行的测试用例")
    missing_audio = [case.name for case in cases if getattr(case, "require_audio", True) and not case.audio_file_id]
    if missing_audio:
        raise HTTPException(status_code=400, detail=f"以下用例要求播放音频，但未绑定音频：{', '.join(missing_audio)}")
    missing_keywords = [case.name for case in cases if case.judge_mode == "kws_rate" and not (case.expected_keywords or "").strip()]
    if missing_keywords:
        raise HTTPException(status_code=400, detail=f"以下 KWS 唤醒率用例未配置期望关键字：{', '.join(missing_keywords)}")
    kws_record_cases = [case.name for case in cases if case.judge_mode == "kws_rate" and case.record_enabled]
    if kws_record_cases:
        raise HTTPException(status_code=400, detail=f"以下 KWS 唤醒率用例开启了录音：{', '.join(kws_record_cases)}。当前第一版唤醒率统计暂不支持每轮录音，请先关闭录音。")
    invalid_threshold_cases = [case.name for case in cases if case.judge_mode == "kws_rate" and not (0 <= float(case.pass_threshold_pct or 0) <= 100)]
    if invalid_threshold_cases:
        raise HTTPException(status_code=400, detail=f"以下 KWS 唤醒率用例的通过阈值超出范围：{', '.join(invalid_threshold_cases)}")


def _preflight_serial(port: str | None, baudrate: int | None) -> None:
    if not port:
        raise HTTPException(status_code=400, detail="串口实时日志模式必须选择串口号")
    try:
        import serial
        ser = serial.Serial(port, baudrate or 115200, timeout=0.2)
        ser.close()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"串口预检查失败，无法打开 {port}：{exc}")

def _safe_filename(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in value)[:120] or "imported.log"


def _resolve_imported_log_path(path: str | None) -> Path:
    if not path:
        raise HTTPException(status_code=400, detail="导入日志模式必须先上传日志文件")
    try:
        file_path = Path(path).resolve(strict=True)
    except FileNotFoundError:
        raise HTTPException(status_code=400, detail="导入日志文件不存在，请重新上传")
    except OSError:
        raise HTTPException(status_code=400, detail="导入日志文件路径非法")

    log_root = LOG_DIR.resolve()
    try:
        file_path.relative_to(log_root)
    except ValueError:
        raise HTTPException(status_code=400, detail="导入日志文件必须来自平台上传目录，请重新上传日志文件")
    if not file_path.is_file():
        raise HTTPException(status_code=400, detail="导入日志文件不存在，请重新上传")
    return file_path


def make_run_dir(sn: str) -> Path:
    now = datetime.now()
    safe_sn = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in sn)
    run_dir = DATA_DIR / now.strftime("%Y-%m-%d") / f"SN_{safe_sn}" / f"run_{now.strftime('%Y%m%d_%H%M%S')}"
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


def _existing_file(path: str | None) -> Path:
    if not path:
        raise HTTPException(status_code=404, detail="文件不存在")
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    return file_path


def _recalculate_overall(db: Session, run_id: int) -> str:
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="测试记录不存在")
    results = [item.result for item in db.query(TestCaseResult).filter(TestCaseResult.run_id == run_id).all()]
    if not results:
        overall = "NEED_REVIEW"
    elif any(item == "FAIL" for item in results):
        overall = "FAIL"
    elif any(item == "ABORT" for item in results):
        overall = "ABORT"
    elif any(item == "NEED_REVIEW" for item in results):
        overall = "NEED_REVIEW"
    elif all(item in {"PASS", "SKIP"} for item in results):
        overall = "PASS"
    else:
        overall = "NEED_REVIEW"
    run.overall_result = overall
    db.commit()
    return overall


def _cleanup_orphan_rerun_plan(db: Session, plan_id: int | None) -> None:
    if not plan_id:
        return
    plan = db.get(TestPlan, plan_id)
    if not plan:
        return
    if not plan.name.startswith("重跑 Run #"):
        return
    linked_run = db.query(TestRun).filter(TestRun.test_plan_id == plan_id).first()
    if linked_run:
        return
    db.query(TestPlanCase).filter(TestPlanCase.test_plan_id == plan_id).delete()
    db.delete(plan)
    db.commit()


@router.post("/import-log")
async def import_log(file: UploadFile = File(...), _: User = Depends(get_current_user)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="导入日志文件名为空")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:8]}_{_safe_filename(file.filename)}"
    out_path = LOG_DIR / filename
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="导入日志文件为空")
    out_path.write_bytes(content)
    return {"stored_path": str(out_path), "filename": file.filename, "size": len(content)}


@router.post("/start", response_model=TestRunOut)
def start_run(data: TestRunStartIn, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _ensure_no_active_run(db)
    selected_case_ids = list(dict.fromkeys(data.selected_case_ids or []))
    if not data.test_plan_id and not selected_case_ids:
        raise HTTPException(status_code=400, detail="请选择测试计划，或至少选择一个测试用例")
    if data.test_plan_id and not db.get(TestPlan, data.test_plan_id):
        raise HTTPException(status_code=404, detail="测试计划不存在")

    cases = _resolve_cases_for_start(db, data.test_plan_id, selected_case_ids)
    _preflight_cases(cases)

    operator = (data.operator or "").strip() or current_user.display_name
    imported_log_file: str | None = data.imported_log_file

    if data.log_source == "imported":
        imported_log_file = str(_resolve_imported_log_path(data.imported_log_file))
        if any(case.judge_mode == "kws_rate" for case in cases):
            raise HTTPException(status_code=400, detail="KWS 唤醒率模式必须使用串口实时日志，不能使用导入日志文件。否则同一份静态日志会被重复统计，结果不可信。")
        if len(cases) != 1:
            raise HTTPException(status_code=400, detail="导入日志模式当前仅支持执行 1 个用例，避免同一份日志被多条用例重复误判。请改用串口实时模式，或一次只选择一个用例复核。")
    else:
        _preflight_serial(data.serial_port, data.baudrate)

    resolved_case_ids = [case.id for case in cases]
    run_dir = make_run_dir(data.sn)
    payload = data.model_dump(exclude={"selected_case_ids"})
    payload["operator"] = operator
    payload["imported_log_file"] = imported_log_file
    row = TestRun(
        **payload,
        selected_case_ids=json.dumps(resolved_case_ids, ensure_ascii=False) if resolved_case_ids else None,
        data_dir=str(run_dir),
        overall_result="CREATED",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    runner_manager.start(row.id)
    return row


@router.get("", response_model=list[TestRunOut])
def list_runs(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    sn: str | None = Query(default=None),
    result: str | None = Query(default=None),
    operator: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
):
    query = db.query(TestRun)
    if sn:
        query = query.filter(TestRun.sn.contains(sn))
    if result:
        query = query.filter(TestRun.overall_result == result)
    if operator:
        query = query.filter(TestRun.operator.contains(operator))
    if date_from:
        try:
            query = query.filter(TestRun.start_time >= datetime.fromisoformat(date_from))
        except ValueError:
            raise HTTPException(status_code=400, detail="date_from 格式应为 YYYY-MM-DD 或 ISO 时间")
    if date_to:
        try:
            end_dt = datetime.fromisoformat(date_to)
            if len(date_to) == 10:
                end_dt = end_dt + timedelta(days=1)
            query = query.filter(TestRun.start_time < end_dt)
        except ValueError:
            raise HTTPException(status_code=400, detail="date_to 格式应为 YYYY-MM-DD 或 ISO 时间")
    return query.order_by(TestRun.id.desc()).limit(limit).all()


@router.get("/{run_id}", response_model=TestRunOut)
def get_run(run_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(TestRun, run_id)
    if not row:
        raise HTTPException(status_code=404, detail="测试记录不存在")
    return row


@router.delete("/{run_id}")
def delete_run(run_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(TestRun, run_id)
    if not row:
        raise HTTPException(status_code=404, detail="测试记录不存在")
    if row.overall_result in ACTIVE_RUN_RESULTS:
        raise HTTPException(status_code=400, detail="测试任务仍在执行中，不能删除")
    runner_status = runner_manager.status(run_id)
    if runner_status and runner_status.get("state") in ACTIVE_RUN_RESULTS:
        raise HTTPException(status_code=400, detail="测试任务仍在执行中，不能删除")

    plan_id = row.test_plan_id
    run_dir = Path(row.data_dir) if row.data_dir else None
    db.query(TestCaseResult).filter(TestCaseResult.run_id == run_id).delete()
    db.delete(row)
    db.commit()
    _cleanup_orphan_rerun_plan(db, plan_id)

    if run_dir and run_dir.exists():
        shutil.rmtree(run_dir, ignore_errors=True)
    return {"ok": True}


@router.get("/{run_id}/results", response_model=list[TestCaseResultOut])
def get_run_results(run_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="测试记录不存在")
    return db.query(TestCaseResult).filter(TestCaseResult.run_id == run_id).order_by(TestCaseResult.id.asc()).all()


@router.get("/{run_id}/status")
def get_run_status(run_id: int, _: User = Depends(get_current_user)):
    return runner_manager.status(run_id) or {"run_id": run_id, "state": "NOT_RUNNING"}


@router.post("/{run_id}/stop", response_model=TestRunOut)
def stop_run(run_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(TestRun, run_id)
    if not row:
        raise HTTPException(status_code=404, detail="测试记录不存在")
    runner_manager.stop(run_id)
    row.overall_result = "ABORT"
    row.end_time = datetime.utcnow()
    db.commit()
    db.refresh(row)
    return row


@router.post("/{run_id}/pause")
def pause_run(run_id: int, _: User = Depends(get_current_user)):
    runner_manager.pause(run_id)
    return {"ok": True}


@router.post("/{run_id}/resume")
def resume_run(run_id: int, _: User = Depends(get_current_user)):
    runner_manager.resume(run_id)
    return {"ok": True}


@router.post("/{run_id}/skip-current")
def skip_current(run_id: int, _: User = Depends(get_current_user)):
    runner_manager.skip_current(run_id)
    return {"ok": True}


@router.post("/{run_id}/position-confirm")
def position_confirm(run_id: int, _: PositionConfirmIn, __: User = Depends(get_current_user)):
    runner_manager.confirm_position(run_id)
    return {"ok": True}


@router.post("/{run_id}/manual-judge")
def manual_judge(run_id: int, data: ManualJudgeIn, current_user: User = Depends(get_current_user)):
    result = data.result.upper()
    if result not in {"PASS", "FAIL", "NEED_REVIEW"}:
        raise HTTPException(status_code=400, detail="人工确认结果只能是 PASS / FAIL / NEED_REVIEW")
    runner_manager.submit_manual_judge(run_id, result, data.fail_reason, current_user.display_name)
    return {"ok": True}


@router.post("/{run_id}/rerun-failed", response_model=TestRunOut)
def rerun_failed(run_id: int, data: RerunFailedIn, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _ensure_no_active_run(db)
    source = db.get(TestRun, run_id)
    if not source:
        raise HTTPException(status_code=404, detail="测试记录不存在")
    wanted = {"FAIL"}
    if data.include_need_review:
        wanted.add("NEED_REVIEW")
    failed = (
        db.query(TestCaseResult)
        .filter(TestCaseResult.run_id == run_id, TestCaseResult.result.in_(wanted), TestCaseResult.case_id.is_not(None))
        .order_by(TestCaseResult.id.asc())
        .all()
    )
    if not failed:
        raise HTTPException(status_code=400, detail="没有可重跑的失败或待复核用例")
    if source.log_source == "imported" and any(item.judge_mode == "kws_rate" for item in failed):
        raise HTTPException(status_code=400, detail="KWS 唤醒率模式必须使用串口实时日志，不能基于导入日志重跑。")

    plan = TestPlan(name=f"重跑 Run #{run_id} 失败用例", description=f"自动创建，用于重跑 Run #{run_id} 的失败/待复核用例", is_active=True)
    db.add(plan)
    db.flush()
    seen: set[int] = set()
    order = 0
    for item in failed:
        if item.case_id is None or item.case_id in seen:
            continue
        seen.add(item.case_id)
        db.add(TestPlanCase(test_plan_id=plan.id, test_case_id=item.case_id, sort_order=order, enabled=True))
        order += 1
    if order == 0:
        raise HTTPException(status_code=400, detail="没有可重跑的有效用例")

    run_dir = make_run_dir(source.sn)
    new_run = TestRun(
        sn=source.sn,
        test_plan_id=plan.id,
        operator=data.operator or current_user.display_name,
        default_distance=source.default_distance,
        default_angle=source.default_angle,
        serial_port=source.serial_port,
        baudrate=source.baudrate,
        audio_output_device=source.audio_output_device,
        audio_input_device=source.audio_input_device,
        log_source=source.log_source,
        imported_log_file=source.imported_log_file,
        remark=f"从 Run #{run_id} 重跑失败/待复核用例",
        data_dir=str(run_dir),
        overall_result="CREATED",
    )
    db.add(new_run)
    db.commit()
    db.refresh(new_run)
    runner_manager.start(new_run.id)
    return new_run


@router.put("/results/{result_id}", response_model=TestCaseResultOut)
def override_result(result_id: int, data: ResultOverrideIn, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(TestCaseResult, result_id)
    if not row:
        raise HTTPException(status_code=404, detail="用例结果不存在")
    result = data.result.upper()
    if result not in {"PASS", "FAIL", "SKIP", "NEED_REVIEW"}:
        raise HTTPException(status_code=400, detail="结果只能是 PASS / FAIL / SKIP / NEED_REVIEW")
    row.result = result
    row.fail_reason = data.fail_reason
    row.confirmed_by = current_user.display_name
    row.confirmed_at = datetime.utcnow()
    db.commit()
    _recalculate_overall(db, row.run_id)
    try:
        generate_reports(db, row.run_id)
    except Exception:
        pass
    db.refresh(row)
    return row


@router.get("/results/{result_id}/serial-log")
def download_case_serial_log(result_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(TestCaseResult, result_id)
    if not row:
        raise HTTPException(status_code=404, detail="用例结果不存在")
    path = _existing_file(row.serial_log_file)
    return FileResponse(path, media_type="text/plain", filename=path.name)


@router.get("/results/{result_id}/recording")
def download_case_recording(result_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(TestCaseResult, result_id)
    if not row:
        raise HTTPException(status_code=404, detail="用例结果不存在")
    path = _existing_file(row.record_file)
    return FileResponse(path, media_type="audio/wav", filename=path.name)


@router.get("/{run_id}/serial-log")
def download_full_serial_log(run_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="测试记录不存在")
    path = _existing_file(str(Path(run.data_dir or "") / "full_serial.log"))
    return FileResponse(path, media_type="text/plain", filename=f"run_{run_id}_full_serial.log")


@router.get("/{run_id}/archive")
def download_run_archive(run_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="测试记录不存在")
    run_dir = Path(run.data_dir or "")
    if not run_dir.exists():
        raise HTTPException(status_code=404, detail="测试数据目录不存在")
    try:
        generate_reports(db, run_id)
    except Exception:
        pass
    archive_path = run_dir / f"run_{run_id}_archive.zip"
    with ZipFile(archive_path, "w", ZIP_DEFLATED) as zf:
        for file_path in run_dir.rglob("*"):
            if file_path.is_file() and file_path != archive_path:
                zf.write(file_path, file_path.relative_to(run_dir))
    return FileResponse(archive_path, media_type="application/zip", filename=archive_path.name)


@router.websocket("/ws/{run_id}")
async def run_ws(websocket: WebSocket, run_id: int, token: str | None = None):
    # WebSocket 无法方便设置 Authorization header，前端通过 query token 传入。
    if not token:
        await websocket.close(code=4401)
        return
    try:
        decode_token(token)
    except Exception:
        await websocket.close(code=4401)
        return
    channel = f"run:{run_id}"
    await ws_hub.connect(channel, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_hub.disconnect(channel, websocket)

from __future__ import annotations

import json
import math
import re
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..hardware.audio_io import play_audio, record_and_play_audio
from ..hardware.serial_capture import ImportedLogCapture, SerialCapture
from ..models import AudioFile, TestCase, TestCaseResult, TestPlanCase, TestRun
from ..runtime import ws_hub
from ..services.judge_engine import JudgeResult, TrialJudgeResult, judge_serial_keyword, judge_serial_keyword_once
from ..services.report_service import generate_reports


class TestRunner:
    """Single-run executor.

    The runner deliberately keeps hardware operations on the test computer. Pause is
    cooperative: it pauses between steps, delays, waiting windows and before judge
    operations. It does not forcibly interrupt a sounddevice playback already in progress.
    """

    def __init__(self, run_id: int):
        self.run_id = run_id
        self.channel = f"run:{run_id}"
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._skip = threading.Event()
        self._paused = threading.Event()
        self._position_confirm = threading.Event()
        self._manual_event = threading.Event()
        self._manual_payload: dict[str, Any] | None = None
        self.status: dict[str, Any] = {"run_id": run_id, "state": "CREATED"}

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, name=f"test-run-{self.run_id}", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._paused.clear()
        self._position_confirm.set()
        self._manual_event.set()
        self._emit("run_stop_requested", {"run_id": self.run_id})

    def pause(self) -> None:
        self._paused.set()
        self._emit("run_pause_requested", {"run_id": self.run_id})

    def resume(self) -> None:
        was_paused = self._paused.is_set()
        self._paused.clear()
        if was_paused:
            self._emit("run_resumed", {"run_id": self.run_id})

    def skip_current(self) -> None:
        self._skip.set()
        self._paused.clear()
        self._position_confirm.set()
        self._manual_event.set()
        self._emit("case_skip_requested", {"run_id": self.run_id})

    def confirm_position(self) -> None:
        self._position_confirm.set()
        self._emit("position_confirmed", {"run_id": self.run_id})

    def submit_manual_judge(self, result: str, fail_reason: str | None, confirmed_by: str) -> None:
        self._manual_payload = {"result": result, "fail_reason": fail_reason, "confirmed_by": confirmed_by}
        self._manual_event.set()
        self._emit("manual_judge_submitted", {"run_id": self.run_id, "result": result})

    def _emit(self, event_type: str, payload: dict[str, Any] | None = None) -> None:
        event = {"type": event_type, "time": datetime.now().isoformat(timespec="seconds"), **(payload or {})}
        ws_hub.emit(self.channel, event)

    def _set_status(self, **kwargs: Any) -> None:
        self.status.update(kwargs)
        self._emit("status", self.status)

    def _run(self) -> None:
        db = SessionLocal()
        serial_capture: SerialCapture | ImportedLogCapture | None = None
        try:
            run = db.get(TestRun, self.run_id)
            if not run:
                self._emit("error", {"message": "测试记录不存在"})
                return
            run.overall_result = "RUNNING"
            db.commit()
            run_dir = Path(run.data_dir or ".")
            run_dir.mkdir(parents=True, exist_ok=True)
            self._set_status(state="RUNNING")

            if getattr(run, "log_source", "serial") == "imported":
                serial_capture = ImportedLogCapture(
                    run.imported_log_file,
                    run_dir / "full_serial.log",
                    on_line=lambda line: self._emit("serial_log", {"line": line}),
                )
            else:
                serial_capture = SerialCapture(
                    run.serial_port,
                    run.baudrate,
                    run_dir / "full_serial.log",
                    on_line=lambda line: self._emit("serial_log", {"line": line}),
                )
            if not serial_capture.start():
                run.overall_result = "ABORT"
                run.end_time = datetime.utcnow()
                reason = serial_capture.open_error or "日志来源初始化失败"
                run.remark = f"{run.remark or ''}\n{reason}".strip()
                db.commit()
                self._set_status(state="ABORT", overall_result="ABORT")
                self._emit("error", {"message": reason})
                self._emit("run_finished", {"result": "ABORT", "message": reason})
                return

            cases = self._load_cases(db, run)
            if not cases:
                run.overall_result = "NEED_REVIEW"
                run.end_time = datetime.utcnow()
                db.commit()
                self._emit("run_finished", {"result": run.overall_result, "message": "测试计划中没有启用的用例"})
                return

            final_results: list[str] = []
            for index, case in enumerate(cases, start=1):
                self._wait_if_paused()
                if self._stop.is_set():
                    final_results.append("ABORT")
                    break
                if self._skip.is_set():
                    self._skip.clear()

                result = self._execute_case(db, run, case, serial_capture, index, len(cases))
                final_results.append(result)
                if result == "FAIL" and case.fail_action == "stop":
                    break
                if result == "ABORT":
                    break

            run = db.get(TestRun, self.run_id)
            if run:
                run.end_time = datetime.utcnow()
                if self._stop.is_set() or "ABORT" in final_results:
                    run.overall_result = "ABORT"
                elif any(item == "FAIL" for item in final_results):
                    run.overall_result = "FAIL"
                elif any(item == "NEED_REVIEW" for item in final_results):
                    run.overall_result = "NEED_REVIEW"
                elif final_results:
                    run.overall_result = "PASS"
                else:
                    run.overall_result = "NEED_REVIEW"
                db.commit()
                try:
                    generate_reports(db, self.run_id)
                except Exception as exc:
                    self._emit("error", {"message": f"报告生成失败：{exc}"})
                self._set_status(state="FINISHED", overall_result=run.overall_result)
                self._emit("run_finished", {"result": run.overall_result})
        except Exception as exc:
            try:
                run = db.get(TestRun, self.run_id)
                if run:
                    run.overall_result = "ABORT"
                    run.end_time = datetime.utcnow()
                    db.commit()
            except Exception:
                pass
            self._emit("error", {"message": str(exc)})
        finally:
            if serial_capture:
                serial_capture.stop()
            db.close()

    def _load_cases(self, db: Session, run: TestRun) -> list[TestCase]:
        selected_ids: list[int] = []
        if getattr(run, "selected_case_ids", None):
            try:
                selected_ids = [int(item) for item in json.loads(run.selected_case_ids or "[]")]
            except (TypeError, ValueError, json.JSONDecodeError):
                selected_ids = []

        if run.test_plan_id:
            links = (
                db.query(TestPlanCase)
                .filter(TestPlanCase.test_plan_id == run.test_plan_id, TestPlanCase.enabled.is_(True))
                .order_by(TestPlanCase.sort_order.asc(), TestPlanCase.id.asc())
                .all()
            )
            if selected_ids:
                selected_set = set(selected_ids)
                return [link.case for link in links if link.case and link.test_case_id in selected_set]
            return [link.case for link in links if link.case]

        if selected_ids:
            rows = db.query(TestCase).filter(TestCase.id.in_(selected_ids)).all()
            by_id = {row.id: row for row in rows}
            return [by_id[item] for item in selected_ids if item in by_id]

        return []

    def _execute_case(self, db: Session, run: TestRun, case: TestCase, serial_capture: SerialCapture | ImportedLogCapture, index: int, total: int) -> str:
        distance = case.distance or run.default_distance
        angle = case.angle or run.default_angle
        run_dir = Path(run.data_dir or ".")
        case_prefix = f"case_{index:03d}_{_safe_name(case.name)}"
        case_serial_path = run_dir / f"{case_prefix}_serial.log"
        record_path = run_dir / f"{case_prefix}_record.wav"
        audio_file = db.get(AudioFile, case.audio_file_id) if case.audio_file_id else None

        self._wait_if_paused()
        self._set_status(state="CASE_RUNNING", case_index=index, total_cases=total, case_name=case.name, distance=distance, angle=angle, judge_mode=case.judge_mode)
        self._emit("case_started", {"index": index, "total": total, "case_name": case.name, "distance": distance, "angle": angle, "judge_mode": case.judge_mode})

        if case.require_position_confirm:
            self._position_confirm.clear()
            self._set_status(state="WAITING_POSITION_CONFIRM")
            self._emit("position_confirm_required", {"case_name": case.name, "distance": distance, "angle": angle})
            self._wait_event(self._position_confirm, allow_pause=False)
            if self._stop.is_set():
                return "ABORT"
            if self._skip.is_set():
                self._skip.clear()
                return self._save_skipped_case(db, case, run, distance, angle, "人工跳过")

        self._wait_if_paused()
        # Imported logs are static evidence for the whole run; every case should be able to match against the full imported log.
        serial_start = 0 if getattr(run, "log_source", "serial") == "imported" else serial_capture.line_count()
        result_row = TestCaseResult(
            run_id=run.id,
            case_id=case.id,
            case_name=case.name,
            audio_file=audio_file.filename if audio_file else None,
            distance=distance,
            angle=angle,
            judge_mode=case.judge_mode,
            kws_expectation=case.kws_expectation if case.judge_mode == "kws_rate" else None,
            expected_keywords=case.expected_keywords,
            fail_keywords=case.fail_keywords,
            match_rule=case.match_rule,
            timeout_sec=case.timeout_sec,
            result="RUNNING",
            serial_log_file=str(case_serial_path),
            record_file=str(record_path) if case.record_enabled else None,
        )
        db.add(result_row)
        db.commit()
        db.refresh(result_row)

        if case.pre_delay_sec:
            self._sleep(case.pre_delay_sec)
        if self._stop.is_set():
            return self._finish_result(db, result_row, "ABORT", "测试被停止", serial_capture, serial_start, case_serial_path)
        if self._skip.is_set():
            self._skip.clear()
            return self._finish_result(db, result_row, "SKIP", "人工跳过", serial_capture, serial_start, case_serial_path)

        if getattr(case, "require_audio", True) and not audio_file:
            return self._finish_result(db, result_row, "FAIL", "用例要求播放音频，但未绑定音频文件", serial_capture, serial_start, case_serial_path)

        if case.judge_mode == "kws_rate":
            return self._execute_kws_rate_case(
                db=db,
                run=run,
                case=case,
                serial_capture=serial_capture,
                serial_start=serial_start,
                case_serial_path=case_serial_path,
                audio_file=audio_file,
                result_row=result_row,
                case_index=index,
                total_cases=total,
            )

        self._wait_if_paused()
        if case.record_enabled:
            self._emit("record_started", {"case_name": case.name, "duration_sec": case.record_duration_sec, "record_mode": case.record_mode})
            self._emit("audio_play_started", {"case_name": case.name, "audio_file": audio_file.filename if audio_file else None})
            audio_result = record_and_play_audio(
                str(record_path),
                audio_file.stored_path if audio_file else None,
                case.record_duration_sec,
                input_device=run.audio_input_device,
                output_device=run.audio_output_device,
                volume=case.play_volume,
                play_count=case.play_count,
                mode=case.record_mode,
            )
            if not audio_result.ok:
                result_row.record_file = None
                db.commit()
                self._emit("audio_error", {"case_name": case.name, "message": audio_result.error})
                return self._finish_result(db, result_row, "FAIL", audio_result.error or "播放/录音失败", serial_capture, serial_start, case_serial_path)
            result_row.record_file = audio_result.path
            self._emit("record_finished", {"case_name": case.name, "record_file": audio_result.path, "message": audio_result.error})
            self._emit("audio_play_finished", {"case_name": case.name})
            db.commit()
        else:
            self._emit("audio_play_started", {"case_name": case.name, "audio_file": audio_file.filename if audio_file else None})
            audio_result = play_audio(audio_file.stored_path if audio_file else None, run.audio_output_device, case.play_volume, case.play_count)
            if not audio_result.ok:
                self._emit("audio_error", {"case_name": case.name, "message": audio_result.error})
                return self._finish_result(db, result_row, "FAIL", audio_result.error or "音频播放失败", serial_capture, serial_start, case_serial_path)
            self._emit("audio_play_finished", {"case_name": case.name, "message": audio_result.error})

        if case.post_delay_sec:
            self._sleep(case.post_delay_sec)

        self._wait_if_paused()
        judge = self._judge_case(case, serial_capture, serial_start, run.operator)
        return self._finish_result(
            db,
            result_row,
            judge.result,
            judge.reason,
            serial_capture,
            serial_start,
            case_serial_path,
            judge.matched_log,
            judge.confirmed_by,
            judge.confirmed_at,
        )

    def _execute_kws_rate_case(
        self,
        db: Session,
        run: TestRun,
        case: TestCase,
        serial_capture: SerialCapture | ImportedLogCapture,
        serial_start: int,
        case_serial_path: Path,
        audio_file: AudioFile | None,
        result_row: TestCaseResult,
        case_index: int,
        total_cases: int,
    ) -> str:
        trial_count = max(int(case.trial_count or 1), 1)
        success_count = 0
        fail_count = 0
        timeout_count = 0
        false_accept_count = 0
        last_reason: str | None = None
        last_matched_log: str | None = None
        trial_details: list[dict[str, Any]] = []
        latencies_ms: list[float] = []
        expectation = getattr(case, "kws_expectation", "wake") or "wake"

        for trial_index in range(1, trial_count + 1):
            self._wait_if_paused()
            if self._stop.is_set():
                return self._finish_result(db, result_row, "ABORT", "测试被停止", serial_capture, serial_start, case_serial_path)
            if self._skip.is_set():
                self._skip.clear()
                return self._finish_result(db, result_row, "SKIP", "人工跳过", serial_capture, serial_start, case_serial_path)

            self._set_status(
                state="CASE_RUNNING",
                case_index=case_index,
                total_cases=total_cases,
                case_name=case.name,
                trial_index=trial_index,
                trial_count=trial_count,
                kws_expectation=expectation,
            )
            self._emit("kws_trial_started", {"case_name": case.name, "trial_index": trial_index, "trial_count": trial_count})
            trial_serial_start = serial_capture.line_count()
            trial_started_at = datetime.now()
            audio_result = play_audio(audio_file.stored_path if audio_file else None, run.audio_output_device, case.play_volume, case.play_count)
            if not audio_result.ok:
                self._emit("audio_error", {"case_name": case.name, "message": audio_result.error, "trial_index": trial_index})
                return self._finish_result(
                    db,
                    result_row,
                    "FAIL",
                    audio_result.error or "音频播放失败",
                    serial_capture,
                    serial_start,
                    case_serial_path,
                )

            judge = self._judge_kws_trial(case, serial_capture, trial_serial_start)
            if judge.result == "ABORT":
                return self._finish_result(db, result_row, "ABORT", judge.reason or "测试被停止", serial_capture, serial_start, case_serial_path)
            if judge.result == "SKIP":
                return self._finish_result(db, result_row, "SKIP", judge.reason or "人工跳过", serial_capture, serial_start, case_serial_path)

            latency_ms = self._extract_latency_ms(
                serial_capture.get_lines_since(trial_serial_start),
                judge.matched_log,
                trial_started_at,
                case.match_rule == "regex",
            )
            if latency_ms is not None:
                latencies_ms.append(latency_ms)

            normalized_result = "PASS"
            if expectation == "wake":
                if judge.result == "PASS":
                    success_count += 1
                else:
                    normalized_result = "FAIL"
                    fail_count += 1
                    if judge.result == "TIMEOUT":
                        timeout_count += 1
            else:
                if judge.result == "PASS":
                    normalized_result = "FAIL"
                    false_accept_count += 1
                    fail_count += 1
                elif judge.result == "FAIL":
                    normalized_result = "FAIL"
                    fail_count += 1
                else:
                    success_count += 1
                    if judge.result == "TIMEOUT":
                        timeout_count += 1

            last_reason = judge.reason
            last_matched_log = judge.matched_log
            trial_details.append(
                {
                    "trial_index": trial_index,
                    "result": normalized_result,
                    "matched_log": judge.matched_log,
                    "reason": judge.reason,
                    "latency_ms": round(latency_ms, 2) if latency_ms is not None else None,
                }
            )
            self._emit(
                "kws_trial_finished",
                {
                    "case_name": case.name,
                    "trial_index": trial_index,
                    "trial_count": trial_count,
                    "result": normalized_result,
                    "reason": judge.reason,
                    "matched_log": judge.matched_log,
                    "latency_ms": round(latency_ms, 2) if latency_ms is not None else None,
                },
            )

            if trial_index < trial_count and case.inter_trial_gap_sec:
                self._sleep(case.inter_trial_gap_sec)

        wake_rate = round((success_count / trial_count) * 100, 2)
        result_row.trial_count = trial_count
        result_row.success_count = success_count
        result_row.fail_count = fail_count
        result_row.timeout_count = timeout_count
        result_row.wake_rate = wake_rate if expectation == "wake" else None
        result_row.false_accept_count = false_accept_count if expectation == "no_wake" else None
        result_row.false_accept_rate = round((false_accept_count / trial_count) * 100, 2) if expectation == "no_wake" else None
        result_row.avg_latency_ms = round(sum(latencies_ms) / len(latencies_ms), 2) if latencies_ms else None
        result_row.p95_latency_ms = self._percentile(latencies_ms, 0.95) if latencies_ms else None
        result_row.trial_details_json = json.dumps(trial_details, ensure_ascii=False)
        db.commit()

        if expectation == "wake":
            threshold = float(case.pass_threshold_pct or 0)
            final_result = "PASS" if wake_rate >= threshold else "FAIL"
            summary = f"唤醒率 {wake_rate:.2f}%（成功 {success_count}/{trial_count}，阈值 {threshold:.2f}%）"
            if result_row.avg_latency_ms is not None:
                summary = f"{summary}；平均时延 {result_row.avg_latency_ms:.2f} ms，P95 {result_row.p95_latency_ms:.2f} ms"
            if final_result != "PASS" and timeout_count:
                summary = f"{summary}；其中超时 {timeout_count} 次"
        else:
            false_accept_rate = result_row.false_accept_rate or 0.0
            limit = float(case.max_false_accept_rate_pct or 0)
            final_result = "PASS" if false_accept_rate <= limit else "FAIL"
            summary = f"误唤醒率 {false_accept_rate:.2f}%（误唤醒 {false_accept_count}/{trial_count}，阈值 <= {limit:.2f}%）"
            if false_accept_count and result_row.avg_latency_ms is not None:
                summary = f"{summary}；平均误唤醒时延 {result_row.avg_latency_ms:.2f} ms，P95 {result_row.p95_latency_ms:.2f} ms"
        if case.post_delay_sec:
            self._sleep(case.post_delay_sec)
        return self._finish_result(
            db,
            result_row,
            final_result,
            None if final_result == "PASS" else summary,
            serial_capture,
            serial_start,
            case_serial_path,
            last_matched_log,
        )

    def _judge_kws_trial(self, case: TestCase, serial_capture: SerialCapture | ImportedLogCapture, serial_start: int) -> TrialJudgeResult:
        if self._stop.is_set():
            return TrialJudgeResult("ABORT", "测试被停止")
        if self._skip.is_set():
            self._skip.clear()
            return TrialJudgeResult("SKIP", "人工跳过")
        return judge_serial_keyword_once(
            get_log_text=lambda: serial_capture.get_text_since(serial_start),
            expected_keywords=case.expected_keywords,
            fail_keywords=case.fail_keywords,
            match_rule=case.match_rule,
            timeout_sec=case.judge_window_sec or case.timeout_sec,
            stop_requested=lambda: self._stop.is_set() or self._skip.is_set(),
            pause_requested=lambda: self._paused.is_set(),
        )

    def _extract_latency_ms(self, lines: list[str], matched_log: str | None, started_at: datetime, use_regex: bool = False) -> float | None:
        if not matched_log:
            return None
        pattern = re.compile(r"^\[(\d{2}:\d{2}:\d{2}\.\d{3})\]")
        for line in lines:
            if use_regex:
                try:
                    if re.search(matched_log, line, re.MULTILINE) is None:
                        continue
                except re.error:
                    if matched_log not in line:
                        continue
            elif matched_log not in line:
                continue
            found = pattern.match(line)
            if not found:
                continue
            try:
                ts = datetime.strptime(found.group(1), "%H:%M:%S.%f")
            except ValueError:
                continue
            line_time = started_at.replace(hour=ts.hour, minute=ts.minute, second=ts.second, microsecond=ts.microsecond)
            if line_time < started_at:
                line_time = line_time + timedelta(days=1)
            return max((line_time - started_at).total_seconds() * 1000, 0.0)
        return None

    def _percentile(self, values: list[float], ratio: float) -> float:
        if not values:
            return 0.0
        ordered = sorted(values)
        index = min(max(math.ceil(len(ordered) * ratio) - 1, 0), len(ordered) - 1)
        return round(ordered[index], 2)

    def _judge_case(self, case: TestCase, serial_capture: SerialCapture | ImportedLogCapture, serial_start: int, operator: str) -> JudgeResult:
        if self._stop.is_set():
            return JudgeResult("ABORT", "测试被停止")
        if self._skip.is_set():
            self._skip.clear()
            return JudgeResult("SKIP", "人工跳过")
        if case.judge_mode == "record_only":
            return JudgeResult("NEED_REVIEW", "仅记录模式")
        if case.judge_mode == "manual":
            self._manual_event.clear()
            self._manual_payload = None
            self._set_status(state="WAITING_MANUAL_JUDGE")
            self._emit("manual_judge_required", {"case_name": case.name})
            self._wait_event(self._manual_event, allow_pause=False)
            if self._stop.is_set():
                return JudgeResult("ABORT", "测试被停止")
            if self._skip.is_set():
                self._skip.clear()
                return JudgeResult("SKIP", "人工跳过")
            payload = self._manual_payload or {"result": "NEED_REVIEW", "fail_reason": "未提交人工确认", "confirmed_by": operator}
            return JudgeResult(
                payload.get("result", "NEED_REVIEW"),
                payload.get("fail_reason"),
                confirmed_by=payload.get("confirmed_by") or operator,
                confirmed_at=datetime.utcnow(),
            )
        return judge_serial_keyword(
            get_log_text=lambda: serial_capture.get_text_since(serial_start),
            expected_keywords=case.expected_keywords,
            fail_keywords=case.fail_keywords,
            match_rule=case.match_rule,
            timeout_sec=case.timeout_sec,
            stop_requested=lambda: self._stop.is_set() or self._skip.is_set(),
            pause_requested=lambda: self._paused.is_set(),
        )

    def _finish_result(
        self,
        db: Session,
        row: TestCaseResult,
        result: str,
        reason: str | None,
        serial_capture: SerialCapture | ImportedLogCapture,
        serial_start: int,
        case_serial_path: Path,
        matched_log: str | None = None,
        confirmed_by: str | None = None,
        confirmed_at: datetime | None = None,
    ) -> str:
        case_serial_path.write_text("\n".join(serial_capture.get_lines_since(serial_start)), encoding="utf-8")
        row.result = result
        row.fail_reason = reason if result != "PASS" else None
        row.matched_log = matched_log
        if confirmed_by:
            row.confirmed_by = confirmed_by
        if confirmed_at:
            row.confirmed_at = confirmed_at
        row.ended_at = datetime.utcnow()
        db.commit()
        self._emit("case_finished", {"case_name": row.case_name, "result": result, "reason": reason, "matched_log": matched_log})
        return result

    def _save_skipped_case(self, db: Session, case: TestCase, run: TestRun, distance: str | None, angle: str | None, reason: str) -> str:
        row = TestCaseResult(
            run_id=run.id,
            case_id=case.id,
            case_name=case.name,
            distance=distance,
            angle=angle,
            judge_mode=case.judge_mode,
            kws_expectation=case.kws_expectation if case.judge_mode == "kws_rate" else None,
            result="SKIP",
            fail_reason=reason,
            trial_count=case.trial_count if case.judge_mode == "kws_rate" else None,
            ended_at=datetime.utcnow(),
        )
        db.add(row)
        db.commit()
        self._emit("case_finished", {"case_name": case.name, "result": "SKIP", "reason": reason})
        return "SKIP"

    def _sleep(self, seconds: float) -> None:
        deadline = time.monotonic() + max(seconds, 0)
        while time.monotonic() < deadline and not self._stop.is_set() and not self._skip.is_set():
            self._wait_if_paused()
            time.sleep(0.1)

    def _wait_event(self, event: threading.Event, *, allow_pause: bool = True) -> None:
        while not event.wait(0.2):
            if allow_pause:
                self._wait_if_paused()
            if self._stop.is_set() or self._skip.is_set():
                break

    def _wait_if_paused(self) -> None:
        pause_emitted = False
        while self._paused.is_set() and not self._stop.is_set() and not self._skip.is_set():
            if not pause_emitted:
                self._set_status(state="PAUSED")
                pause_emitted = True
            time.sleep(0.2)
        if pause_emitted and not self._stop.is_set() and not self._skip.is_set():
            self._emit("run_resumed", {"run_id": self.run_id})


def _safe_name(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in value)[:60]


class RunnerManager:
    def __init__(self) -> None:
        self._runners: dict[int, TestRunner] = {}
        self._lock = threading.Lock()

    def start(self, run_id: int) -> TestRunner:
        with self._lock:
            runner = self._runners.get(run_id)
            if not runner:
                runner = TestRunner(run_id)
                self._runners[run_id] = runner
            runner.start()
            return runner

    def get(self, run_id: int) -> TestRunner | None:
        with self._lock:
            return self._runners.get(run_id)

    def stop(self, run_id: int) -> None:
        runner = self.get(run_id)
        if runner:
            runner.stop()

    def pause(self, run_id: int) -> None:
        runner = self.get(run_id)
        if runner:
            runner.pause()

    def resume(self, run_id: int) -> None:
        runner = self.get(run_id)
        if runner:
            runner.resume()

    def skip_current(self, run_id: int) -> None:
        runner = self.get(run_id)
        if runner:
            runner.skip_current()

    def confirm_position(self, run_id: int) -> None:
        runner = self.get(run_id)
        if runner:
            runner.confirm_position()

    def submit_manual_judge(self, run_id: int, result: str, fail_reason: str | None, confirmed_by: str) -> None:
        runner = self.get(run_id)
        if runner:
            runner.submit_manual_judge(result, fail_reason, confirmed_by)

    def status(self, run_id: int) -> dict[str, Any] | None:
        runner = self.get(run_id)
        return runner.status if runner else None

    def has_active_runner(self, except_run_id: int | None = None) -> bool:
        active_states = {"CREATED", "RUNNING", "CASE_RUNNING", "WAITING_POSITION_CONFIRM", "WAITING_MANUAL_JUDGE", "PAUSED"}
        with self._lock:
            for run_id, runner in self._runners.items():
                if except_run_id is not None and run_id == except_run_id:
                    continue
                if runner.status.get("state") in active_states:
                    return True
            return False


runner_manager = RunnerManager()

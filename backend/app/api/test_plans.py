from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import AudioFile, TestCase, TestPlan, TestPlanCase, TestRun, User
from ..schemas import PlanCaseOut, PlanCasesUpdateIn, TestPlanImportIn, TestPlanIn, TestPlanOut

router = APIRouter(prefix="/api/test-plans", tags=["test-plans"])


def _case_payload(case: TestCase, link: TestPlanCase | None = None) -> dict:
    return {
        "name": case.name,
        "description": case.description,
        "audio_file_id": case.audio_file_id,
        "require_audio": case.require_audio,
        "audio_filename": case.audio_file.filename if case.audio_file else None,
        "play_count": case.play_count,
        "play_volume": case.play_volume,
        "pre_delay_sec": case.pre_delay_sec,
        "post_delay_sec": case.post_delay_sec,
        "record_enabled": case.record_enabled,
        "record_duration_sec": case.record_duration_sec,
        "record_mode": case.record_mode,
        "distance": case.distance,
        "angle": case.angle,
        "require_position_confirm": case.require_position_confirm,
        "judge_mode": case.judge_mode,
        "expected_keywords": case.expected_keywords,
        "fail_keywords": case.fail_keywords,
        "match_rule": case.match_rule,
        "timeout_sec": case.timeout_sec,
        "trial_count": case.trial_count,
        "kws_expectation": case.kws_expectation,
        "pass_threshold_pct": case.pass_threshold_pct,
        "max_false_accept_rate_pct": case.max_false_accept_rate_pct,
        "inter_trial_gap_sec": case.inter_trial_gap_sec,
        "judge_window_sec": case.judge_window_sec,
        "fail_action": case.fail_action,
        "sort_order": link.sort_order if link else 0,
        "enabled": link.enabled if link else True,
    }


@router.post("", response_model=TestPlanOut)
def create_plan(data: TestPlanIn, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = TestPlan(**data.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("", response_model=list[TestPlanOut])
def list_plans(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(TestPlan).order_by(TestPlan.id.desc()).all()


@router.post("/import", response_model=TestPlanOut)
def import_plan(data: TestPlanImportIn, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Import a test plan JSON exported by this platform.

    Audio files are not copied in the JSON. During import the system tries to
    reconnect cases to existing audio files by exported `audio_filename`; if no
    matching audio exists, the case is still imported with an empty audio binding.
    """
    plan = TestPlan(name=data.name, description=data.description, is_active=data.is_active)
    db.add(plan)
    db.flush()
    for idx, item in enumerate(data.cases):
        payload = item.model_dump(exclude={"sort_order", "enabled", "audio_filename"})
        if item.audio_filename:
            audio = db.query(AudioFile).filter(AudioFile.filename == item.audio_filename).first()
            if audio:
                payload["audio_file_id"] = audio.id
            elif payload.get("audio_file_id") and not db.get(AudioFile, payload["audio_file_id"]):
                payload["audio_file_id"] = None
        elif payload.get("audio_file_id") and not db.get(AudioFile, payload["audio_file_id"]):
            payload["audio_file_id"] = None
        case = TestCase(**payload)
        db.add(case)
        db.flush()
        db.add(TestPlanCase(test_plan_id=plan.id, test_case_id=case.id, sort_order=item.sort_order if item.sort_order is not None else idx, enabled=item.enabled))
    db.commit()
    db.refresh(plan)
    return plan


@router.get("/{plan_id}/export")
def export_plan(plan_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    plan = db.get(TestPlan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="测试计划不存在")
    links = (
        db.query(TestPlanCase)
        .filter(TestPlanCase.test_plan_id == plan_id)
        .order_by(TestPlanCase.sort_order.asc(), TestPlanCase.id.asc())
        .all()
    )
    return {
        "version": 1,
        "name": plan.name,
        "description": plan.description,
        "is_active": plan.is_active,
        "cases": [_case_payload(link.case, link) for link in links if link.case],
    }


@router.get("/{plan_id}", response_model=TestPlanOut)
def get_plan(plan_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(TestPlan, plan_id)
    if not row:
        raise HTTPException(status_code=404, detail="测试计划不存在")
    return row


@router.put("/{plan_id}", response_model=TestPlanOut)
def update_plan(plan_id: int, data: TestPlanIn, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(TestPlan, plan_id)
    if not row:
        raise HTTPException(status_code=404, detail="测试计划不存在")
    for key, value in data.model_dump().items():
        setattr(row, key, value)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{plan_id}")
def delete_plan(plan_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(TestPlan, plan_id)
    if not row:
        raise HTTPException(status_code=404, detail="测试计划不存在")
    linked_run = db.query(TestRun).filter(TestRun.test_plan_id == plan_id).order_by(TestRun.id.asc()).first()
    if linked_run:
        raise HTTPException(status_code=400, detail=f"该测试计划已有执行记录引用（Run #{linked_run.id}），不能删除")
    db.delete(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="该测试计划仍被其他数据引用，暂时不能删除")
    return {"ok": True}


@router.get("/{plan_id}/cases", response_model=list[PlanCaseOut])
def list_plan_cases(plan_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    plan = db.get(TestPlan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="测试计划不存在")
    return (
        db.query(TestPlanCase)
        .filter(TestPlanCase.test_plan_id == plan_id)
        .order_by(TestPlanCase.sort_order.asc(), TestPlanCase.id.asc())
        .all()
    )


@router.put("/{plan_id}/cases", response_model=list[PlanCaseOut])
def update_plan_cases(plan_id: int, data: PlanCasesUpdateIn, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    plan = db.get(TestPlan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="测试计划不存在")
    db.query(TestPlanCase).filter(TestPlanCase.test_plan_id == plan_id).delete()
    for idx, item in enumerate(data.items):
        if not db.get(TestCase, item.test_case_id):
            raise HTTPException(status_code=400, detail=f"测试用例不存在：{item.test_case_id}")
        db.add(
            TestPlanCase(
                test_plan_id=plan_id,
                test_case_id=item.test_case_id,
                sort_order=item.sort_order if item.sort_order is not None else idx,
                enabled=item.enabled,
            )
        )
    db.commit()
    return (
        db.query(TestPlanCase)
        .filter(TestPlanCase.test_plan_id == plan_id)
        .order_by(TestPlanCase.sort_order.asc(), TestPlanCase.id.asc())
        .all()
    )

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import AudioFile, TestCase, TestCaseResult, TestPlanCase, User
from ..schemas import TestCaseIn, TestCaseOut

router = APIRouter(prefix="/api/test-cases", tags=["test-cases"])


def _validate_audio_file(db: Session, audio_file_id: int | None) -> None:
    if audio_file_id is not None and not db.get(AudioFile, audio_file_id):
        raise HTTPException(status_code=400, detail=f"音频文件不存在：{audio_file_id}")


@router.post("", response_model=TestCaseOut)
def create_case(data: TestCaseIn, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _validate_audio_file(db, data.audio_file_id)
    row = TestCase(**data.model_dump())
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="测试用例保存失败，请检查关联音频是否存在")
    db.refresh(row)
    return row


@router.get("", response_model=list[TestCaseOut])
def list_cases(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(TestCase).order_by(TestCase.id.desc()).all()


@router.get("/{case_id}", response_model=TestCaseOut)
def get_case(case_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(TestCase, case_id)
    if not row:
        raise HTTPException(status_code=404, detail="测试用例不存在")
    return row


@router.put("/{case_id}", response_model=TestCaseOut)
def update_case(case_id: int, data: TestCaseIn, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(TestCase, case_id)
    if not row:
        raise HTTPException(status_code=404, detail="测试用例不存在")
    _validate_audio_file(db, data.audio_file_id)
    for key, value in data.model_dump().items():
        setattr(row, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="测试用例保存失败，请检查关联音频是否存在")
    db.refresh(row)
    return row


@router.delete("/{case_id}")
def delete_case(case_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(TestCase, case_id)
    if not row:
        raise HTTPException(status_code=404, detail="测试用例不存在")
    linked_plan = db.query(TestPlanCase).filter(TestPlanCase.test_case_id == case_id).order_by(TestPlanCase.id.asc()).first()
    if linked_plan:
        raise HTTPException(status_code=400, detail=f"该测试用例仍被测试计划引用（关联 ID: {linked_plan.test_plan_id}）")
    linked_result = db.query(TestCaseResult).filter(TestCaseResult.case_id == case_id).order_by(TestCaseResult.id.asc()).first()
    if linked_result:
        raise HTTPException(status_code=400, detail=f"该测试用例已有执行记录（Result #{linked_result.id}），不能删除")
    db.delete(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="该测试用例仍被其他数据引用，暂时不能删除")
    return {"ok": True}

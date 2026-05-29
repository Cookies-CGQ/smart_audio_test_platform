from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import TestRun, User
from ..services.report_service import generate_reports

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/{run_id}/html")
def report_html(run_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="测试记录不存在")
    html_path, _ = generate_reports(db, run_id)
    return FileResponse(html_path, media_type="text/html", filename=f"run_{run_id}_report.html")


@router.get("/{run_id}/xlsx")
def report_xlsx(run_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="测试记录不存在")
    _, xlsx_path = generate_reports(db, run_id)
    return FileResponse(
        xlsx_path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"run_{run_id}_report.xlsx",
    )

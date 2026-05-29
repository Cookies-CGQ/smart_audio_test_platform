import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
import numpy as np
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import AUDIO_DIR
from ..database import get_db
from ..deps import get_current_user
from ..models import AudioFile, TestCase, User
from ..schemas import AudioFileOut, AudioWaveformOut

router = APIRouter(prefix="/api/audio", tags=["audio"])


def read_audio_info(path: Path):
    try:
        import soundfile as sf
        with sf.SoundFile(str(path)) as f:
            return {
                "duration_sec": len(f) / float(f.samplerate),
                "sample_rate": f.samplerate,
                "channels": f.channels,
                "format": f.format,
            }
    except Exception:
        return {
            "duration_sec": None,
            "sample_rate": None,
            "channels": None,
            "format": path.suffix.lstrip(".").upper(),
        }


def build_waveform(path: Path, points: int = 480):
    try:
        import soundfile as sf
        with sf.SoundFile(str(path)) as f:
            frames = len(f)
            if frames <= 0:
                return {
                    "duration_sec": 0,
                    "sample_rate": f.samplerate,
                    "channels": f.channels,
                    "format": f.format,
                    "subtype": f.subtype,
                    "frames": 0,
                    "file_size_bytes": path.stat().st_size,
                    "peaks": [],
                }

            bucket_size = max(frames // points, 1)
            peaks: list[float] = []
            while len(peaks) < points:
                block = f.read(bucket_size, dtype="float32", always_2d=True)
                if block.size == 0:
                    break
                peaks.append(float(np.max(np.abs(block))))

            if len(peaks) > points:
                peaks = peaks[:points]
            if len(peaks) < points and peaks:
                peaks.extend([peaks[-1]] * (points - len(peaks)))

            return {
                "duration_sec": frames / float(f.samplerate),
                "sample_rate": f.samplerate,
                "channels": f.channels,
                "format": f.format,
                "subtype": f.subtype,
                "frames": frames,
                "file_size_bytes": path.stat().st_size,
                "peaks": [round(min(max(v, 0.0), 1.0), 4) for v in peaks],
            }
    except Exception:
        return {
            "duration_sec": None,
            "sample_rate": None,
            "channels": None,
            "format": path.suffix.lstrip(".").upper(),
            "subtype": None,
            "frames": None,
            "file_size_bytes": path.stat().st_size if path.exists() else None,
            "peaks": [],
        }


@router.post("/upload", response_model=AudioFileOut)
def upload_audio(file: UploadFile = File(...), _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    suffix = Path(file.filename or "audio.wav").suffix.lower()
    if suffix not in {".wav", ".mp3", ".flac", ".ogg", ".m4a"}:
        raise HTTPException(status_code=400, detail="暂不支持该音频格式")
    stored = AUDIO_DIR / f"{uuid4().hex}{suffix}"
    with stored.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    info = read_audio_info(stored)
    row = AudioFile(
        filename=file.filename or stored.name,
        stored_path=str(stored),
        **info,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("", response_model=list[AudioFileOut])
def list_audio(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(AudioFile).order_by(AudioFile.id.desc()).all()


@router.get("/{audio_id}/waveform", response_model=AudioWaveformOut)
def get_audio_waveform(audio_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(AudioFile, audio_id)
    if not row:
        raise HTTPException(status_code=404, detail="音频文件不存在")
    path = Path(row.stored_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="音频文件不存在")
    return {
        "id": row.id,
        "filename": row.filename,
        **build_waveform(path),
    }


@router.delete("/{audio_id}")
def delete_audio(audio_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(AudioFile, audio_id)
    if not row:
        raise HTTPException(status_code=404, detail="音频文件不存在")
    linked_case = db.query(TestCase).filter(TestCase.audio_file_id == audio_id).order_by(TestCase.id.asc()).first()
    if linked_case:
        raise HTTPException(status_code=400, detail=f"该音频文件仍被测试用例引用：{linked_case.name}")
    db.delete(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="该音频文件仍被其他配置引用，暂时不能删除")
    try:
        Path(row.stored_path).unlink(missing_ok=True)
    except Exception:
        pass
    return {"ok": True}


@router.get("/{audio_id}/download")
def download_audio(audio_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(AudioFile, audio_id)
    if not row:
        raise HTTPException(status_code=404, detail="音频文件不存在")
    path = Path(row.stored_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="音频文件不存在")
    return FileResponse(path, filename=row.filename)

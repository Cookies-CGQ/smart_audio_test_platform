from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path
from typing import Callable


class SerialCapture:
    def __init__(self, port: str | None, baudrate: int | None, log_path: Path, on_line: Callable[[str], None] | None = None):
        self.port = port
        self.baudrate = baudrate or 115200
        self.log_path = log_path
        self.on_line = on_line
        self._lines: list[str] = []
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._serial = None
        self.open_error: str | None = None

    def start(self) -> bool:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.port:
            self._append("未配置串口，跳过串口读取")
            return False
        try:
            import serial
            self._serial = serial.Serial(self.port, self.baudrate, timeout=0.1)
        except Exception as exc:
            self.open_error = str(exc)
            self._append(f"打开串口失败：{exc}")
            return False
        self._thread = threading.Thread(target=self._read_loop, name=f"serial-{self.port}", daemon=True)
        self._thread.start()
        self._append(f"串口已打开：{self.port} @ {self.baudrate}")
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        try:
            if self._serial:
                self._serial.close()
        except Exception:
            pass
        self._append("串口读取已停止")

    def line_count(self) -> int:
        with self._lock:
            return len(self._lines)

    def get_lines_since(self, index: int) -> list[str]:
        with self._lock:
            return list(self._lines[index:])

    def get_text_since(self, index: int) -> str:
        return "\n".join(self.get_lines_since(index))

    def snapshot(self) -> list[str]:
        with self._lock:
            return list(self._lines)

    def write(self, payload: str) -> None:
        if not self._serial:
            raise RuntimeError("串口未打开")
        self._serial.write(payload.encode("utf-8"))

    def _read_loop(self) -> None:
        buffer = b""
        while not self._stop.is_set():
            try:
                chunk = self._serial.read(256) if self._serial else b""
                if not chunk:
                    continue
                buffer += chunk
                while b"\n" in buffer:
                    raw, buffer = buffer.split(b"\n", 1)
                    line = raw.decode("utf-8", errors="replace").rstrip("\r")
                    self._append(line)
            except Exception as exc:
                self._append(f"串口读取异常：{exc}")
                break
        if buffer:
            self._append(buffer.decode("utf-8", errors="replace").rstrip("\r"))

    def _append(self, message: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        line = f"[{ts}] {message}"
        with self._lock:
            self._lines.append(line)
        try:
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass
        if self.on_line:
            try:
                self.on_line(line)
            except Exception:
                pass


class ImportedLogCapture:
    """SerialCapture-compatible adapter for imported DUT logs."""

    def __init__(self, source_path: str | Path | None, log_path: Path, on_line: Callable[[str], None] | None = None):
        self.source_path = Path(source_path) if source_path else None
        self.log_path = log_path
        self.on_line = on_line
        self._lines: list[str] = []
        self._lock = threading.Lock()
        self.open_error: str | None = None

    def start(self) -> bool:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.source_path:
            self.open_error = "未选择导入日志文件"
            self._append("未选择导入日志文件")
            return False
        if not self.source_path.exists():
            self.open_error = f"导入日志文件不存在：{self.source_path}"
            self._append(self.open_error)
            return False
        try:
            text = _read_text_with_fallback(self.source_path)
        except Exception as exc:
            self.open_error = str(exc)
            self._append(f"读取导入日志失败：{exc}")
            return False
        self._append(f"已导入日志文件：{self.source_path}")
        for line in text.splitlines():
            self._append(line)
        self._append("导入日志读取完成")
        return True

    def stop(self) -> None:
        self._append("导入日志模式已结束")

    def line_count(self) -> int:
        with self._lock:
            return len(self._lines)

    def get_lines_since(self, index: int) -> list[str]:
        with self._lock:
            return list(self._lines[index:])

    def get_text_since(self, index: int) -> str:
        return "\n".join(self.get_lines_since(index))

    def snapshot(self) -> list[str]:
        with self._lock:
            return list(self._lines)

    def write(self, payload: str) -> None:
        raise RuntimeError("导入日志模式不支持发送串口命令")

    def _append(self, message: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        line = f"[{ts}] {message}"
        with self._lock:
            self._lines.append(line)
        try:
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass
        if self.on_line:
            try:
                self.on_line(line)
            except Exception:
                pass


def _read_text_with_fallback(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gbk", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")

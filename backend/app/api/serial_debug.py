from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..auth import decode_token
from ..config import LOG_DIR
from ..hardware.serial_capture import SerialCapture
from ..runtime import ws_hub

router = APIRouter(tags=["serial-debug"])


@router.websocket("/ws/serial-debug")
async def serial_debug_ws(websocket: WebSocket, token: str | None = None, port: str | None = None, baudrate: int = 115200):
    if not token:
        await websocket.accept()
        await websocket.close(code=4401)
        return
    try:
        decode_token(token)
    except Exception:
        await websocket.accept()
        await websocket.close(code=4401)
        return

    channel = f"serial-debug:{id(websocket)}"
    log_path = Path(LOG_DIR) / "serial_debug.log"
    capture: SerialCapture | None = None
    await ws_hub.connect(channel, websocket)
    try:
        capture = SerialCapture(
            port,
            baudrate,
            log_path,
            on_line=lambda line: ws_hub.emit(channel, {"type": "serial_log", "line": line}),
        )
        started = capture.start()
        if started:
            ws_hub.emit(channel, {"type": "status", "message": f"串口调试连接已启动：{port}"})
        else:
            ws_hub.emit(channel, {"type": "status", "message": f"串口调试未启动：{capture.open_error or '未选择串口'}"})
        while True:
            text = await websocket.receive_text()
            if text.startswith("send:") and capture:
                capture.write(text[5:])
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        ws_hub.emit(channel, {"type": "error", "message": str(exc)})
    finally:
        if capture:
            capture.stop()
        ws_hub.disconnect(channel, websocket)

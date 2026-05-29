from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from threading import Lock
from typing import Any

from fastapi import WebSocket


class WebSocketHub:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._history: dict[str, deque[dict[str, Any]]] = defaultdict(lambda: deque(maxlen=300))
        self._lock = Lock()
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, channel: str, websocket: WebSocket) -> None:
        await websocket.accept()
        with self._lock:
            self._connections[channel].add(websocket)
            history = list(self._history[channel])
        for event in history:
            await websocket.send_json(event)

    def disconnect(self, channel: str, websocket: WebSocket) -> None:
        with self._lock:
            self._connections[channel].discard(websocket)

    async def broadcast(self, channel: str, event: dict[str, Any]) -> None:
        with self._lock:
            targets = list(self._connections[channel])
        dead: list[WebSocket] = []
        for websocket in targets:
            try:
                await websocket.send_json(event)
            except Exception:
                dead.append(websocket)
        if dead:
            with self._lock:
                for websocket in dead:
                    self._connections[channel].discard(websocket)

    def emit(self, channel: str, event: dict[str, Any]) -> None:
        with self._lock:
            self._history[channel].append(event)
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(self.broadcast(channel, event), self._loop)


ws_hub = WebSocketHub()

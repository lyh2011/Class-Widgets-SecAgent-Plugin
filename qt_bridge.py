"""Marshal HTTP tool calls onto the Qt GUI thread."""

from __future__ import annotations

import threading
from typing import Any, Callable

from PySide6.QtCore import QObject, Qt, Signal, Slot

from service import ToolError

DispatchFn = Callable[[str, dict[str, Any]], Any]


class QtInvoker(QObject):
    _requested = Signal(int)

    def __init__(self, dispatch: DispatchFn) -> None:
        super().__init__()
        self._dispatch = dispatch
        self._lock = threading.Lock()
        self._next_id = 0
        self._pending: dict[int, dict[str, Any]] = {}
        self._requested.connect(self._run, Qt.ConnectionType.QueuedConnection)

    def call(self, name: str, args: dict[str, Any], timeout: float = 60) -> Any:
        event = threading.Event()
        with self._lock:
            request_id = self._next_id
            self._next_id += 1
            self._pending[request_id] = {
                "name": name,
                "args": args,
                "event": event,
                "result": None,
                "error": None,
            }
        self._requested.emit(request_id)
        if not event.wait(timeout):
            with self._lock:
                self._pending.pop(request_id, None)
            raise ToolError("Class Widgets 主线程调用超时", 504)
        with self._lock:
            box = self._pending.pop(request_id)
        error = box["error"]
        if error is not None:
            raise error
        return box["result"]

    @Slot(int)
    def _run(self, request_id: int) -> None:
        with self._lock:
            box = self._pending.get(request_id)
        if box is None:
            return
        try:
            box["result"] = self._dispatch(box["name"], box["args"])
        except Exception as error:  # noqa: BLE001
            box["error"] = error
        finally:
            box["event"].set()

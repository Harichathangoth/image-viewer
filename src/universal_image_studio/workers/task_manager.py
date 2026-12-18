"""Asynchronous QThreadPool worker orchestration with cancellation and signals."""

from __future__ import annotations

import logging
import threading
import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from universal_image_studio.core.exceptions import CancelledError

logger = logging.getLogger(__name__)


class CancellationToken:
    """Thread-safe cooperative cancellation token."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def is_cancelled(self) -> bool:
        return self._event.is_set()

    def raise_if_cancelled(self) -> None:
        if self._event.is_set():
            raise CancelledError("Operation cancelled by user")


class WorkerSignals(QObject):
    """Qt signals emitted by background tasks onto the main thread."""

    started = Signal()
    progress = Signal(int, str)  # percent (0..100), status message
    item_progress = Signal(int, str, str, int)  # row_index, status, message, output_size
    finished = Signal(object)
    error = Signal(str)
    cancelled = Signal()


class FunctionTask(QRunnable):
    """QRunnable wrapping any callable with CancellationToken and progress callback."""

    def __init__(
        self,
        fn: Callable[..., Any],
        *args: Any,
        token: CancellationToken | None = None,
        pass_progress: bool = False,
        pass_token: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.token = token or CancellationToken()
        self.pass_progress = pass_progress
        self.pass_token = pass_token
        self.signals = WorkerSignals()

    def run(self) -> None:
        self.signals.started.emit()
        try:
            self.token.raise_if_cancelled()
            call_kwargs = dict(self.kwargs)
            if self.pass_token:
                call_kwargs["token"] = self.token
            if self.pass_progress:
                call_kwargs["progress_cb"] = lambda pct, msg="": self.signals.progress.emit(
                    int(pct), str(msg)
                )
            result = self.fn(*self.args, **call_kwargs)
            self.token.raise_if_cancelled()
            self.signals.finished.emit(result)
        except CancelledError:
            self.signals.cancelled.emit()
        except Exception as exc:
            logger.exception("Worker task failed: %s", exc)
            tb = traceback.format_exc(limit=3)
            self.signals.error.emit(f"{exc}\n{tb}")


class TaskManager(QObject):
    """Central manager for background image loading, thumbnails, conversion, and batch jobs."""

    def __init__(self, max_threads: int | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.pool = QThreadPool.globalInstance()
        if max_threads is not None:
            self.pool.setMaxThreadCount(max(2, max_threads))
        self._active_tasks: set[FunctionTask] = set()

    def submit(
        self,
        fn: Callable[..., Any],
        *args: Any,
        token: CancellationToken | None = None,
        pass_progress: bool = False,
        pass_token: bool = False,
        on_finished: Callable[[Any], None] | None = None,
        on_error: Callable[[str], None] | None = None,
        on_progress: Callable[[int, str], None] | None = None,
        on_cancelled: Callable[[], None] | None = None,
        **kwargs: Any,
    ) -> FunctionTask:
        """Schedule a callable on the thread pool and wire optional callbacks."""
        task = FunctionTask(
            fn,
            *args,
            token=token,
            pass_progress=pass_progress,
            pass_token=pass_token,
            **kwargs,
        )
        self._active_tasks.add(task)

        def _cleanup() -> None:
            self._active_tasks.discard(task)

        if on_finished is not None:
            task.signals.finished.connect(on_finished)
        if on_error is not None:
            task.signals.error.connect(on_error)
        if on_progress is not None:
            task.signals.progress.connect(on_progress)
        if on_cancelled is not None:
            task.signals.cancelled.connect(on_cancelled)

        task.signals.finished.connect(lambda _res: _cleanup())
        task.signals.error.connect(lambda _err: _cleanup())
        task.signals.cancelled.connect(_cleanup)

        self.pool.start(task)
        return task

    def wait_for_done(self, msecs: int = 5000) -> bool:
        return self.pool.waitForDone(msecs)

"""Single-instance local IPC server/client using QtNetwork QLocalServer/QLocalSocket."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable

from PySide6.QtCore import QObject
from PySide6.QtNetwork import QLocalServer, QLocalSocket

logger = logging.getLogger(__name__)

DEFAULT_SERVER_NAME = "SreenilPixel_SingleInstance_v1"


def try_forward_to_running_instance(
    file_path: str | None,
    *,
    viewer_only: bool = True,
    server_name: str = DEFAULT_SERVER_NAME,
    timeout_ms: int = 500,
) -> bool:
    """If an instance is already listening on `server_name`, send it the open payload and return True."""
    socket = QLocalSocket()
    socket.connectToServer(server_name)
    if not socket.waitForConnected(timeout_ms):
        return False

    payload = json.dumps({"path": file_path or "", "viewer_only": viewer_only}).encode("utf-8")
    socket.write(payload + b"\n")
    socket.flush()
    socket.waitForBytesWritten(timeout_ms)
    # Wait briefly for peer acknowledgement or close so Windows Named Pipe flushes cleanly
    socket.waitForReadyRead(400)
    socket.disconnectFromServer()
    return True


class SingleInstanceServer(QObject):
    """Listens for file-open messages from secondary Explorer launches."""

    def __init__(
        self,
        on_open_request: Callable[[str, bool], None],
        *,
        server_name: str = DEFAULT_SERVER_NAME,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_open_request = on_open_request
        self._buffers: dict[int, bytearray] = {}
        self._server = QLocalServer(self)
        QLocalServer.removeServer(server_name)
        if not self._server.listen(server_name):
            logger.warning(
                "Could not listen on single-instance pipe %s: %s",
                server_name,
                self._server.errorString(),
            )
        else:
            self._server.newConnection.connect(self._handle_connection)

    def _handle_connection(self) -> None:
        while self._server.hasPendingConnections():
            client = self._server.nextPendingConnection()
            if client is None:
                continue
            cid = id(client)
            self._buffers[cid] = bytearray()
            client.readyRead.connect(lambda c=client: self._on_client_data(c))
            client.disconnected.connect(lambda c=client: self._on_client_disconnected(c))
            if client.bytesAvailable() > 0:
                self._on_client_data(client)

    def _on_client_data(self, client: QLocalSocket) -> None:
        cid = id(client)
        buf = self._buffers.setdefault(cid, bytearray())
        buf.extend(bytes(client.readAll()))
        if b"\n" in buf:
            line, _, _rest = buf.partition(b"\n")
            self._buffers.pop(cid, None)
            client.write(b"OK\n")
            client.flush()
            client.disconnectFromServer()
            self._dispatch_line(line)

    def _on_client_disconnected(self, client: QLocalSocket) -> None:
        cid = id(client)
        buf = self._buffers.pop(cid, None)
        if buf is not None:
            buf.extend(bytes(client.readAll()))
            if buf.strip():
                self._dispatch_line(bytes(buf))
        client.deleteLater()

    def _dispatch_line(self, raw_bytes: bytes) -> None:
        raw = raw_bytes.decode("utf-8", errors="replace").strip()
        if not raw:
            return
        try:
            data = json.loads(raw.splitlines()[0])
            path = str(data.get("path", "")).strip()
            viewer_only = bool(data.get("viewer_only", True))
            self._on_open_request(path, viewer_only)
        except Exception as exc:
            logger.debug("Invalid IPC payload: %s", exc)

    def close(self) -> None:
        self._server.close()

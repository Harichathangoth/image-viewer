"""Application entry point for Universal Image Studio."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from universal_image_studio.core import setup_logging
from universal_image_studio.core.paths import get_app_asset_path
from universal_image_studio.core.single_instance import (
    SingleInstanceServer,
    try_forward_to_running_instance,
)
from universal_image_studio.ui import MainWindow
from universal_image_studio.version import APP_DOMAIN, APP_NAME, APP_ORG, APP_VERSION


def create_application(argv: list[str] | None = None) -> QApplication:
    """Create or reuse the QApplication instance with standard metadata."""
    existing = QApplication.instance()
    app = existing if isinstance(existing, QApplication) else QApplication(
        argv if argv is not None else sys.argv
    )
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(APP_ORG)
    app.setOrganizationDomain(APP_DOMAIN)
    icon_file = get_app_asset_path("app_icon.ico") or get_app_asset_path("app_icon.png")
    if icon_file is not None:
        app.setWindowIcon(QIcon(str(icon_file)))
    return app


def main(argv: list[str] | None = None) -> int:
    """Initialize logging, enforce single-instance IPC when appropriate, and enter Qt event loop."""
    parser = argparse.ArgumentParser(prog="universal-image-studio", description=APP_NAME)
    parser.add_argument(
        "image_path",
        nargs="?",
        help="Optional image or folder path to open on startup",
    )
    parser.add_argument(
        "--studio",
        action="store_true",
        help="Force full Studio workspace even when opening a single image file",
    )
    parser.add_argument(
        "--new-window",
        action="store_true",
        help="Open a new window instead of reusing an already-running instance",
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Initialize window and codec registry, print diagnostics, and exit 0",
    )
    args, qt_args = parser.parse_known_args(argv)

    log_path = setup_logging()
    logger = logging.getLogger(__name__)
    logger.info("Starting %s v%s (log=%s)", APP_NAME, APP_VERSION, log_path)

    app = create_application([sys.argv[0], *qt_args])

    if not args.smoke_test and not args.new_window:
        viewer_only = bool(args.image_path and Path(args.image_path).is_file() and not args.studio)
        if try_forward_to_running_instance(args.image_path, viewer_only=viewer_only):
            logger.info("Forwarded open request to running instance: %s", args.image_path)
            return 0

    window = MainWindow()

    if args.smoke_test:
        dec_count = len(window.registry.supported_decode_formats())
        enc_count = len(window.registry.supported_encode_formats())
        print(f"{APP_NAME} v{APP_VERSION} OK | Decoders={dec_count} | Encoders={enc_count}")
        window.close()
        return 0

    ipc_server = None
    if not args.new_window:
        ipc_server = SingleInstanceServer(window.handle_external_open_request, parent=window)

    if args.image_path:
        target = Path(args.image_path)
        if target.is_dir():
            window.open_folder(target)
        elif target.is_file():
            if not args.studio:
                window.set_viewer_only_mode(True)
            window.open_image_path(target, defer_folder_scan=True)

    window.show()
    exit_code = app.exec()
    if ipc_server is not None:
        ipc_server.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

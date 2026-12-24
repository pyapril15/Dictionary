"""Entry point for initializing and launching the Dictionary desktop application."""

import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from src.app_logic.app_config import AppConfig
from src.app_logic.log import Log
from src.app_services.github_service import UpdateUtility
from src.app_ui.main_window import MainWindow
from src.app_ui.ui_update_window import UpdateWindow


class DictionaryApp:
    """Encapsulates application setup, update orchestration, and the Qt event loop."""

    def __init__(self, config: AppConfig, log: Log) -> None:
        self._config = config
        self._log = log
        self._logger_app = log.app
        self._logger_update = log.update

        try:
            self._logger_app.info("Initializing DictionaryApp instance.")
            self._app: QApplication = QApplication(sys.argv)
            self._window: Optional[MainWindow] = None
            self._update_utility: UpdateUtility = UpdateUtility(config, log)
            self._initialize_app()
        except Exception as exc:
            self._logger_app.exception("Critical failure during app initialization: %s", exc)
            sys.exit(1)

    def _initialize_app(self) -> None:
        try:
            self._app.aboutToQuit.connect(self._on_close)
            self._app.setWindowIcon(QIcon(self._config.app_icon_path))
            self._logger_app.info("Window icon set from path: %s", self._config.app_icon_path)
            self._load_stylesheet()
        except Exception as exc:
            self._logger_app.exception("Error during UI setup: %s", exc)

        try:
            self._logger_app.info("Checking update status.")
            if self._update_utility.is_version_discontinued():
                self._logger_update.warning(
                    "Application version %s is discontinued. Initiating forced update.",
                    self._config.app_version,
                )
                started = self._update_utility.update_for_discontinued(
                    self._on_discontinued_found
                )
                if not started:
                    self._logger_update.critical(
                        "No valid update available for discontinued version. Exiting."
                    )
                    sys.exit(1)
            else:
                self._update_utility.check_for_updates(self._on_update_found)
        except Exception as exc:
            self._logger_update.exception("Failed to check for updates: %s", exc)

    def _load_stylesheet(self) -> None:
        try:
            with open(self._config.stylesheet, "r", encoding="utf-8") as stylesheet_file:
                qss = stylesheet_file.read()
            self._app.setStyleSheet(qss)
            self._logger_app.info("Stylesheet loaded successfully: %s", self._config.stylesheet)
        except FileNotFoundError:
            self._logger_app.error("Stylesheet file not found: %s", self._config.stylesheet)
        except PermissionError:
            self._logger_app.error(
                "Permission denied when accessing stylesheet: %s", self._config.stylesheet
            )
        except Exception as exc:
            self._logger_app.exception("Unexpected error loading stylesheet: %s", exc)

    def _resolve_downloaded_exe_path(
        self,
        update_dialog: UpdateWindow,
        target_version: str,
    ) -> Path:
        update_manager = getattr(update_dialog, "update_manager", None)
        if update_manager is not None and hasattr(update_manager, "download_path"):
            return Path(update_manager.download_path)
        return Path(self._config.exe_dir).parent / f"Dictionary_{target_version}.exe"

    def _on_update_found(
        self,
        release_info: dict[str, Any],
        update_url: str,
        version_tuple: tuple[str, str],
    ) -> None:
        try:
            current_version, target_version = version_tuple
            self._logger_update.info(
                "Optional update available (%s -> %s). Displaying update dialog.",
                current_version,
                target_version,
            )
            update_dialog = UpdateWindow(release_info, update_url, version_tuple, False, self._log)

            def handle_success() -> None:
                downloaded_exe = self._resolve_downloaded_exe_path(update_dialog, target_version)
                self._logger_update.info(
                    "Optional update downloaded (%s). Scheduling replacement.", downloaded_exe
                )
                self._schedule_self_delete(
                    target_version=target_version,
                    new_exe_path=downloaded_exe,
                )

            update_dialog.update_finished.connect(handle_success)
            update_dialog.exec()
        except Exception as exc:
            self._logger_update.exception("Failed to show optional update dialog: %s", exc)

    def _on_discontinued_found(
        self,
        release_info: dict[str, Any],
        update_url: str,
        version_tuple: tuple[str, str],
    ) -> None:
        try:
            current_version, target_version = version_tuple
            self._logger_update.info(
                "Launching forced update dialog (%s -> %s).",
                current_version,
                target_version,
            )
            update_dialog = UpdateWindow(release_info, update_url, version_tuple, True, self._log)

            def handle_close() -> None:
                self._logger_update.warning("User declined mandatory update. Exiting application.")
                sys.exit(0)

            def handle_success() -> None:
                downloaded_exe = self._resolve_downloaded_exe_path(update_dialog, target_version)
                self._logger_update.info(
                    "Mandatory update finished (%s). Initiating cleanup.", downloaded_exe
                )
                self._schedule_self_delete(
                    target_version=target_version,
                    new_exe_path=downloaded_exe,
                )

            update_dialog.rejected.connect(handle_close)
            update_dialog.update_finished.connect(handle_success)
            update_dialog.exec()
        except Exception as exc:
            self._logger_update.exception("Error during forced update process: %s", exc)
            sys.exit(1)

    def _schedule_self_delete(
        self,
        target_version: str,
        new_exe_path: Optional[Path] = None,
    ) -> None:
        """Launch a batch helper to delete the old executable and start the downloaded binary."""
        if not getattr(sys, "frozen", False):
            self._logger_app.info(
                "Skipping self-delete while running from source. Downloaded update: %s",
                new_exe_path or f"Dictionary_{target_version}.exe",
            )
            return

        current_exe_path = Path(self._config.exe_dir).resolve()
        folder = current_exe_path.parent
        replacement_exe = (
            Path(new_exe_path).resolve()
            if new_exe_path is not None
            else folder / f"Dictionary_{target_version}.exe"
        )

        if not replacement_exe.exists():
            self._logger_app.error(
                "Replacement executable not found; aborting self-delete: %s", replacement_exe
            )
            return

        batch_script = "\n".join(
            [
                "@echo off",
                "timeout /t 2 /nobreak > NUL",
                f'del "{current_exe_path}" > NUL 2>&1',
                f'start "" "{replacement_exe}"',
                'del "%~f0" > NUL 2>&1',
                "",
            ]
        )

        batch_path = folder / "delete_self.bat"
        try:
            batch_path.write_text(batch_script, encoding="utf-8")
            self._logger_app.info("Self-deletion batch script created: %s", batch_path)
            subprocess.Popen(["cmd", "/c", str(batch_path)])
        except Exception as exc:
            self._logger_app.exception("Failed to schedule self-deletion after update: %s", exc)
            return

        sys.exit(0)

    def _on_close(self) -> None:
        self._logger_app.info("Application is closing. Performing cleanup.")

    def run(self) -> None:
        try:
            self._logger_app.info("Creating and displaying main window.")
            self._window = MainWindow(self._config, self._log)
            self._window.show()
            self._logger_app.info("Main event loop started.")
            sys.exit(self._app.exec())
        except Exception as exc:
            self._logger_app.exception("Unhandled error in application loop: %s", exc)
            sys.exit(1)


if __name__ == "__main__":
    _config = AppConfig()
    _config.ensure_structure()

    _log = Log(_config)
    _log.app.info("Application launch sequence started.")
    _log.config.info("Directory structure validated and ready.")

    try:
        app = DictionaryApp(_config, _log)
        app.run()
    except Exception as fatal_error:
        _log.app.critical("Fatal error in main block: %s", fatal_error, exc_info=True)
        sys.exit(1)

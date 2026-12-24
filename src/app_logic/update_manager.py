"""Threaded update download worker and Qt signal coordinator."""

import os
import sys
import tempfile
import threading
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

import requests
from PySide6.QtCore import QObject, Signal

from src.app_logic.log import Log
from src.utils.meta import MetaQObjectABC

DOWNLOAD_CHUNK_SIZE = 8192
DOWNLOAD_TIMEOUT_SECONDS = 15


def resolve_update_download_dir() -> Path:
    """Return the destination folder for downloaded update executables.

    Frozen builds save next to ``sys.executable`` so replacement scripts can
    swap binaries cleanly. Source runs use a temp directory to keep the repo clean.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(tempfile.gettempdir()) / "DictionaryApp_updates"


class AbstractDownloadWorker(QObject, ABC, metaclass=MetaQObjectABC):
    """Abstract QObject base class for background update downloaders."""

    def __init__(self, url: str, save_path: str, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._url: str = url
        self._save_path: str = save_path

    @abstractmethod
    def start(self) -> None:
        """Start downloading the update file."""

    @abstractmethod
    def _download_file(self) -> None:
        """Execute the streaming HTTP download."""


class AbstractUpdateManager(QObject, ABC, metaclass=MetaQObjectABC):
    """Abstract QObject interface coordinating update downloads and restarts."""

    def __init__(
        self,
        update_url: str,
        version: str,
        download_dir: Optional[Path] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._update_url: str = update_url
        self._version: str = version
        self._download_dir: Path = download_dir or resolve_update_download_dir()
        self._filename: str = f"Dictionary_{version}.exe"
        self._save_path: Path = self._download_dir / self._filename

    @property
    def download_path(self) -> Path:
        """Return the full destination path of the downloaded update executable."""
        return self._save_path

    @abstractmethod
    def start_update(self) -> None:
        """Begin downloading the update."""

    @abstractmethod
    def close_application(self) -> None:
        """Emit the restart signal so callers can schedule cleanup and relaunch."""


class DownloadWorker(AbstractDownloadWorker):
    """Downloads an update executable on a daemon thread using a ``.part`` temp file."""

    progress_signal = Signal(int)
    status_signal = Signal(str)
    download_complete_signal = Signal()

    def __init__(
        self,
        url: str,
        save_path: str,
        log: Log,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(url, save_path, parent)
        self._logger = log.update
        self._cancel_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._logger.debug("DownloadWorker initialized (target=%s).", save_path)

    def cancel(self) -> None:
        """Signal the active download loop to abort and clean up its partial file."""
        self._cancel_event.set()

    def start(self) -> None:
        """Launch the download in a background daemon thread."""
        self._cancel_event.clear()
        self._logger.info("Launching download thread for %s.", self._save_path)
        try:
            self._thread = threading.Thread(target=self._download_file, daemon=True)
            self._thread.start()
        except Exception as exc:
            self._logger.critical("Failed to start download thread: %s", exc)
            self.status_signal.emit(f"Thread start error: {exc}")

    def _download_file(self) -> None:
        target_path = Path(self._save_path)
        part_path = target_path.with_suffix(f"{target_path.suffix}.part")
        self._logger.info("Downloading update from %s to %s.", self._url, part_path)

        try:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            with requests.get(
                self._url,
                stream=True,
                timeout=DOWNLOAD_TIMEOUT_SECONDS,
            ) as response:
                response.raise_for_status()
                total_size = int(response.headers.get("content-length", 0))
                bytes_downloaded = 0

                with open(part_path, "wb") as output_file:
                    for chunk in response.iter_content(chunk_size=DOWNLOAD_CHUNK_SIZE):
                        if self._cancel_event.is_set():
                            raise InterruptedError("Download cancelled.")
                        if not chunk:
                            continue
                        output_file.write(chunk)
                        bytes_downloaded += len(chunk)
                        if total_size > 0:
                            progress = min(int((bytes_downloaded / total_size) * 100), 100)
                            self.progress_signal.emit(progress)

            if bytes_downloaded == 0:
                raise ValueError("Download failed: received empty response body.")

            os.replace(part_path, target_path)
            self.progress_signal.emit(100)
            self._logger.info("Download completed: %s", target_path)
            self.download_complete_signal.emit()
        except InterruptedError:
            part_path.unlink(missing_ok=True)
            self._logger.info("Download cancelled; partial file removed: %s", part_path)
            self.status_signal.emit("Download cancelled.")
        except requests.RequestException as exc:
            part_path.unlink(missing_ok=True)
            self._logger.error("Network error during download: %s", exc)
            self.status_signal.emit(f"Network error: {exc}")
        except Exception as exc:
            part_path.unlink(missing_ok=True)
            self._logger.critical("Unexpected download error: %s", exc)
            self.status_signal.emit(f"Download failed: {exc}")


class UpdateManager(AbstractUpdateManager):
    """Coordinates ``DownloadWorker`` signals and update lifecycle transitions."""

    progress_signal = Signal(int)
    status_signal = Signal(str)
    download_complete_signal = Signal()
    restart_signal = Signal()

    def __init__(
        self,
        update_url: str,
        version: str,
        log: Log,
        download_dir: Optional[Path] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(update_url, version, download_dir, parent)
        self._logger = log.update
        self._logger.info(
            "Initializing UpdateManager for version %s (dest=%s).",
            version,
            self._save_path,
        )
        self._worker = DownloadWorker(update_url, str(self._save_path), log, parent=self)
        self._connect_signals()

    def _connect_signals(self) -> None:
        self._worker.progress_signal.connect(self.progress_signal.emit)
        self._worker.status_signal.connect(self.status_signal.emit)
        self._worker.download_complete_signal.connect(self.download_complete_signal.emit)
        self._logger.debug("DownloadWorker signals connected to UpdateManager.")

    def start_update(self) -> None:
        """Start the update download."""
        self._logger.info("Starting update download for version %s.", self._version)
        try:
            self._worker.start()
        except Exception as exc:
            self._logger.error("Error starting update: %s", exc)
            self.status_signal.emit(f"Update start failed: {exc}")

    def cancel_update(self) -> None:
        """Cancel an in-progress download and clean up partial files."""
        self._logger.info("Cancelling update download for version %s.", self._version)
        self._worker.cancel()

    def close_application(self) -> None:
        """Emit ``restart_signal`` for callers wiring post-update restart hooks."""
        self._logger.info("Emitting restart_signal for version %s.", self._version)
        self.restart_signal.emit()

"""
Update dialog window for the Dictionary application.

Displays available or mandatory update details, streams download progress,
surfaces error/cancellation status messages, and allows cancelling an active
download cleanly.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPalette
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.app_logic.log import Log
from src.app_logic.update_manager import UpdateManager
from src.utils.meta import MetaQObjectABC


class AbstractUpdateWindow(QDialog, ABC, metaclass=MetaQObjectABC):
    """Abstract base class defining structure and signals for the update dialog."""

    update_started = Signal()
    update_finished = Signal()

    def __init__(
        self,
        update_info: Dict[str, Any],
        update_file_url: Optional[str],
        versions: Tuple[str, str],
        log: Log,
        is_discontinued: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.update_info = update_info
        self.update_file_url = update_file_url
        self.versions = versions
        self._log = log
        self._is_discontinued = is_discontinued
        self.update_manager: Optional[UpdateManager] = None

        self.setWindowTitle("Update Required" if self._is_discontinued else "Update Available")
        self.setFixedSize(440, 360)

        self._init_ui()
        self._init_signals()

        if self.update_file_url:
            self._init_update_manager()

    def showEvent(self, event) -> None:
        """Apply a vertical gradient background when the dialog is displayed."""
        super().showEvent(event)
        self._apply_gradient_background()

    def _init_ui(self) -> None:
        self._create_labels()
        self._create_scroll_area()
        self._create_progress_bar()
        self._create_buttons()
        self._assemble_layout()

    def _init_signals(self) -> None:
        if self.update_manager:
            self._connect_signals()

    def _init_update_manager(self) -> None:
        if self.update_file_url is None:
            return
        self.update_manager = UpdateManager(
            self.update_file_url,
            self.versions[1],
            self._log,
            parent=self,
        )
        self._connect_signals()

    def _apply_gradient_background(self) -> None:
        palette = QPalette()
        gradient = QLinearGradient(0, 0, 0, self.height())
        gradient.setColorAt(0, QColor("#FFDEE9"))
        gradient.setColorAt(1, QColor("#B5FFFC"))
        palette.setBrush(QPalette.Window, QBrush(gradient))
        self.setPalette(palette)
        self.setAutoFillBackground(True)

    @abstractmethod
    def _create_labels(self) -> None:
        """Create title, version, and status labels."""

    @abstractmethod
    def _create_scroll_area(self) -> None:
        """Create scrollable area for release notes."""

    @abstractmethod
    def _create_progress_bar(self) -> None:
        """Create the download progress bar."""

    @abstractmethod
    def _create_buttons(self) -> None:
        """Create action buttons."""

    @abstractmethod
    def _assemble_layout(self) -> None:
        """Assemble UI widgets into the dialog layout."""

    @abstractmethod
    def _connect_signals(self) -> None:
        """Connect UpdateManager signals to UI slots."""


class UpdateWindow(AbstractUpdateWindow):
    """Concrete update dialog supporting progress, status errors, and cancellation."""

    def __init__(
        self,
        update_info: Dict[str, Any],
        update_file_url: Optional[str],
        versions: Tuple[str, str],
        is_discontinued: bool,
        log: Log,
        parent: Optional[QWidget] = None,
    ) -> None:
        self._log_update = log.update
        self._is_downloading = False
        self._signals_connected = False
        super().__init__(
            update_info,
            update_file_url,
            versions,
            log,
            is_discontinued,
            parent=parent,
        )

    def _create_labels(self) -> None:
        title = "Update Required" if self._is_discontinued else "Update Available"
        version_text = (
            f"Version {self.versions[0]} is discontinued. Please update to {self.versions[1]}."
            if self._is_discontinued
            else f"Current Version: {self.versions[0]}\nLatest Version: {self.versions[1]}"
        )

        self.title_label = QLabel(title, alignment=Qt.AlignCenter)
        self.title_label.setStyleSheet(
            "background: transparent; font-size: 18px; font-weight: bold; color: #1f2937;"
        )

        self.version_label = QLabel(version_text, alignment=Qt.AlignCenter)
        self.version_label.setWordWrap(True)
        self.version_label.setStyleSheet(
            "background: transparent; font-size: 13px; color: #374151;"
        )

        self.status_label = QLabel("", alignment=Qt.AlignCenter)
        self.status_label.setObjectName("update_status_label")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet(
            "background: transparent; font-size: 12px; color: #334155;"
        )

    def _create_scroll_area(self) -> None:
        description = self.update_info.get("body", "")
        self.scroll_area: Optional[QScrollArea] = None

        if description:
            self.scroll_area = QScrollArea()
            self.scroll_area.setWidgetResizable(True)
            self.scroll_area.setStyleSheet(
                "QScrollArea { background: #ffffff; border: 1px solid #d1d5db; "
                "border-radius: 6px; }"
            )

            self.description_label = QLabel(description)
            self.description_label.setStyleSheet(
                "font-size: 12px; color: #374151; background: #ffffff; padding: 6px;"
            )
            self.description_label.setWordWrap(True)

            scroll_content = QWidget()
            scroll_content.setStyleSheet("background: #ffffff;")
            scroll_layout = QVBoxLayout(scroll_content)
            scroll_layout.setContentsMargins(6, 6, 6, 6)
            scroll_layout.addWidget(self.description_label)

            self.scroll_area.setWidget(scroll_content)

    def _create_progress_bar(self) -> None:
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet(
            """
            QProgressBar {
                border: 1px solid #d1d5db;
                border-radius: 6px;
                height: 18px;
                background-color: #f3f4f6;
                text-align: center;
                color: #1f2937;
            }
            QProgressBar::chunk {
                background-color: #22c55e;
                border-radius: 5px;
            }
            """
        )

    def _create_buttons(self) -> None:
        self.update_now_btn = QPushButton("Update Now")
        self.update_now_btn.setEnabled(self.update_file_url is not None)
        self.update_now_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #16a34a;
                color: #ffffff;
                font-size: 13px;
                font-weight: 600;
                padding: 8px 14px;
                border-radius: 6px;
                border: none;
            }
            QPushButton:hover {
                background-color: #15803d;
            }
            QPushButton:disabled {
                background-color: #9ca3af;
                color: #f3f4f6;
            }
            """
        )
        self.update_now_btn.clicked.connect(self._on_update_clicked)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #e5e7eb;
                color: #1f2937;
                font-size: 13px;
                font-weight: 600;
                padding: 8px 14px;
                border-radius: 6px;
                border: 1px solid #d1d5db;
            }
            QPushButton:hover {
                background-color: #d1d5db;
            }
            QPushButton:disabled {
                color: #9ca3af;
            }
            """
        )
        self.cancel_btn.clicked.connect(self._on_cancel_clicked)

    def _assemble_layout(self) -> None:
        layout = QVBoxLayout()
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        layout.addWidget(self.title_label)
        layout.addWidget(self.version_label)
        if self.scroll_area:
            layout.addWidget(self.scroll_area, stretch=1)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.status_label)

        button_row = QHBoxLayout()
        button_row.setSpacing(10)
        button_row.addWidget(self.update_now_btn)
        button_row.addWidget(self.cancel_btn)
        layout.addLayout(button_row)

        self.setLayout(layout)

    def _connect_signals(self) -> None:
        if self.update_manager and not self._signals_connected:
            self.update_manager.progress_signal.connect(self.progress_bar.setValue)
            self.update_manager.status_signal.connect(self._on_status_message)
            self.update_manager.download_complete_signal.connect(self._on_update_complete)
            self._signals_connected = True

    def _set_status(self, message: str, color: str = "#334155") -> None:
        self.status_label.setStyleSheet(
            f"background: transparent; font-size: 12px; color: {color};"
        )
        self.status_label.setText(message)

    def _on_status_message(self, message: str) -> None:
        """Surface download errors or cancellation feedback and restore controls."""
        self._is_downloading = False
        lower_message = message.lower()
        if "cancel" in lower_message:
            self._log_update.info("Update download status: %s", message)
            self._set_status(message, color="#92400e")
        else:
            self._log_update.error("Update download error: %s", message)
            self._set_status(message, color="#b91c1c")

        self.progress_bar.setValue(0)
        self.update_now_btn.setEnabled(self.update_file_url is not None)
        self.cancel_btn.setEnabled(True)
        self.cancel_btn.setText("Close")

    def _on_update_clicked(self) -> None:
        try:
            self._log_update.info("User clicked 'Update Now'.")
            confirm = QMessageBox.question(
                self,
                "Confirm Update",
                f"Are you sure you want to update to version {self.versions[1]}?",
                QMessageBox.Yes | QMessageBox.No,
            )

            if confirm == QMessageBox.No:
                self._log_update.info("User declined update.")
                return

            if not self.update_manager:
                self._init_update_manager()

            if not self.update_manager:
                self._set_status("No downloadable update file is available.", color="#b91c1c")
                return

            self._is_downloading = True
            self.update_started.emit()
            self.update_now_btn.setEnabled(False)
            self.cancel_btn.setEnabled(True)
            self.cancel_btn.setText("Cancel")
            self.progress_bar.setValue(0)
            self._set_status(f"Downloading version {self.versions[1]}...", color="#334155")

            self.update_manager.start_update()
            self._log_update.info("Update process started.")
        except Exception as exc:
            self._is_downloading = False
            self.update_now_btn.setEnabled(self.update_file_url is not None)
            self.cancel_btn.setEnabled(True)
            self.cancel_btn.setText("Close")
            self._set_status(f"Failed to start update: {exc}", color="#b91c1c")
            self._log_update.exception("Error on update button click: %s", exc)
            QMessageBox.critical(
                self,
                "Update Error",
                "An error occurred while starting the update.",
            )

    def _on_cancel_clicked(self) -> None:
        """Cancel an active download or close the dialog when idle."""
        if self._is_downloading and self.update_manager:
            self._log_update.info("User requested update cancellation.")
            self.cancel_btn.setEnabled(False)
            self._set_status("Cancelling download...", color="#92400e")
            self.update_manager.cancel_update()
            return
        self.reject()

    def _on_update_complete(self) -> None:
        try:
            self._is_downloading = False
            self._log_update.info("Update download complete.")
            self._set_status("Download complete.", color="#15803d")
            QMessageBox.information(
                self,
                "Update Complete",
                "The update has been downloaded successfully.",
            )
            self.update_finished.emit()
            self.accept()
        except Exception as exc:
            self._log_update.exception("Error completing update: %s", exc)
            self._set_status(f"Error completing update: {exc}", color="#b91c1c")
            QMessageBox.critical(self, "Error", "An error occurred after the update completed.")

    def closeEvent(self, event) -> None:
        """Cancel any active download before closing the window."""
        if self._is_downloading and self.update_manager:
            self.update_manager.cancel_update()
            self._is_downloading = False
        super().closeEvent(event)

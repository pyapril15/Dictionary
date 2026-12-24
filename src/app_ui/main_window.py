"""Main UI controller for the Dictionary application.

Handles search input, case-insensitive autocomplete, background WordNet
initialization and lookups via QThread workers, and rendering of extended
WordNet entries (part of speech, synonyms, and antonyms).
"""

import json
from typing import Any, Dict, List, Optional, Set

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QCompleter, QListWidgetItem, QMessageBox, QWidget

from src.app_logic.app_config import AppConfig
from src.app_logic.dictionary import Dictionary
from src.app_logic.log import Log
from src.app_ui.ui_main_window import Ui_Form

MAX_RELATED_TERMS_PREVIEW = 8


class _DictionaryInitWorker(QObject):
    """Initializes Dictionary (including WordNet corpus loading) off the GUI thread."""

    ready = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, config: AppConfig, log: Log) -> None:
        super().__init__()
        self._config = config
        self._log = log

    def run(self) -> None:
        try:
            service = Dictionary(self._config, self._log)
            self.ready.emit(service)
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()


class _LookupWorker(QObject):
    """Executes a WordNet lookup off the GUI thread."""

    result_ready = Signal(str, object)
    error_occurred = Signal(str, str)
    finished = Signal()

    def __init__(self, dictionary: Dictionary, word: str) -> None:
        super().__init__()
        self._dictionary = dictionary
        self._word = word

    def run(self) -> None:
        try:
            entries = self._dictionary.fetch_extended(self._word)
            if entries is None:
                entries = self._dictionary.fetch(self._word)
            self.result_ready.emit(self._word, entries)
        except Exception as exc:
            self.error_occurred.emit(self._word, str(exc))
        finally:
            self.finished.emit()


def _format_related_terms(label: str, terms: List[str]) -> tuple[str, str]:
    """Return ``(display_line, full_line)`` for synonyms or antonyms."""
    full_line = f"   {label}: {', '.join(terms)}"
    if len(terms) <= MAX_RELATED_TERMS_PREVIEW:
        return full_line, full_line
    preview = ", ".join(terms[:MAX_RELATED_TERMS_PREVIEW])
    remaining = len(terms) - MAX_RELATED_TERMS_PREVIEW
    return f"   {label}: {preview} (+{remaining} more)", full_line


class IMainWindow:
    """Interface for main window controllers."""

    def load_cached_definitions(self) -> None:
        raise NotImplementedError

    def setup_ui(self) -> None:
        raise NotImplementedError

    def connect_signals(self) -> None:
        raise NotImplementedError

    def display_definitions(self, definitions: List[Dict[str, Any]]) -> None:
        raise NotImplementedError

    def on_search_clicked(self) -> None:
        raise NotImplementedError

    def on_text_changed(self, text: str) -> None:
        raise NotImplementedError


class MainWindow(QWidget, IMainWindow):
    """Main window controller with non-blocking WordNet loading and lookups."""

    def __init__(self, config: AppConfig, log: Log) -> None:
        super().__init__()
        self._config = config
        self._log = log
        self._ui = Ui_Form()
        self._dictionary: Optional[Dictionary] = None
        self._definitions: Dict[str, List[Dict[str, Any]]] = {}
        self._is_closing = False
        self._active_lookup_word: Optional[str] = None
        self._pending_lookup_word: Optional[str] = None
        self._active_threads: Set[QThread] = set()
        self._active_workers: Set[QObject] = set()

        self._logger_app = log.app
        self._logger_logic = log.logic

        try:
            self._logger_app.info("Initializing MainWindow.")
            self.setup_ui()
            self.connect_signals()
            self.load_cached_definitions()
            self._init_completer()
            self._start_dictionary_init()
            self._logger_app.info("MainWindow initialized successfully.")
        except Exception as exc:
            self._logger_app.critical("Initialization error: %s", exc, exc_info=True)
            QMessageBox.critical(self, "Initialization Error", f"Initialization failed: {exc}")

    def setup_ui(self) -> None:
        self._logger_app.debug("Setting up UI.")
        self._ui.setupUi(self)
        self._ui.search_item_btn.setIcon(QIcon(self._config.search_icon_path))
        self._ui.search_item_btn.setDisabled(True)

    def connect_signals(self) -> None:
        self._logger_app.debug("Connecting signals.")
        self._ui.search_item.textChanged.connect(self.on_text_changed)
        self._ui.search_item.returnPressed.connect(self.on_search_clicked)
        self._ui.search_item_btn.clicked.connect(self.on_search_clicked)

    def load_cached_definitions(self) -> None:
        """Load cached definitions immediately from disk or via Dictionary service."""
        self._logger_logic.info("Loading cached definitions.")
        try:
            if self._dictionary is not None:
                self._definitions = self._dictionary.load_cache()
            else:
                self._definitions = self._read_cache_file_directly()
            self._logger_logic.info("Loaded %d cached definitions.", len(self._definitions))
        except Exception as exc:
            self._logger_logic.error("Cache load error: %s", exc, exc_info=True)
            QMessageBox.critical(self, "Load Error", "Could not load cached definitions.")

    def _read_cache_file_directly(self) -> Dict[str, List[Dict[str, Any]]]:
        """Read dictionary.json before WordNet finishes loading so autocomplete works instantly."""
        cache_file = self._config.dictionary_file
        if not cache_file.exists():
            return {}
        try:
            raw = cache_file.read_text(encoding="utf-8").strip()
            if not raw:
                return {}
            data = json.loads(raw)
            if not isinstance(data, dict):
                return {}
            return {
                key.strip().lower(): value
                for key, value in data.items()
                if isinstance(key, str) and key.strip() and isinstance(value, list)
            }
        except (OSError, json.JSONDecodeError) as exc:
            self._logger_logic.warning("Initial cache read skipped: %s", exc)
            return {}

    def _init_completer(self) -> None:
        self._logger_app.debug("Initializing completer.")
        try:
            completer = QCompleter(sorted(self._definitions.keys(), key=str.lower), self)
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            popup = completer.popup()
            if popup is not None:
                popup.setObjectName("completer_popup")
            self._ui.search_item.setCompleter(completer)
        except Exception as exc:
            self._logger_app.error("Completer error: %s", exc, exc_info=True)

    def _track_worker(self, thread: QThread, worker: QObject) -> None:
        self._active_threads.add(thread)
        self._active_workers.add(worker)

        def cleanup() -> None:
            self._active_threads.discard(thread)
            self._active_workers.discard(worker)
            worker.deleteLater()
            thread.deleteLater()

        thread.finished.connect(cleanup)

    def _start_dictionary_init(self) -> None:
        thread = QThread(self)
        worker = _DictionaryInitWorker(self._config, self._log)
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.ready.connect(self._on_dictionary_ready)
        worker.failed.connect(self._on_dictionary_init_failed)
        worker.finished.connect(thread.quit)

        self._track_worker(thread, worker)
        thread.start()

    def _on_dictionary_ready(self, dictionary: object) -> None:
        if self._is_closing:
            return
        self._dictionary = dictionary  # type: ignore[assignment]
        self.load_cached_definitions()
        self._init_completer()
        self._logger_logic.info("Dictionary backend ready.")

        pending = self._pending_lookup_word
        self._pending_lookup_word = None
        if pending and self._ui.search_item.text().strip().lower() == pending:
            self._execute_lookup(pending)

    def _on_dictionary_init_failed(self, error_message: str) -> None:
        if self._is_closing:
            return
        self._logger_logic.error("Dictionary initialization failed: %s", error_message)
        self._pending_lookup_word = None
        self._show_status_item("Dictionary failed to initialize. Check logs for details.")

    def on_text_changed(self, text: str) -> None:
        self._logger_app.debug("Text changed: '%s'", text)
        try:
            self._ui.listWidget.clear()
            cleaned_text = text.strip().lower()

            if not cleaned_text:
                self._pending_lookup_word = None
                self._ui.search_item_btn.setDisabled(True)
                return

            if cleaned_text in self._definitions:
                self._logger_logic.info("Found '%s' in cache.", cleaned_text)
                self.display_definitions(self._definitions[cleaned_text])
                self._ui.search_item_btn.setDisabled(True)
                return

            is_fetching_same_word = self._active_lookup_word == cleaned_text
            self._ui.search_item_btn.setDisabled(is_fetching_same_word)
        except Exception as exc:
            self._logger_logic.error("Text change error: %s", exc, exc_info=True)

    def on_search_clicked(self) -> None:
        word = self._ui.search_item.text().strip().lower()
        if not word:
            self._logger_app.warning("Empty search clicked.")
            return

        if word in self._definitions:
            self._logger_logic.debug("'%s' already cached.", word)
            self.display_definitions(self._definitions[word])
            self._ui.search_item_btn.setDisabled(True)
            return

        if self._dictionary is None:
            self._pending_lookup_word = word
            self._ui.search_item_btn.setDisabled(True)
            self._show_status_item(f"Loading dictionary to look up '{word}'...")
            return

        self._execute_lookup(word)

    def _execute_lookup(self, word: str) -> None:
        if self._dictionary is None or self._active_lookup_word == word:
            return

        self._active_lookup_word = word
        self._ui.search_item_btn.setDisabled(True)
        self._show_status_item(f"Looking up '{word}'...")

        thread = QThread(self)
        worker = _LookupWorker(self._dictionary, word)
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.result_ready.connect(self._on_lookup_result)
        worker.error_occurred.connect(self._on_lookup_error)
        worker.finished.connect(thread.quit)

        self._track_worker(thread, worker)
        thread.start()

    def _on_lookup_result(self, word: str, definitions: object) -> None:
        if self._active_lookup_word == word:
            self._active_lookup_word = None

        if self._is_closing:
            return

        current_text = self._ui.search_item.text().strip().lower()
        if isinstance(definitions, list) and definitions:
            if self._dictionary is not None:
                self._dictionary.add(word, definitions)
            self._definitions[word] = definitions
            self._init_completer()
            if current_text == word:
                self.display_definitions(definitions)
                self._ui.search_item_btn.setDisabled(True)
            self._logger_logic.info("Fetched and cached '%s'.", word)
            return

        if current_text == word:
            self._show_no_definitions_found(word)
            self._ui.search_item_btn.setDisabled(False)

    def _on_lookup_error(self, word: str, error_message: str) -> None:
        if self._active_lookup_word == word:
            self._active_lookup_word = None

        if self._is_closing:
            return

        self._logger_logic.error("Search error for '%s': %s", word, error_message)
        if self._ui.search_item.text().strip().lower() == word:
            self._ui.search_item_btn.setDisabled(False)
            self._show_status_item(f"Lookup error for '{word}': {error_message}")
        QMessageBox.critical(self, "Search Error", f"An error occurred: {error_message}")

    def _show_status_item(self, message: str) -> None:
        self._ui.listWidget.clear()
        item = QListWidgetItem(message)
        item.setForeground(Qt.gray)
        self._ui.listWidget.addItem(item)

    def _show_no_definitions_found(self, word: str) -> None:
        self._logger_logic.warning("No definitions found for '%s'.", word)
        self._show_status_item("No definitions found for this word.")

    def display_definitions(self, definitions: List[Dict[str, Any]]) -> None:
        """Render definitions, examples, part of speech, synonyms, and antonyms."""
        self._logger_app.debug("Displaying %d definitions.", len(definitions))
        try:
            self._ui.listWidget.clear()
            for index, entry in enumerate(definitions, 1):
                part_of_speech = entry.get("part_of_speech", "")
                header = (
                    f"{index}. [{part_of_speech}] {entry['definition']}"
                    if part_of_speech
                    else f"{index}. {entry['definition']}"
                )
                display_lines = [header]
                tooltip_lines = [header]

                examples = entry.get("examples", [])
                if examples:
                    display_lines.append("   Examples:")
                    tooltip_lines.append("   Examples:")
                    for example in examples:
                        example_line = f"   - {example}"
                        display_lines.append(example_line)
                        tooltip_lines.append(example_line)

                synonyms = entry.get("synonyms", [])
                if synonyms:
                    short_line, full_line = _format_related_terms("Synonyms", synonyms)
                    display_lines.append(short_line)
                    tooltip_lines.append(full_line)

                antonyms = entry.get("antonyms", [])
                if antonyms:
                    short_line, full_line = _format_related_terms("Antonyms", antonyms)
                    display_lines.append(short_line)
                    tooltip_lines.append(full_line)

                item = QListWidgetItem("\n".join(display_lines))
                item.setToolTip("\n".join(tooltip_lines))
                self._ui.listWidget.addItem(item)
        except Exception as exc:
            self._logger_app.error("Display error: %s", exc, exc_info=True)

    def closeEvent(self, event) -> None:
        """Mark window closing and allow running worker threads to finish cleanly."""
        self._is_closing = True
        for thread in list(self._active_threads):
            thread.quit()
            thread.wait(2000)
        super().closeEvent(event)

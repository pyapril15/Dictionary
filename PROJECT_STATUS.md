# Project Status — Dictionary

## Summary

**Stage:** Polished MVP / v1.0.0.

Both backend and frontend layers have been hardened and refined: centralized versioning, atomic JSON caching, offline-safe GitHub update checks, `QObject`-based update downloads with status & cancellation UI, background WordNet initialization/lookup workers, async startup update checks, QSS cleanup, extended WordNet rendering (part of speech, synonyms, antonyms), baseline `pytest`/`ruff` tooling, and project documentation under `docs/`.

## Completed

### Backend, Build & CI
- **Centralized Versioning (`src/version.py`):** Single source of truth `__version__ = "1.0.0"`, consumed by `app_config.py`, `setup.py`, and `Jenkinsfile`.
- **Hardened Configuration (`src/app_logic/app_config.py`, `src/utils/meta.py`):** Fixed `_initialized` bug, aliased `AppConfig = _ConfigManager`, added `default_theme` to `AbstractConfigManager`, extracted `resolve_runtime_dir()` with `Path.home()` fallback, and added `SingletonMeta.reset_instance()`.
- **Clean Logging (`src/app_logic/log.py`):** Added `app` property to `AbstractLoggerManager`, corrected `Log` docstring, kept 5 rotating loggers (5 MB, 3 backups).
- **Hardened Dictionary & Caching (`src/app_logic/dictionary.py`):** Case-insensitive `normalize_word()`, removed redundant `@lru_cache`, atomic JSON writes (`mkstemp` + `fsync` + `os.replace`), empty/corrupt JSON recovery, offline missing-corpus guards, and `fetch_extended()`.
- **Offline-Safe GitHub Service (`src/app_services/github_service.py`):** Distinguishes API failures (`None`) from empty releases (`[]`), uses `packaging.version.parse`, caches one request per session, and returns structured results.
- **Repaired Auto-Updater Backend (`src/app_logic/update_manager.py`, `main.py`):** Inherited `DownloadWorker` and `UpdateManager` from `QObject` via `MetaQObjectABC`, streams to `.part` files with cancellation/error cleanup, and targets the downloaded replacement executable in `_schedule_self_delete()`.
- **Build & CI/CD (`setup.py`, `build.bat`, `Run_Dictionary.bat`, `Jenkinsfile`, `requirements*.txt`):** Dynamic version lookup, `ruff` + `pytest` CI stage, `setup.py` build instead of deleted `Dictionary.spec`, HTTP `201` checks, temp file cleanup, `%~dp0` launcher, WordNet-only downloads, and Python 3.10–3.14 compatible `>=` bounds.
- **Testing & Docs (`pyproject.toml`, `tests/`, `docs/`):** Offline-safe unit tests, `ruff` config, and full guides under `docs/`.

### Frontend & UX
- **Update Dialog Feedback & Cancel (`src/app_ui/ui_update_window.py`):** Connected `UpdateManager.status_signal` to a color-coded status label, added a Cancel/Close button wired to `cancel_update()`, restored controls on error/cancellation, prevented double signal connections, and cancelled active downloads on dialog close.
- **Case-Insensitive Search & Keyboard UX (`src/app_ui/main_window.py`, `src/app_ui/ui_main_window.py`):** Normalized `cleaned_text` with `.strip().lower()`, connected `search_item.returnPressed` to `on_search_clicked`, fixed `"List of definitions"` tooltip typo, removed unused `self._current_word`, removed numpad-only `"Enter"` shortcut, resized window to `460x500`, and enabled vertical scrollbars as needed.
- **Stylesheet Cleanup (`resources/styles/stylesheet.qss`):** Fixed line-36 comment syntax, removed unsupported CSS properties (`box-shadow`, `transition`, `cursor: pointer`), scoped the main gradient to `#Form` so dialogs keep clean backgrounds, and styled the completer popup properly via `QListView#completer_popup`.
- **Non-Blocking Workers (`src/app_ui/main_window.py`, `main.py`):** Moved `Dictionary` / WordNet initialization and lookups onto background `QThread` workers with loading states, and moved the startup GitHub update check onto a daemon thread bridged to the main Qt loop via `_UpdateCheckBridge` signals.
- **Extended WordNet Rendering (`src/app_ui/main_window.py`):** Uses `Dictionary.fetch_extended()` (falling back to `fetch()`) to display part of speech, examples, synonyms, and antonyms (with full lists in tooltips).

## Remaining Minor Backlog

1. **`IMainWindow` ABC consistency (`src/app_ui/main_window.py`):** Plain class raising `NotImplementedError` rather than inheriting from `ABC`.
2. **Missing Qt Designer source:** `dictionary.ui` referenced in `ui_main_window.py`'s header comment is not in the repository.
3. **Cross-platform packaging/updater:** Updater self-deletion script and build helpers remain Windows-only (`.bat` / `.exe`).
4. **UI smoke & widget tests:** Current `pytest` suite covers backend/config/GitHub logic; headless Qt widget tests could be added with `pytest-qt` or `QT_QPA_PLATFORM=offscreen`.

## Recommended Next Steps

1. Run a packaged Windows executable build (`python setup.py --nltk --clean --test`) and verify the live WordNet download, lookup UI, and update dialog end-to-end.
2. Add optional headless Qt widget tests (`QT_QPA_PLATFORM=offscreen`) covering `MainWindow` extended rendering and `UpdateWindow` status/cancel states.
3. Bump `__version__` in `src/version.py` and publish the next release via Jenkins when ready.

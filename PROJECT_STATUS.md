# Project Status — Dictionary

## Summary

**Stage:** Hardened MVP / v1.0.0.

The backend, configuration, logging, WordNet/cache layer, GitHub update service, auto-updater backend, build scripts, Jenkins CI/CD pipeline, baseline unit tests, and documentation have been refactored and hardened. The PySide6 frontend layer (`src/app_ui/` and `resources/`) was intentionally left untouched pending a dedicated UI pass.

## Completed

- **Centralized Versioning (`src/version.py`):** Single source of truth `__version__ = "1.0.0"`, consumed by `app_config.py`, `setup.py`, and `Jenkinsfile`.
- **Hardened Configuration (`src/app_logic/app_config.py`, `src/utils/meta.py`):**
  - Fixed `_initialized` attribute naming bug in `_ConfigManager.__init__`.
  - Aliased `AppConfig = _ConfigManager` so no duplicate entries exist in `SingletonMeta.__instances`.
  - Added `default_theme` to `AbstractConfigManager`.
  - Extracted `resolve_runtime_dir()` with safe `Path.home()` fallback when `LOCALAPPDATA` is unset in frozen mode.
  - Added `SingletonMeta.reset_instance()` / `get_cached_instances()` for isolated unit tests.
- **Clean Logging (`src/app_logic/log.py`):** Added missing `app` property to `AbstractLoggerManager`, fixed misleading `Log` docstring, kept 5 rotating loggers (5 MB, 3 backups).
- **Hardened Dictionary & Caching (`src/app_logic/dictionary.py`):**
  - Normalized cache and lookup keys via `normalize_word()` (`.strip().lower()`).
  - Removed redundant `@functools.lru_cache` on singleton instance method.
  - Implemented atomic JSON writes via temp file + `fsync` + `os.replace`.
  - Handled missing, empty, non-object, and corrupted `dictionary.json` gracefully by resetting to `{}`.
  - Added `fetch_extended(word)` returning part of speech, synonyms, and antonyms while keeping `fetch()` shape unchanged.
  - Guarded offline/missing WordNet corpus loading with clear error logging.
- **Offline-Safe GitHub Service (`src/app_services/github_service.py`):**
  - Distinguished API errors (`None`) from empty release lists (`[]`) so offline startup no longer exits.
  - Replaced string comparison with `packaging.version.parse` (`is_newer_version()`).
  - Added single-request per-session caching with timeout guard.
  - Returned structured status dictionaries from `check_for_updates()` and boolean from `update_for_discontinued()` (removed `sys.exit(1)` from service layer).
- **Repaired Auto-Updater Backend (`src/app_logic/update_manager.py`, `main.py`):**
  - Inherited `AbstractDownloadWorker` and `AbstractUpdateManager` from `QObject` via `MetaQObjectABC` so PySide6 `Signal`s work properly.
  - Streamed downloads to `.part` temp files in `sys.executable`'s folder (frozen) or temp dir (dev), with atomic rename and cancellation/error cleanup.
  - Fixed `main.py::_schedule_self_delete()` to target the newly downloaded executable path/version (and safely no-op in dev mode).
  - Wired optional update completion in `main.py` to match mandatory update handling.
- **Build & CI/CD Hardening (`setup.py`, `build.bat`, `Run_Dictionary.bat`, `Jenkinsfile`, `requirements.txt`, `requirements-dev.txt`):**
  - Updated `Jenkinsfile` to read `src/version.py`, run `ruff` and `pytest`, build via `python setup.py --nltk --clean`, fix `echo ERROR:` typo, verify HTTP status codes on release/upload, and clean up temp JSON files and `.venv` in `post { always }`.
  - Fixed hardcoded path in `Run_Dictionary.bat` to use `%~dp0`.
  - Removed unused NLTK corpora downloads (`punkt`, `averaged_perceptron_tagger`, `stopwords`); replaced placeholder URLs/emails in `setup.py`.
  - Split direct dependencies (`requirements.txt`) from dev/test/lint dependencies (`requirements-dev.txt`).
- **Testing & Lint Config (`pyproject.toml`, `tests/`):**
  - Added minimal `ruff` and `pytest` config in `pyproject.toml`.
  - Added offline-safe unit tests: `tests/test_app_config.py`, `tests/test_dictionary.py`, `tests/test_github_service.py`.
- **Documentation (`README.md`, `latest_version.md`, `context.md`, `PROJECT_STATUS.md`):** Removed stale template text and aligned docs strictly with current implementation.

## Known Issues & Technical Debt (Untouched Frontend / Environment)

These items live in the intentionally untouched `src/app_ui/` and `resources/` layers (plus environment notes):

1. **Error signals not displayed in `UpdateWindow` (`src/app_ui/ui_update_window.py`):** `UpdateManager.status_signal` is now properly emitted on download errors/cancellation, but `UpdateWindow` does not yet connect to it to show error messages.
2. **Case-sensitive UI cache check (`src/app_ui/main_window.py`):** `cleaned_text in self._definitions` checks exact casing while `QCompleter` is case-insensitive. (Backend now stores/fetches lowercase keys; UI lookup should also `.lower()`.)
3. **Search shortcut & minor UI polish (`src/app_ui/ui_main_window.py`, `src/app_ui/main_window.py`):** Button shortcut uses `"Enter"` (numpad) instead of `search_item.returnPressed`; tooltip typo `"List of definations"`; `self._current_word` is unused; `IMainWindow` does not inherit from `ABC`; `dictionary.ui` source file is missing from repo.
4. **QSS syntax and non-Qt properties (`resources/styles/stylesheet.qss`):** Missing `/*` comment opener on line 36 (`padding: 8px;  Padding inside completer items`); contains unsupported CSS properties (`box-shadow`, `transition`, `cursor: pointer`) and targets `QCompleter` directly instead of its popup view.
5. **Synchronous UI-thread calls (`src/app_ui/main_window.py`, `main.py`):** Startup update checks and first-time WordNet downloads/lookups still run synchronously on the GUI thread.
6. **Extended WordNet data not rendered yet:** `Dictionary.fetch_extended()` returns part of speech, synonyms, and antonyms, ready for a future UI enhancement.

## Recommended Next Steps

1. **Frontend UI pass (`src/app_ui/`):** Connect `UpdateManager.status_signal` in `UpdateWindow`, lowercase `cleaned_text` in `MainWindow.on_text_changed`, bind `search_item.returnPressed`, fix the tooltip typo, and expose `Dictionary.fetch_extended()` (part of speech, synonyms, antonyms).
2. **Stylesheet cleanup (`resources/styles/stylesheet.qss`):** Fix the line-36 comment syntax, remove unsupported CSS properties, and style the completer popup via `QAbstractItemView`/`QListView`.
3. **Async UX:** Move startup GitHub update checks and WordNet lookup/download onto background threads (`QThread` / worker signals) so the GUI remains responsive.
4. **Run full test/CI verification in a project venv:** Install `requirements-dev.txt` in `.venv`, run `ruff check .`, `pytest`, and verify a Windows PyInstaller build via `python setup.py --nltk --clean`.

# API Reference

## `src/version.py`

- `__version__: str` — Current application version (`"1.0.0"`).

---

## `src/utils/meta.py`

### `SingletonMeta(ABCMeta)`
Thread-safe singleton metaclass compatible with Python ABCs.
- `reset_instance(target_class: type) -> None` — Evicts a cached singleton instance (for tests).
- `get_cached_instances() -> Dict[type, object]` — Returns a shallow copy of cached singleton entries.

### `MetaQObjectABC(type(QObject), ABCMeta)`
Combined metaclass for abstract PySide6 `QObject` subclasses.

---

## `src/app_logic/app_config.py`

### Exceptions
- `ConfigurationNotInitializedError` — Raised when accessing runtime paths before `ensure_structure()`.

### Functions
- `resolve_runtime_dir(base_dir: Path, is_frozen: bool) -> Path`
  - Returns `base_dir` in dev mode.
  - Returns `%LOCALAPPDATA%\DictionaryApp` in frozen mode (falls back to `Path.home() / "DictionaryApp"` if `LOCALAPPDATA` is unset/empty).

### `AppConfig` (alias for `_ConfigManager`)
Implements `AbstractConfigManager`. Call `ensure_structure()` before reading runtime path properties.

| Member | Type | Requires `ensure_structure()` | Description |
| --- | --- | --- | --- |
| `ensure_structure()` | `None` | — | Creates `data/`, `logs/`, default `dictionary.json`, and log files |
| `app_name` | `str` | No | `"Dictionary"` |
| `app_version` | `str` | No | Imported from `src.version.__version__` |
| `developer` | `str` | No | `"Praveen Yadav"` |
| `base_dir` | `Path` | No | Project root / bundle root |
| `exe_dir` | `Path` | No | Resolved executable (frozen) or `sys.argv[0]` (dev) |
| `app_icon_path` | `str` | No | Path to `resources/icons/app_icon.ico` |
| `search_icon_path` | `str` | No | Path to `resources/icons/search_icon.svg` |
| `stylesheet` | `str` | No | Path to `resources/styles/stylesheet.qss` |
| `debug_mode` | `bool` | No | `True` when running from source |
| `default_theme` | `str` | No | `"light"` |
| `runtime_dir` | `Path` | Yes | Writable runtime root directory |
| `data_dir` | `Path` | Yes | Directory containing `dictionary.json` |
| `logs_dir` | `Path` | Yes | Directory containing `.log` files |
| `dictionary_file` | `Path` | Yes | Path to `dictionary.json` |
| `all_log_files` | `Dict[str, Path]` | Yes | Copy of category → log file mapping |

---

## `src/app_logic/log.py`

Constants: `LOG_MAX_BYTES = 5 * 1024 * 1024`, `LOG_BACKUP_COUNT = 3`.

### `Log(config: AppConfig)`
Subclass of `_LoggerManager` (`AbstractLoggerManager`). Requires an instance:

```python
log = Log(config)
log.logic.info("Lookup started")
```

Properties & methods:
- `get_logger(category: str) -> Optional[Logger]`
- `app`, `dictionary`, `logic`, `update`, `config` → `logging.Logger`

---

## `src/app_logic/dictionary.py`

### Functions
- `normalize_word(word: str) -> str` — Returns `word.strip().lower()`.

### `Dictionary(config: AppConfig, log: Log)`
Public facade over `_DictionaryService` (`AbstractDictionaryService`).

| Method | Alias | Returns | Description |
| --- | --- | --- | --- |
| `fetch_definitions(word)` | `fetch(word)` | `Optional[List[Dict[str, Any]]]` | Cache-first WordNet lookup returning `[{"definition": str, "examples": list[str]}]` |
| `fetch_extended(word)` | — | `Optional[List[Dict[str, Any]]]` | Enriched WordNet entries with `definition`, `examples`, `part_of_speech`, `synonyms`, `antonyms` |
| `load_cached_definitions()` | `load_cache()` | `Dict[str, List[Dict[str, Any]]]` | Loads & normalizes keys; resets missing/empty/corrupt/non-dict JSON to `{}` |
| `save_cached_definitions()` | `save_cache()` | `None` | Atomically persists `_definitions_cache` (`mkstemp` → `fsync` → `os.replace`) |
| `add_to_cache(word, definitions)` | `add(word, definitions)` | `None` | Stores normalized key and persists atomically |
| `get_cached_words()` | `words()` | `List[str]` | List of normalized cached word keys |

---

## `src/app_services/github_service.py`

### Functions
- `is_newer_version(candidate_version: str, current_version: str) -> bool` — Compares via `packaging.version.parse` (strips leading `"v"`; returns `False` on `InvalidVersion`).

### `GitHubUpdateService(log, owner="pyapril15", repo="Dictionary", timeout=8)`
- `last_error: Optional[str]` — Error message from most recent failed request.
- `clear_cache() -> None` — Clears in-memory session release cache.
- `get_latest_release() -> Optional[Dict[str, Any]]` — Returns newest release payload or `None`.
- `get_all_versions() -> Optional[Set[str]]` — Returns version tags without `"v"`, or `None` on API failure.
- `get_update_info() -> Tuple[Optional[Dict], Optional[str], Optional[str]]` — `(release, exe_download_url, version)`.

### `UpdateUtility(config, log, github_service=None)`
- `check_for_updates(callback) -> Dict[str, Any]` — Invokes `callback(release, url, (current, latest))` if a newer `.exe` exists. Returns dict with keys: `status`, `update_available`, `current_version`, `latest_version`, `download_url`, `release`, `error`.
  - Possible `status` values: `"update_available"`, `"up_to_date"`, `"no_releases"`, `"invalid_release"`, `"missing_asset"`, `"error"`.
- `is_version_discontinued() -> bool` — Returns `True` only when GitHub responds with non-empty releases excluding `current_version`. Returns `False` on network/API errors or empty lists.
- `update_for_discontinued(callback) -> bool` — Invokes `callback` when a downloadable release exists; returns `False` otherwise.

---

## `src/app_logic/update_manager.py`

### Functions
- `resolve_update_download_dir() -> Path` — `Path(sys.executable).parent` when frozen; `<temp>/DictionaryApp_updates` in dev mode.

### `DownloadWorker(url, save_path, log, parent=None)`
Subclasses `AbstractDownloadWorker(QObject, ABC, metaclass=MetaQObjectABC)`.
- Signals: `progress_signal(int)`, `status_signal(str)`, `download_complete_signal()`
- Methods: `start()`, `cancel()`

### `UpdateManager(update_url, version, log, download_dir=None, parent=None)`
Subclasses `AbstractUpdateManager(QObject, ABC, metaclass=MetaQObjectABC)`.
- Signals: `progress_signal(int)`, `status_signal(str)`, `download_complete_signal()`, `restart_signal()`
- Property: `download_path -> Path`
- Methods: `start_update()`, `cancel_update()`, `close_application()` (emits `restart_signal`)

---

## `main.py`

### `DictionaryApp(config: AppConfig, log: Log)`
- Initializes `QApplication`, icon, stylesheet, and `UpdateUtility`.
- Runs discontinued/optional update checks and launches `MainWindow`.
- `_schedule_self_delete(target_version: str, new_exe_path: Optional[Path] = None)` — In frozen mode, creates `delete_self.bat` to delete the old executable and launch the downloaded replacement. Safely no-ops in dev mode.
- `run()` — Shows `MainWindow` and enters the Qt event loop.

---

## `src/app_ui/` (Frontend Layer — Unchanged)

- `main_window.py` — `IMainWindow`, `MainWindow(QWidget, IMainWindow)` (search input, completer, definition list).
- `ui_main_window.py` — `Ui_Form` generated by Qt UIC 6.6.3.
- `ui_update_window.py` — `AbstractUpdateWindow`, `UpdateWindow(QDialog)` (optional/forced update dialog).

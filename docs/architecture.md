# Architecture

Dictionary is a single-process desktop GUI application organized into a thin entry point (`main.py`), backend logic/services (`src/app_logic/`, `src/app_services/`), shared utilities (`src/utils/`), centralized version (`src/version.py`), and PySide6 UI views (`src/app_ui/`).

## Component Overview

```mermaid
flowchart TD
    Main["main.py (DictionaryApp)"] --> Config["src/app_logic/app_config.py (AppConfig)"]
    Main --> Log["src/app_logic/log.py (Log)"]
    Main --> UpdateUtil["src/app_services/github_service.py (UpdateUtility)"]
    Main --> MainWin["src/app_ui/main_window.py (MainWindow)"]
    Main --> UpdateWin["src/app_ui/ui_update_window.py (UpdateWindow)"]

    Config --> Version["src/version.py (__version__)"]
    Config --> Meta["src/utils/meta.py (SingletonMeta)"]
    Log --> Meta
    Dict["src/app_logic/dictionary.py (Dictionary)"] --> Meta

    MainWin --> Dict
    Dict --> WordNet["NLTK WordNet Corpus"]
    Dict --> Cache["data/dictionary.json"]

    UpdateUtil --> GH["GitHubUpdateService"]
    GH --> GHAPI["GitHub Releases API"]

    UpdateWin --> UpdateMgr["src/app_logic/update_manager.py (UpdateManager)"]
    UpdateMgr --> Worker["DownloadWorker (QObject + thread)"]
    UpdateMgr --> MetaQ["src/utils/meta.py (MetaQObjectABC)"]
```

## Core Flows

### 1. Startup & Update Check

```mermaid
sequenceDiagram
    participant App as main.py
    participant Cfg as AppConfig
    participant Log as Log
    participant Upd as UpdateUtility
    participant GH as GitHubUpdateService
    participant UI as UpdateWindow / MainWindow

    App->>Cfg: AppConfig() & ensure_structure()
    App->>Log: Log(config)
    App->>Upd: is_version_discontinued()
    Upd->>GH: get_all_versions() [HTTP GET cached per session]
    alt API failed or no releases
        GH-->>Upd: None or empty set
        Upd-->>App: False (continue offline)
    else Current version discontinued
        Upd-->>App: True
        App->>Upd: update_for_discontinued(callback)
        Upd->>GH: get_update_info() [uses cached response]
        App->>UI: UpdateWindow(is_discontinued=True).exec()
    else Version supported
        App->>Upd: check_for_updates(callback)
        Upd->>GH: get_update_info() [uses cached response]
        opt Newer .exe release found (semver)
            App->>UI: UpdateWindow(is_discontinued=False).exec()
        end
    end
    App->>UI: MainWindow.show() & QApplication.exec()
```

### 2. Dictionary Lookup & Atomic Caching

1. `MainWindow` loads cached entries via `Dictionary.load_cache()`, which normalizes all keys with `.strip().lower()` and resets missing, empty, non-object, or corrupted JSON files to `{}`.
2. A case-insensitive `QCompleter` is populated from cache keys.
3. On lookup, `Dictionary.fetch(word)`:
   - Normalizes the input word (`.strip().lower()`).
   - Returns cached entries immediately on hit (no redundant `@lru_cache` or WordNet call).
   - Calls `_ensure_wordnet_ready()` (downloads `wordnet` if `LookupError`).
   - Returns `[{"definition": str, "examples": list[str]}]` for UI compatibility.
4. `Dictionary.add(word, definitions)` updates `_definitions_cache` and calls `_atomic_write_json()`:
   - Writes to a temp file created in the same directory via `tempfile.mkstemp`.
   - Calls `flush()` and `os.fsync()`.
   - Atomically swaps it in with `os.replace(temp_path, target_path)`.
   - Removes the temp file on any error.
5. `Dictionary.fetch_extended(word)` provides enriched WordNet entries (`part_of_speech`, `synonyms`, `antonyms`) ready for future UI support.

### 3. Update Download & Self-Replacement

- `DownloadWorker` and `UpdateManager` both inherit from `QObject` + `ABC` via `MetaQObjectABC` so PySide6 `Signal` objects work properly at runtime.
- Downloads stream in 8 KB chunks to `<target>.part` inside:
  - `Path(sys.executable).resolve().parent` when frozen
  - `Path(tempfile.gettempdir()) / "DictionaryApp_updates"` when running from source
- On completion, the file is atomically renamed via `os.replace(part_path, target_path)`.
- On error or cancellation (`cancel()` / `cancel_update()`), the `.part` file is deleted.
- When `UpdateWindow.update_finished` fires (both optional and mandatory paths), `main.py::_schedule_self_delete()` writes `delete_self.bat` targeting the **newly downloaded** executable path/version (and safely skips deletion when running from source).

## Cache Schema (`dictionary.json`)

```json
{
  "tree": [
    {
      "definition": "a tall perennial woody plant having a main trunk and branches...",
      "examples": []
    }
  ]
}
```

## Key Design Patterns

- **Single Source of Truth:** `src/version.py` defines `__version__`; imported by `app_config.py`, `setup.py`, and read dynamically by `Jenkinsfile`.
- **Singletons:** `SingletonMeta` ensures thread-safe single instances for `_ConfigManager` (aliased as `AppConfig`), `_LoggerManager`, and `_DictionaryService`. `reset_instance()` supports isolated unit tests.
- **Interface Separation:** Backend services expose `ABC` base classes (`AbstractConfigManager`, `AbstractLoggerManager`, `AbstractDictionaryService`, `AbstractGitHubService`, `AbstractDownloadWorker`, `AbstractUpdateManager`) with concrete implementations and concise facades (`AppConfig`, `Log`, `Dictionary`).
- **Qt + ABC Metaclass:** `MetaQObjectABC` resolves conflicts between `QObject` and `ABCMeta`.
- **Logging:** Five `RotatingFileHandler` loggers (`DEBUG` to disk, `INFO` to console; 5 MB × 3 backups).

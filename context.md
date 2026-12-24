# Context — Dictionary

## Project Purpose

A Windows-focused desktop GUI Dictionary application built with Python, PySide6, and NLTK WordNet. It lets users look up English word definitions and usage examples, caches looked-up words in a local JSON file with atomic writes and autocomplete support, and includes an offline-safe GitHub Releases update checker and downloader.

## Tech Stack & Key Dependencies

- **Language:** Python (version configured in `pyproject.toml` for `py310+` target; `build.bat` checks `python`)
- **Direct Runtime & Build Dependencies (`requirements.txt`):**
  - `PySide6>=6.9.0` (desktop GUI; Python 3.14 resolves to `>=6.10.1`)
  - `nltk>=3.9.1` (uses `nltk.corpus.wordnet`)
  - `requests>=2.32.3` (GitHub API & streaming update downloads)
  - `packaging>=24.2` (semantic version parsing)
  - `pyinstaller>=6.12.0` (Windows standalone `.exe` packaging)
- **Dev Dependencies (`requirements-dev.txt`):**
  - `-r requirements.txt`
  - `pytest>=8.3.0`
  - `ruff>=0.8.0`
- **Storage:** Local JSON file (`data/dictionary.json` in dev; `%LOCALAPPDATA%\DictionaryApp\data\dictionary.json` when frozen, falling back to `Path.home()` if `LOCALAPPDATA` is unset) + 5 rotating log files. No database server or ORM.
- **External API:** GitHub Releases API (`https://api.github.com/repos/pyapril15/Dictionary/releases`).
- **CI/CD:** `Jenkinsfile` (Windows `bat` pipeline reading version from `src/version.py`, running `ruff` & `pytest`, building via `python setup.py --nltk --clean`, tagging, releasing with HTTP status checks, merging `build -> main`, and cleaning temp files).

## Folder Structure

```text
Dictionary/
├── main.py                              # Entry point; DictionaryApp lifecycle, QSS loading, update orchestration, self-delete helper
├── setup.py                             # PyInstaller build script reading src/version.py & generating dist helper files
├── build.bat                            # Windows interactive build wrapper (installs deps, downloads WordNet, runs setup.py)
├── Run_Dictionary.bat                   # Portable Windows launcher using %~dp0
├── Jenkinsfile                          # Jenkins CI/CD release pipeline (Windows batch stages)
├── pyproject.toml                       # pytest and ruff configuration
├── requirements.txt                     # Direct runtime/build dependencies
├── requirements-dev.txt                 # Dev/test/lint dependencies
├── latest_version.md                    # Release notes body for GitHub Releases
├── README.md                            # Project overview and usage docs
├── LICENSE                              # MIT License
├── data/
│   └── dictionary.json                  # Local word-definition cache (tracks sample entry: "tree")
├── prj_img/                             # README/release preview images
├── resources/                           # Untouched frontend assets
│   ├── icons/{app_icon.ico,search_icon.svg}
│   └── styles/stylesheet.qss
├── tests/                               # Offline-safe pytest unit tests
│   ├── test_app_config.py
│   ├── test_dictionary.py
│   └── test_github_service.py
└── src/
    ├── __init__.py
    ├── version.py                       # Single source of truth: __version__ = "1.0.0"
    ├── utils/
    │   ├── __init__.py
    │   └── meta.py                      # SingletonMeta (with reset_instance) & MetaQObjectABC
    ├── app_logic/
    │   ├── __init__.py
    │   ├── app_config.py                # AbstractConfigManager, _ConfigManager, AppConfig alias, resolve_runtime_dir
    │   ├── log.py                       # AbstractLoggerManager (includes app), _LoggerManager, Log (5 rotating loggers)
    │   ├── dictionary.py                # WordNet lookup, normalize_word, atomic JSON cache, fetch_extended helper
    │   └── update_manager.py            # QObject-based DownloadWorker (.part atomic rename + cancel) & UpdateManager
    ├── app_services/
    │   ├── __init__.py
    │   └── github_service.py            # GitHubUpdateService (session cache, offline-safe) & UpdateUtility (semver)
    └── app_ui/                          # Untouched PySide6 frontend layer
        ├── __init__.py
        ├── main_window.py               # IMainWindow, MainWindow controller
        ├── ui_main_window.py            # Generated Qt UI class Ui_Form (uic 6.6.3)
        └── ui_update_window.py          # AbstractUpdateWindow, UpdateWindow dialog
```

## Architecture & Data Flow

1. **Startup (`main.py`):**
   - Instantiates `AppConfig()` (aliased directly to `_ConfigManager` so no duplicate singleton entry exists) and calls `ensure_structure()`.
   - Instantiates `Log(_config)` (5 rotating loggers: `app`, `dictionary`, `logic`, `update`, `config`; 5 MB max, 3 backups).
   - Creates `DictionaryApp`, sets window icon, loads `resources/styles/stylesheet.qss`, and runs update checks via `UpdateUtility`.
2. **Update Check & Download (`github_service.py` -> `ui_update_window.py` -> `update_manager.py`):**
   - `GitHubUpdateService._fetch_releases()` caches one HTTP response per session and distinguishes failure (`None`) from empty releases (`[]`).
   - `is_version_discontinued()` returns `False` on API errors or empty lists so offline startup never exits.
   - `check_for_updates()` compares versions via `packaging.version.parse` and returns a structured status dict while invoking the UI callback when a newer `.exe` asset is available.
   - `update_for_discontinued()` returns a `bool`; `main.py` handles exit only when a confirmed discontinued version has no downloadable update.
   - `DownloadWorker` and `UpdateManager` inherit from `QObject` via `MetaQObjectABC`. Downloads stream to `<target>.part` inside `sys.executable`'s folder (frozen) or `<temp>/DictionaryApp_updates` (dev), rename atomically via `os.replace`, and remove `.part` on error/cancellation.
   - Both optional and mandatory update completions in `main.py` pass the actual downloaded `Path` and target version to `_schedule_self_delete()` (which is a no-op when running from source).
3. **Dictionary Lookup & Caching (`main_window.py` -> `dictionary.py`):**
   - Lookup and cache keys are normalized with `normalize_word()` (`.strip().lower()`).
   - `Dictionary.fetch_definitions()` checks `_definitions_cache` first (no redundant `@lru_cache`), then queries WordNet if `_ensure_wordnet_ready()` succeeds. Offline missing-corpus errors are logged cleanly and return `None`.
   - `Dictionary.fetch_extended()` returns enriched WordNet entries (`definition`, `examples`, `part_of_speech`, `synonyms`, `antonyms`) ready for future UI work while keeping `fetch()` compatible with `MainWindow`.
   - `save_cached_definitions()` uses `_atomic_write_json()` (temp file in same directory + `fsync` + `os.replace`). Empty, non-dict, or corrupted `dictionary.json` resets cleanly to `{}`.

### Local JSON Cache Schema (`data/dictionary.json`)

```json
{
  "<normalized lowercase word>": [
    {
      "definition": "<string>",
      "examples": ["<string>"]
    }
  ]
}
```

## Key Conventions & Patterns

- **Single Version Source:** `src/version.py` defines `__version__`; imported by `app_config.py`, `setup.py`, and read dynamically by `Jenkinsfile`.
- **Singletons & Test Isolation:** `SingletonMeta` exposes `reset_instance()` and `get_cached_instances()` for clean test fixtures. `AppConfig = _ConfigManager` ensures a single cache entry.
- **Qt + ABC Integration:** `MetaQObjectABC` resolves metaclass conflicts for `AbstractUpdateWindow`, `AbstractDownloadWorker`, and `AbstractUpdateManager`.
- **Backwards Compatibility:** `src/app_ui/` and `resources/` remain unmodified; all public method signatures, dict shapes, and Qt signal names consumed by the UI are preserved.

## Environment & Commands

### Environment Variables

- **No `.env` file is used.**
- `LOCALAPPDATA` (optional Windows env var read in `resolve_runtime_dir()`; falls back to `Path.home()` when unset/empty in frozen mode).
- `GITHUB_TOKEN` (Jenkins credential ID bound to `github-token` in `Jenkinsfile`).

### Key Commands

```powershell
# Install runtime + build deps
pip install -r requirements.txt

# Install dev/test/lint deps
pip install -r requirements-dev.txt

# Run application from source
python main.py

# Run offline-safe unit tests
pytest

# Lint backend/tests/build scripts (frontend UI files excluded in pyproject.toml)
ruff check .

# Build standalone Windows executable
python setup.py --nltk --clean
# Optional flags: --test

# Interactive Windows build wrapper
.\build.bat
```

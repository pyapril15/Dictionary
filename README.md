# Dictionary

![Dictionary Banner](prj_img/dictionary.png)

A Windows-focused desktop GUI Dictionary application built with Python, PySide6, and NLTK WordNet.

## Preview

<p align="center">
  <img src="https://raw.githubusercontent.com/pyapril15/Dictionary/main/prj_img/version/100/update_available.png" width="45%" />
  <img src="https://raw.githubusercontent.com/pyapril15/Dictionary/main/prj_img/version/100/update_required.png" width="45%" />
</p>

## Features

### Available Now
- Word definition and usage example lookup powered by NLTK WordNet
- Case-insensitive local JSON caching with atomic writes and corrupted-file recovery (`data/dictionary.json` in dev; `%LOCALAPPDATA%\DictionaryApp\data\dictionary.json` when packaged)
- Autocomplete suggestions (`QCompleter`) populated from cached words
- Categorized rotating file + console logging (`app`, `dictionary`, `logic`, `update`, `config`)
- Offline-safe GitHub Releases update checking with semantic version comparison and threaded `.part` downloads
- Backend helper (`Dictionary.fetch_extended`) returning part of speech, synonyms, and antonyms from WordNet
- PyInstaller Windows packaging (`setup.py`, `build.bat`) and Jenkins release pipeline (`Jenkinsfile`)

### Planned (Not Yet Exposed in UI)
- Displaying part of speech, synonyms, and antonyms in the main window
- Background threading for startup update checks and WordNet lookups
- UI polish (search `Return` key binding, QSS cleanup, tooltip wording)

## Project Structure

```text
Dictionary/
├── data/dictionary.json                 # Local JSON cache
├── prj_img/                             # Preview images
├── resources/
│   ├── icons/{app_icon.ico,search_icon.svg}
│   └── styles/stylesheet.qss
├── src/
│   ├── version.py                       # Single source of truth for __version__
│   ├── utils/meta.py                    # SingletonMeta & MetaQObjectABC
│   ├── app_logic/
│   │   ├── app_config.py                # Singleton config & runtime paths
│   │   ├── dictionary.py                # WordNet lookup & atomic JSON cache
│   │   ├── log.py                       # Rotating categorized loggers
│   │   └── update_manager.py            # QObject download worker & manager
│   ├── app_services/
│   │   └── github_service.py            # GitHub Releases API client
│   └── app_ui/
│       ├── main_window.py
│       ├── ui_main_window.py
│       └── ui_update_window.py
├── tests/                               # Offline-safe pytest unit tests
├── main.py                              # Application entry point
├── setup.py                             # PyInstaller packager
├── build.bat                            # Windows build wrapper
├── Run_Dictionary.bat                   # Portable dist launcher
├── Jenkinsfile                          # Windows CI/CD release pipeline
├── pyproject.toml                       # pytest and ruff configuration
├── requirements.txt                     # Direct runtime/build dependencies
├── requirements-dev.txt                 # Dev/test/lint dependencies
└── latest_version.md                    # Release notes body
```

## Documentation

Full guides live in [`docs/`](docs/index.md):

- [Getting Started](docs/getting-started.md) — Setup, runtime paths, offline behavior
- [Architecture](docs/architecture.md) — Diagrams, lookup/update flows, cache schema
- [API Reference](docs/api-reference.md) — Modules, classes, methods, and Qt signals
- [Build & Release](docs/build-and-release.md) — PyInstaller packaging and Jenkins CI/CD
- [Testing & Contributing](docs/testing-and-contributing.md) — `pytest`, `ruff`, and conventions

## Development Setup

```powershell
git clone https://github.com/pyapril15/Dictionary.git
cd Dictionary
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements-dev.txt
```

## Usage

### Run from Source
```powershell
python main.py
```

### Run Tests & Lint
```powershell
pytest
ruff check .
```

### Build Windows Executable
```powershell
# Using Python directly (outputs dist\Dictionary.exe and helper scripts)
python setup.py --nltk --clean

# Or using the interactive Windows wrapper
.\build.bat
```

## License

MIT License — see [LICENSE](LICENSE).

## Author

- Praveen Yadav ([pyapril15](https://github.com/pyapril15))

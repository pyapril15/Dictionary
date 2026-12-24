# Dictionary v1.0.0

![Dictionary Banner](prj_img/dictionary.png)

## What's New in v1.0.0

### Core Application
- Desktop dictionary lookup powered by PySide6 and NLTK WordNet with usage examples.
- Case-insensitive local JSON caching with atomic writes and automatic recovery if the cache file is empty or corrupted.
- Autocomplete suggestions from locally cached words.
- Categorized rotating logging (`app`, `dictionary`, `logic`, `update`, `config`).

### Reliability & Auto-Updater
- Offline-safe GitHub Releases update checking: network errors and timeouts no longer block application startup.
- Semantic version comparison using `packaging.version`.
- Single-request session caching for GitHub Releases API checks.
- Fixed Qt `Signal` inheritance on `DownloadWorker` and `UpdateManager` with `.part` temporary downloads and automatic cleanup on error or cancellation.
- Fixed self-replacement script to target the newly downloaded executable version/path.

### Build & Developer Tooling
- Centralized application version in `src/version.py`.
- Updated `Jenkinsfile` to read the version dynamically, build via `setup.py`, run `ruff` and `pytest`, verify HTTP statuses, and clean up temporary release files.
- Removed unused NLTK corpus downloads (only `wordnet` is required).
- Added baseline `pyproject.toml`, `requirements-dev.txt`, and offline-safe unit tests under `tests/`.

<p align="center">
  <img src="https://raw.githubusercontent.com/pyapril15/Dictionary/main/prj_img/version/100/update_available.png" width="45%" />
  <img src="https://raw.githubusercontent.com/pyapril15/Dictionary/main/prj_img/version/100/update_required.png" width="45%" />
</p>

## Download & Install

**[Download Dictionary.exe](https://github.com/pyapril15/Dictionary/releases/download/v1.0.0/Dictionary.exe)**

Run `Dictionary.exe` directly on Windows. Runtime cache and logs are stored in `%LOCALAPPDATA%\DictionaryApp`.

## Resources

- [View Source Code on GitHub](https://github.com/pyapril15/Dictionary)

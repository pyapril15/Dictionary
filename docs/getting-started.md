# Getting Started

## Prerequisites

- **OS:** Windows 10/11 recommended (packaging, launcher scripts, and `%LOCALAPPDATA%` runtime paths target Windows)
- **Python:** 3.10–3.14
  - Note: On **Python 3.14**, `PySide6` requires `>=6.10.1`. `requirements.txt` uses minimum bounds (`PySide6>=6.9.0`) so `pip` resolves a compatible wheel automatically.
- **Internet (optional):** Only needed to install dependencies, download the NLTK `wordnet` corpus on first run (if not already present), and check GitHub Releases for updates.

## Setup from Source

```powershell
git clone https://github.com/pyapril15/Dictionary.git
cd Dictionary

python -m venv .venv
.\.venv\Scripts\activate

# Runtime and PyInstaller packaging dependencies
pip install -r requirements.txt

# Or include pytest and ruff for development
pip install -r requirements-dev.txt
```

## Download WordNet Corpus (Optional Pre-fetch)

The app automatically attempts `nltk.download("wordnet", quiet=True)` when WordNet is missing. To pre-fetch it once before running offline:

```powershell
python -c "import nltk; nltk.download('wordnet', quiet=True)"
```

## Run the Application

```powershell
python main.py
```

If running a built Windows package:

```powershell
.\Run_Dictionary.bat
# or directly:
.\dist\Dictionary.exe
```

## Runtime Files & Locations

| Mode | Runtime Root | Dictionary Cache | Logs |
| --- | --- | --- | --- |
| Development (from source) | `<repo>/` | `<repo>/data/dictionary.json` | `<repo>/logs/*.log` |
| Packaged (`.exe`, frozen) | `%LOCALAPPDATA%\DictionaryApp\` | `%LOCALAPPDATA%\DictionaryApp\data\dictionary.json` | `%LOCALAPPDATA%\DictionaryApp\logs/*.log` |

If `LOCALAPPDATA` is unset or empty in frozen mode, `resolve_runtime_dir()` falls back to `Path.home() / "DictionaryApp"`.

Five rotating log files are created (5 MB max per file, 3 backups):
- `app.log`
- `dictionary.log`
- `logic.log`
- `update.log`
- `config.log`

## Offline Behavior

- **Startup:** If GitHub's Releases API is unreachable, times out, or returns an HTTP/JSON error, `UpdateUtility.is_version_discontinued()` returns `False` and `check_for_updates()` reports `"error"` — the main window launches normally.
- **Lookups:** Cached words in `dictionary.json` and already-downloaded WordNet data work fully offline. If WordNet is missing *and* offline, lookups log an error and return `None` instead of crashing.

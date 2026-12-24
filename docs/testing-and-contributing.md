# Testing & Contributing

## Development Environment

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements-dev.txt
```

## Linting & Formatting (`ruff`)

Configured in [pyproject.toml](../pyproject.toml):
- `line-length = 100`
- `target-version = "py310"`
- Enabled rule sets: `E`, `F`, `I`, `W`
- Excluded paths: `build`, `dist`, and untouched frontend files (`src/app_ui/main_window.py`, `src/app_ui/ui_main_window.py`, `src/app_ui/ui_update_window.py`)

```powershell
ruff check .
ruff check --fix .
ruff format --check .
```

## Running Tests (`pytest`)

All tests are offline-safe and do not require network access or downloaded NLTK corpora.

```powershell
pytest
```

### Test Suites
- [tests/test_app_config.py](../tests/test_app_config.py) — Singleton identity, version source, dev/frozen path resolution, `LOCALAPPDATA` fallback, `ensure_structure()`.
- [tests/test_dictionary.py](../tests/test_dictionary.py) — Key normalization, cache hits, atomic writes & temp cleanup, corrupt JSON recovery, mocked WordNet `fetch()` & `fetch_extended()`, offline missing-corpus handling.
- [tests/test_github_service.py](../tests/test_github_service.py) — Semver comparison (`1.10.0 > 1.2.0`), offline timeout safety, empty releases handling, single-request session caching.

### Testing Notes
- **Mocking NLTK WordNet:** `nltk.corpus.wordnet` is a `LazyCorpusLoader`. Patch the module attribute `dictionary_module.wn` with a `SimpleNamespace` stub (see `_fake_wordnet()` in `tests/test_dictionary.py`) rather than accessing `dictionary_module.wn.ensure_loaded` directly, which would trigger disk corpus lookup.
- **Isolating Singletons:** Use `SingletonMeta.reset_instance(cls)` inside `autouse` fixtures so tests never leak singleton state across cases.

## Conventions

- Keep version updates exclusively in `src/version.py`.
- Use type hints and concise docstrings on public classes/functions.
- Keep functions focused and prefer descriptive variable names.
- Preserve backwards compatibility for any public methods, dict shapes, or Qt signals consumed by `src/app_ui/`.
- Do not commit runtime artifacts (`dist/`, `build/`, `*.exe`, `*.log`, `.venv/`, `release.json`, `response.json`).

## Completed Frontend Refinements

- `UpdateManager.status_signal` connected to a status label in `UpdateWindow` with working Cancel/Close handling.
- Case-insensitive `MainWindow.on_text_changed`, `search_item.returnPressed` binding, `"List of definitions"` tooltip fix, and unused `self._current_word` removed.
- `resources/styles/stylesheet.qss` syntax fixed, unsupported web CSS properties removed, `#Form`-scoped gradient, and `QListView#completer_popup` selector applied.
- Background `QThread` workers for WordNet initialization/lookups and async daemon-thread startup update checks bridged onto the Qt event loop.
- Extended WordNet data (part of speech, synonyms, antonyms) rendered in `MainWindow` with fallback to standard definitions/examples.

## Remaining Minor Items

Tracked in [PROJECT_STATUS.md](../PROJECT_STATUS.md):
- Optionally convert `IMainWindow` to inherit from `ABC`.
- Add headless Qt widget tests (`QT_QPA_PLATFORM=offscreen`).
- Restore or remove reference to the missing `dictionary.ui` Qt Designer file.

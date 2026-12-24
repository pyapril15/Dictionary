# Build & Release

## Local Packaging (`setup.py`)

`setup.py` runs PyInstaller in `--onefile --windowed` mode, reads `__version__` from `src/version.py`, and generates distribution files under `dist/`.

```powershell
# Standard build
python setup.py

# Pre-download WordNet corpus, build, and remove temporary build/ & .spec files
python setup.py --nltk --clean

# Launch the built executable as a smoke test
python setup.py --test
```

### Flags
| Flag | Action |
| --- | --- |
| `--nltk` | Runs `nltk.download("wordnet", quiet=True)` before building |
| `--clean` | Deletes `build/`, `__pycache__/`, and `Dictionary.spec` after building (keeps `dist/`) |
| `--test` | Launches `dist\Dictionary.exe` after building |

### Outputs in `dist/`
- `Dictionary.exe` — Standalone Windows executable
- `README_DIST.txt` — Distribution overview and runtime notes
- `LICENSE.txt` — Copy of `LICENSE`
- `README.md`, `latest_version.md` — Copied project docs
- `install.bat` — Optional Windows installer (copies to `%PROGRAMFILES%\Dictionary Application` and creates Desktop & Start Menu shortcuts)

## Interactive Windows Wrapper (`build.bat`)

```powershell
.\build.bat
```

`build.bat` verifies Python and `pip`, installs `requirements.txt` (with a `>=` fallback install if needed), downloads `wordnet`, runs an import check on `main.py`, builds via `python setup.py` (with a direct PyInstaller fallback), and prompts to launch/clean up.

## Portable Launcher (`Run_Dictionary.bat`)

Uses `%~dp0` to change to the repository/distribution directory and start `dist\Dictionary.exe`.

## CI/CD Pipeline (`Jenkinsfile`)

The Windows batch pipeline runs these stages:

1. **Checkout** — Checks out the repository.
2. **Read Version** — Reads `__version__` dynamically from `src/version.py` and sets `VERSION = v<version>`.
3. **Setup Virtual Env** — Creates `.venv` and upgrades `pip`.
4. **Install Dependencies** — Installs `requirements-dev.txt`.
5. **Test & Lint** — Runs `ruff check .` and `pytest`.
6. **Build EXE** — Runs `python setup.py --nltk --clean` and verifies `dist\Dictionary.exe` exists.
7. **Git Tag & Push** — Tags `v<version>` and pushes it to GitHub using the `GITHUB_TOKEN` Jenkins credential.
8. **GitHub Release** — Posts `latest_version.md` as release body via PowerShell JSON serialization and asserts HTTP `201`.
9. **Upload .exe** — Uploads `dist\Dictionary.exe` to the release's `upload_url` and asserts HTTP `201`.
10. **Merge to main & Cleanup** — Merges `origin/build` into `main` and deletes the remote `build` branch.
11. **`post { always }`** — Removes `release.json`, `response.json`, and `.venv`.

### Required Jenkins Credential
- Credential ID: `GITHUB_TOKEN` (bound to env var `github-token`), with permissions to push tags/branches and create GitHub Releases on `pyapril15/Dictionary`.

## Release Checklist

1. Bump `__version__` in [src/version.py](../src/version.py).
2. Update release notes in [latest_version.md](../latest_version.md).
3. Run `ruff check .` and `pytest`.
4. Run `python setup.py --nltk --clean --test` locally to smoke-test the `.exe`.
5. Push to the `build` branch (or trigger Jenkins) to publish the GitHub Release and merge to `main`.

## What's New in v1.1.0

![Dictionary Banner](prj_img/dictionary.png)

- Fixed offline startup crash when GitHub Releases API is unreachable or times out.
- Switched update checks to semantic versioning with per-session caching.
- Repaired Qt `Signal` inheritance and `.part` atomic download handling in the auto-updater.
- Connected `UpdateManager.status_signal` to show download errors and cancellations in the UI.
- Added case-insensitive dictionary lookups, atomic `dictionary.json` writes, and corrupt JSON recovery.
- Surfaced WordNet part of speech, synonyms, and antonyms alongside definitions and examples.
- Moved startup update checks and WordNet lookups off the GUI thread.
- Updated `stylesheet.qss`, keyboard search (`returnPressed`), CI/packaging scripts, tests, and docs.
# Changelog

## v1.0.0 — first public release

LitMind is a distributable fork of a personal tool ("GT Library"), reworked so anyone
can install it, pick their own library folder, and run it independently.

### Added
- Folder picker on first launch — no more hardcoded paths. Your chosen folder is remembered in `userData/config.json`.
- Automatic setup of a new library folder: bundled UI/scripts are copied in, plus an empty database and full-text index if starting fresh.
- Gemini API key is now saved after first entry (previously read from an environment variable and never persisted). Editable any time from the Update panel.
- `--folder` argument on all four pipeline scripts (`process_articles.py`, `check_duplicates.py`, `enrich_citations.py`, `build_fulltext_index.py`), so they operate on whichever folder the app points them at.
- `setup.sh` + `requirements.txt` for manual Python environment setup, plus **automatic** dependency installation from inside the app: clicking Update Library installs missing packages itself (with a retry that drops `--user` if it's rejected, e.g. inside a virtualenv). LitMind only asks you to act manually if Python 3 itself is missing.
- vis-network and Chart.js are now bundled locally — Network and Analytics views work fully offline.
- Cancel button for the Update pipeline — stops the running step immediately instead of waiting it out.
- Real-time log streaming during updates (Python subprocess output was previously buffered and arrived all at once at the end).
- End-of-run summary report: what succeeded, what failed, and why, instead of scrolling through raw logs.
- Uninstaller (`Uninstall LitMind.command`), auto-copied next to the app on first launch. Removes the app and its settings; only touches your library data with explicit confirmation.
- New app icon and identity: LitMind, "AI-powered research library".
- macOS builds for both Apple Silicon (arm64) and Intel (x64).

### Fixed
- Duplicate log lines during updates (an IPC listener was being re-registered on every click instead of once).
- Update-mode toggle buttons (Fast / Full) not visually reflecting the selected mode.
- Python subprocess PATH resolution — the app could pick a different `python3` than the one `setup.sh` installed packages into, causing `ModuleNotFoundError` even after setup.

### Known limitations
- macOS only — no Windows build yet.
- Not code-signed or notarized by Apple; first launch requires right-click → Open.
- Template updates (new app versions) don't automatically propagate into already-initialized library folders — the UI/scripts are copied once, on first use, per folder.

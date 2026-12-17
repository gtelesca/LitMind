# Changelog

## v1.1.3

### Added
- **Show or hide table columns** — right-click any column header in the Review table. Your choice is remembered.
- **Published column** (optional, hidden by default) — the publication date as year-month, taken from CrossRef (online date first, then print). Filled by the citation step of **Update Library**; run a **Full** update once to fill it for articles you already have.
- **Added column** (optional, hidden by default) — the date an article entered your library, recorded the moment **Update Library** first processes it. For articles already in your library before this version, it is filled once from the PDF file's creation date on disk, as the closest available approximation.
- **Automatic DOI recovery** — for articles without a DOI, the citation step now searches CrossRef by title, first author and journal. Only safe matches are applied (the first author must match and the title must be near-identical); uncertain ones are saved in `doi_candidates.json` for manual review, and the update summary lists what was recovered. Articles already searched without success are not searched again, except in **Full** mode.
- **Libraries: table view** next to the card view, and cards that are all the same size.
- **ⓘ explanations** on every Analytics chart and on the Network modes and controls.
- **Large collaborations** — articles with more than 20 authors (the APA 7 limit) now show as "First author et al. (N authors)" in the table. The complete list is kept in a new `authors_full` column and is used for the author search, the Analytics author charts and the co-author network, so an author is always a real name, never "et al.". In the co-author network these articles count for each author but draw no links, unless you tick **Include large collaborations**.
- README: a section explaining why citation counts (CrossRef) are lower than Google Scholar's.
- **Literature review generation for a library** — click the 📝 icon on any library (Libraries page) to have the Assistant write a synthesized, thematically organized literature review across every article in it, with inline citations. Works up to 15 articles; above that, Gemini can start silently leaving some papers out of the synthesis, so larger libraries show a message suggesting a smaller or narrower one instead. The whole full text of every article is sent (no per-paper truncation), typically taking 10-50 seconds depending on size.
- **Duplicate removal during Update Library** — the duplicates dialog now has a "Remove" button next to each file. It moves the PDF into a `duplicates/` folder (never deletes it), removes it from the table, and logs what happened and why in `duplicates_log.json`.

### Changed
- The rule for abbreviating long author lists now lives in code instead of the AI prompt. The old prompt contradicted itself ("never use et al." vs "abbreviate multi-lab papers") and gave inconsistent results, including abbreviations on articles with only 6 authors.
- The Network slider "Min. shared keywords" is now "Min. shared articles", which is what it counts.
- Analytics year charts now include articles published before 1971 (they were silently left out).
- The **Type** column in the Review table now wraps like the other columns.
- Switched to `gemini-3.5-flash-lite` everywhere (article processing, Assistant chat, literature review). Google retired `gemini-2.5-flash` on 2026-12-01 and was already silently redirecting requests to the new model; this just makes it explicit instead of relying on that redirect.
- **Update Library now has 4 focused modes instead of Fast/Full** — "New articles only" (unchanged from Fast), "Everything" (unchanged from Full), and two new narrow modes: "Citations only" (just refreshes citations, nothing else) and "Duplicate check only" (just checks for duplicates, nothing else). The duplicate check still runs automatically in "New articles only" and "Everything" since those can introduce new duplicates, but never in "Citations only".

### Fixed
- A malformed JSON reply from Gemini is now retried immediately (up to 5 times) instead of failing the article until the next update.
- The terminal report's "Senza DOI" count included leftovers from renamed or deleted files; it now counts only this run.
- New rows are written following the CSV file's actual header, so a library created with an older column order can no longer end up with misaligned rows. Missing columns are added automatically.
- Removed the "Network ↗" link in the article cards, which did not do anything.

### Notes
- Pages and scripts are copied into a library folder the first time it is created. To use the v1.1.3 pages and scripts in a library you already have, copy the updated `Literature_database` files over yours; new columns are added to your CSV by the next update.

## v1.1.1

### Added
- **Libraries** — a 5th nav tab for organizing your collection: quick tags (My publications, Read, Favorite) plus custom collections you build around a topic, with icons always visible in the Review table.
- **Download references (.txt)** — export the APA reference list of whatever's currently filtered (a library, a search, or any combination) as a plain-text file, from the Review toolbar.
- The Review toolbar is now laid out in a consistent 3-row grid: search/filters, library/view controls, keyword panel — with a bigger search bar, a narrower journal dropdown, and uniform-height buttons.

### Fixed
- Creating a custom library silently did nothing — Electron's renderer doesn't implement `window.prompt()`; replaced it with a custom in-page dialog.
- The Assistant's Deep search mode could time out on large full-text contexts — raised its timeout from 60s to 180s.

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

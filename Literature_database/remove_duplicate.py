"""
remove_duplicate.py — resolve one file from a duplicate group found by check_duplicates.py.

Removes the file's row from literature_database.csv, moves its PDF into a
duplicates/ folder next to the library's PDFs (never deletes it), prunes its
entries from full_text_index.json and citations_log.json, and appends a
record to duplicates_log.json.

Exit codes:
  0 — removed successfully
  1 — error (missing CSV row, I/O failure, etc.)

Prints a RESULT_JSON:<json> line on stdout for the Electron app to parse.
"""

import argparse
import csv
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

_parser = argparse.ArgumentParser(add_help=False)
_parser.add_argument("--folder", required=True,
                      help="Library root folder (containing PDFs and Literature_database/)")
_parser.add_argument("--filename", required=True)
_parser.add_argument("--group-type", default="")
_parser.add_argument("--group-key", default="")
_args = _parser.parse_args()

ROOT_FOLDER = Path(_args.folder)
DB_FOLDER = ROOT_FOLDER / "Literature_database"
CSV_PATH = DB_FOLDER / "literature_database.csv"
FULLTEXT_PATH = DB_FOLDER / "full_text_index.json"
CITATIONS_PATH = DB_FOLDER / "citations_log.json"
DUPLICATES_LOG_PATH = DB_FOLDER / "duplicates_log.json"
FILENAME = _args.filename


def fail(msg: str):
    print(f"RESULT_JSON:{json.dumps({'ok': False, 'error': msg})}")
    sys.exit(1)


def remove_csv_row():
    if not CSV_PATH.exists():
        fail(f"CSV not found: {CSV_PATH}")
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames
        rows = list(reader)
    kept = [r for r in rows if r.get("filename") != FILENAME]
    if len(kept) == len(rows):
        fail(f"No row for {FILENAME} in {CSV_PATH.name}")
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=header, restval="")
        writer.writeheader()
        writer.writerows(kept)


def move_pdf():
    """Moves the PDF into ROOT_FOLDER/duplicates/ instead of deleting it. Returns
    the destination path, or None if the PDF was already missing (proceed anyway —
    the CSV/index cleanup is still valid)."""
    src = ROOT_FOLDER / FILENAME
    if not src.exists():
        return None
    dest_dir = ROOT_FOLDER / "duplicates"
    dest_dir.mkdir(exist_ok=True)
    dest = dest_dir / FILENAME
    if dest.exists():
        stem, suffix = dest.stem, dest.suffix
        n = 1
        while dest.exists():
            dest = dest_dir / f"{stem} ({n}){suffix}"
            n += 1
    shutil.move(str(src), str(dest))
    return str(dest)


def prune_json(path: Path):
    if not path.exists():
        return
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and FILENAME in data:
        del data[FILENAME]
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


def append_log(moved_to):
    entries = []
    if DUPLICATES_LOG_PATH.exists():
        try:
            with open(DUPLICATES_LOG_PATH, encoding="utf-8") as f:
                entries = json.load(f)
        except (json.JSONDecodeError, OSError):
            entries = []
    entries.append({
        "filename": FILENAME,
        "group_type": _args.group_type,
        "group_key": _args.group_key,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "moved_to": moved_to,
    })
    with open(DUPLICATES_LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2, ensure_ascii=False)


def main():
    remove_csv_row()
    moved_to = move_pdf()
    prune_json(FULLTEXT_PATH)
    prune_json(CITATIONS_PATH)
    append_log(moved_to)
    print(f"RESULT_JSON:{json.dumps({'ok': True, 'moved_to': moved_to})}")
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        fail(str(e))

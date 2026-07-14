"""
check_duplicates.py — Duplicate check on literature_database.csv.

Exit codes:
  0 — no duplicates found
  2 — duplicates found (not an error, requires user decision)
  1 — unexpected error

When duplicates are found, prints a DUPLICATES_JSON:<json> line on stdout
so that the Electron app can parse it and show a confirmation dialog.
"""

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

_parser = argparse.ArgumentParser(add_help=False)
_parser.add_argument("--folder", default=str(Path(__file__).resolve().parent.parent),
                      help="Library root folder (containing PDFs and Literature_database/)")
_args, _ = _parser.parse_known_args()

DB_FOLDER = Path(_args.folder) / "Literature_database"
CSV_PATH  = DB_FOLDER / "literature_database.csv"


def load_rows():
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def check(rows):
    duplicates = []

    # ── Duplicate DOIs ────────────────────────────────────────────────────────
    doi_map = defaultdict(list)
    for r in rows:
        doi = r.get("doi", "").strip().lower()
        if doi and doi not in ("n/a", "not specified", ""):
            doi_map[doi].append(r["filename"])
    for doi, files in doi_map.items():
        if len(files) > 1:
            duplicates.append({"type": "doi", "key": doi, "files": files})

    # ── Duplicate titles ──────────────────────────────────────────────────────
    title_map = defaultdict(list)
    for r in rows:
        t = r.get("title", "").strip().lower()
        if t and t not in ("n/a", "not specified", ""):
            title_map[t].append(r["filename"])
    for t, files in title_map.items():
        if len(files) > 1:
            duplicates.append({"type": "title", "key": t, "files": files})

    return duplicates


def main():
    try:
        rows = load_rows()
    except FileNotFoundError:
        print(f"CSV not found: {CSV_PATH}", file=sys.stderr)
        sys.exit(1)

    duplicates = check(rows)

    if not duplicates:
        print("✓ No duplicates found.")
        sys.exit(0)

    print(f"\n⚠ {len(duplicates)} duplicate group(s) found:\n")
    for d in duplicates:
        label = "DOI  " if d["type"] == "doi" else "Title"
        key   = d["key"] if d["type"] == "doi" else d["key"][:80]
        print(f"  [{label}] {key}")
        for f in d["files"]:
            print(f"           → {f}")
    print()

    # Emit structured line for the Electron app to parse
    print(f"DUPLICATES_JSON:{json.dumps(duplicates)}")

    sys.exit(2)


if __name__ == "__main__":
    main()

"""
build_fulltext_index.py
Extracts full text from all PDFs listed in literature_database.csv
and saves the result to full_text_index.json.

Status codes per entry:
  ok    — text extracted successfully
  scan  — likely a scanned/image-based PDF (< 100 chars/page on average)
  empty — no text extracted but no exception raised
  error — pypdf raised an exception

Run:
  python3 build_fulltext_index.py
"""

import argparse
import csv
import json
import os
import sys
import time

try:
    import pypdf
except ImportError:
    sys.exit("pypdf not found. Run: pip install pypdf")

# ── Paths ────────────────────────────────────────────────────────────────────
SCRIPT_DIR  = os.path.dirname(os.path.abspath(__file__))
_parser = argparse.ArgumentParser(add_help=False)
_parser.add_argument("--folder", default=os.path.dirname(SCRIPT_DIR),
                      help="Library root folder (containing PDFs and Literature_database/)")
_args, _ = _parser.parse_known_args()

ROOT_FOLDER = os.path.abspath(_args.folder)
DB_FOLDER   = os.path.join(ROOT_FOLDER, "Literature_database")
PDF_DIR     = ROOT_FOLDER                              # PDFs live at the library root
CSV_PATH    = os.path.join(DB_FOLDER, "literature_database.csv")
INDEX_PATH  = os.path.join(DB_FOLDER, "full_text_index.json")

SCAN_THRESHOLD = 100   # chars per page below which we flag as "scan"

# ── Load existing index (resume-friendly) ────────────────────────────────────
if os.path.exists(INDEX_PATH):
    with open(INDEX_PATH, encoding="utf-8") as f:
        index = json.load(f)
    print(f"Loaded existing index with {len(index)} entries — will skip already processed files.")
else:
    index = {}

# ── Load filenames from CSV ───────────────────────────────────────────────────
with open(CSV_PATH, newline="", encoding="utf-8") as f:
    filenames = [row["filename"] for row in csv.DictReader(f) if row["filename"].strip()]

total      = len(filenames)
to_process = [f for f in filenames if f not in index]
print(f"Total entries in CSV: {total} | Already indexed: {total - len(to_process)} | To process: {len(to_process)}")

# ── Extract ───────────────────────────────────────────────────────────────────
errors = []
scans  = []

for i, filename in enumerate(to_process, 1):
    pdf_path = os.path.join(PDF_DIR, filename)
    print(f"[{i}/{len(to_process)}] {filename}", end=" ... ", flush=True)

    if not os.path.exists(pdf_path):
        index[filename] = {"text": "", "pages": 0, "status": "error",
                           "error": "file not found on disk"}
        errors.append(filename)
        print("ERROR (file not found)")
        continue

    try:
        reader = pypdf.PdfReader(pdf_path)
        num_pages = len(reader.pages)
        parts = []
        for page in reader.pages:
            try:
                parts.append(page.extract_text() or "")
            except Exception:
                parts.append("")

        text = "\n".join(parts).strip()
        chars_per_page = len(text) / num_pages if num_pages else 0

        if not text:
            status = "empty"
            errors.append(filename)
            print(f"EMPTY ({num_pages} pages)")
        elif chars_per_page < SCAN_THRESHOLD:
            status = "scan"
            scans.append(filename)
            print(f"SCAN ({num_pages} pages, {chars_per_page:.0f} chars/page)")
        else:
            status = "ok"
            print(f"ok ({num_pages} pages, {len(text):,} chars)")

        index[filename] = {"text": text, "pages": num_pages, "status": status}

    except Exception as e:
        index[filename] = {"text": "", "pages": 0, "status": "error", "error": str(e)}
        errors.append(filename)
        print(f"ERROR ({e})")

    # Save incrementally every 50 files
    if i % 50 == 0:
        with open(INDEX_PATH, "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False)
        print(f"  → index saved ({len(index)} entries)")

# ── Final save ────────────────────────────────────────────────────────────────
with open(INDEX_PATH, "w", encoding="utf-8") as f:
    json.dump(index, f, ensure_ascii=False)

# ── Summary ───────────────────────────────────────────────────────────────────
ok_count = sum(1 for v in index.values() if v["status"] == "ok")
print(f"""
─────────────────────────────────────
Index saved to: {INDEX_PATH}
─────────────────────────────────────
  ok     : {ok_count}
  scan   : {len(scans)}
  errors : {len([v for v in index.values() if v['status'] == 'error'])}
  empty  : {len([v for v in index.values() if v['status'] == 'empty'])}
  TOTAL  : {len(index)}
""")

if scans:
    print("Scanned/image PDFs (need OCR):")
    for f in scans:
        print(f"  {f}")

if errors:
    print("\nErrors:")
    for f in errors:
        entry = index.get(f, {})
        print(f"  {f} — {entry.get('error', 'unknown')}")

print("REPORT_JSON:" + json.dumps({
    "step": "build_fulltext_index",
    "total": len(index),
    "ok": ok_count,
    "scan": len(scans),
    "failures": [
        {"filename": f, "reason": index.get(f, {}).get("error") or "no extractable text"}
        for f in errors
    ],
}))

import argparse
import csv
import json
import os
import re
import time
import urllib.request
import urllib.error

# ── Configuration ─────────────────────────────────────────────────────────────
_parser = argparse.ArgumentParser(add_help=False)
_parser.add_argument("--folder", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      help="Library root folder (containing PDFs and Literature_database/)")
_args, _ = _parser.parse_known_args()

BASE_DIR   = os.path.join(os.path.abspath(_args.folder), "Literature_database")
CSV_PATH   = os.path.join(BASE_DIR, "literature_database.csv")
LOG_PATH   = os.path.join(BASE_DIR, "citations_log.json")
MAILTO     = "giovanni.telesca@unisi.it"
SLEEP_SEC  = 0.5
# ─────────────────────────────────────────────────────────────────────────────

DOI_REGEX = re.compile(r'10\.\d{4,}/\S+')


def extract_doi(apa_ref: str) -> str:
    if not apa_ref:
        return ""
    m = DOI_REGEX.search(apa_ref)
    return m.group(0).rstrip(".,)") if m else ""


def fetch_crossref(doi: str) -> dict:
    url = f"https://api.crossref.org/works/{doi}?mailto={MAILTO}"
    req = urllib.request.Request(url, headers={"User-Agent": f"LiteratureDB/1.0 (mailto:{MAILTO})"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read())


def extract_references(message: dict) -> str:
    """Extract DOIs from the reference list, semicolon-separated."""
    refs = message.get("reference", [])
    dois = []
    for ref in refs:
        doi = ref.get("DOI", "").strip()
        if doi:
            dois.append(doi.lower())
    return "; ".join(dois)


def load_log() -> dict:
    if os.path.exists(LOG_PATH):
        with open(LOG_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_log(log: dict) -> None:
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2, ensure_ascii=False)


def main() -> None:
    import sys
    full_refresh = "--full" in sys.argv

    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames)
        rows = list(reader)

    # Add columns if missing
    for col in ("doi", "citation_count", "references"):
        if col not in fieldnames:
            fieldnames.insert(fieldnames.index("apa_reference"), col)

    log = load_log()

    if full_refresh:
        # Full mode: reset all "ok" entries so everything gets re-fetched
        reset_count = sum(1 for v in log.values() if v == "ok")
        log = {k: v for k, v in log.items() if v != "ok"}
        save_log(log)
        print(f"Full refresh: {reset_count} articoli da riprocessare...")
    else:
        # Fast mode: only process articles not yet in the log
        new_count = sum(1 for r in rows if r["filename"] not in log)
        print(f"Fast mode: {new_count} new article(s) to enrich...")

    total = len(rows)
    enriched = 0
    skipped = 0
    failed = 0
    no_doi_files = []
    failures = []

    for i, row in enumerate(rows):
        filename = row["filename"]

        # Extract DOI if not already set
        if not row.get("doi"):
            row["doi"] = extract_doi(row.get("apa_reference", ""))

        doi = row.get("doi", "")

        # Skip if already enriched
        if log.get(filename) == "ok":
            skipped += 1
            continue

        if not doi:
            print(f"  [{i+1}/{total}] NO DOI: {filename}")
            log[filename] = "no_doi"
            no_doi_files.append(filename)
            row.setdefault("citation_count", "")
            row.setdefault("references", "")
            save_log(log)
            continue

        try:
            print(f"  [{i+1}/{total}] Fetching: {doi}")
            data = fetch_crossref(doi)
            msg = data["message"]
            row["citation_count"] = str(msg.get("is-referenced-by-count", ""))
            row["references"]     = extract_references(msg)
            log[filename] = "ok"
            enriched += 1
            ref_count = len(row["references"].split(";")) if row["references"] else 0
            print(f"           → {row['citation_count']} citations · {ref_count} references")
        except urllib.error.HTTPError as e:
            print(f"  [{i+1}/{total}] HTTP {e.code}: {filename}")
            row.setdefault("citation_count", "")
            row.setdefault("references", "")
            log[filename] = f"error_{e.code}"
            failed += 1
            failures.append({"filename": filename, "reason": f"CrossRef HTTP {e.code} for DOI {doi}"})
        except Exception as e:
            print(f"  [{i+1}/{total}] ERROR: {filename} — {e}")
            row.setdefault("citation_count", "")
            row.setdefault("references", "")
            log[filename] = f"error: {str(e)[:80]}"
            failed += 1
            failures.append({"filename": filename, "reason": str(e)[:200]})

        save_log(log)
        time.sleep(SLEEP_SEC)

    # Write updated CSV
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n── Report ──")
    print(f"  Totale articoli:        {total}")
    print(f"  Arricchiti:             {enriched}")
    print(f"  Già presenti (skipped): {skipped}")
    print(f"  Senza DOI:              {sum(1 for v in log.values() if v == 'no_doi')}")
    print(f"  Errori:                 {failed}")
    print(f"  CSV aggiornato:         {CSV_PATH}")

    print("REPORT_JSON:" + json.dumps({
        "step": "enrich_citations",
        "total": total,
        "enriched": enriched,
        "skipped": skipped,
        "no_doi": no_doi_files,
        "failed": failed,
        "failures": failures,
    }))


if __name__ == "__main__":
    main()

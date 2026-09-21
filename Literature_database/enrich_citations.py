import argparse
import csv
import json
import os
import difflib
import re
import time
import unicodedata
import urllib.parse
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
CANDIDATES_PATH = os.path.join(BASE_DIR, "doi_candidates.json")
MAILTO     = "giovanni.telesca@unisi.it"
SLEEP_SEC  = 0.5
SEARCH_SLEEP_SEC = 0.3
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


NON_JOURNAL_TYPES = {"Preprint", "PhD Thesis", "Other Thesis", "Report/Policy"}
PLACEHOLDER_JOURNAL_RE = re.compile(
    r"^(pre-?print|not (specified|applicable)|n/?a|unknown|none)\b|universit|thesis|dissertation|repository", re.I)


def extract_pub_date(message: dict) -> str:
    """Year-month ("1959-09") or just year ("1959") from CrossRef: online date first, then print."""
    for key in ("published-online", "published-print", "issued", "published"):
        parts = ((message.get(key) or {}).get("date-parts") or [[]])[0]
        try:
            year = int(parts[0])
        except (IndexError, TypeError, ValueError):
            continue
        try:
            return f"{year:04d}-{int(parts[1]):02d}"
        except (IndexError, TypeError, ValueError):
            return f"{year:04d}"
    return ""


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).lower().strip()


def _item_year(item: dict):
    for key in ("published-online", "published-print", "issued", "published"):
        parts = ((item.get(key) or {}).get("date-parts") or [[]])[0]
        try:
            return int(parts[0])
        except (IndexError, TypeError, ValueError):
            continue
    return None


def search_crossref(title: str, author: str, journal: str) -> list:
    params = {"query.title": title, "rows": "3", "mailto": MAILTO}
    if author:
        params["query.author"] = author
    if journal:
        params["query.container-title"] = journal
    url = "https://api.crossref.org/works?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": f"LiteratureDB/1.0 (mailto:{MAILTO})"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read())["message"].get("items", [])


def find_doi_by_metadata(row: dict):
    """Layer 2 of the DOI lookup: search CrossRef by title + first author (+ journal when it is a real one).

    Returns ("accepted" | "candidate", info) or (None, None). Only "accepted" is safe to write to the CSV:
    the first author must match, and the title must be near-identical, or similar with a year within 2.
    """
    title = (row.get("title") or "").strip()
    if not title:
        return None, None
    first = ((row.get("authors") or "").split(";")[0].split(",")[0]).strip()
    journal = (row.get("journal") or "").strip()
    use_journal = bool(journal) and row.get("article_type") not in NON_JOURNAL_TYPES \
        and not PLACEHOLDER_JOURNAL_RE.search(journal)
    try:
        csv_year = int(row.get("year") or "")
    except ValueError:
        csv_year = None

    best_candidate = None
    for with_journal in ([True, False] if use_journal else [False]):
        items = search_crossref(title, first, journal if with_journal else "")
        for item in items:
            cr_title = (item.get("title") or [""])[0]
            sim = difflib.SequenceMatcher(None, _norm(title), _norm(cr_title)).ratio()
            families = [_norm(a.get("family", "")) for a in item.get("author", []) if a.get("family")]
            author_ok = (not first) or any(_norm(first) in f or f in _norm(first) for f in families)
            cr_year = _item_year(item)
            year_gap = abs(csv_year - cr_year) if csv_year and cr_year else None
            info = {"doi": item.get("DOI"), "title": cr_title, "year": cr_year, "similarity": round(sim, 3)}
            if author_ok and (sim >= 0.9 or (sim >= 0.7 and (year_gap is None or year_gap <= 2))):
                return "accepted", info
            if sim >= 0.5 and (best_candidate is None or sim > best_candidate["similarity"]):
                best_candidate = info
        time.sleep(SEARCH_SLEEP_SEC)
    return ("candidate", best_candidate) if best_candidate else (None, None)


def save_json(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def load_candidates() -> dict:
    if os.path.exists(CANDIDATES_PATH):
        with open(CANDIDATES_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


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
    for col in ("doi", "citation_count", "references", "publication_date"):
        if col not in fieldnames:
            fieldnames.insert(fieldnames.index("apa_reference"), col)

    log = load_log()

    if full_refresh:
        # Full mode: reset all "ok" entries so everything gets re-fetched, and
        # forget earlier failed title searches so those articles are searched again
        reset_count = sum(1 for v in log.values() if v == "ok")
        log = {k: v for k, v in log.items() if v not in ("ok", "no_doi_searched")}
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
    doi_recovered = []
    candidates = load_candidates()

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

        searched = log.get(filename) == "no_doi_searched"
        if not doi and not searched:
            try:
                status, info = find_doi_by_metadata(row)
                searched = True
            except Exception as e:
                status, info = None, None
                print(f"  [{i+1}/{total}] Title search failed for {filename}: {e}")
            if status == "accepted":
                doi = row["doi"] = info["doi"]
                candidates.pop(filename, None)
                doi_recovered.append({"filename": filename, "doi": doi})
                print(f"  [{i+1}/{total}] DOI found by title search: {doi} (title match {info['similarity']})")
            elif status == "candidate":
                candidates[filename] = info
                save_json(CANDIDATES_PATH, candidates)

        if not doi:
            print(f"  [{i+1}/{total}] NO DOI: {filename}")
            log[filename] = "no_doi_searched" if searched else "no_doi"
            no_doi_files.append(filename)
            row.setdefault("citation_count", "")
            row.setdefault("references", "")
            row.setdefault("publication_date", "")
            save_log(log)
            continue

        try:
            print(f"  [{i+1}/{total}] Fetching: {doi}")
            data = fetch_crossref(doi)
            msg = data["message"]
            row["citation_count"] = str(msg.get("is-referenced-by-count", ""))
            row["references"]     = extract_references(msg)
            row["publication_date"] = extract_pub_date(msg)
            log[filename] = "ok"
            enriched += 1
            ref_count = len(row["references"].split(";")) if row["references"] else 0
            print(f"           → {row['citation_count']} citations · {ref_count} references")
        except urllib.error.HTTPError as e:
            print(f"  [{i+1}/{total}] HTTP {e.code}: {filename}")
            row.setdefault("citation_count", "")
            row.setdefault("references", "")
            row.setdefault("publication_date", "")
            log[filename] = f"error_{e.code}"
            failed += 1
            failures.append({"filename": filename, "reason": f"CrossRef HTTP {e.code} for DOI {doi}"})
        except Exception as e:
            print(f"  [{i+1}/{total}] ERROR: {filename} — {e}")
            row.setdefault("citation_count", "")
            row.setdefault("references", "")
            row.setdefault("publication_date", "")
            log[filename] = f"error: {str(e)[:80]}"
            failed += 1
            failures.append({"filename": filename, "reason": str(e)[:200]})

        save_log(log)
        time.sleep(SLEEP_SEC)

    save_json(CANDIDATES_PATH, candidates)

    # Write updated CSV
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n── Report ──")
    print(f"  Totale articoli:        {total}")
    print(f"  Arricchiti:             {enriched}")
    print(f"  Già presenti (skipped): {skipped}")
    print(f"  Senza DOI:              {len(no_doi_files)}")
    print(f"  DOI da ricerca titolo:  {len(doi_recovered)}")
    print(f"  Errori:                 {failed}")
    print(f"  CSV aggiornato:         {CSV_PATH}")

    print("REPORT_JSON:" + json.dumps({
        "step": "enrich_citations",
        "total": total,
        "enriched": enriched,
        "skipped": skipped,
        "no_doi": no_doi_files,
        "doi_recovered": doi_recovered,
        "doi_candidates": len(candidates),
        "failed": failed,
        "failures": failures,
    }))


if __name__ == "__main__":
    main()

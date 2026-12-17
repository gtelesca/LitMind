import argparse
import base64
import csv
import json
import os
import time
from datetime import date
from pathlib import Path

from google import genai
from google.genai import types

# ── Configuration ────────────────────────────────────────────────────────────
_parser = argparse.ArgumentParser(add_help=False)
_parser.add_argument("--folder", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      help="Library root folder (containing PDFs and Literature_database/)")
_args, _ = _parser.parse_known_args()

PDF_FOLDER = os.path.abspath(_args.folder)
DB_FOLDER  = PDF_FOLDER + "/Literature_database"
OUTPUT_CSV = DB_FOLDER + "/literature_database.csv"
LOG_FILE   = DB_FOLDER + "/processed_log.json"
FAILED_LOG = DB_FOLDER + "/failed_log.json"
BATCH_SIZE = 100
BATCH_PAUSE_SECONDS = 60
MAX_RETRIES = 5
MAX_LISTED_AUTHORS = 20   # APA 7 lists up to 20 authors; beyond that the table shows "First et al. (N authors)"
RETRY_WAIT_SECONDS = 15
TEST_MODE = False
TEST_LIMIT = 3         # number of articles to process in test mode
TEST_CSV = DB_FOLDER + "/literature_database_test.csv"
MODEL = "gemini-3.5-flash-lite"
# ─────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are a scientific article analyzer. For each article provided, extract a structured summary and return it as a JSON object with exactly these keys:

"title": full title of the article
"authors": ALL authors as they appear in the article (Last, F.M. format, separated by semicolons). Never use "et al." — always list every single author individually, no matter how many there are
"year": publication year as integer
"journal": journal or publication venue name
"article_type": one of the following categories only:
  "Research Article" (includes empirical, original, observational studies)
  "Research Article/Brief Report" (short empirical reports)
  "Research Article/Registered Report" (pre-registered studies)
  "Research Article/Data Article" (data papers)
  "Review" (narrative, systematic, scoping reviews)
  "Meta-Analysis"
  "Theoretical Paper" (conceptual, discussion, framework papers)
  "Book Chapter"
  "Perspective/Opinion" (perspective, opinion, commentary pieces)
  "PhD Thesis"
  "Other Thesis" (master's, undergraduate, departmental theses)
  "Report/Policy" (policy reports, white papers, institutional reports, working papers)
  "Editorial" (editorials, introductions to special issues, forum introductions)
  "Tutorial/Teaching" (tutorials, teaching materials, manuals, course essays)
  "Conference Paper"
  "Preprint"
  "Other: Presidential Address" (only for presidential addresses)
  Use the most specific matching category. Do not invent new categories.
"keywords": keywords as they appear explicitly in the article (typically 4–6); if no keywords are listed, infer up to 5 from the content; always semicolon-separated
"abstract": concise overview of the article covering its purpose, approach, and main contribution. Length: 4–5 sentences
"theoretical_frameworks": key theories and conceptual models discussed. Length: 8–12 sentences
"objectives_hypotheses": main research goals and stated hypotheses. Clearly report all stated hypotheses. Length: 8–12 sentences
"methodology_findings": study design, participants/sample, measures/variables, procedures, key results and relevant data points with precise values. Length: 8–12 sentences
"discussion_limitations": interpretation of results, broader implications, reported limitations, and proposed future directions. Length: 8–12 sentences
"apa_reference": full APA 7th edition reference of the article, including DOI

Rules:
- Return ONLY a valid JSON object, no preamble, no markdown fences, no additional text
- Use formal academic language throughout
- Do not copy text directly from the article; reformulate in original academic prose
- Always include precise values (exact participant counts, statistical coefficients, effect sizes)
- Rely exclusively on the content of the article
- Add in-text citations where appropriate within the summary sections
- Do not use emojis"""

CSV_COLUMNS = [
    "filename", "date_added", "title", "authors", "authors_full", "year", "journal", "article_type",
    "keywords", "abstract", "theoretical_frameworks",
    "objectives_hypotheses", "methodology_findings", "discussion_limitations",
    "doi", "citation_count", "references", "publication_date", "apa_reference",
]


def load_json_log(path: str):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_json_log(path: str, data) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def ensure_csv_header(path: str) -> None:
    if not os.path.exists(path):
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
            writer.writeheader()


def ensure_csv_columns(path: str) -> None:
    """Add any CSV_COLUMNS missing from an existing file (libraries created before a column existed)."""
    header = csv_header(path)
    if not header or all(c in header for c in CSV_COLUMNS):
        return
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for col in CSV_COLUMNS:
        if col in header:
            continue
        i = CSV_COLUMNS.index(col)
        prev = next((c for c in reversed(CSV_COLUMNS[:i]) if c in header), None)
        header.insert(header.index(prev) + 1 if prev else 0, col)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=header, restval="")
        writer.writeheader()
        writer.writerows(rows)


def apply_author_rule(row: dict) -> None:
    """Display list in `authors`; complete list in `authors_full` (only when the display list is abbreviated)."""
    names = [a.strip() for a in (row.get("authors") or "").split(";") if a.strip()]
    if len(names) > MAX_LISTED_AUTHORS:
        row["authors_full"] = "; ".join(names)
        row["authors"] = f"{names[0]} et al. ({len(names)} authors)"
    else:
        row["authors_full"] = ""


def csv_header(path: str):
    try:
        with open(path, newline="", encoding="utf-8") as f:
            return next(csv.reader(f), None) or None
    except FileNotFoundError:
        return None


def append_csv_row(path: str, row: dict) -> None:
    # Follow the header already in the file, so a library whose columns differ from
    # CSV_COLUMNS (e.g. created before a column was added) never gets misaligned rows.
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=csv_header(path) or CSV_COLUMNS, restval="", extrasaction="ignore")
        writer.writerow(row)


def load_csv_filenames(path: str) -> set:
    """Return the set of filenames already present in the CSV, to guard
    against re-appending a row for a file that crashed between the CSV
    write and the log save (which would otherwise create a duplicate row)."""
    filenames = set()
    if os.path.exists(path):
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:
                fn = r.get("filename")
                if fn:
                    filenames.add(fn)
    return filenames


def call_api_with_retry(client: genai.Client, pdf_path: str, filename: str) -> dict:
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with open(pdf_path, "rb") as f:
                pdf_bytes = f.read()

            response = client.models.generate_content(
                model=MODEL,
                contents=[
                    types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"),
                    "Please analyze this scientific article and return the structured JSON summary. List every author individually, even for multi-lab studies with many authors.",
                ],
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0.1,
                ),
            )

            if response.text is None:
                raise ValueError("429")  # treat as retryable
            raw = response.text.strip()
            if not raw:
                raise ValueError("Empty response from API — file may not be a scientific article")
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()
            # Detect non-article responses (plain text instead of JSON)
            if not raw.startswith("{"):
                raise ValueError(f"NOT_AN_ARTICLE: {raw[:100]}")
            return json.loads(raw)

        except Exception as e:
            # Model output is non-deterministic: a malformed-JSON reply usually parses on a second try.
            if isinstance(e, json.JSONDecodeError):
                if attempt < MAX_RETRIES:
                    print(f"  [JSON] Malformed response on attempt {attempt}/{MAX_RETRIES} for {filename}. Retrying…")
                    continue
                raise ValueError(f"JSON parse error: {e}") from e
            msg = str(e)
            is_rate_limit = "429" in msg or "503" in msg or "quota" in msg.lower() or "rate" in msg.lower() or "unavailable" in msg.lower()
            if is_rate_limit:
                print(f"  [429] Rate limit on attempt {attempt}/{MAX_RETRIES} for {filename}. "
                      f"Waiting {RETRY_WAIT_SECONDS}s…")
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_WAIT_SECONDS)
                    continue
            raise


def process_pdf(client: genai.Client, pdf_path: Path,
                processed_log: dict, failed_log: dict,
                output_csv: str = OUTPUT_CSV, dry_logs: bool = False,
                existing_filenames: set = None, run_failures: list = None) -> bool:
    filename = pdf_path.name
    print(f"  Processing: {filename}")
    try:
        data = call_api_with_retry(client, str(pdf_path), filename)

        row = {"filename": filename}
        for col in CSV_COLUMNS[1:]:
            row[col] = data.get(col, "")
        row["date_added"] = date.today().isoformat()
        apply_author_rule(row)

        # Guard against duplicate rows: if a previous run crashed between
        # writing the CSV row and saving the log, the file would otherwise
        # be reprocessed and appended again.
        if existing_filenames is not None and filename in existing_filenames:
            print(f"  ⚠ Already present in CSV — skipping row write, updating log only: {filename}")
        else:
            append_csv_row(output_csv, row)
            if existing_filenames is not None:
                existing_filenames.add(filename)

        if not dry_logs:
            processed_log[filename] = True
            save_json_log(LOG_FILE, processed_log)
        print(f"  OK: {filename}")
        return True

    except Exception as e:
        error_msg = str(e)
        if error_msg.startswith("NOT_AN_ARTICLE"):
            print(f"  SKIPPED (not an article): {filename}")
            if not dry_logs:
                processed_log[filename] = "skipped"
                save_json_log(LOG_FILE, processed_log)
        else:
            print(f"  FAILED: {filename} — {error_msg}")
            if not dry_logs:
                failed_log[filename] = error_msg
                save_json_log(FAILED_LOG, failed_log)
            if run_failures is not None:
                run_failures.append({"filename": filename, "reason": error_msg})
        return False


def main() -> None:
    pdf_folder = Path(PDF_FOLDER)
    if not pdf_folder.exists():
        raise FileNotFoundError(f"PDF folder not found: {PDF_FOLDER}")

    all_pdfs = sorted(pdf_folder.glob("*.pdf"))
    print(f"Found {len(all_pdfs)} PDF(s) in {PDF_FOLDER}")

    client = genai.Client()  # reads GEMINI_API_KEY from environment

    if TEST_MODE:
        print(f"\n⚠ TEST MODE — processing only {TEST_LIMIT} articles → {TEST_CSV}")
        candidates = [p for p in all_pdfs if not p.name.startswith("0_")][:TEST_LIMIT]
        output_csv = TEST_CSV
        ensure_csv_header(output_csv)
        ensure_csv_columns(output_csv)
        ok_count = 0
        for pdf_path in candidates:
            if process_pdf(client, pdf_path, {}, {}, output_csv=output_csv, dry_logs=True):
                ok_count += 1
        print(f"\n── Test report ──")
        print(f"  Processed: {ok_count}/{len(candidates)}")
        print(f"  Output:    {output_csv}")
        print(f"\nInspect {TEST_CSV}, then set TEST_MODE = False and rerun for the full batch.")
        return

    processed_log: dict = load_json_log(LOG_FILE)
    failed_log: dict = load_json_log(FAILED_LOG)

    to_process = [p for p in all_pdfs if p.name not in processed_log]
    skipped = len(all_pdfs) - len(to_process)
    print(f"Skipping {skipped} already processed. Will process {len(to_process)} file(s).")

    ensure_csv_header(OUTPUT_CSV)
    ensure_csv_columns(OUTPUT_CSV)
    existing_filenames = load_csv_filenames(OUTPUT_CSV)

    success_count = 0
    fail_count = 0
    run_failures = []

    for batch_start in range(0, len(to_process), BATCH_SIZE):
        batch = to_process[batch_start: batch_start + BATCH_SIZE]
        batch_num = batch_start // BATCH_SIZE + 1
        total_batches = (len(to_process) + BATCH_SIZE - 1) // BATCH_SIZE
        print(f"\n── Batch {batch_num}/{total_batches} ({len(batch)} file(s)) ──")

        for pdf_path in batch:
            ok = process_pdf(client, pdf_path, processed_log, failed_log,
                             existing_filenames=existing_filenames, run_failures=run_failures)
            if ok:
                success_count += 1
            else:
                fail_count += 1

        if batch_start + BATCH_SIZE < len(to_process):
            print(f"\nBatch complete. Pausing {BATCH_PAUSE_SECONDS}s before next batch…")
            time.sleep(BATCH_PAUSE_SECONDS)

    print("\n── Final report ──")
    print(f"  Total PDFs found:          {len(all_pdfs)}")
    print(f"  Successfully processed:    {success_count}")
    print(f"  Skipped (already in log):  {skipped}")
    print(f"  Failed this run:           {fail_count}")

    print("REPORT_JSON:" + json.dumps({
        "step": "process_articles",
        "total": len(all_pdfs),
        "success": success_count,
        "skipped": skipped,
        "failed": fail_count,
        "failures": run_failures,
    }))


if __name__ == "__main__":
    main()

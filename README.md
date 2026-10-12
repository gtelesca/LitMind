<p align="center">
  <img src="app-src/assets/icon.svg.png" width="120" alt="LitMind icon">
</p>

<h1 align="center">LitMind</h1>
<p align="center"><em>AI-powered research library</em></p>

---

LitMind is a desktop app for researchers who manage a personal library of scientific
articles. It reads your PDFs, uses Gemini to extract metadata and deep summaries for
each one, and gives you a searchable database, a chat assistant over your full-text
library, co-author/citation/keyword network views, and an analytics dashboard — all
running locally, offline-capable once your library is indexed.

## Screenshots

|                              |                                |
| ---------------------------- | ------------------------------ |
| ![Library](assets/screenshots/library.png) | ![Network](assets/screenshots/network.png) |
| ![Analytics](assets/screenshots/analytics.png) | ![Assistant](assets/screenshots/assistant.png) |

## Requirements

- macOS (Apple Silicon or Intel)
- A Gemini API key (see below) — only needed if you want to *update* the library or use the Assistant chat. Browsing an already-built library needs no API key.
- Python 3 — only needed for the **Update Library** feature (see below). Browsing, search, the Assistant, Network and Analytics views work without it.

## Getting a Gemini API key

1. Go to [Google AI Studio](https://aistudio.google.com/apikey) and sign in with a Google account.
2. Click **Create API key** (create a new Google Cloud project if it asks — the default option is fine).
3. Copy the key (starts with `AIza...`) and paste it into LitMind's Update panel the first time you run an update, or into the Assistant. It's saved after that — you won't need to paste it again.

**About cost:** the API is pay-as-you-go, billed by usage, not a flat subscription. There's a free tier, but it's rate-limited and easy to hit if you're processing many articles at once. For reference, processing a personal library of ~1,700 articles (metadata + summaries for each, plus ongoing Assistant chat use) cost around **€17 over 90 days** of fairly intensive use. Light, occasional use (browsing + a few Assistant questions, no bulk updates) costs a lot less. Check current pricing at [ai.google.dev/pricing](https://ai.google.dev/pricing) and keep an eye on usage in the [Google AI Studio](https://aistudio.google.com/) dashboard if you're cost-conscious.

## What's new

### v1.1.3

- **Show or hide table columns** with a right-click on any column header, including an optional **Published** date column (year-month, from CrossRef).
- **Automatic DOI recovery:** articles without a DOI are looked up on CrossRef by title and author; uncertain matches are saved for you to review.
- **Long author lists:** articles with more than 20 authors show as "First author et al. (N authors)", but every author is still found by the author search and counted in the charts and the network.
- **Libraries** can be shown as a table as well as cards, and have a new 📝 action to generate a full literature review across every article in them (see [Libraries](#libraries) below).
- **ⓘ explanations** on every Analytics chart and on the Network controls.
- Fixes: malformed AI replies are retried, the "Type" column wraps, and a few reporting details. See the [changelog](CHANGELOG.md).

### v1.1

- **Libraries** — a new tab for organizing your collection: quick tags (My publications, Read, Favorite) plus custom collections you build around a topic.
- Icons for every tag are always visible right in the Review table, and update live as you toggle them.
- **Download references (.txt)** — export the APA reference list of whatever's currently filtered (a library, a search, or any combination) as a plain-text file, right from the Review toolbar.
- The Review toolbar is now laid out in a consistent 3-row grid, with a bigger search bar and uniform-height buttons.
- Fixed a bug where creating a custom library could silently fail to do anything.
- Fixed the Assistant's Deep search mode timing out on large full-text contexts (60s → 180s).

|                              |                                |
| ---------------------------- | ------------------------------ |
| ![Libraries tab](assets/screenshots/libraries.png) | ![Labels in the Review table](assets/screenshots/libraries-table.png) |

## Installing

1. Download `LitMind-<version>-arm64.dmg` (Apple Silicon Macs) or `LitMind-<version>.dmg` (Intel Macs) from the [Releases](../../releases) page.
2. Open the DMG and drag **LitMind** into **Applications**.
3. LitMind isn't notarized by Apple, so the first time you open it macOS will refuse with an "unidentified developer" warning. To get past it just once:
   **Right-click (or Control-click) LitMind → Open → Open.**
   After that, it opens normally with a regular double-click.
4. On first launch, LitMind asks you to pick a folder — this is where your library lives (PDFs at the top level, plus a `Literature_database` subfolder LitMind manages for you). Pick an empty folder to start fresh, or point it at an existing LitMind library folder to pick up where you left off. A Dropbox/iCloud folder works well if you want the library to follow you across machines.

An **Uninstall LitMind.command** script is copied next to the app on first launch — double-click it any time to remove the app and its saved settings. It will never delete your library data without asking you explicitly first.

## The Update feature and Python

Browsing, searching, the Assistant, Network and Analytics views all work out of the box, no setup needed. Only the **Update Library** button (which processes new PDFs, checks duplicates, fetches citation counts, and builds the full-text search index) needs Python 3.

If you already have Python 3 installed (macOS ships with one), you don't need to do anything: the first time you click **Update Library**, LitMind checks for the required packages (`google-genai`, `pypdf`) and installs them automatically if missing — you'll see it happen in the log, no terminal needed.

The only thing LitMind can't do for you is install Python itself. If it's genuinely missing, LitMind tells you so and points to [python.org/downloads](https://www.python.org/downloads/) (or `brew install python3`) — install it, then click Update again.

To set it up manually instead (e.g. ahead of time, or to troubleshoot), you can still run `./setup.sh` from a terminal inside your library folder's `Literature_database` subfolder.

## Tour

### Library (Review)
Search and filter your collection by title, author, keyword, year, journal, or article type. Click any row to open its detail card:

![Article detail](assets/screenshots/article-detail.png)

- The AI-generated abstract, plus four expandable sections with a deeper academic summary: **theoretical frameworks**, **objectives & hypotheses**, **methodology & findings**, **discussion & limitations**.
- The full **APA reference**, ready to copy.
- A **DOI** link that opens the publisher's page.
- An **Open PDF** button that opens the source file directly inside LitMind, no need to go hunting for it in Finder.

Right-click any column header to show or hide columns (for example the optional **Published** date, or **Added** — when the article entered your library). Articles with more than 20 authors appear as "First author et al. (N authors)"; the full list is still used when you search by author, and in the charts and the network.

### Libraries
Group articles into your own collections, plus three quick tags (**My publications**, **Read**, **Favorite**) you can toggle right from the Review table. Show the libraries as cards or as a table.

Click the 📝 icon on any library to have the Assistant write a literature review synthesizing every article in it — not a paper-by-paper summary, but a thematically organized review with inline citations, in the same chat you'd use to ask questions. Works up to 15 articles; a larger library will ask you to pick a smaller or more focused one instead.

### Assistant
Ask questions about your literature in plain language. The assistant answers with citations back to the source articles, and works in two modes:

**Standard mode** answers from titles, keywords and abstracts — fast, good for broad questions:

![Assistant standard mode](assets/screenshots/assistant-light.png)

**Deep search** loads the full text of every relevant paper before answering — slower, but pulls in specific findings, numbers and quotes you won't get from an abstract alone:

![Assistant deep search mode](assets/screenshots/assistant-deep.png)

**Save chat** exports the whole conversation as a `.txt` file, with a References section listing the full APA citation of every article that came up — handy for pulling a reading list straight out of a chat:

```
LitMind — Assistant chat transcript
7/14/2026, 5:05:10 PM

You:
explain the relationship between moral foundations and political ideology

Assistant:
The relationship between moral foundations and political ideology is a key area
of research, particularly within Moral Foundations Theory (MFT)...
[... rest of the answer ...]

References

Atari, M., Haidt, J., Graham, J., Koleva, S., Stevens, S. T., & Dehghani, M. (2023).
Morality beyond the WEIRD: How the nomological network of morality varies across
cultures. Journal of Personality and Social Psychology, 125(5), 1157–1188.
https://doi.org/10.1037/pspp0000470

Boss, H. (2022). Gen-Z and millennial perceptions of social justice messages from
churches: Identifying effective messaging frames using Moral Foundations Theory
(Departmental Honors Thesis, Texas Christian University).

[... one entry per cited article ...]
```

### Network
Visualizes your library as a graph — co-authorship, citation links, or shared keywords — so you can spot clusters and connections that aren't obvious from a table. Click the ⓘ next to the modes and controls for a short explanation of what they show.

### Analytics
An 8-section dashboard (publication trends over time, top journals, article types, keyword frequency, and more) built with Chart.js. Click the ⓘ next to each chart for what it shows and how it is computed.

### Update Library
Runs a 4-step pipeline: process new PDFs with Gemini → check for duplicates (DOI/title matching; LitMind lists them and lets you continue or abort, it does not merge anything) → fetch citation counts and publication dates from CrossRef, looking up a missing DOI by title and author → rebuild the full-text search index. Choose **Fast** (only new articles) or **Full** (refresh citation counts for everything). You can cancel mid-run, and a summary report tells you what succeeded, what failed, and why.

## How article summaries are generated

The first pipeline step (`Literature_database/process_articles.py`) sends each PDF, unmodified, straight to Gemini 2.5 Flash along with this system prompt:

```
You are a scientific article analyzer. For each article provided, extract a structured summary and return it as a JSON object with exactly these keys:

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
- Do not use emojis
```

This prompt is tuned for hypothesis-driven empirical studies — the kind typical of social psychology and, more broadly, quantitative social science. If your field doesn't fit that mold (e.g. the four fixed sections `theoretical_frameworks`, `objectives_hypotheses`, `methodology_findings`, `discussion_limitations` don't map well onto your papers), you're free to edit it: `process_articles.py` is a plain, editable Python script living inside your library's `Literature_database` folder, not something baked into the app. Open it in any text editor, change the prompt text to fit your discipline, save, and the next **Update Library** run will use your version.

## About citation counts

The "Cited by" numbers come from [CrossRef](https://www.crossref.org/), not Google Scholar, so they are usually **lower** than what you'd see on Scholar. For example, a classic 1959 study can show around 700 citations on CrossRef and around 2,500 on Google Scholar.

The two count different things. CrossRef only counts citations between works that are registered with a DOI and whose publishers deposited their reference lists. That makes it a narrower but cleaner signal: formally tracked citations between published, DOI-registered work. Google Scholar crawls the open web, so it also picks up books, theses, conference papers and other grey literature. Neither number is wrong; they are different definitions of "citation".

LitMind uses CrossRef because it has a free, open API. Google Scholar has no public API, so using it would mean unofficial scraping or a paid service. Older papers may also show no reference list at all, because their publishers never deposited one.

## Notes on syncing across machines

If your library folder lives in Dropbox/iCloud, LitMind on a second machine will pick up the same data once sync completes. Only run **Update Library** from one machine at a time — since the database file is rewritten in full on each update, running updates from two machines close together (before sync catches up) can create conflicted copies.

## Support

Questions, bugs, feature requests? Email [telesca.giovanni@gmail.com](mailto:telesca.giovanni@gmail.com).

If you find LitMind useful, a coffee is always appreciated: [buymeacoffee.com/telescagioe](https://buymeacoffee.com/telescagioe) ☕

## Credits

Built by Giovanni Telesca. Uses [Google Gemini](https://ai.google.dev/) for article analysis and chat, [CrossRef](https://www.crossref.org/) for citation data, [vis-network](https://visjs.github.io/vis-network/) and [Chart.js](https://www.chartjs.org/) for visualizations.

## License

[MIT](LICENSE)

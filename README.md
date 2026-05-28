# OCR Expiry Monitor

OCR a PDF or image, extract **issue date** and **expiry date**, get a Discord notification, and watch everything from a small web dashboard.

Runs in Docker with two pieces:

- **OCR** is powered by **[Typhoon OCR](https://opentyphoon.ai)** — a Thai-native OCR model accessed via API (cloud, requires API key).
- **Date extraction, categorization, and auto-renaming** are powered by a **local LLM** running in an [Ollama](https://ollama.com) sidecar container. Categories are *not* drawn from a preset list — the model picks whatever short noun phrase best describes each document. Default model is `qwen2.5:3b` (~1.9 GB, multilingual including Thai).

## Quick start

```bash
cp .env.example .env
# edit .env: paste your TYPHOON_API_KEY and DISCORD_WEBHOOK_URL

docker compose up --build
```

Then open <http://localhost:8000>.

## How files get in

Three ways, pick whichever you like — all three are always on:

| Method        | How                                                    |
| ------------- | ------------------------------------------------------ |
| Web dashboard | Drag & drop on <http://localhost:8000>                 |
| Watched folder| Drop files into `./inbox/` — auto-processed, then moved to `./processed/` |
| REST API      | `curl -F file=@doc.pdf http://localhost:8000/api/scan` |

Supported: `.pdf .png .jpg .jpeg .tif .tiff .bmp .webp`

## What you get

Every scan produces:

- **Category** — chosen freely by the LLM as a short noun phrase. Could be `Passport`, `Driver License`, `Health Insurance Policy`, `Vehicle Registration`, `ใบขับขี่`, `บัตรประชาชน`, or anything else that fits — there is no fixed list.
- **Issue date** and **expiry date** parsed by the LLM (with regex fallback if the LLM is unavailable). Buddhist Era years are auto-converted to Gregorian.
- **Auto-renamed file** — the original is renamed to `{Category}_{ExpiryYYYYMMDD}_{originalstem}.{ext}` (e.g. `Passport_20300511_john-smith.pdf` or `บัตรประชาชน_20300511_scan.pdf`) and moved into `./processed/`. If no expiry date is found, the issue date is used (prefixed `iss`); if neither, `NODATE`. Unicode (including Thai) is preserved in the slug.
- A **status**: `valid`, `expiring_soon` (≤ `EXPIRY_WARNING_DAYS` away), `expired`, `unknown` (no date found), or `error` (OCR failed).
- A **Discord embed** with all of the above, color-coded.
- A row in the dashboard, sorted newest-first.

## Configuration (`.env`)

| Variable                     | Default        | Purpose                                            |
| ---------------------------- | -------------- | -------------------------------------------------- |
| `TYPHOON_API_KEY`            | —              | **Required.** Get one at <https://opentyphoon.ai>. |
| `DISCORD_WEBHOOK_URL`        | —              | Required for notifications; leave blank to disable |
| `EXPIRY_WARNING_DAYS`        | `30`           | How early to flag `expiring_soon`                  |
| `TYPHOON_MODEL`              | `typhoon-ocr`  | Override if Typhoon ships a new model              |
| `TYPHOON_TASK_TYPE`          | `default`      | `default` returns plain text; `structure` returns layout-aware JSON |
| `TYPHOON_MAX_TOKENS`         | `16384`        | Cap per-page output                                |
| `TYPHOON_TEMPERATURE`        | `0.1`          | Low values keep extraction deterministic           |
| `TYPHOON_TOP_P`              | `0.6`          |                                                    |
| `TYPHOON_REPETITION_PENALTY` | `1.2`          |                                                    |
| `TYPHOON_PAGES`              | (all pages)    | JSON list to restrict OCR to specific PDF pages, e.g. `[1]` |
| `OLLAMA_MODEL`               | `qwen2.5:3b`   | Any model available to Ollama. Larger = slower + smarter (e.g. `qwen2.5:7b`, `llama3.2:3b`) |
| `OLLAMA_TIMEOUT_SEC`         | `180`          | Per-call timeout for the LLM                       |
| `OLLAMA_MAX_TEXT_CHARS`      | `8000`         | Trim very long OCR text before sending to the LLM  |

**Thai is handled natively** — Typhoon OCR returns proper Thai text, and `qwen2.5` is multilingual. As a safety net, if the LLM is unreachable the regex date extractor still normalizes Thai numerals (`๐–๙`), Thai month names (full + abbreviations like `ม.ค.`), and the `พ.ศ.` Buddhist Era marker.

## How analysis works

For each scan, the OCR text is sent to the local LLM with a strict JSON-mode system prompt asking for `{category, issue_date, expiry_date}`. Categories are free-form short noun phrases — the model decides. Dates come back as ISO `YYYY-MM-DD`; the prompt explicitly instructs BE → Gregorian conversion (subtract 543) and the `_parse_iso` validator throws away anything that isn't a real date.

If the LLM call fails (network, model still pulling, malformed JSON), the pipeline falls back to the label-based regex date extractor in `app/dates.py` and records the document with `category="Unknown"` plus an `error` note. Nothing is lost.

The raw OCR text is stored in the DB (`raw_text` column) so you can re-run analysis or audit decisions later.

### Swapping the LLM

Set `OLLAMA_MODEL` in `.env` to any Ollama-compatible model. After changing, pull it:

```bash
docker compose exec ollama ollama pull qwen2.5:7b
```

Smaller is faster on CPU; larger is more accurate. On the first `docker compose up`, the `ollama_init` service pulls the default model once into the named `ollama_data` volume — subsequent starts are instant.

## Project layout

```
app/
  main.py        FastAPI app + endpoints
  pipeline.py    OCR -> LLM analyze -> rename/move -> persist -> notify
  ocr.py         Typhoon OCR API client (PDF + image)
  llm.py         Local LLM (Ollama) — category + date extraction
  dates.py       Regex-based date extraction (fallback when LLM is down)
  categorizer.py Unicode-safe slug helper for filenames
  notifier.py    Discord webhook
  watcher.py     Background folder watcher
  db.py          SQLite
  config.py      Env vars
  static/index.html   Dashboard
inbox/           Drop files here
processed/       Renamed files end up here after scanning
data/            SQLite DB lives here
```

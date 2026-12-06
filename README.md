# ReceiptForge

**A fully open-source, self-hosted alternative to Dext.** Upload receipts and invoices, extract the accounting data locally, review it, search the archive, and export to QuickBooks, Xero or CSV. No proprietary APIs, no telemetry, no paywalled features.

[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-0f766e.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab.svg)
![React 19](https://img.shields.io/badge/react-19-149eca.svg)
![Docker](https://img.shields.io/badge/deploy-docker%20compose-2496ed.svg)

---

## Why ReceiptForge

Most receipt tools are cloud services that ask you to upload financial records to someone else's servers and then charge per seat. ReceiptForge is the opposite:

- **Runs on your hardware.** Documents, extracted text and the database stay on your server.
- **Local extraction.** PyMuPDF, Tesseract, PaddleOCR, Docling and optional Ollama — all local.
- **No proprietary services.** No cloud OCR, no LLM API keys, no telemetry.
- **Real portability.** PostgreSQL + files on disk, plus CSV/QuickBooks/Xero exports.
- **Free software.** AGPL-3.0-or-later. Audit it, modify it, self-host it.

## Screenshots

| Dashboard | Review & correct |
| --- | --- |
| ![Dashboard](docs/screenshots/dashboard.png) | ![Review](docs/screenshots/review.png) |

| Documents | Mobile |
| --- | --- |
| ![Documents](docs/screenshots/documents.png) | ![Mobile](docs/screenshots/mobile-dashboard.png) |

## Features

- PDF, PNG, JPEG, TIFF and WebP uploads with magic-byte validation and size limits.
- Local text extraction with a layered pipeline:
  - digital PDF text layer via PyMuPDF,
  - Tesseract CLI as the always-available OCR fallback,
  - PaddleOCR when installed,
  - Docling for layout/table-aware PDF extraction when installed,
  - optional Ollama for structured field extraction.
- Automatic vendor, date, currency, subtotal, tax, total, invoice number, category and line-item extraction.
- Manual review with editable fields, editable line items and a confidence/extraction detail panel.
- Full-text archive search across vendor, invoice number, notes, filenames, categories and raw OCR text.
- Filters by review status and document date, with pagination.
- CSV, QuickBooks CSV and Xero bills CSV exports, with spreadsheet formula-injection protection.
- Modern React UI, responsive down to phones, no external fonts or assets.
- First-run owner setup, scrypt password hashing, opaque HttpOnly session cookies, login throttling and Origin checks.
- Single-command Docker Compose deployment with PostgreSQL, a non-root API container and an nginx-served SPA.

## Quick start

```bash
git clone https://github.com/chandanritvik/receiptforge.git
cd receiptforge
cp .env.example .env        # change POSTGRES_PASSWORD before exposing it
docker compose up -d --build
```

Open **http://localhost:8080** and create the first owner account.

That is the whole deployment. The default image includes Tesseract OCR, so scanned receipts work out of the box.

### Optional: PaddleOCR + Docling

PaddleOCR and Docling are large dependencies. The default image keeps the install lean; enabling them is one build flag:

```bash
INSTALL_AI=1 docker compose up -d --build
```

PaddleOCR is preferred automatically when available. Docling's `auto` mode uses layout-aware extraction for PDFs with little or no native text; set `DOCLING_MODE=always` to use it for every PDF (slower, but better on complex tables).

> PaddleOCR and Docling download their model weights on first use. They run entirely on your machine after that. On a fully air-gapped host, pre-download the models into the image/volume before disconnecting.

### Optional: local LLM with Ollama

```bash
docker compose --profile ollama up -d
docker compose exec ollama ollama pull llama3.2
# set OLLAMA_ENABLED=true in .env, then:
docker compose up -d api
```

Ollama is used only to improve structured extraction. If it is unreachable, ReceiptForge silently falls back to deterministic heuristics. Set `OLLAMA_MODEL` to any model you have pulled.

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│  Browser — React 19 + TypeScript SPA                              │
│  Dashboard · Upload · Review · Search · Exports · Settings        │
└───────────────────────────────┬──────────────────────────────────┘
                                │ same-origin /api
┌───────────────────────────────▼──────────────────────────────────┐
│  nginx — static files, CSP/security headers, reverse proxy        │
└───────────────────────────────┬──────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────┐
│  FastAPI (single worker, background extraction)                   │
│  auth · documents · search · exports · system                     │
│                                                                  │
│  Extractor: PyMuPDF → Docling (optional) → PaddleOCR/Tesseract    │
│  Structuring: heuristics → Ollama (optional)                      │
└───────────────┬───────────────────────────────┬──────────────────┘
                │                               │
        ┌───────▼────────┐              ┌───────▼────────┐
        │ PostgreSQL 16  │              │ /data volume   │
        │ metadata/index │              │ originals      │
        └────────────────┘              └────────────────┘
```

The API creates its schema on startup, so a fresh deployment needs no manual migration step. Background extraction runs in-process; the Compose configuration intentionally uses one API worker. If you scale API replicas, move extraction to a real queue first.

## How extraction works

1. **Store safely.** The upload is identified by magic bytes (not the client MIME type), assigned a random filename and written with a hard size cap.
2. **Read text.**
   - PDFs with a text layer are read with PyMuPDF.
   - If Docling is enabled and available, layout/table Markdown can replace or augment the text layer.
   - Scanned PDFs are rendered to images and OCR'd; image uploads are OCR'd directly.
   - Tesseract is the default engine; PaddleOCR is used first when installed.
3. **Structure fields.**
   - Deterministic heuristics detect vendor, date, currency, subtotal, tax, total, invoice number, category and line items.
   - Date order can be `auto`, `mdy` or `dmy` via `DATE_ORDER`.
   - If Ollama is enabled, a local model refines the structured output; values are validated before storage.
4. **Review.** Every document lands in `needs_review`. The UI shows confidence, fields found, engines used and any warnings. Correct anything, then mark it reviewed.
5. **Export.** Generate generic CSV, QuickBooks CSV or Xero bills CSV for a date range.

Extraction failures are surfaced on the document with a retry button. A document with unreadable text is still kept and can be filled in manually.

## Configuration

Copy `.env.example` to `.env`. Compose reads these values.

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `8080` | Host port for the web UI |
| `POSTGRES_DB` / `POSTGRES_USER` | `receiptforge` | Database name/user |
| `POSTGRES_PASSWORD` | `receiptforge` | **Change this** for any shared deployment |
| `MAX_UPLOAD_MB` | `20` | API and nginx upload limit |
| `COOKIE_SECURE` | `false` | Set `true` when served over HTTPS |
| `INSTALL_AI` | `0` | Build PaddleOCR + Docling into the API image |
| `OCR_ENGINE` | `auto` | `auto`, `paddle`, `tesseract` or `none` |
| `DOCLING_MODE` | `auto` | `auto`, `always` or `never` |
| `DATE_ORDER` | `auto` | `auto`, `mdy` or `dmy` |
| `DEFAULT_CURRENCY` | `USD` | Fallback when no currency marker is found |
| `OLLAMA_ENABLED` | `false` | Enable local LLM refinement |
| `OLLAMA_BASE_URL` | `http://ollama:11434` | Ollama endpoint |
| `OLLAMA_MODEL` | `llama3.2` | Model name |
| `OLLAMA_TIMEOUT_SECONDS` | `120` | LLM request timeout |

API-only settings (`api/app/config.py`) include `SESSION_DAYS` (default 7), `LOGIN_MAX_FAILURES` (10) and `LOGIN_WINDOW_SECONDS` (900).

## Exports

| Format | Shape | Notes |
| --- | --- | --- |
| **Generic CSV** | One row per line item | All fields, notes, status, repeated document totals |
| **QuickBooks CSV** | One row per document: Date, Payee, Description, Amount, Tax, Currency, Invoice No., Category | Maps onto the QuickBooks Online expense/bill import wizard; line descriptions are joined so one receipt stays one transaction |
| **Xero bills CSV** | One row per line item: ContactName, InvoiceNumber, InvoiceDate, DueDate, Description, Quantity, UnitAmount, AccountCode, TaxType, TaxAmount, Currency | AccountCode and TaxType are blank for mapping; document tax is allocated across lines so the bill total is not doubled |

- Documents with `failed` status are excluded unless explicitly filtered.
- Amounts are exported in each document's recorded currency. ReceiptForge does **not** perform FX conversion.
- Text values that begin with `=`, `+`, `-` or `@` are prefixed with an apostrophe to prevent spreadsheet formula injection.

## Security and privacy

- Passwords: salted **scrypt** (`N=2^15`, `r=8`, `p=1`), constant-time verification.
- Sessions: 256-bit opaque tokens; only SHA-256 hashes are stored. Cookies are `HttpOnly`, `SameSite=Lax`, and `Secure` when configured.
- Login throttling: per-IP/email failure window, in-process.
- CSRF defence: `SameSite=Lax` plus explicit Origin validation for unsafe methods.
- Uploads: magic-byte type detection, random storage names, path-traversal guards, size caps.
- File serving: private, `no-store`, `X-Content-Type-Options: nosniff`; previews are same-origin only.
- CSV: formula-injection protection.
- No analytics, telemetry, external fonts, CDNs or proprietary API calls.
- Docker: API container drops to an unprivileged user, `no-new-privileges` is set, Postgres is not published.
- CSP and security headers are set by nginx for the SPA.

**Internet-facing checklist:** use HTTPS, set `COOKIE_SECURE=true`, replace the default Postgres password, keep the database private, back up the `receipt_data` and `postgres_data` volumes, and patch images regularly. See [SECURITY.md](SECURITY.md).

## Development

### Backend

```bash
cd api
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn app.main:app --reload --port 8000
```

Without PostgreSQL the API defaults to SQLite at `api/data/receiptforge.db`. Tables are created on startup. API docs: http://localhost:8000/api/docs

Run tests:

```bash
cd api
pytest
```

### Frontend

```bash
cd web
npm ci
npm run dev
```

Vite serves http://localhost:5173 and proxies `/api` to `http://localhost:8000`. For a production build:

```bash
npm run build
```

### Docker build without Compose

```bash
# Repository root is the build context for both images.
docker build -f docker/api.Dockerfile -t receiptforge-api .
docker build -f docker/web.Dockerfile -t receiptforge-web .
```

## Project layout

```
api/
  app/
    routers/        auth, documents, exports, system
    services/       parser, OCR, Docling, Ollama, pipeline, storage, exporters
    models.py       SQLAlchemy models
    security.py     scrypt, sessions, throttling, Origin checks
    main.py         FastAPI app, middleware, schema bootstrap
  tests/            auth, documents, parser/storage, exports
web/
  src/
    components/     shell, upload, toasts, icons
    pages/          dashboard, documents, review, upload, exports, settings, auth
    api.ts          fetch/XHR client and export downloads
    styles.css      design system, responsive layout
docker/             API/web images, nginx template, entrypoint
compose.yaml        PostgreSQL + API + web + optional Ollama
```

## Current limitations / roadmap

See [docs/PROGRESS.md](docs/PROGRESS.md) for a detailed progress log, verification evidence and the remaining backlog.

This is a working MVP, deliberately small and auditable. Sensible next steps:

- User management and per-user workspaces (currently a single shared archive with one owner account after first-run setup).
- Alembic migrations for long-lived deployments (startup `create_all` is fine for MVP).
- Durable job queue for multi-replica extraction.
- Duplicate detection, approvals and audit log.
- Additional accounting formats and configurable account/tax mappings.
- PaddleOCR/Docling pre-baked model images for fully offline installs.
- Currency conversion is intentionally out of scope.

## License

ReceiptForge is licensed under the **GNU Affero General Public License v3.0 or later**. See [LICENSE](LICENSE). If you run a modified version as a network service, the AGPL requires you to offer its corresponding source.

Third-party components and their licenses are listed in [ATTRIBUTION.md](ATTRIBUTION.md). Notably, PyMuPDF is AGPL-licensed, which is compatible with this project's license.

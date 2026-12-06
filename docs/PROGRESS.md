# ReceiptForge — Project Status

**Version:** 0.1.0 (working MVP)  
**Last updated:** 2026-12-07  
**License:** AGPL-3.0-or-later

This document records what is implemented, how it was verified, and what is deliberately left for the next iteration.

## Progress

### Backend (FastAPI + PostgreSQL)

- [x] First-run owner setup and login with salted scrypt password hashing.
- [x] Opaque session tokens stored as SHA-256 hashes; HttpOnly + SameSite cookies.
- [x] Login throttling and Origin checks on unsafe methods.
- [x] PDF/PNG/JPEG/TIFF/WebP upload with magic-byte validation, random storage names and size limits.
- [x] Local extraction pipeline:
  - [x] PyMuPDF native PDF text layer and page rendering.
  - [x] Tesseract OCR fallback (installed in the default Docker image).
  - [x] PaddleOCR adapter (optional `INSTALL_AI=1` build).
  - [x] Docling adapter for layout/table-aware extraction (optional `INSTALL_AI=1` build).
  - [x] Ollama structured-field refinement (optional Compose profile).
- [x] Heuristic extraction of vendor, date, currency, subtotal, tax, total, invoice number, category and line items.
- [x] Document statuses: queued, processing, needs_review, reviewed, failed; retry endpoint.
- [x] Manual review API with editable fields and line items.
- [x] Full-text search across vendor, invoice number, notes, filename, category and raw OCR text.
- [x] Status/date filters, pagination, dashboard statistics and vendor totals.
- [x] CSV, QuickBooks CSV and Xero bills CSV exports.
- [x] CSV formula-injection protection; proportional tax allocation for Xero lines.
- [x] Health endpoint and system capability reporting.
- [x] Startup schema bootstrap via SQLAlchemy `create_all`.

### Frontend (React 19 + TypeScript + Vite)

- [x] First-run setup and login screens.
- [x] Responsive app shell with dashboard, documents, upload, exports and settings.
- [x] Drag-and-drop multiple uploads with progress and per-file errors.
- [x] Searchable/filterable document archive.
- [x] Review screen with original PDF/image preview, editable fields, line items, confidence and extraction diagnostics.
- [x] Mark-reviewed workflow, re-extract and delete actions, download original.
- [x] Export screen with date presets, status filter and blob downloads.
- [x] Settings with engine capabilities, storage/document counts, password change and session revocation.
- [x] Hand-written CSS design system; no external fonts, icons or CDNs.

### Deployment and project hygiene

- [x] Single-command Docker Compose: PostgreSQL + non-root API + nginx web + optional Ollama profile.
- [x] Named volumes for database, uploads and Ollama models.
- [x] nginx CSP/security headers, gzip, upload limit template and SPA fallback.
- [x] Environment template (`.env.example`) and Docker build args (`INSTALL_AI`).
- [x] AGPL-3.0 license, README, security policy, contribution guide, attribution and changelog.
- [x] GitHub Actions CI for backend tests, frontend build and both Docker images.
- [x] UI screenshots in `docs/screenshots/`.

### Verification performed

- [x] **30 backend tests pass** (`pytest`) covering auth, uploads, extraction, review edits, search/stats, parser/storage, exports and security checks.
- [x] **Frontend production build passes** (`tsc --noEmit && vite build`).
- [x] **Docker images build successfully** (`docker compose build`).
- [x] **Full Docker stack starts healthy** (Postgres, API, nginx) and PDF extraction through nginx + PostgreSQL was validated.
- [x] **Tesseract image OCR validated** in local development (scanned receipt → vendor/date/total/line items).
- [x] API container runs as UID 10001 (`appuser`), not root.
- [x] Manual UI walkthrough performed with Playwright at desktop and mobile widths.

## Remaining / next iteration

### High priority

- [ ] **PaddleOCR + Docling end-to-end validation** with `INSTALL_AI=1` on the target Docker platform. Adapters are implemented but the default image intentionally excludes these heavy dependencies.
- [ ] **Migrations.** Replace startup `create_all` with Alembic before long-lived/production use.
- [ ] **Durable extraction queue.** Background tasks are in-process and require one API worker. Move to a persistent queue before scaling replicas.
- [ ] **Deployment hardening.** Enforce HTTPS, `COOKIE_SECURE=true`, strong Postgres password, backups and reverse-proxy limits.
- [ ] **Dependency patch cadence.** Add Dependabot/Renovate and review optional AI dependency licenses/model weights.

### Medium priority

- [ ] User management and per-user workspaces (currently a single trusted archive owned by the first account).
- [ ] Duplicate detection and duplicate merge.
- [ ] Audit log / per-field change history.
- [ ] Configurable accounting account codes and tax-type mapping for QuickBooks/Xero.
- [ ] More export formats and bank-statement formats.
- [ ] Frontend unit/component tests (current checks are TypeScript build + manual Playwright walkthrough).
- [ ] Upload-time virus/malware scanning hook for higher-risk deployments.
- [ ] Better line-item heuristic coverage (discounts, multi-line descriptions, deposits).
- [ ] Currency ambiguity handling (for example `$` → USD vs CAD/AUD) and optional FX normalization.
- [ ] Pre-baked PaddleOCR/Docling model images for air-gapped installs.
- [ ] Scheduled backups and restore documentation.

### Known limitations

- Single workspace and a single owner account after first-run setup.
- No email/password-reset flow; recovery requires server access.
- Extraction is heuristic and always lands in `needs_review`; manual review is expected.
- Document totals in different currencies are not normalized in dashboard/export summaries.
- The `failed`/`processing` states are best-effort; a crash during extraction can leave a document in `processing` until re-extracted.
- FastAPI `/api/docs` is exposed for operator convenience.

## Quick verification commands

```bash
# Backend
cd api
pytest

# Frontend
cd web
npm run build

# Full stack
cp .env.example .env
docker compose up -d --build
# open http://localhost:8080
```

## Repository map

```
api/        FastAPI application, extraction services, tests
web/        React + TypeScript SPA
docker/     API/web Dockerfiles, entrypoint, nginx template
docs/       Status and UI screenshots
compose.yaml
```

See the top-level [README](../README.md) for setup, configuration and feature documentation.

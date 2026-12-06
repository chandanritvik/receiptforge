# Changelog

All notable changes to ReceiptForge are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses semantic versioning.

## [0.1.0] — 2026-12-07

First working MVP.

### Added

- PDF/image upload with magic-byte validation, random storage names and configurable size limits.
- Local extraction pipeline: PyMuPDF text layer, Tesseract OCR, optional PaddleOCR, optional Docling, optional Ollama refinement.
- Heuristic extraction of vendor, date, currency, subtotal, tax, total, invoice number, category and line items.
- Manual review UI with editable fields, editable line items, confidence bar and extraction diagnostics.
- Searchable archive with full-text search, status/date filters and pagination.
- CSV, QuickBooks CSV and Xero bills CSV exports with formula-injection protection.
- First-run owner setup, scrypt password hashing, opaque sessions, login throttling and Origin checks.
- React 19 + TypeScript UI with responsive layout, dark sidebar, dashboard, upload queue and settings.
- Single-command Docker Compose deployment: PostgreSQL, non-root FastAPI container, nginx SPA, optional Ollama profile.
- Optional `INSTALL_AI=1` build for PaddleOCR + Docling.
- Backend test suite covering auth, uploads/extraction, search/stats, review edits, parser/storage and exports.
- CI workflow for backend tests and frontend production build.
- AGPL-3.0 license, security policy, contribution guide and attribution notes.

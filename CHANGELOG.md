# Changelog

## 1.0.0 — ReceiptForge fork

First release of the ReceiptForge fork, based on Receipt Wrangler.

### Added

- **Local rules extraction** (`LOCAL_RULES` processing provider): offline Tesseract OCR plus a deterministic parser for vendor, amount, date and tax. No API key, network call or model download.
- **Tax capture** on receipts: new `tax` column, API field, receipt-form input and magic-fill support.
- **Accounting exports**: QuickBooks Online expense CSV, Xero bills CSV and a generic journal CSV, available from the API (`format=QUICKBOOKS|XERO|GENERIC`) and the receipts/dashboard export menus.
- **Documentation** for local extraction, accounting export, deployment, mobile capture and architecture.
- **Compose deployment** (`compose.yaml`, `.env.example`) with SQLite and Redis.

### Changed

- Rebranded user-facing strings and the web app title to ReceiptForge.
- Export endpoints now parse `format` and `currency` query parameters.
- The desktop API client and mobile API client were regenerated from the updated OpenAPI spec.

### Upstream

Everything else is inherited from Receipt Wrangler: multi-user groups, categories, tags, splits, reports, email ingest, OIDC/SSO, API keys, MCP server and the Flutter app.

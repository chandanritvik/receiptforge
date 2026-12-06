# Architecture

ReceiptForge is the Receipt Wrangler monolith with a local-only extraction path and accounting exports added.

## Components

| Path | Stack | Role |
|---|---|---|
| `api/` | Go 1.26, Chi, GORM, Asynq | REST API, auth, OCR, extraction, exports, background jobs, MCP server |
| `desktop/` | Angular 21, NGXS, Material + Bootstrap | Web UI: upload, review, settings, exports |
| `mobile/` | Flutter | Camera capture and review |
| `docker/` | nginx + Go + Tesseract | Single production container |

## Processing providers

`ReceiptProcessingSettings.aiType` chooses how OCR text becomes a receipt:

| `aiType` | Behaviour |
|---|---|
| `OPEN_AI`, `OPEN_AI_CUSTOM`, `GEMINI` | Prompt + hosted LLM |
| `OLLAMA` | Prompt + local LLM server |
| `LOCAL_RULES` | **Deterministic parser, no prompt, no network** |

`ReceiptProcessingService.processImages` handles the shared image/PDF → OCR step. For `LOCAL_RULES` it branches before prompt construction:

```
image/PDF
   │
   ▼
OcrService (Tesseract or EasyOCR)
   │  text
   ▼
extraction.Extract(text)
   │  vendor, amount, date, tax, currency, warnings
   ▼
commands.UpsertReceiptCommand
   │
   ▼
quick scan / magic fill / email ingest fills group, paid-by, status
   │
   ▼
receipt row (+ tax column)
```

The local branch records a `CHAT_COMPLETION` system task containing the extracted JSON and any warnings, so the settings screen still shows what happened.

## Accounting exports

The existing export handlers (`/api/export`, `/api/export/{groupId}`) now parse `format`:

- `CSV` keeps the original zip (`receipts.csv` + `items.csv`).
- `QUICKBOOKS`, `XERO`, `GENERIC` call `AccountingExportService.Build`.

Permission handling is unchanged: the handler intersects the caller's grants with the receipt filter, masks hidden users/categories/tags, then renders the CSV.

## Data model changes in this fork

- `Receipt.tax` / `UpsertReceiptCommand.tax` — a decimal tax amount (default `0`). It is exposed by the API and rendered in the receipt form. Existing rows are migrated to `0`.
- `AiClientType.LOCAL_RULES` — a new processing provider value.
- `ExportFormat.QUICKBOOKS`, `XERO`, `GENERIC` — new export values.

The SQLite/PostgreSQL/MariaDB schema is migrated by GORM `AutoMigrate` on startup.

## Auth and permissions

Unchanged from upstream: JWT bearer tokens, API keys, group roles, per-group receipt permissions, paid-by visibility, category/tag grants. The new export formats use the same `GroupReceiptsRead` permission and masking as the zip export.

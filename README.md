# ReceiptForge

**Self-hosted invoice and receipt capture that replaces Dext — without per-document fees or a paid AI API.**

ReceiptForge is a fork of [Receipt Wrangler](https://github.com/Receipt-Wrangler/receipt-wrangler) focused on a simple, fully local workflow:

> Upload or photograph an invoice → vendor, amount, date and tax are extracted automatically → export to your accounting software.

Everything can run on your own hardware. The built-in **Local rules** provider uses Tesseract OCR plus a deterministic parser, so there is no API key, no cloud service, no per-receipt charge, and no model download.

---

## Why ReceiptForge?

| | Dext / hosted tools | ReceiptForge |
|---|---|---|
| Cost model | Per-document / per-user subscription | Free, self-hosted |
| Data location | Vendor cloud | Your server, your database |
| AI extraction | Paid cloud AI | Local OCR + rules by default |
| Accounting export | Built in | QuickBooks Online, Xero, generic journal CSV |
| Source code | Closed | AGPL-3.0 |

## Feature checklist

- [x] **Upload or photograph an invoice.** Drag and drop files on the desktop app, use the mobile app camera, or forward invoices to the built-in email inbox.
- [x] **Automatically extract vendor, amount, date and tax.** The `LOCAL_RULES` processing provider runs Tesseract OCR and then extracts all four fields with deterministic rules. No AI API.
- [x] **Export to accounting software.** Download QuickBooks Online expense CSV, Xero bills CSV, or a vendor-neutral journal CSV from the receipts table or the API.
- [x] **Process everything locally.** ReceiptForge never requires a paid AI provider. The optional Ollama provider exists if you want a local LLM, but it is not needed.
- [x] Multi-user groups, categories, tags, splits, reports, email ingest, mobile app, OIDC/SSO, API keys and an MCP server — inherited from the upstream project.

## Quick start (Docker)

1. Generate two long random secrets:

   ```bash
   openssl rand -hex 32   # SECRET_KEY
   openssl rand -hex 32   # ENCRYPTION_KEY
   ```

2. Create a `compose.yaml` (or use the one in this repository) and start it:

   ```yaml
   services:
     receiptforge:
       build:
         context: .
         dockerfile: docker/Dockerfile
       ports:
         - "8080:80"
       environment:
         ENV: prod
         BASE_PATH: /app/receipt-wrangler-api
         DB_ENGINE: sqlite
         DB_FILENAME: wrangler.db
         SECRET_KEY: replace-me
         ENCRYPTION_KEY: replace-me
         REDIS_HOST: redis
         REDIS_PORT: "6379"
       volumes:
         - receiptforge-data:/app/receipt-wrangler-api/data
         - receiptforge-sqlite:/app/receipt-wrangler-api/sqlite
         - receiptforge-logs:/app/receipt-wrangler-api/logs
       depends_on:
         - redis
     redis:
       image: redis:7-alpine
       volumes:
         - receiptforge-redis:/data
   volumes:
     receiptforge-data:
     receiptforge-sqlite:
     receiptforge-logs:
     receiptforge-redis:
   ```

   ```bash
   docker compose up -d --build
   ```

3. Open <http://localhost:8080> and create the first account.

4. Go to **System Settings → Receipt Processing Settings → Add** and create a provider:
   - **AI Type:** `Local rules (no AI, offline)`
   - **OCR Engine:** `Tesseract`

   Set it as the system provider (and optionally as the fallback) in **System Settings → System Settings**. That is the whole local-extraction configuration.

5. Upload a receipt from **Receipts**, or use **Quick Scan** on the dashboard. Vendor, amount, date and tax are filled in automatically.

See [docs/deployment.md](docs/deployment.md) for PostgreSQL/MariaDB, reverse-proxy, offline, and development setups.

## Local extraction

The parser lives in [`api/internal/extraction`](api/internal/extraction) and is deliberately small, testable, and dependency-free apart from `shopspring/decimal`.

It understands:

- Currency amounts in `$1,234.56`, `1.234,56`, `1 234,56`, `£1,200.00`, `₹590.00`, and ISO-code forms such as `USD 42.00`.
- Dates in ISO (`2024-03-14`), numeric (`03/14/2024`, `14/03/2024`, `02.05.2024`) and month-name (`14 March 2024`, `March 14, 2024`) forms.
- Total labels (`Grand Total`, `Total Due`, `Amount Due`, `Balance Due`, `Total`) and tax labels (`Tax`, `VAT`, `GST`, `HST`, `PST`, `QST`, `CGST`, `SGST`, `IGST`, `MwSt`, `USt`), including component taxes that must be summed.
- Refund/credit totals, which are returned as negative amounts.
- Emailed invoices, where the `From:` header is preferred as the vendor.

It intentionally does **not** guess line items or invent values. Missing fields are left empty and recorded as warnings in the processing task, so a human can fill them in.

Full details, limitations and tuning guidance: [docs/local-extraction.md](docs/local-extraction.md).

## Accounting export

From the receipts table overflow menu (or the dashboard download menu), choose:

| Option | Output | Use |
|---|---|---|
| Receipt archive (ZIP) | `receipts.csv` + `items.csv` | Backup / spreadsheet |
| QuickBooks Online (CSV) | Expense-import columns | QBO **Import expenses** |
| Xero bills (CSV) | Bills-import columns | Xero **Import bills** |
| Generic journal (CSV) | Vendor-neutral journal | Any accounting tool |

The API endpoints accept the format directly:

```bash
# All receipts in group 3, QuickBooks Online format
curl -X POST "$HOST/api/export/3?format=QUICKBOOKS&currency=USD" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"page":1,"pageSize":-1,"filter":{}}' \
  -o receiptforge-quickbooks.csv

# Selected receipts, Xero format
curl -X POST "$HOST/api/export?format=XERO&currency=CAD&receiptIds=12&receiptIds=13" \
  -H "Authorization: Bearer $TOKEN" \
  -o receiptforge-xero.csv
```

Column definitions, account/tax mapping and caveats: [docs/accounting-export.md](docs/accounting-export.md).

## Architecture

```
desktop/  Angular 21 web UI (upload, review, export)
mobile/   Flutter app (camera capture, review)
api/      Go API + background jobs + OCR + local extraction
docker/   Single-container production build (nginx + Go + Tesseract)
```

The local path is:

```
image/PDF ──► Tesseract OCR ──► internal/extraction ──► UpsertReceiptCommand
                                      │
                                      ├─ vendor
                                      ├─ amount
                                      ├─ date
                                      ├─ tax
                                      └─ currency (for export)
```

See [docs/architecture.md](docs/architecture.md) for request flows and the processing provider model.

## The four requested features, precisely

1. **Upload or photograph an invoice** — the desktop upload control and Quick Scan accept images and PDFs; the Flutter app can capture with the device camera; the email task accepts attachments and invoice bodies.
2. **Automatically extract vendor, amount, date and tax** — `LOCAL_RULES` returns `name`, `amount`, `date` and `tax`; the desktop receipt form shows all four (tax is editable).
3. **Export to accounting software** — `format=QUICKBOOKS`, `format=XERO`, or `format=GENERIC` on the existing export endpoints, plus menu items in the UI.
4. **Process everything locally, without paid AI APIs** — the default local path makes zero outbound network calls. Optional providers (OpenAI, Gemini, Ollama) are still available but are never required.

## Upstream and license

ReceiptForge is a fork of Receipt Wrangler. Upstream and this fork are licensed under the **GNU Affero General Public License v3.0**; see [LICENSE](LICENSE) and [ATTRIBUTION.md](ATTRIBUTION.md). If you run a modified ReceiptForge as a network service, the AGPL requires you to make the corresponding source available to its users.

## Contributing

Bug reports and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## Documentation index

- [Local extraction](docs/local-extraction.md)
- [Accounting export](docs/accounting-export.md)
- [Deployment](docs/deployment.md)
- [Mobile capture](docs/mobile.md)
- [Architecture](docs/architecture.md)
- [Changelog](CHANGELOG.md)

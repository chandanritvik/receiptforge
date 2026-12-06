# Local extraction (no AI, no paid APIs)

ReceiptForge ships a deterministic receipt parser that runs entirely on your server. It is exposed as the **Local rules** processing provider (`LOCAL_RULES`).

## What it does

Given OCR text from an image or PDF (or the plain-text body of an emailed invoice), the parser returns:

| Field | Behaviour |
|---|---|
| `name` (vendor) | Prefers the email `From:` header, then the first plausible letterhead line. Filters totals, addresses, payment rails and boilerplate. |
| `amount` | Finds the most specific total label (`Grand Total`, `Total Due`, `Amount Due`, `Balance Due`, `Total`). Falls back to the largest currency-looking amount. Derives total from `subtotal + tax` when no total survives OCR. |
| `date` | Supports ISO, numeric and month-name formats. Uses date labels (`Invoice Date`, `Receipt Date`, `Purchase Date`, `Date`) when present. Times are zeroed and stored as UTC. |
| `tax` | Sums `VAT`, `GST`, `HST`, `PST`, `QST`, `CGST`, `SGST`, `IGST`, `MwSt`, `USt` and generic `tax` lines. A `Total Tax` line wins over individual components. Percentages such as `VAT 20%` are ignored. |

It also detects the currency (`USD`, `EUR`, `GBP`, `INR`, …) for accounting export, and turns refund/credit totals negative.

The implementation is in [`api/internal/extraction`](../api/internal/extraction). Tests cover US, UK, European and Indian invoices, refunds, subtotal+tax derivation and decimal formats:

```bash
cd api
go test ./internal/extraction/...
```

## Enabling it

### UI

1. **System Settings → Receipt Processing Settings → Add**
2. Set **AI Type** to `Local rules (no AI, offline)`.
3. Set **OCR Engine** to `Tesseract`.
4. Save, then select the provider as the system provider in **System Settings → System Settings**.

### API

```bash
curl -X POST "$HOST/api/receiptProcessingSettings" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Local rules",
    "description": "Offline OCR + rules extraction",
    "aiType": "LOCAL_RULES",
    "ocrEngine": "TESSERACT",
    "promptId": 0,
    "isVisionModel": false,
    "enforceJsonResponseFormat": false
  }'
```

Then point the system settings at the returned id (see `upsertSystemSettings` in the OpenAPI spec).

## Requirements

- Tesseract must be installed. The production Docker image installs it (see `api/set-up-dependencies.sh`). On macOS: `brew install tesseract`. On Debian/Ubuntu: `apt-get install tesseract-ocr`.
- No API key, network access, model download or GPU is required.
- EasyOCR can be used instead of Tesseract if it is installed, but Tesseract is the supported default.

## How the parser decides

### Amounts

1. Lines containing the most specific total label are preferred, in order: `grand total`, `total due`, `amount due`, `balance due`, `total amount`, `amount payable`, `total paid`, `invoice total`, `receipt total`, `total`.
2. Subtotal, tax-total, discount, item-count and payment-tray lines are excluded from the fallback.
3. If nothing matches, the largest currency-looking amount wins. Masked card numbers (`****1234`) and long digit runs are ignored.
4. Percentages are stripped before parsing, so `VAT 20% £200.00` yields `200.00`, not `20`.

### Decimals

Both `1,234.56` and `1.234,56` are understood. The last separator wins when both comma and dot are present. A single comma followed by exactly two digits is a decimal comma; otherwise it is a thousands separator.

### Dates

- `YYYY-MM-DD` is unambiguous.
- Dot-separated dates (`02.05.2024`) are treated as day-first.
- Slash/dash dates are US month-first unless the first component is greater than 12 (`14/03/2024` is day-first).
- Two-digit years are read as 2000–2099.
- Years outside 2000…current+1 are rejected as OCR noise.

### Vendors

Rejected lines include dates, amounts, addresses, phone/email/web, `receipt`, `invoice`, `total`, `tax`, payment brands, `thank you`, cashier/terminal labels and anything with more digits than letters. Company suffixes (`Ltd`, `GmbH`, `LLC`, `Store`, `Cafe`, …) boost a line's score.

## Limitations

- Rotated, low-resolution or handwritten receipts still depend on OCR quality. Review the extracted values before exporting.
- Line items are not inferred. Add them manually if you need per-item reporting.
- The parser is English-label oriented; it understands the common tax names above but not every localised label. Add keywords in `isTaxLine` / `isTaxIdentifierLine` if your region uses another term.
- Multiple currencies in one document are resolved to the first ISO code or the first currency symbol. Set the export currency explicitly when needed.
- Missing fields are left blank and recorded as warnings in the processing task (`System Tasks → Chat Completion`). They are never invented.

## Why not an LLM?

Rules are predictable, auditable, fast (milliseconds), free, and work offline. For unusual documents, you can add an optional Ollama provider, but it is not required and the default local path never calls one.

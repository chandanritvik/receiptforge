# Accounting export

ReceiptForge can turn receipts into CSVs that QuickBooks Online, Xero or a generic ledger can import. The original Receipt Wrangler zip export is still available.

## Formats

| `format` | Filename | Shape |
|---|---|---|
| `CSV` (default) | `data.zip` | `receipts.csv` + `items.csv` (original archive) |
| `QUICKBOOKS` | `receiptforge-quickbooks-YYYYMMDD.csv` | QuickBooks Online expense import |
| `XERO` | `receiptforge-xero-YYYYMMDD.csv` | Xero bills import |
| `GENERIC` | `receiptforge-journal-YYYYMMDD.csv` | Vendor-neutral journal |

All formats respect the caller's group permissions, receipt filters and paid-by/category/tag visibility masking.

## QuickBooks Online

Columns:

```text
Date,Description,Amount,Account,Class,Location,Customer,Billable,Tax,Tax Code,Memo
```

- `Date` is `MM/DD/YYYY`.
- `Amount` is the receipt total; refunds are negative.
- `Account` is `Uncategorized Expense` so nothing is posted to the wrong account without review.
- `Tax` is the captured tax amount.
- `Memo` contains the receipt id, categories, tags and a non-USD currency note.
- `Class`, `Location`, `Customer`, `Billable` and `Tax Code` are blank for you to map in the import wizard.

Use **QuickBooks Online → Transactions → Bank transactions → Import**, or the expenses import flow, then map `Uncategorized Expense` to the right account.

## Xero

Columns:

```text
ContactName,InvoiceNumber,InvoiceDate,DueDate,Description,Quantity,UnitAmount,AccountCode,TaxType,TaxAmount,Currency
```

- `InvoiceNumber` is `RF-<receipt id>`.
- `InvoiceDate` and `DueDate` are the receipt date in `YYYY-MM-DD`.
- `UnitAmount` is the **net** amount (`total - tax`), because Xero expects tax separately.
- `AccountCode` is `400` (Xero's General Expenses). Change it in the CSV or map it during import.
- `TaxType` is `Tax on Purchases` when tax is non-zero, otherwise `NONE`.
- `Currency` comes from the `currency` query parameter (default `USD`).

Use **Xero → Business → Bills → Import**.

## Generic journal

Columns:

```text
Date,Reference,Vendor,Description,Amount,Tax,Currency,Category,Tags,PaidBy,Status,GroupId
```

This is the safest choice for tools without a dedicated importer (Wave, Zoho Books, Odoo, a spreadsheet, or a custom script).

## API

Both existing export endpoints accept the new formats:

```bash
# All receipts in a group
POST /api/export/{groupId}?format=QUICKBOOKS&currency=USD
Content-Type: application/json

{"page":1,"pageSize":-1,"filter":{}}
```

```bash
# Selected receipts
POST /api/export?format=XERO&currency=CAD&receiptIds=12&receiptIds=13
```

The response is `text/csv` with a `Content-Disposition` filename. Errors:

- `400` for an unknown `format` or a currency that is not a three-letter ISO 4217 code.
- `403` when the caller lacks `GroupReceiptsRead` for any requested receipt/group.

## UI

- **Receipts table → overflow menu → Export all for accounting** (QuickBooks / Xero / generic).
- **Receipts table → select receipts → overflow menu → Selected to QuickBooks/Xero/journal**.
- **Dashboard → download menu → QuickBooks / Xero / generic**.

## Caveats

- One currency per download. Set `currency` (or the UI default, USD) to the ledger currency. Multi-currency ledgers should export one currency at a time.
- Account codes and tax codes are intentionally generic. Accounting packages differ by organisation; map them on import.
- Refunds are exported with a negative amount. If your accounting package expects a separate credit-note import, split refunds into their own export.
- CSV fields that begin with `=`, `+`, `-`, `@`, tab or carriage return are prefixed with an apostrophe to prevent spreadsheet formula injection. Numeric amounts are left untouched.

# Attribution

ReceiptForge is a fork of [Receipt Wrangler](https://github.com/Receipt-Wrangler/receipt-wrangler).

The upstream project and this fork are distributed under the GNU Affero General Public License v3.0. The original copyright notices and license texts are retained in `api/LICENSE`, `desktop/LICENSE` and `docker/LICENSE`; a copy is also provided at the repository root in `LICENSE`.

## Changes in this fork

- Added the `LOCAL_RULES` receipt processing provider: a deterministic, offline parser for vendor, amount, date and tax (`api/internal/extraction`).
- Added a `tax` field to receipts, the API and the receipt form.
- Added accounting exports for QuickBooks Online, Xero and a generic journal (`api/internal/services/accounting_export.go`).
- Added local-only documentation, Compose deployment files and rebranded user-facing strings to ReceiptForge.

No upstream source was removed. Bug reports about upstream behaviour should still be checked against the original project.

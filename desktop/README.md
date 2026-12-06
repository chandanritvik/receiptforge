# ReceiptForge Desktop

The Angular web interface for ReceiptForge.

## Overview

- Upload or drag-and-drop invoice images and PDFs
- Quick Scan and magic fill
- Review and edit vendor, amount, date and tax
- Export receipts to QuickBooks Online, Xero or a generic journal
- Dashboards, groups, categories, tags, splits and reports
- System settings, including the offline `Local rules` processing provider

## Getting Started

See the [repository README](../README.md) and [deployment guide](../docs/deployment.md).

## Development

```bash
npm ci
npm start
npm test
```

The API client in `src/open-api/` is generated from `../api/swagger.yml`. Do not hand-edit it.

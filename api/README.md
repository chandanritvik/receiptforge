# ReceiptForge API

The Go API for ReceiptForge.

## Overview

- Receipt and invoice management with groups, categories, tags and splits
- Tesseract/EasyOCR text extraction
- **Local rules** extraction: deterministic vendor/amount/date/tax parsing with no AI API
- Optional OpenAI, Gemini and Ollama providers
- Email ingest, background jobs, reports, API keys and an MCP server
- Accounting exports: QuickBooks Online, Xero and generic journal CSV

## Getting Started

See the [repository README](../README.md) and [deployment guide](../docs/deployment.md).

## Development

```bash
go test ./...
go run . --env dev
```

On macOS, the OCR dependency needs Tesseract/Leptonica headers; see the deployment guide.

The OpenAPI contract is `swagger.yml`. Regenerate clients with `./generate-client.sh desktop ../desktop/src/open-api` and `./generate-client.sh mobile ../mobile/api`.

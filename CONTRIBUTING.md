# Contributing

Thanks for helping improve ReceiptForge.

## Before you start

- Search existing issues first.
- For a large change, open an issue describing the approach.
- Read the component guides: [`api/CLAUDE.md`](api/CLAUDE.md), [`desktop/CLAUDE.md`](desktop/CLAUDE.md), [`mobile/CLAUDE.md`](mobile/CLAUDE.md). They document the conventions and the traps in this codebase.

## Local setup

```bash
# API
cd api
go test ./...
go run . --env dev

# Desktop
cd desktop
npm ci
npm start

# Mobile
cd mobile
flutter pub get
flutter run
```

On macOS, the API needs Tesseract/Leptonica headers. See [docs/deployment.md](docs/deployment.md#local-development).

## Tests

- Go: `cd api && go test ./...`
- Desktop: `cd desktop && npm test`
- Mobile: `cd mobile && flutter test`

Add tests for new behaviour. The local extractor is covered by table-driven tests in `api/internal/extraction/extract_test.go`; accounting exports in `api/internal/services/accounting_export_test.go`.

## API changes

`api/swagger.yml` is the contract. If you change it:

1. Update the Go handler/model.
2. Regenerate both clients:
   ```bash
   cd api
   ./generate-client.sh desktop ../desktop/src/open-api
   ./generate-client.sh mobile ../mobile/api
   ```
3. Never hand-edit `desktop/src/open-api/` or `mobile/api/`.

When you add a value to an enum the API returns, add it to `swagger.yml` in the same change. The Dart client is strict about closed enums.

## Style

Match the surrounding code. Keep comments focused on *why*, not *what*. Do not reflow unrelated code or rename exported symbols without a reason.

## License

By contributing you agree that your contributions are licensed under the GNU Affero General Public License v3.0 (see [LICENSE](LICENSE)).

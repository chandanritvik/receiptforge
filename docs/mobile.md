# Mobile capture

ReceiptForge keeps the upstream Flutter app in [`mobile/`](../mobile). It can photograph an invoice and submit it to the same API and local extraction pipeline as the desktop app.

## Capture flow

1. Open the app and sign in to your ReceiptForge server (or scan the login QR code from **About** on the web app).
2. Tap the add button and take a photo of the invoice, or choose an existing image.
3. The configured system processing provider runs. With `LOCAL_RULES`, Tesseract OCR and the rules parser run on the server.
4. Review the prefilled vendor, amount, date and tax, adjust if needed, and save.
5. Export from the web app (QuickBooks, Xero or generic journal).

## Building

```bash
cd mobile
flutter pub get
flutter build apk          # Android
flutter build ios          # iOS (macOS + Xcode required)
```

The API client in `mobile/api/` is generated from `api/swagger.yml`. Regenerate it whenever the spec changes:

```bash
cd api
./generate-client.sh mobile ../mobile/api
```

The script applies the repository's dart-dio patches (unknown-enum fallback for the two enums that appear in the login payload). Do not hand-edit `mobile/api/`.

## Notes

- The mobile app does not need an AI key; it talks only to your server.
- Camera permissions are declared by the Flutter project. If you publish your own build, set the Android application id and iOS bundle id first.
- The server must be reachable from the phone (LAN, VPN, or a public HTTPS hostname).

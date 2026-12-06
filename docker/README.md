# Docker

This directory contains the production and development container definitions.

## Production

Build from the repository root:

```bash
docker build -f docker/Dockerfile -t receiptforge:latest .
```

Or use the Compose file and environment example at the repository root:

```bash
cp .env.example .env   # set SECRET_KEY and ENCRYPTION_KEY
docker compose up -d --build
```

The image serves the Angular app with nginx, runs the Go API, and installs Tesseract and ImageMagick for local extraction. See [../docs/deployment.md](../docs/deployment.md) for environment variables, PostgreSQL/MariaDB and offline installation.

## Development

`docker/dev/Dockerfile` adds development tooling, SSH access, the documentation site, Java for OpenAPI generation and the Flutter SDK.

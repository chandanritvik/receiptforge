# Deployment

ReceiptForge is a single Go + Angular application. The production image serves the web UI with nginx and proxies `/api` to the Go process. PostgreSQL, MariaDB and SQLite are supported.

## Docker Compose (SQLite)

The root [`compose.yaml`](../compose.yaml) is a working starting point:

```bash
cp .env.example .env
# edit .env and set strong SECRET_KEY and ENCRYPTION_KEY values
docker compose up -d --build
```

Open <http://localhost:8080>. Data lives in the named volumes:

- `receiptforge-sqlite` — `wrangler.db`
- `receiptforge-data` — uploaded images and generated files
- `receiptforge-logs`
- `receiptforge-redis` — Asynq background-job queue

Redis is required by the background job system even when you only use SQLite.

## Docker build

```bash
docker build -f docker/Dockerfile -t receiptforge:latest .
docker run --rm -p 8080:80 \
  -e ENV=prod \
  -e DB_ENGINE=sqlite \
  -e DB_FILENAME=wrangler.db \
  -e SECRET_KEY="$(openssl rand -hex 32)" \
  -e ENCRYPTION_KEY="$(openssl rand -hex 32)" \
  -e REDIS_HOST=redis \
  -e REDIS_PORT=6379 \
  -v receiptforge-sqlite:/app/receipt-wrangler-api/sqlite \
  -v receiptforge-data:/app/receipt-wrangler-api/data \
  receiptforge:latest
```

The image installs Tesseract and ImageMagick, which the local extraction path needs.

## Environment

| Variable | Purpose |
|---|---|
| `ENV` | `prod` for production |
| `BASE_PATH` | Runtime base path, default `/app/receipt-wrangler-api` in the image |
| `DB_ENGINE` | `sqlite`, `postgresql` or `mariadb` |
| `DB_FILENAME` | SQLite filename (default `wrangler.db`) |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Server database connection |
| `SECRET_KEY` | JWT/session signing secret. Required in `prod`. |
| `ENCRYPTION_KEY` | Encrypts stored API keys and secrets. Required in `prod`; changing it invalidates stored secrets. |
| `REDIS_HOST`, `REDIS_PORT`, `REDIS_USER`, `REDIS_PASSWORD` | Asynq queue |
| `TZ` | Container time zone; the app's own time zone is set in System Settings |

Generate secrets with `openssl rand -hex 32`. Never reuse the development values (`test`) in production.

## PostgreSQL / MariaDB

Use the upstream schema and the same environment variables. A minimal Compose service looks like:

```yaml
db:
  image: postgres:17
  environment:
    POSTGRES_DB: receiptforge
    POSTGRES_USER: receiptforge
    POSTGRES_PASSWORD: change-me
  volumes:
    - receiptforge-postgres:/var/lib/postgresql/data
```

and on the app service:

```yaml
environment:
  DB_ENGINE: postgresql
  DB_HOST: db
  DB_PORT: "5432"
  DB_NAME: receiptforge
  DB_USER: receiptforge
  DB_PASSWORD: change-me
```

The API runs GORM `AutoMigrate` on startup, including the new `tax` column on receipts.

## Reverse proxy and HTTPS

Terminate TLS at your proxy (Caddy, Traefik, nginx) and forward to port 80. Set the public URL and secure-cookie options in **System Settings**, and keep `OIDC` redirect URLs aligned with the public hostname.

## Offline installation

The local extraction path is fully offline. To install without internet access:

1. Build the image on a connected machine: `docker build -f docker/Dockerfile -t receiptforge:latest .`
2. Save it: `docker save receiptforge:latest -o receiptforge.tar`
3. Load it on the air-gapped host: `docker load -i receiptforge.tar`
4. Run it as above. No AI API calls are made.

## Local development

```bash
# API
cd api
go run . --env dev

# Desktop
cd desktop
npm ci
npm start
```

The dev API expects `DB_ENGINE=sqlite`, `SECRET_KEY`, `ENCRYPTION_KEY`, and Redis (`REDIS_HOST`, `REDIS_PORT`). On macOS, Tesseract/Leptonica headers are needed to compile the OCR dependency:

```bash
brew install go tesseract leptonica imagemagick
export CGO_CPPFLAGS="-I$(brew --prefix leptonica)/include -I$(brew --prefix tesseract)/include"
export CGO_CXXFLAGS="$CGO_CPPFLAGS"
export CGO_CFLAGS="$CGO_CPPFLAGS"
export CGO_LDFLAGS="-L$(brew --prefix leptonica)/lib -L$(brew --prefix tesseract)/lib"
```

Run the API tests with the same environment variables.

## Upgrades

Back up the database and the `data`/`sqlite` volumes, then replace the image. The new `tax` column is added automatically; existing receipts default to `0`.

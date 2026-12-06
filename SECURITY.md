# Security policy

ReceiptForge stores financial documents, so security reports are welcome and taken seriously.

## Reporting a vulnerability

Please **do not open a public issue** for a vulnerability. Use GitHub's private vulnerability reporting on the repository (Security → Report a vulnerability) or contact the maintainer privately. Include:

- affected version/commit,
- steps to reproduce,
- impact,
- any suggested fix or mitigation.

You can expect an acknowledgement as soon as practical. Please allow time for a fix before public disclosure.

## Supported versions

The `main` branch and the latest tagged release receive security fixes. This is an MVP; there is no long-term support promise yet.

## Threat model and deployment assumptions

ReceiptForge is designed for a **single trusted workspace**:

- The first account created owns the instance. There is no public registration after setup.
- All authenticated users (currently one owner) can see all documents in the archive.
- The server is trusted; clients are browsers.
- PostgreSQL and the `/data` volume are trusted local infrastructure.
- Extraction is local. Optional Ollama is a local service.

ReceiptForge is **not** currently designed for:

- mutually untrusted tenants in one instance,
- exposing PostgreSQL directly to the internet,
- verifying the provenance of uploaded documents,
- regulatory certification (e.g. SOC 2, HIPAA).

## Built-in controls

- Salted scrypt password hashing with constant-time comparison.
- Opaque session tokens; only hashes are stored in the database.
- `HttpOnly`, `SameSite=Lax` cookies; `Secure` configurable for TLS deployments.
- Login failure throttling per IP/email.
- Origin checks on unsafe HTTP methods (defence in depth alongside SameSite).
- Upload magic-byte validation, random storage filenames, path traversal guards and streaming size limits.
- File responses marked `no-store`; nginx sets CSP and standard security headers for the SPA.
- CSV formula-injection protection for text fields.
- Docker API image runs as an unprivileged user with `no-new-privileges`; PostgreSQL is not published by Compose.

## Hardening checklist for internet-facing deployments

1. Serve ReceiptForge over HTTPS (reverse proxy or load balancer).
2. Set `COOKIE_SECURE=true`.
3. Replace `POSTGRES_PASSWORD` with a long random secret before first start. Changing it after the volume is initialised requires updating the database role too.
4. Keep the Postgres service on a private network; never publish port 5432.
5. Back up both `postgres_data` and `receipt_data` volumes, and test restores.
6. Set a reverse-proxy request-body limit consistent with `MAX_UPLOAD_MB`.
7. Keep the host, Docker images, Python and npm dependencies patched.
8. If enabling Ollama, keep it private too. It has no authentication by default.
9. Review `/api/system/info` after upgrades to confirm expected engines and no unexpected services.

## Known limitations

- Background extraction runs in-process with a single API worker. Do not run multiple unrelated API replicas without introducing a queue.
- Login throttling is in-process, so it resets on restart and is per worker.
- The startup schema bootstrap (`create_all`) does not perform migrations.
- No audit log or per-field change history yet.

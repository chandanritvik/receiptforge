# Security policy

## Reporting a vulnerability

Please do not open a public issue for a security problem. Use GitHub's private vulnerability reporting on this repository (Security → Report a vulnerability), or contact the maintainer directly.

Include:

- The affected version or commit.
- Reproduction steps.
- The impact you believe it has.
- Any suggested fix.

You should receive an acknowledgement within a few days.

## Deployment hardening

- Set strong, unique `SECRET_KEY` and `ENCRYPTION_KEY` values. Never use the development `test` values in production.
- Serve ReceiptForge over HTTPS and enable secure cookies in System Settings.
- Keep `DB_*` and `REDIS_*` credentials out of source control.
- Restrict network access to the API/Redis where possible.
- Back up the database and uploaded files before upgrades.
- Review generated accounting CSVs before importing them into a ledger.

## Local processing

The `LOCAL_RULES` provider makes no outbound network calls. If you configure OpenAI, Gemini or a remote Ollama instance, receipt text leaves your server according to that provider's terms.

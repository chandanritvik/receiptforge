# Contributing to ReceiptForge

Thanks for helping build a private, open-source receipt tool. The project favours minimal dependencies, auditable code and local-first behaviour.

## Ground rules

- No proprietary APIs, telemetry, paid tiers or cloud-only features.
- Keep the default deployment working with one `docker compose` command.
- Prefer small dependencies and standard-library solutions.
- Add targeted tests for behaviour changes.
- Security-sensitive changes need a short threat-model note in the pull request.

## Development setup

### API

```bash
cd api
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest
uvicorn app.main:app --reload --port 8000
```

The API defaults to SQLite and creates tables on startup. Tests use an isolated temporary SQLite database and disable OCR/LLM.

### Web

```bash
cd web
npm ci
npm run build      # typecheck + production build
npm run dev        # http://localhost:5173, proxies /api to :8000
```

## Tests

- Backend: `cd api && pytest`
- Frontend: `cd web && npm run build` (TypeScript checks included)

When changing extraction heuristics, add or update fixtures in `api/tests/test_parser.py`. When changing API contracts, update the React types in `web/src/types.ts` and the relevant tests.

## Code style

- Python: 4 spaces, type hints on public functions, no unnecessary abstractions.
- TypeScript: strict mode, functional components, no `any` unless unavoidable.
- CSS: reuse the variables and primitives in `web/src/styles.css`.
- Keep the UI accessible: labels on inputs, keyboard-operable dropzones, visible focus states.

## Commit and PR expectations

- Explain the user-visible change and the test evidence.
- Include screenshots for UI changes when practical.
- Call out migrations, configuration changes and security implications.
- Keep pull requests focused; separate refactors from features.

## License

Contributions are accepted under AGPL-3.0-or-later. By submitting a pull request you agree to license your contribution under the same terms.

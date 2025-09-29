# Repository Guidelines

## Project Structure & Module Organization
- Core server: `college_deadlines_server.py` (MCP tools and orchestration)
- Node automation: `vtop_assignments_automation.js` (end‑to‑end VTOP flow)
- Bridge: `captcha_bridge.py` (Python ↔ Node)
- Captcha solver: `captcha_solver/` (Node code + extensions + tests)
- Credentials: `storage/credentials.py` (file‑backed store; override dir via `MCP_DATA_DIR`)
- Tests and utilities at repo root: `test_*.py`, `*.js`, `test_mcp_integration.sh`
- Containerization: `Dockerfile`, `docker-compose.yml`, see `DOCKER_SETUP.md`

## Build, Test, and Development Commands
- Install deps: `pip install -r requirements.txt` and `npm install && (cd captcha_solver && npm install)`
- Install browsers: `python -m playwright install chromium` and `(cd captcha_solver && npx playwright install chromium)`
- Run locally: `python college_deadlines_server.py` (or `./start_with_display.sh` for headless Xvfb)
- Docker: `docker build -t college-deadlines-mcp .` then `docker run --rm -e VTOP_USERNAME=… -e VTOP_PASSWORD=… college-deadlines-mcp`
- Tests:
  - Integration: `bash test_mcp_integration.sh`
  - Captcha module: `npm run test-captcha` (runs `captcha_solver/test-runner.js`)
  - Python smoke: `python test_mcp_communication.py` (and other `test_*.py`)

## Coding Style & Naming Conventions
- Python: PEP 8, 4‑space indent, type hints where practical; snake_case for files/functions/tools.
- JavaScript: 4‑space indent; prefer `const/let`, async/await with explicit timeouts; avoid logging secrets.
- Filenames: code uses snake_case; config/docs may use kebab‑case (e.g., `college-deadlines-catalog.yaml`).

## Testing Guidelines
- Many tests require a built Docker image and valid VTOP credentials via `.env` or env vars.
- Name new tests `test_<feature>.<py|js>`; keep deterministic and self‑contained.
- For network/UI flows, add short timeouts and clear error messages; document prerequisites at file top.

## Commit & Pull Request Guidelines
- Commits: imperative mood, <=72 chars subject, include scope (e.g., server, captcha, docker).
- PRs must include: purpose, implementation notes, how to run/verify, risks, and linked issues.
- Update docs when behavior or interfaces change; never commit secrets or `.env`.

## Security & Configuration Tips
- Required env: `VTOP_USERNAME`, `VTOP_PASSWORD`; optional `VTOP_BASE_URL`. Use `MCP_DATA_DIR` to relocate credential storage.
- macOS EventKit/Reminders paths are mac‑only—ensure graceful fallbacks elsewhere.

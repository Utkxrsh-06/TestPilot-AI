# TestPilot AI

TestPilot AI is a browser-based functional QA platform. The initial backend accepts structured test steps and executes them with Playwright Chromium.

## Run locally

Install Python 3.11 or newer. From `backend` in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m playwright install chromium
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the API. The `POST /api/v1/execute` endpoint accepts a name and steps. Use only websites you own or have permission to test. This development API is intended for local use.

```json
{
  "name": "Check example page",
  "steps": [
    {"action": "navigate", "url": "https://example.com"},
    {"action": "assert_visible", "role": "heading", "name": "Example Domain"}
  ]
}
```

Run API tests from `backend` with `.\.venv\Scripts\python -m pytest`.

## Architecture

```mermaid
flowchart LR
    Client --> FastAPI
    FastAPI --> Schema[Pydantic validation]
    Schema --> Runner[Playwright runner]
    Runner --> Chromium
    Runner --> Result[Structured result]
```

## Implementation checklist

- [x] Initial FastAPI application and typed test actions
- [x] Chromium execution and result classification
- [x] API validation tests
- [ ] Browser integration tests and evidence capture
- [x] Initial single-page DOM inventory via `POST /api/v1/explore`
- [ ] Multi-page exploration
- [x] Initial Gemini structured planning and test generation
- [ ] LangGraph orchestration and checkpoints
- [ ] PostgreSQL persistence and background jobs
- [ ] WebSocket progress and React dashboard
- [ ] Reporting, deployment and advanced QA capabilities

The initial endpoint runs synchronously with respect to the HTTP response while using asynchronous browser APIs. Background jobs and durable run management are planned.

## Page exploration

Send `{"url":"https://example.com","max_elements":100}` to `POST /api/v1/explore`. The response contains the page title, final URL, visible interactive elements and a truncation flag. Names and roles are DOM-based approximations. Exploration currently covers one page and does not activate controls.

## Gemini test generation

Set `GOOGLE_API_KEY` in your environment before starting the backend. Optionally set `GEMINI_MODEL` to a model available to your account. Install the updated dependencies with `python -m pip install -r requirements.txt` from `backend`.

POST to `/api/v1/generate` with `instructions` and the `inventory` object returned by `/api/v1/explore`. The response contains a structured plan and validated test specifications. Review the generated tests before submitting individual cases to `/api/v1/execute`. Generation calls Gemini and may incur API charges. No tests are executed automatically.

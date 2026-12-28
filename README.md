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
- [x] LangGraph orchestration and SQLite checkpoints
- [x] PostgreSQL run persistence and in-process background tasks
- [x] WebSocket progress events
- [x] React dashboard with live run views
- [x] Initial evaluation and HTML/PDF reports
- [ ] Deployment and advanced QA capabilities

The initial endpoint runs synchronously with respect to the HTTP response while using asynchronous browser APIs. Background jobs and durable run management are planned.

## Page exploration

Send `{"url":"https://example.com","max_elements":100}` to `POST /api/v1/explore`. The response contains the page title, final URL, visible interactive elements and a truncation flag. Names and roles are DOM-based approximations. Exploration currently covers one page and does not activate controls.

## Gemini test generation

Set `GOOGLE_API_KEY` in your environment before starting the backend. Optionally set `GEMINI_MODEL` to a model available to your account. Install the updated dependencies with `python -m pip install -r requirements.txt` from `backend`.

POST to `/api/v1/generate` with `instructions` and the `inventory` object returned by `/api/v1/explore`. The response contains a structured plan and validated test specifications. Review the generated tests before submitting individual cases to `/api/v1/execute`. Generation calls Gemini and may incur API charges. No tests are executed automatically.

## Workflow orchestration

`POST /api/v1/workflows` accepts `url`, `instructions` and optional `error_retries` (0–2, default 0). The workflow explores the page, generates a plan and test cases, then executes each case and returns results with attempt history. Retries repeat an entire case on browser errors, so enable them only when repeating interactions is acceptable.

Checkpoints are stored in `checkpoints.sqlite` in the working directory. Set `TESTPILOT_CHECKPOINT_DB` to change the path. After an interrupted run, POST to `/api/v1/workflows/{run_id}/resume`. Completed cases are checkpointed between cases. An interrupted case may run again. The HTTP request waits for completion; background jobs and live progress are planned for later phases. Avoid concurrent resumes of the same run.


## Evaluation and reports

Completed workflows expose GET `/api/v1/workflows/{run_id}/evaluation`, `/report.html` and `/report.pdf`. Findings distinguish assertion failures, execution errors and successful retries. Severity and confidence require manual triage. Failure screenshots are saved in `evidence/` and can be retrieved from `/api/v1/evidence/{uuid}` using the filename without `.png`. Console errors are included in findings. Reports omit fill values from reproduction steps.

## PostgreSQL and live runs

Install dependencies from `backend`, provision PostgreSQL and set `DATABASE_URL` to an asyncpg URL such as `postgresql+asyncpg://testpilot:testpilot@localhost:5432/testpilot`. See `backend/.env.example` for environment variables. Load these into your shell before starting the API. Run `python -m alembic upgrade head` from `backend` to create the tables.

Create a project with POST `/api/v1/projects` using `name` and `website_url`. Start a background run with POST `/api/v1/test-runs` using `project_id`, `instructions` and optional `error_retries`. List projects and runs with GET on the same collection endpoints. GET `/api/v1/test-runs/{run_id}` returns the current record. `/results` and `/report?format=html` or `pdf` are available after completion.

Connect to `ws://localhost:8000/api/v1/test-runs/{run_id}/events` for persisted progress events. The stream replays events and closes after a terminal event. POST `/api/v1/test-runs/{run_id}/cancel` cancels a task in the process handling it.

Background tasks currently run in the API process. A process restart can leave queued or running records unfinished. The SQLite graph checkpoints remain available for manual workflow resumption. A durable job queue and automatic recovery are future work.

## Frontend dashboard

Install Node.js 20 or newer. With the backend, PostgreSQL migrations and Gemini configuration running as described above, open another terminal.

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL printed in the terminal. The development server proxies API and WebSocket requests to `http://127.0.0.1:8000`. The dashboard includes project creation, test configuration, run history, live progress, findings and report downloads. Light and dark themes are saved locally in the browser.

Run `npm run build` from `frontend` to type-check and build the production assets. Production hosting needs a server that forwards `/api` to the backend and serves the SPA fallback for client routes.

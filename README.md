# JobRadar

A personal job finder that collects entry-level backend postings from public job APIs, scores
each one with a local LLM, and shows the best fits first.

![Radar home page](docs/images/home.png)

## Why I built it

Job hunting was taking more time than the work it was supposed to lead to. Finding roles that matched my stack and experience meant digging through job boards one posting at a time, and I tracked every application by hand in a spreadsheet: the link, the pay, the status, my notes.

JobRadar puts all of that in one place. It pulls postings from company job boards, scores each one against my skills and what I'm looking for, and keeps my applications, links, pay and status together in a single tracker.

The point is to spend less time searching and more time building projects and sending applications.

## Features

- **Radar home.** The top matches appear as blips on a radar: closer and brighter means a
  better fit. Below it, a paginated list of every job, 25 per page.
- **Filters.** MySQL full-text search, seniority, workplace (remote, hybrid, on-site), status,
  minimum fit score and minimum salary. Filter state lives in the URL, so a view can be bookmarked.
- **Job detail.** Fit score with the model's one-line reason, salary, location, tech tags and a
  link to the original posting. Save, hide or mark as applied.
- **Application tracker.** A board grouped by status (applied, screening, interviewing, offer,
  rejected, withdrawn, ghosted) with follow-up dates, an overdue list, response-rate stats and
  CSV export. Applications can link to a job or be added by hand.
- **Pipeline status.** The history of collector runs per source (fetched, new, classified and error
  counts, duration), and a warning badge when the last successful run is more than 7 hours old.

| | |
|---|---|
| ![Job detail](docs/images/job-detail.png) | ![Application tracker](docs/images/tracker.png) |
| ![Filters](docs/images/filters.png) | ![Pipeline status](docs/images/pipeline.png) |

## Architecture

```mermaid
flowchart LR
    subgraph Sources["Public job APIs"]
        GH[Greenhouse]
        LV[Lever]
        AB[Ashby]
    end

    subgraph Worker["Worker (every 6 h)"]
        COL[Collectors]
        PIPE[Normalize, dedupe,<br/>keyword prefilter]
        LLM[Classifier]
    end

    GH & LV & AB --> COL
    COL -->|raw JSON| RAW[(MySQL<br/>raw_postings)]
    RAW --> PIPE
    PIPE --> LLM
    LLM <-->|JSON prompt / reply| OLL[Ollama<br/>qwen2.5:14b, local GPU]
    LLM -->|fit score, tags| JOBS[(MySQL<br/>jobs)]
    JOBS --> API[FastAPI]
    API -->|/api proxy| WEB[React]
```

- **Collectors** (`backend/jobradar/collectors/`) call each company's public board API, with a
  real User-Agent and backoff on HTTP 429. The raw payload is stored before any transform, so
  the pipeline can be re-run without fetching again. Upserts key on `(source, source_job_id)`,
  so re-running a collector is idempotent.
- **Pipeline** (`backend/jobradar/pipeline/`) normalizes company, location, salary, seniority
  and workplace, then drops obvious non-matches with a keyword prefilter before any LLM call.
- **Classifier** sends the posting to a local Ollama model, asks for JSON and validates it with a
  Pydantic schema. Bad output is retried twice; after that the job is marked `unclassified`
  instead of failing the run. Prompts are versioned files (`backend/jobradar/llm/prompts/`), and
  each job stores the prompt version that scored it.
- **API** (`backend/jobradar/api/`) serves jobs, applications, pipeline runs and search
  profiles. Ranking and reporting queries are raw SQL via `text()`; CRUD uses the ORM.
- **Frontend** (`frontend/src/`) talks to the API through Vite's `/api` proxy. API types are
  generated from FastAPI's OpenAPI schema.

## Tech stack

| Layer | Tools |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 (async, aiomysql), Alembic, httpx |
| Database | MySQL 8.4 |
| LLM | Ollama, `qwen2.5:14b` (fallback `llama3.1:8b`), running on a local RTX 3090 |
| Frontend | React 19, TypeScript (strict), Vite, Tailwind CSS 4 |
| Quality | pytest, testcontainers, ruff, mypy `--strict`, Vitest, oxlint, pre-commit |
| Ops | Docker Compose, GitHub Actions |

## Quick start

Needs Docker with GPU support for the Ollama container, Python 3.12 and Node.
Commands are for Windows PowerShell; `tasks.ps1` stands in for a Makefile.

```powershell
# 1. Config
Copy-Item .env.example .env          # then change the passwords

# 2. Start MySQL, API, worker, Ollama and the web app
docker compose up -d

# 3. Pull the model once (stored on the host, survives container rebuilds)
docker compose exec ollama ollama pull qwen2.5:14b

# 4. Create the schema (migrations run from the host)
cd backend; python -m venv .venv; .venv\Scripts\python -m pip install -e ".[dev]"; cd ..
.\tasks.ps1 migrate

# 5. Optional: run the pipeline once now instead of waiting for the worker
.\tasks.ps1 run --source all
```

- Web app: http://localhost:5173
- API docs: http://localhost:8000/docs

Companies to collect from are listed in `config/companies.yaml`.

### Frontend development

```powershell
docker compose stop web              # frees port 5173
cd frontend
npm ci
npm run dev                          # http://localhost:5173, proxies /api to localhost:8000
npm run gen:api                      # regenerate API types after a backend schema change
```

## Testing

```powershell
.\tasks.ps1 test                     # pytest, then Vitest
.\tasks.ps1 test -k jobs             # a subset of pytest
.\tasks.ps1 lint                     # ruff, ruff format --check, mypy, oxlint, tsc
```

Backend tests need Docker running: database and API tests start a real MySQL container through
testcontainers, not SQLite. No test touches the network; collectors replay recorded JSON fixtures
and LLM calls are mocked.

**Backend: 319 tests in `backend/tests/`**

| Area | Files | Tests |
|---|---|---|
| API endpoints (incl. SQL injection checks on search and filters) | `test_api_jobs.py`, `test_api_applications.py`, `test_api_pipeline.py`, `test_api_profiles.py`, `test_health.py` | 56 |
| Database: migrations up/down, repositories, ranking SQL | `test_migrations.py`, `test_repositories.py`, `test_applications_repo.py`, `test_ranked_jobs.py` | 46 |
| Collectors, against recorded fixtures | `test_greenhouse.py`, `test_lever.py`, `test_ashby.py` | 15 |
| Pipeline: normalize, prefilter, salary, location, tags | `test_normalize.py`, `test_prefilter.py`, `test_salary.py`, `test_workplace.py`, `test_tech_tags.py`, `test_process.py`, `test_run.py` | 165 |
| Classifier and LLM client (mocked Ollama) | `test_classify.py`, `test_classify_pending.py`, `test_llm_client.py`, `test_eval_classifier.py` | 33 |
| Worker scheduling | `test_worker.py` | 4 |

**Frontend: 114 tests in `frontend/src/lib/`**

| File | Covers | Tests |
|---|---|---|
| `filters.test.ts` | URL and API query parsing, validation | 35 |
| `jobStatus.test.ts` | save/hide/open transitions, optimistic updates and rollback | 26 |
| `tracker.test.ts` | grouping, overdue follow-ups, stats, edit patches | 15 |
| `fit.test.ts` | fit bands and radar blip placement | 12 |
| `format.test.ts` | relative times and durations | 9 |
| `health.test.ts` | stale-pipeline detection | 9 |
| `nav.test.ts` | routing | 8 |

**CI** (`.github/workflows/ci.yml`) runs on every push, in two parallel jobs:

- **backend:** ruff, ruff format check, mypy, pytest (MySQL via testcontainers on the runner)
- **frontend:** oxlint, production build (includes `tsc`), Vitest

The same checks run locally as pre-commit hooks.

## Project layout

```
backend/
  jobradar/        collectors, pipeline, llm, db, api, worker.py
  migrations/      Alembic
  tests/           pytest suite and recorded fixtures
  eval/            re-runs the classifier on fixed postings to compare prompt versions
frontend/src/      App.tsx (routes), pages/, components/, lib/ (logic + tests)
config/            companies.yaml, search_profiles.yaml, target_profile.md
docs/              plan, product brief, design system
```

More detail: [`docs/plan.md`](docs/plan.md) (phases and architecture),
[`docs/walkthrough.md`](docs/walkthrough.md) (a guided read of the code).

## Data sources

Only official APIs and public job-board endpoints. No scraping of LinkedIn, Indeed, Glassdoor or
any site whose terms forbid it.

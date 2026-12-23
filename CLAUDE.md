# CLAUDE.md — JobRadar

## What this is
A personal job finder for entry-level Python/SQL backend roles. A scheduled worker collects
postings from job APIs, a local LLM (Ollama on an RTX 3090) classifies them, MySQL stores them,
FastAPI serves them, React displays them. Full plan: `docs/plan.md`.

This is also a portfolio project for a backend Python job search. Code quality, tests,
commit history and the README matter as much as features.

## Stack (don't change without asking)
- Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, httpx (worker: plain asyncio loop)
- MySQL 8
- Ollama, model `qwen2.5:14b` (fallback `llama3.1:8b`)
- React + TypeScript + Vite + Tailwind + TanStack Query
- pytest, ruff, mypy, Docker Compose

## Layout
```
backend/
  jobradar/
    api/          # FastAPI routers, request/response schemas
    collectors/   # one module per source, all implement BaseCollector
    pipeline/     # normalize, dedupe, prefilter, classify
    llm/          # Ollama client, prompts, output schemas
    db/           # models, session, repositories
    worker.py     # scheduler entrypoint
  migrations/     # Alembic
  tests/
  eval/           # classifier evaluation script and posting ids
docs/             # plan, product, prompts, runbook, walkthrough
design/           # DESIGN.md and reference images
frontend/
  src/
config/
  companies.yaml
  search_profiles.yaml
profile/
  experience.md   # my background, used by the cover-letter feature (Phase 5)
```

## Agents
The main session runs on Opus and acts as the **lead engineer**. It plans, breaks work into
small tasks, makes design decisions, handles anything ambiguous, delegates, and reviews every
result. The lead does not write feature code itself; it delegates and reviews.

Worker subagents in `.claude/agents/` run on Sonnet and execute small, well-defined tasks fast.
A task handed to a worker must be small enough to finish in one go: one endpoint, one component,
one collector, one migration. It names the files to touch and how "done" is checked.
If a worker hits a decision the task didn't cover, it stops and reports back instead of guessing.

Lead review checklist for every worker result: tests pass, lint passes, follows these rules,
diff only touches what the task named, nothing invented.

Workers, by area:
- `ingestion` — collectors, normalizer, dedupe, classifier, worker
- `database` — schema, migrations, indexes, raw SQL queries
- `backend` — FastAPI endpoints, schemas, API tests
- `frontend` — React UI, design system, components

A change that crosses areas (e.g. new column shown in the UI) goes database → backend → frontend, in that order.

## Rules

### General
- Read `docs/plan.md` before starting work. Only work on the current phase unless told otherwise.
- Small commits, one concern each. Conventional commit messages (`feat:`, `fix:`, `test:`, `refactor:`, `chore:`).
- No new dependency without saying why in the commit message.
- Never add `Co-Authored-By: Claude`, "Generated with Claude Code", or any mention of Claude/AI
  in commit messages or PRs.
- Never commit secrets. API keys live in `.env`, which is gitignored. Keep `.env.example` current.

### Commit messages
- Conventional prefix: `feat:`, `fix:`, `test:`, `refactor:`, `chore:`, `docs:`, `ci:`.
- Subject: short, imperative, lowercase, under 50 characters, no trailing period.
- Body optional: 1–3 sentences explaining why, not what.
- No AI-sounding words: comprehensive, robust, ensure, leverage, seamless, enhance.
- No emoji.
- Never mention Claude or AI. No `Co-Authored-By` or "Generated with" lines.
- Author is George Tatakis only.

### Python
- Type hints everywhere. `mypy --strict` must pass on `jobradar/`.
- `ruff check` and `ruff format` must pass.
- Async for I/O (httpx, DB). No `requests`.
- Pydantic models at every boundary: API input/output, collector output, LLM output.
- No bare `except`. Catch specific errors, log them with context.
- Use `logging`, not `print`.

### Database
- Every schema change is an Alembic migration. Never edit a migration that's been applied.
- Every foreign key gets an index. Index columns used in WHERE/ORDER BY when the query can
  actually use the index; prefer composites matching real queries.
- Use the ORM for CRUD. Write raw SQL (via `text()`) for reporting queries so the project shows real SQL.
- Upserts on `raw_postings` use `(source, source_job_id)`; re-running a collector must be idempotent.

### Data collection
- Only use official APIs and public job-board endpoints (Greenhouse, Lever, Ashby, Adzuna, USAJobs, Remotive, JSearch).
- Do not scrape LinkedIn, Indeed, Glassdoor or any site whose terms forbid it.
- Respect rate limits. Identify with a real User-Agent. Back off on 429.
- Store the raw payload before transforming it, so the pipeline can be re-run without re-fetching.

### LLM
- All LLM calls go through `jobradar/llm/client.py`.
- Request JSON (`format: json`) and validate with a Pydantic schema. On failure: retry twice, then mark the job `unclassified`. Never crash the run.
- Prompts live in `jobradar/llm/prompts/` as versioned files. Store the prompt version on each classified row.
- Cover-letter feature: only use facts from `profile/experience.md`. Never invent experience. If a qualification isn't met, say so.

### Testing
- Every collector has tests with recorded JSON fixtures, no live network in tests.
- API and DB tests run against real MySQL via testcontainers, not SQLite.
- LLM calls are mocked in unit tests. One opt-in integration test (`-m llm`) hits real Ollama.
- New feature = new tests in the same commit.

### Frontend
- TypeScript strict mode. No `any`.
- API types generated from FastAPI's OpenAPI schema (`openapi-typescript`), not written by hand.
- Follow the design tokens in `frontend/src/styles/tokens.css`. No one-off hex colors.

## Commands
Windows, PowerShell 5.1. No `make`: `tasks.ps1` at the repo root replaces it. It uses
`backend\.venv` directly (no activation needed) and loads `.env` without overriding the shell.
```
docker compose up -d                 # mysql + api + web (+ worker from Phase 1)
.\tasks.ps1 test                     # pytest then vitest (extra args go to pytest: test -k health)
.\tasks.ps1 lint                     # ruff, ruff format --check, mypy, oxlint, tsc
.\tasks.ps1 format                   # ruff format + ruff check --fix
.\tasks.ps1 migrate                  # alembic upgrade head
.\tasks.ps1 run --source all         # python -m jobradar run: one manual pipeline run
```
- PowerShell 5.1 has no `&&`: chain with `.\tasks.ps1 lint; if ($?) { .\tasks.ps1 test }`.
- `curl` is an alias for Invoke-WebRequest there; use `curl.exe`.
- Passing JSON to native commands (docker, curl.exe) from PowerShell mangles quotes or adds a BOM;
  use Git Bash or `Invoke-RestMethod` for that.
- Pre-commit hooks run on every commit (whitespace, private keys, ruff, mypy). CI runs the same
  checks via `.github/workflows/ci.yml`.

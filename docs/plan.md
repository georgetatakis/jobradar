# JobRadar: Build Plan

A self-hosted job finder for entry-level backend / software engineering roles.
A local LLM on the RTX 3090 desktop runs on a schedule, pulls postings from job sources,
scores and tags each one, and loads them into MySQL. A web app shows them, filters them,
and (later) tracks applications and drafts cover-letter wording.

## Does this work? Yes, with one correction

The "AI scanning the internet" is really two parts, and keeping them separate is what makes
the project look like real backend work:

1. **Collectors** (plain Python) fetch postings from job APIs and public job-board feeds.
   Deterministic, testable, cheap.
2. **Classifier** (local LLM via Ollama on the 3090) reads each posting and returns structured
   JSON: seniority, workplace type, salary range, stack, "fits me?" score, reason.

An LLM browsing the web on its own would be slow, flaky and hard to test. An ETL pipeline
with an LLM step in the middle is what backend teams actually build, and it's what interviewers
want to hear you explain.

### Where jobs come from (legal sources only)

LinkedIn and Indeed forbid scraping in their terms and actively block it. Don't build on them.
Use these instead:

| Source | Access | Notes |
|---|---|---|
| Greenhouse job boards | Public JSON API, no key | `boards-api.greenhouse.io/v1/boards/{company}/jobs` — thousands of tech companies |
| Lever job boards | Public JSON API, no key | `api.lever.co/v0/postings/{company}` |
| Ashby job boards | Public JSON API, no key | Popular with startups |
| Adzuna | Free API key | Aggregator, has salary data, US coverage |
| USAJobs | Free API key | Federal tech roles |
| Remotive / RemoteOK | Public API | Remote-only roles |
| JSearch (RapidAPI) | Free tier, paid above | Pulls from Google for Jobs, which includes LinkedIn/Indeed listings legally |

Greenhouse + Lever + Ashby alone cover most of the companies hiring junior Python devs.
You keep a `companies.yaml` list and the collector walks it.

## Architecture

```
┌──────────────── 3090 desktop (always on) ────────────────┐
│                                                          │
│  Scheduler (asyncio loop, every 6h)                      │
│     │                                                    │
│     ▼                                                    │
│  Collectors ──► raw_postings (MySQL) ──► Normalizer      │
│  (Greenhouse, Lever, Adzuna…)            (dedupe, clean) │
│                                               │          │
│                                               ▼          │
│                               Classifier (Ollama, Qwen)  │
│                                               │          │
│                                               ▼          │
│                                          jobs (MySQL)    │
│                                               │          │
│  FastAPI  ◄───────────────────────────────────┘          │
│     │                                                    │
└─────┼────────────────────────────────────────────────────┘
      ▼
  React frontend (browser, any device on your network)
```

Everything runs in Docker Compose: `mysql`, `api`, `worker`, `web`, plus `ollama` with
GPU access through Docker Desktop's NVIDIA support.

## Stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.12 | Your target job |
| API | FastAPI + Pydantic v2 | Most-requested Python API framework in junior backend postings; auto OpenAPI docs |
| DB | MySQL 8 | You asked for it |
| DB access | SQLAlchemy 2.0 + Alembic migrations | Shows you know ORMs *and* migrations; write raw SQL for reports so you show SQL too |
| HTTP | httpx (async) | |
| Scheduler | Plain asyncio loop inside the worker | One job on one interval; no dependency needed |
| Local LLM | Ollama + Qwen2.5 14B Instruct (Q4) | Fits in 24 GB VRAM with room; good at JSON output. Llama 3.1 8B as fallback |
| Frontend | React + TypeScript + Vite + Tailwind + TanStack Query | Most common pairing in job postings; TS shows discipline |
| Tests | pytest, pytest-asyncio, testcontainers (real MySQL in tests) | |
| Quality | ruff, mypy, pre-commit | |
| CI | GitHub Actions: lint, type-check, test | Recruiters do look at the green check |

## Agent setup

```
            Lead engineer — main session, Opus
   plans · splits tasks · decides ambiguous calls · reviews
        │            │             │             │
   database      ingestion      backend       frontend
   (Sonnet)      (Sonnet)       (Sonnet)      (Sonnet)
```

- Start each session with `claude`, then `/model opus`. That session is the lead.
- The lead owns the design calls: schema shape, API contract (OpenAPI), prompt design for the
  classifier. Workers implement those decisions; they don't make them.
- Workers get small tasks with named files and a done-check. Stuck on a decision → report back.
- Order per phase: lead designs → database → (ingestion, backend, frontend in parallel, each in
  its own git worktree) → lead reviews each branch → you read the diff → PR → CI green → merge.
- The lead reviews; you still read every diff. You have to be able to explain all of it in an interview.

## Database (v1)

```sql
companies        (id, name, ats_type, ats_slug, active, created_at)
raw_postings     (id, source, source_job_id, payload JSON, fetched_at,
                  UNIQUE(source, source_job_id))
jobs             (id, raw_posting_id FK, company_id FK, title, location,
                  workplace_type ENUM('remote','hybrid','onsite','unknown'),
                  seniority ENUM('intern','entry','mid','senior','unknown'),
                  salary_min, salary_max, salary_currency,
                  description_text, url, posted_at,
                  fit_score TINYINT, fit_reason TEXT, tags JSON,
                  status ENUM('new','seen','hidden','saved'),
                  created_at, updated_at)
search_profiles  (id, name, keywords JSON, exclude_keywords JSON,
                  seniority JSON, workplace JSON, min_salary, active)
pipeline_runs    (id, started_at, finished_at, source, fetched, inserted,
                  classified, errors, status)
```

v2 adds:
```sql
applications     (id, job_id FK NULL UNIQUE, company, title, url, location,
                  status ENUM('applied','screening','interviewing','offer',
                  'rejected','withdrawn','ghosted'), applied_on, salary_asked,
                  salary_currency, cover_letter, contact_name, notes,
                  next_step, next_step_date)
application_events (id, application_id FK, from_status, to_status, occurred_at)
jobs.status      gains 'applied', set only by creating an application
```

The "applied jobs is a different database" idea becomes a different **table** in the same
database with a foreign key to `jobs`. That's the normal design and it lets you write
joins like "response rate by company size" for your portfolio.

## Phases

### Phase 0 — Setup (1–2 days)
- [x] Repo, Docker Compose with MySQL, FastAPI hello-world, Vite app
- [x] ruff, mypy, pytest, pre-commit, GitHub Actions
- [x] CLAUDE.md, `docs/prompts.md`, `.claude/agents/`
- [x] Install Ollama on the 3090, pull `qwen2.5:14b`, confirm JSON output works

Commit conventions are defined in CLAUDE.md (Rules → Commit messages).

### Phase 1 — Data pipeline (the core, ~1 week)
- [x] Alembic migrations for v1 tables
- [x] Greenhouse collector + tests with recorded fixtures
- [x] Lever, Ashby collectors
- [ ] Adzuna collector
- [x] Normalizer: HTML → text, dedupe across sources (company + normalized title + location)
- [x] Keyword pre-filter (drop "Senior", "Staff", "Principal", "10+ years" before the LLM sees them)
- [x] Classifier: prompt + Pydantic schema, retries on bad JSON, store fit_score + reason
- [ ] Worker as a plain asyncio loop (every 6 hours, no overlapping runs), `pipeline_runs` logging
  <!-- shortcut: one fixed interval for all sources; switch to APScheduler when sources need different schedules or cron-style times. -->
- [x] CLI: `python -m jobradar run --source greenhouse` for manual runs

**Done when:** worker runs unattended for 48 hours and `jobs` has a few hundred classified rows.

### Phase 2 — API (~3–4 days)
- [x] `GET /jobs` with filters: q, seniority, workplace, min_salary, min_fit, status, pagination
- [x] `GET /jobs/{id}`, `PATCH /jobs/{id}` (status)
- [x] `GET /search-profiles` (read-only)
  <!-- shortcut: no POST/PUT; run.py re-syncs config/search_profiles.yaml every run and the pipeline reads the YAML, so API edits would be lost. Add writes once the DB becomes the source of truth. -->
- [x] `GET /pipeline/runs` (health page)
- [x] API tests against a real MySQL container

### Phase 3 — Frontend (~1 week)
- [x] `tokens.css` from `design/DESIGN.md` + one sample page (header, one job card, radar-ring
  fit score). **Stop for approval before building other screens.**
- [x] Job list with filter sidebar, fit-score badge, workplace/seniority chips
- [x] Job detail panel, "Open posting" link, Save / Hide
- [x] Search profiles view (read-only, matches the API)
- [x] Pipeline status page

**Done when:** every screen is usable at 390px phone width.

### Phase 4 — Application tracker (v2)
- [x] `applications` + `application_events` tables
- [ ] "Did you apply?" button on job detail → creates application
- [ ] Tracker board (columns by status) + simple stats
- [x] CSV export

### Phase 5 — Qualification matcher + cover-letter lines (v3)
- [ ] `profile/experience.md`: your projects and experience (pulled from the Road to SWE project)
- [ ] LLM extracts qualifications from the description as a list
- [ ] For each qualification, LLM writes 3 phrasings using only facts from `experience.md`
- [ ] Hard rule: never invent experience; flag qualifications you don't meet instead

### Phase 6 — Portfolio polish
- [ ] README with architecture diagram, screenshots, "why I built it"
- [ ] Short demo video / GIF
- [ ] Write-up of one hard problem (dedupe or LLM JSON reliability)

### Backlog
- [ ] Apply seniority, workplace and min salary from search profiles in the prefilter

## Risks

- **LLM output drift:** enforce JSON with Ollama's `format` param + Pydantic validation; retry, then mark `unclassified`.
- **Rate limits / bans:** respect each API's limits, cache, run every 2h not every minute.
- **Scope creep:** Phases 4–5 don't start until Phase 3 is deployed and you're using it daily.
- **Desktop sleep:** disable sleep on the 3090 box; Docker `restart: unless-stopped`.

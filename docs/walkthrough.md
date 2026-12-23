# JobRadar walkthrough

A short tour of the project as of 2026-12-06 (Phase 1, after C3).

## What it does today
One command reads `config/companies.yaml` (10 Greenhouse companies), calls Greenhouse's public JSON API
for each, validates every job with Pydantic, and stores the untouched payload in MySQL (`raw_postings`),
logging the run in `pipeline_runs`. Running it again doesn't duplicate rows. That's it so far: nothing writes
to `jobs` yet (no normalizing, dedupe, prefilter or LLM), the API only has `/health`, and the React app is
the Vite starter. Ashby is merged and Lever is in review, but the run command is only wired to Greenhouse.

## How a job flows through the system
1. **CLI entry:** `backend/jobradar/__main__.py` parses `--source` and calls `run()`.
2. **Load config:** `backend/jobradar/config.py` reads `companies.yaml` and validates it with Pydantic.
3. **Sync companies:** `backend/jobradar/pipeline/run.py` upserts each company into `companies`
   (name cleaned by `pipeline/normalize.py`), then starts a `pipeline_runs` row.
4. **Fetch:** `backend/jobradar/collectors/http.py` `get_json()` makes the HTTP call: real User-Agent,
   retries on 429/5xx/network errors with `Retry-After` or exponential backoff, raises `CollectorError`.
5. **Validate:** `backend/jobradar/collectors/greenhouse.py` checks each item against `GreenhouseJob`
   (id, title, url, updated_at). Bad items are counted and skipped; good ones become a `CollectedPosting`
   carrying the raw payload.
6. **Store:** `backend/jobradar/db/repositories.py` `RawPostingRepository.upsert()` runs
   `INSERT … ON DUPLICATE KEY UPDATE` on `(source, source_job_id)`. A SHA-256 hash of the payload tells it
   whether the posting changed.
7. **Finish:** `run.py` marks the run `success`, `partial` or `failed` with counts.

## Folder map
| Folder | What lives there |
|---|---|
| `.claude/agents/` | Instructions for the 4 worker agents (database, ingestion, backend, frontend) |
| `.github/workflows/` | CI: lint, type-check, tests on every PR |
| `backend/jobradar/api/` | FastAPI app (only `/health` for now) |
| `backend/jobradar/collectors/` | One module per job source, plus the base class and shared HTTP helper |
| `backend/jobradar/pipeline/` | Run orchestration and normalizing; dedupe, prefilter, classifier go here next |
| `backend/jobradar/db/` | SQLAlchemy models, session factory, repositories |
| `backend/migrations/` | Alembic migrations (one so far: the v1 schema) |
| `backend/tests/` | pytest suite and recorded Greenhouse JSON fixture |
| `config/` | `companies.yaml`, the list of companies to collect from |
| `design/` | Visual design direction for the frontend |
| `docs/` | Project docs like this one |
| `frontend/` | Vite + React + TS + Tailwind starter and `styles/tokens.css` |

## The 10 files to read, in order
1. **`docs/plan.md`**: architecture and phases. *Key idea:* collectors (plain Python) and the classifier (LLM) are
   separate on purpose; it's an ETL pipeline, not an AI browsing the web.
2. **`config/companies.yaml`**: what gets collected. *Key idea:* input is config, not code; adding a company
   is one line.
3. **`backend/jobradar/__main__.py`**: the CLI. *Key idea:* exit code 1 if any run failed, so a scheduler or
   CI can notice.
4. **`backend/jobradar/config.py`**: YAML loading. *Key idea:* Pydantic validates the input at the boundary;
   bad files fail with a clear `ValueError`.
5. **`backend/jobradar/collectors/base.py`**: `BaseCollector`, `CollectedPosting`. *Key idea:* every source
   implements the same interface, `collect(company) -> CollectionResult`.
6. **`backend/jobradar/collectors/http.py`**: `get_json`. *Key idea:* the retry logic. 4xx fails fast;
   429, 5xx and network errors back off. `sleep` is injectable so tests don't wait.
7. **`backend/jobradar/collectors/greenhouse.py`**: first real collector. *Key idea:* one bad item is
   skipped and counted; a bad response shape fails the whole company.
8. **`backend/jobradar/pipeline/run.py`**: the orchestrator. *Key idea:* the run is logged before work starts,
   commits per company, and a crash still records a `failed` run before re-raising.
9. **`backend/jobradar/db/repositories.py`**: the upserts. *Key idea:* the ODKU + hash trick, and why
   `payload_hash` has to be assigned last.
10. **`backend/migrations/versions/3f9c1a7b2d40_v1_schema.py`**: the schema. *Key idea:* every index matches
    a future query, and the `raw_postings.job_id` FK is added after `jobs` exists because the two tables
    reference each other.

## The database
- **`companies`**: one row per employer; unique on `normalized_name` and on `(ats_type, ats_slug)`.
- **`raw_postings`**: the untouched API payload; unique on `(source, source_job_id)`; `outcome` will record
  what happened to it (job, duplicate, filtered, error).
- **`jobs`**: the cleaned, classified posting (title, seniority, workplace, salary, fit_score, fit_reason,
  tags, status); unique on `dedupe_key`. Empty for now.
- **`search_profiles`**: saved filters (keywords, excludes, seniority, workplace, min salary). Unused so far.
- **`pipeline_runs`**: one row per source per run, with counts and status.

**How they connect:** `jobs.company_id → companies.id`, `jobs.raw_posting_id → raw_postings.id` (1:1), and
`raw_postings.job_id → jobs.id` back again (set both for the posting that became the job and for its
duplicates). `search_profiles` and `pipeline_runs` stand alone.

## How to run and check it
```powershell
docker compose up -d
.\tasks.ps1 migrate
.\tasks.ps1 run --source greenhouse     # or --source all
.\tasks.ps1 lint; if ($?) { .\tasks.ps1 test }
docker compose exec mysql mysql -u <user> -p jobradar   # user from .env
```
```sql
SHOW TABLES;
SELECT COUNT(*) FROM raw_postings;                      -- run twice, count must not double
SELECT source, COUNT(*) FROM raw_postings GROUP BY source;
SELECT id, name, ats_slug FROM companies;
SELECT id, source, status, fetched, inserted, errors, error_message
  FROM pipeline_runs ORDER BY started_at DESC LIMIT 10;
SELECT source_job_id, JSON_UNQUOTE(payload->'$.title') AS title
  FROM raw_postings LIMIT 10;
```

## Where we are (2026-12-06)
- **Done in docs/plan.md:** all of Phase 0 and the v1 Alembic migrations.
- **Done but not ticked yet:** Greenhouse collector (PR #4) and Ashby collector (PR #5).
- **In review:** PR #6, Lever collector.
- **C4 (normalizer, dedupe, prefilter):** not started. Next step is the lead proposing the dedupe rule and the
  prefilter word list.
- **Cleanup:** merged branches (`phase-0`, `chore/commit-rules`, `feat/schema`, `feat/greenhouse`,
  `feat/ashby`) can be deleted; `origin/feat/lever` looks like a leftover duplicate of PR #6's branch; the
  `../jobradar-ashby` worktree can go now that Ashby is merged.

## 5 interview questions
1. **"What happens if you run the collector twice?"** Inserts are upserts on the unique key
   `(source, source_job_id)`. MySQL returns rowcount 1 for a new row and 2 for an update, so only real inserts
   are counted. If the payload's SHA-256 hash changed, the new payload is stored and `processed_at`/`outcome`
   are reset so it gets reprocessed.
2. **"How do you handle rate limits and flaky APIs?"** `get_json` retries 429, 5xx and network errors up to
   3 times, waiting for `Retry-After` or `2^attempt` seconds, capped at 60. Other 4xx errors fail immediately
   because retrying won't help. One failing company is logged and skipped; the run continues.
3. **"Why store the raw payload instead of just the cleaned job?"** So the normalizer and classifier can be
   re-run when rules or prompts change, without re-fetching and hitting rate limits. It's also an audit trail
   of exactly what the API returned.
4. **"How do you know if a run failed?"** Every run writes a `pipeline_runs` row first (`running`), then
   updates it to `success`, `partial` (some errors) or `failed` (every company failed, or it crashed). On a
   crash, `run.py` rolls back, records `failed` with the error, and re-raises; the CLI exits 1.
5. **"Why test against real MySQL instead of SQLite?"** The code relies on MySQL-specific features:
   `ON DUPLICATE KEY UPDATE`, `LAST_INSERT_ID(id)`, native ENUMs, JSON columns and a FULLTEXT index. SQLite
   would fail or behave differently, so tests start a real MySQL 8 with testcontainers.

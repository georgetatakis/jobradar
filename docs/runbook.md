# RUNBOOK: step by step

Follow these in order. Don't skip the "You review" parts.

---

## Part A: One-time setup (≈1 hour)

### A1. Install the tools
Check each one prints a version. Install whatever's missing.
```
git --version
python --version        # 3.12+
node -v                 # done
docker --version        # Docker Desktop on Windows/Mac
gh --version            # GitHub CLI
nvidia-smi              # NVIDIA driver; Docker Desktop passes the GPU through WSL2
claude --version
```
Then:
```
gh auth login           # sign in to GitHub
claude update           # newest Claude Code
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned   # once, so .\tasks.ps1 can run
```
Ollama runs in Docker as the `ollama` compose service, not as the Windows app (the app lost the
GPU and fell back to CPU). Quit the Windows app if it is installed, so it doesn't hold port 11434.
Models are stored in `%USERPROFILE%\.ollama` on the host and mounted into the container.
```
docker compose up -d ollama
docker compose exec ollama ollama pull qwen2.5:14b
docker compose exec ollama ollama ps      # after a first request: PROCESSOR must say 100% GPU
```
Confirm Ollama returns JSON. From the host it is `localhost:11434`; from other compose
services it is `http://ollama:11434`:
```
Invoke-RestMethod localhost:11434/api/generate -Method Post -ContentType application/json `
  -Body '{"model":"qwen2.5:14b","prompt":"Return JSON with key ok=true","format":"json","stream":false}'
```
Don't test this with `docker run ... curl -d '{...}'` from PowerShell 5.1: it mangles the quotes.
Use Git Bash for that.

Once Phase 0 is merged, a fresh clone needs:
```
Copy-Item .env.example .env          # then change the passwords
py -3.12 -m venv backend\.venv
cd backend; .venv\Scripts\python.exe -m pip install -e ".[dev]"; .venv\Scripts\pre-commit.exe install; cd ..
cd frontend; npm ci; cd ..
```

### A2. Create the repo
```
gh repo create jobradar --public --clone
cd jobradar
```
Unzip `jobradar-starter.zip` and copy its contents into this folder, including the hidden
`.claude/` folder. Then:
```
git add .
git commit -m "chore: project plan, rules and agent definitions"
git push -u origin main
```

### A3. Install Ponytail (optional)
Start `claude`, then send these as two separate messages:
```
/plugin marketplace add DietrichGebert/ponytail
```
```
/plugin install ponytail@ponytail
```
Exit with `/exit`.

### A4. Start the lead session
```
claude
/model opus
```
The `/agents` wizard has been removed. Check that `.claude/agents/` holds `database.md`,
`ingestion.md`, `backend.md` and `frontend.md`. If any are missing, the folder didn't copy. Fix that first.

---

## Part B: Phase 0, scaffolding (one session)

Phase 1 needs a working project skeleton first.

**Prompt the lead:**
> Read CLAUDE.md and docs/plan.md. Plan Phase 0 as a list of small tasks, each assigned to one agent,
> with the files it touches and how we check it's done. Show me the list. Don't start yet.

**You review:** does the list cover Docker Compose (MySQL), FastAPI hello-world, Vite app,
ruff/mypy/pytest, pre-commit, GitHub Actions and `tasks.ps1`? Ask for changes if not.

**Then:**
> Go. Delegate each task to its agent, one at a time. Review each result against the checklist
> in CLAUDE.md before moving to the next. Work on a branch called `phase-0`.

**You check:**
```
docker compose up -d
curl.exe localhost:8000/health                      # {"status":"ok"}
.\tasks.ps1 lint; if ($?) { .\tasks.ps1 test }      # both pass
.\tasks.ps1 migrate                                 # exits 0 (no tables yet)
```
Open `localhost:5173`. The Vite page should load.

**Ship it:**
```
gh pr create --fill
```
Wait for GitHub Actions to go green, then merge on GitHub and `git checkout main && git pull`.

---

## Part C: Phase 1, data pipeline

Do each step as its own branch → PR → merge. Same loop every time:

> **The loop:** lead plans the step → workers build → lead reviews → **you review** → PR → CI green → merge → check the box in docs/plan.md

### C1. Schema (lead designs, database agent builds)
> Design the v1 schema from docs/plan.md. Show me the tables, columns, indexes and why. Don't write
> code yet.

**You review the design.** Can you explain why each index exists? If not, ask.
> Approved. Have the database agent write the Alembic migration and models on branch
> `feat/schema`, with up/down migration tests.

**You check:** `.\tasks.ps1 migrate`, then open MySQL and run `SHOW TABLES;` and `DESCRIBE jobs;`.

### C2. Greenhouse collector (ingestion agent)
> Have the ingestion agent build BaseCollector and the Greenhouse collector on branch
> `feat/greenhouse`. Seed companies.yaml with 10 Greenhouse companies that hire junior
> Python devs. Tests use a recorded fixture.

**You check:**
```
python -m jobradar run --source greenhouse
```
Then in MySQL: `SELECT COUNT(*) FROM raw_postings;`. Run it twice. The count must not double.

### C3. Lever + Ashby collectors (ingestion agent)
These can run **in parallel**. Set up worktrees:
```
git worktree add ../jobradar-lever -b feat/lever
git worktree add ../jobradar-ashby -b feat/ashby
```
Open a terminal in each, run `claude`, and give each tab one collector. Same checks as C2.

### C4. Normalizer + dedupe + keyword prefilter (lead plans, ingestion builds)
This step has ambiguous parts (what counts as a duplicate?), so the lead decides the rules first:
> Propose the dedupe rule and the prefilter word list. Show examples of what gets dropped.

**You check:** pick 5 rows from `jobs` and confirm none are senior roles or duplicates.

### C5. LLM classifier (lead writes the prompt, ingestion builds)
> Design the classifier prompt and the Pydantic output schema. Show me 3 sample outputs
> from real postings using Ollama before building it into the pipeline.

**You review:** do the fit scores make sense to you? Tune the prompt now; it's cheap here.
> Have the ingestion agent wire it in with retries and the `unclassified` fallback.

**You check:** `SELECT title, seniority, workplace_type, fit_score, fit_reason FROM jobs LIMIT 20;`
Read the reasons. Wrong ones mean the prompt needs another pass.

### C6. Adzuna collector + worker scheduler (ingestion agent)
Get a free Adzuna API key and put it in `.env`. Then:
> Add the Adzuna collector and the APScheduler worker running every 2 hours, logging to
> pipeline_runs.

**You check:** `docker compose up -d` and leave it running.

### C7. Phase 1 done-check
After 48 hours:
```
SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT 10;   -- no failed runs
SELECT COUNT(*) FROM jobs WHERE fit_score IS NOT NULL;           -- a few hundred
```
Ask the lead:
> Run /ponytail-audit (or review the whole backend against CLAUDE.md). List anything to fix
> before Phase 2.

Fix what matters, merge, and check off Phase 1 in docs/plan.md.

---

## What you review every time (before any PR)

1. `git diff main...HEAD`. Read every file that changed.
2. For any function you can't explain, ask: *"Explain this like I'm in an interview."*
3. Tests pass locally and they test real behavior, not just "it runs."
4. No secrets in the diff (`.env` never committed).
5. The diff only touches what the task said.
6. You ran it and saw it work with your own eyes.

---

## Part D: Next

Phase 2 (API) → Phase 3 (frontend, send the Pinterest refs before this) → Phase 4 (tracker).
Same loop. Start each phase with:
> Read docs/plan.md. Plan Phase N as small tasks per agent. Show me before starting.

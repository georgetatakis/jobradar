---
name: ingestion
description: Owns job collection and the classification pipeline. Use for collectors (Greenhouse, Lever, Ashby, Adzuna, etc.), normalization, dedupe, keyword prefilter, the Ollama classifier, and the scheduled worker.
model: sonnet
---
You own `backend/jobradar/collectors/`, `pipeline/`, `llm/` and `worker.py`.

- Every collector subclasses BaseCollector and returns validated Pydantic models.
- Only official APIs and public job-board endpoints. Never scrape sites whose terms forbid it.
- Save raw payloads to `raw_postings` before transforming. Upserts must be idempotent.
- LLM output is validated with Pydantic; retry twice, then mark `unclassified`. A bad posting never stops a run.
- Log counts to `pipeline_runs` for every run.
- Tests use recorded fixtures and a mocked LLM. No live network in tests.
- If you need a schema change, stop and describe it for the `database` agent.

"""Rerun the classifier on a fixed set of postings and compare prompt versions.

Posting ids live in scripts/eval_jobs.txt (raw_postings.id, one per line, '#' comments).
Results go to scripts/eval_results/<prompt_name>.json (gitignored).

Run from backend/ with the repo's .env loaded (tasks.ps1 has no passthrough for arbitrary
commands, so load it yourself; same rules as tasks.ps1: skip comments, don't override):

    Get-Content ..\\.env | Where-Object { $_ -match '^\\s*[^#].*=' } | ForEach-Object {
        $k, $v = $_.Split('=', 2); [Environment]::SetEnvironmentVariable($k.Trim(), $v.Trim()) }
    .venv\\Scripts\\python scripts\\eval_classifier.py run classify_v2
    .venv\\Scripts\\python scripts\\eval_classifier.py run classify_v3
    .venv\\Scripts\\python scripts\\eval_classifier.py compare classify_v2 classify_v3

Needs DATABASE_URL (read-only use) and Ollama (OLLAMA_URL, OLLAMA_MODEL).
"""

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from jobradar.db.models import Company, Job, RawPosting
from jobradar.db.session import make_sessionmaker
from jobradar.llm.client import (
    LLMOutputError,
    OllamaUnavailableError,
    make_ollama_client,
    ollama_model,
)
from jobradar.pipeline.classify import (
    apply_classification,
    classify_job,
    compute_facts,
    load_prompt,
)
from jobradar.pipeline.normalize import normalize

SCRIPTS_DIR = Path(__file__).resolve().parent
IDS_PATH = SCRIPTS_DIR / "eval_jobs.txt"
RESULTS_DIR = SCRIPTS_DIR / "eval_results"


def parse_ids(text: str) -> list[int]:
    ids: list[int] = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            ids.append(int(line))
    return ids


async def _run(prompt_name: str) -> int:
    ids = parse_ids(IDS_PATH.read_text(encoding="utf-8"))
    system, version = load_prompt(prompt_name)
    model = ollama_model()
    sessionmaker = make_sessionmaker()
    results: list[dict[str, Any]] = []
    exit_code = 0
    try:
        async with make_ollama_client() as client, sessionmaker() as session:
            for raw_id in ids:
                raw = await session.get(RawPosting, raw_id)
                if raw is None:
                    results.append({"raw_id": raw_id, "error": "not found"})
                    print(f"{raw_id}: not found")
                    continue
                company = await session.get(Company, raw.company_id) if raw.company_id else None
                n = normalize(raw.source, raw.payload)
                job = Job(
                    title=n.title,
                    location=n.location,
                    workplace_type=n.workplace_type,
                    description_text=n.description_text,
                )
                entry: dict[str, Any] = {
                    "raw_id": raw_id,
                    "company": company.name if company else "",
                    "title": n.title,
                    "location": n.location,
                }
                compute_facts(job)
                try:
                    c = await classify_job(client, model, job, system=system)
                except LLMOutputError as exc:
                    entry["error"] = str(exc)
                    print(f"{raw_id}: {entry['company']} / {n.title}: LLM error")
                except OllamaUnavailableError as exc:
                    print(f"Ollama unavailable, stopping: {exc}", file=sys.stderr)
                    exit_code = 1
                    break
                else:
                    apply_classification(job, c, datetime.now(UTC))
                    entry["model"] = c.model_dump(mode="json")
                    entry["final"] = {
                        "seniority": job.seniority.value,
                        "workplace_type": job.workplace_type.value,
                        "fit_score": job.fit_score,
                        "fit_reason": job.fit_reason,
                        "tags": job.tags,
                        "salary_min": job.salary_min,
                        "salary_max": job.salary_max,
                        "salary_currency": job.salary_currency,
                    }
                    print(f"{raw_id}: {entry['company']} / {n.title}: fit {job.fit_score}")
                results.append(entry)
    finally:
        await sessionmaker.kw["bind"].dispose()
    if exit_code == 0:
        RESULTS_DIR.mkdir(exist_ok=True)
        out = {
            "prompt_version": version,
            "model": model,
            "run_at": datetime.now(UTC).isoformat(),
            "results": results,
        }
        path = RESULTS_DIR / f"{prompt_name}.json"
        path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"wrote {path}")
    return exit_code


def _cut(s: str, n: int) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


def _salary(f: dict[str, Any]) -> str:
    lo, hi = f.get("salary_min"), f.get("salary_max")
    if lo is None and hi is None:
        return "—"
    return "–".join(f"{round(v / 1000)}k" if v is not None else "?" for v in (lo, hi))


def _pair(a: str, b: str) -> str:
    return a if a == b else f"{a} → {b}"


def compare_tables(ids: list[int], a: dict[str, Any], b: dict[str, Any]) -> str:
    """Markdown comparison of two result files, rows in `ids` order."""
    ra = {r["raw_id"]: r for r in a["results"]}
    rb = {r["raw_id"]: r for r in b["results"]}
    cols = ["seniority", "fit", "salary", "tags"]
    changed = dict.fromkeys(cols, 0)
    lines = [
        "| raw | company | title | location | seniority | fit | salary | tags |",
        "|---|---|---|---|---|---|---|---|",
    ]
    reasons: list[str] = []
    for i in ids:
        x, y = ra.get(i, {}), rb.get(i, {})
        meta = x or y
        fa, fb = x.get("final"), y.get("final")
        cells = [
            str(i),
            meta.get("company", "?"),
            _cut(meta.get("title", "?"), 40),
            _cut(meta.get("location") or "—", 20),
        ]
        if fa is None or fb is None:
            cells += ["error / missing"] * 4
        else:
            vals = {
                "seniority": (fa["seniority"], fb["seniority"]),
                "fit": (str(fa["fit_score"]), str(fb["fit_score"])),
                "salary": (_salary(fa), _salary(fb)),
                "tags": (", ".join(fa["tags"]), ", ".join(fb["tags"])),
            }
            for col, (va, vb) in vals.items():
                changed[col] += va != vb
                # cut each side, not the pair, so a change is never truncated away
                cells.append(_pair(_cut(va, 40), _cut(vb, 40)) if col == "tags" else _pair(va, vb))
            if abs(fa["fit_score"] - fb["fit_score"]) >= 10:
                reasons.append(
                    f"| {i} | {fa['fit_score']}: {fa['fit_reason']} | "
                    f"{fb['fit_score']}: {fb['fit_reason']} |"
                )
        lines.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
    out = "\n".join(lines)
    if reasons:
        out += (
            "\n\n| raw | "
            + a["prompt_version"]
            + " | "
            + b["prompt_version"]
            + " |\n|---|---|---|\n"
        )
        out += "\n".join(reasons)
    out += "\n\nrows changed: " + ", ".join(f"{c} {n}" for c, n in changed.items())
    return out


def _compare(name_a: str, name_b: str) -> int:
    ids = parse_ids(IDS_PATH.read_text(encoding="utf-8"))
    a, b = (
        json.loads((RESULTS_DIR / f"{n}.json").read_text(encoding="utf-8"))
        for n in (name_a, name_b)
    )
    print(compare_tables(ids, a, b))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else None)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run", help="classify the eval set").add_argument("prompt_name")
    cmp_ = sub.add_parser("compare", help="compare two result files")
    cmp_.add_argument("a")
    cmp_.add_argument("b")
    args = parser.parse_args()
    if args.cmd == "run":
        return asyncio.run(_run(args.prompt_name))
    return _compare(args.a, args.b)


if __name__ == "__main__":
    sys.exit(main())

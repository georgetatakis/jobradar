import importlib.util
from pathlib import Path
from typing import Any

_spec = importlib.util.spec_from_file_location(
    "eval_classifier", Path(__file__).resolve().parents[1] / "scripts" / "eval_classifier.py"
)
assert _spec and _spec.loader
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)


def test_parse_ids() -> None:
    text = "# header\n5837  # job 159\n\n   \n580\n# 99\n"
    assert ev.parse_ids(text) == [5837, 580]


def _result(
    raw_id: int, fit: int, sal: tuple[int | None, int | None], tags: list[str]
) -> dict[str, Any]:
    return {
        "raw_id": raw_id,
        "company": "Acme",
        "title": "Engineer",
        "location": "Remote",
        "final": {
            "seniority": "entry",
            "fit_score": fit,
            "fit_reason": f"why{fit}",
            "salary_min": sal[0],
            "salary_max": sal[1],
            "tags": tags,
        },
    }


def test_compare_tables() -> None:
    a = {
        "prompt_version": "v2-x",
        "results": [_result(1, 40, (None, None), ["a"]), _result(2, 50, (None, None), ["a"])],
    }
    b = {
        "prompt_version": "v3-x",
        "results": [_result(1, 70, (120000, 150000), ["a"]), _result(2, 50, (None, None), ["a"])],
    }
    out = ev.compare_tables([1, 2], a, b)
    assert "| 1 | Acme | Engineer | Remote | entry | 40 → 70 | — → 120k–150k | a |" in out
    assert "| 2 | Acme | Engineer | Remote | entry | 50 | — | a |" in out
    assert "| 1 | 40: why40 | 70: why70 |" in out
    assert "| 2 | 50: why50" not in out
    assert "rows changed: seniority 0, fit 1, salary 1, tags 0" in out

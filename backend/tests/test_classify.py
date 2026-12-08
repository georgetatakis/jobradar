from datetime import UTC, datetime

from jobradar.db.models import ClassificationStatus, Job, Seniority, WorkplaceType
from jobradar.llm.schemas import Classification
from jobradar.pipeline.classify import (
    _PROFILE,
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    apply_classification,
    build_user_message,
    load_prompt,
    mark_unclassified,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _cls(**kw: object) -> Classification:
    base: dict[str, object] = {
        "seniority": "entry",
        "workplace_type": "remote",
        "tags": ["Python"],
        "fit_score": 70,
        "fit_reason": "ok",
    }
    return Classification.model_validate(base | kw)


def _job(
    workplace: WorkplaceType = WorkplaceType.UNKNOWN,
    description: str = "d",
    location: str | None = None,
    title: str = "t",
) -> Job:
    return Job(
        title=title, description_text=description, workplace_type=workplace, location=location
    )


def test_salary_hour() -> None:
    job = _job()
    apply_classification(
        job, _cls(salary_min=20, salary_max=30, salary_period="hour", salary_currency="USD"), NOW
    )
    assert (job.salary_min, job.salary_max, job.salary_currency) == (41600, 62400, "USD")


def test_salary_month() -> None:
    job = _job()
    apply_classification(job, _cls(salary_min=3000, salary_max=4000, salary_period="month"), NOW)
    assert (job.salary_min, job.salary_max) == (36000, 48000)


def test_salary_year_and_none() -> None:
    job = _job()
    apply_classification(job, _cls(salary_min=70000, salary_max=90000, salary_period="year"), NOW)
    assert (job.salary_min, job.salary_max) == (70000, 90000)
    apply_classification(job, _cls(salary_min=70000, salary_max=90000), NOW)
    assert job.salary_min == 70000
    apply_classification(job, _cls(), NOW)
    assert job.salary_min is None


def test_salary_regex_wins_over_model() -> None:
    job = _job(description="Pay is $100,000 - $120,000 per year")
    apply_classification(
        job, _cls(salary_min=1, salary_max=2, salary_period="year", salary_currency="EUR"), NOW
    )
    assert (job.salary_min, job.salary_max, job.salary_currency) == (100000, 120000, "USD")


def test_cap_non_us_location() -> None:
    job = _job(location="Taiwan")
    apply_classification(job, _cls(fit_score=25), NOW)
    assert job.fit_score == 10
    assert "Capped at 10: located outside the US." in job.fit_reason


def test_cap_not_applied_when_already_low() -> None:
    job = _job(location="Taiwan")
    apply_classification(job, _cls(fit_score=5), NOW)
    assert job.fit_score == 5
    assert "Capped" not in job.fit_reason


def test_no_cap_us_or_missing_location() -> None:
    job = _job(location="New York, NY")
    apply_classification(job, _cls(fit_score=80), NOW)
    assert job.fit_score == 80
    job = _job()
    apply_classification(job, _cls(fit_score=80), NOW)
    assert job.fit_score == 80


def test_workplace_known_wins() -> None:
    job = _job(WorkplaceType.HYBRID)
    apply_classification(job, _cls(workplace_type="remote"), NOW)
    assert job.workplace_type == WorkplaceType.HYBRID


def test_workplace_filled_when_unknown() -> None:
    job = _job()
    apply_classification(job, _cls(workplace_type="remote"), NOW)
    assert job.workplace_type == WorkplaceType.REMOTE


def test_tags_trimmed_and_deduped() -> None:
    job = _job()
    names = [f"t{i}" for i in range(15)]
    job = _job(description="Python SQL " + " ".join(names))
    tags = ["Python", "python", "SQL"] + names
    apply_classification(job, _cls(tags=tags), NOW)
    assert job.tags[:2] == ["python", "sql"]
    assert len(job.tags) == 10


def test_applied_fields() -> None:
    job = _job()
    apply_classification(job, _cls(), NOW)
    assert job.seniority == Seniority.ENTRY
    assert job.classification_status == ClassificationStatus.CLASSIFIED
    assert job.prompt_version == PROMPT_VERSION
    assert job.classified_at == NOW


def test_mark_unclassified() -> None:
    job = _job()
    mark_unclassified(job, NOW)
    assert job.classification_status == ClassificationStatus.UNCLASSIFIED
    assert job.prompt_version == PROMPT_VERSION


def test_prompt_version_and_prompt() -> None:
    assert PROMPT_VERSION.startswith("classify_v4-")
    assert len(PROMPT_VERSION) <= 32
    assert _PROFILE in SYSTEM_PROMPT
    assert "{profile}" not in SYSTEM_PROMPT


def test_load_prompt_by_name() -> None:
    system, version = load_prompt("classify_v2")
    assert version.startswith("classify_v2-")
    assert "{profile}" not in system


def test_user_message_location_check() -> None:
    assert build_user_message(_job(location="New York, NY")).startswith("Location check: US\n")
    assert build_user_message(_job(location="Taiwan")).startswith(
        "Location check: outside the US\n"
    )
    assert build_user_message(_job()).startswith("Location check: unclear\n")


def _tags(description: str, tags: list[str]) -> list[str]:
    job = _job(description=description)
    apply_classification(job, _cls(tags=tags), NOW)
    return job.tags


def test_tags_must_appear_in_text() -> None:
    assert _tags("We use Go and Kafka.", ["python", "sql"]) == []
    assert _tags("We use Go and Kafka.", ["go", "kafka", "python"]) == ["go", "kafka"]
    assert _tags("We use Postgres.", ["postgresql"]) == ["postgresql"]
    assert _tags("We use Go.", ["golang"]) == ["go"]
    assert _tags("We use Postgres.", ["postgres", "postgresql"]) == ["postgresql"]
    assert _tags("We go above and beyond.", ["go"]) == []
    assert _tags("We use JavaScript.", ["java"]) == []
    assert _tags("We use C++.", ["c++"]) == ["c++"]


def _sen(model: str, description: str = "d", title: str = "t") -> Seniority:
    job = _job(description=description, title=title)
    apply_classification(job, _cls(seniority=model), NOW)
    return job.seniority


def test_seniority_rules() -> None:
    assert _sen("senior", "3+ years of experience") == Seniority.MID
    assert _sen("senior") == Seniority.UNKNOWN
    assert _sen("senior", title="Senior Software Engineer") == Seniority.SENIOR
    assert _sen("senior", "3+ years of experience", title="Senior Software Engineer") == (
        Seniority.MID
    )
    assert _sen("entry", "8+ years of experience") == Seniority.SENIOR
    assert _sen("mid", "2+ years of experience") == Seniority.ENTRY
    assert _sen("intern", "3+ years of experience") == Seniority.INTERN

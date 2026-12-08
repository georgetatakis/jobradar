from datetime import UTC, datetime

from jobradar.db.models import ClassificationStatus, Job, Seniority, WorkplaceType
from jobradar.llm.schemas import Classification
from jobradar.pipeline.classify import (
    _PROFILE,
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    apply_classification,
    build_user_message,
    compute_facts,
    load_prompt,
    mark_unclassified,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _cls(**kw: object) -> Classification:
    base: dict[str, object] = {"fit_score": 70, "fit_reason": "ok"}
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


def _facts(**kw: object) -> Job:
    job = _job(**kw)  # type: ignore[arg-type]
    compute_facts(job)
    return job


def test_seniority_intern_beats_years() -> None:
    job = _facts(title="Software Engineer Intern", description="5+ years of experience")
    assert job.seniority == Seniority.INTERN


def test_seniority_years_beat_senior_title() -> None:
    assert (
        _facts(title="Senior Engineer", description="3+ years of experience").seniority
        == Seniority.MID
    )
    assert _facts(description="2+ years of experience").seniority == Seniority.ENTRY
    assert _facts(description="8+ years of experience").seniority == Seniority.SENIOR


def test_seniority_senior_title_without_years() -> None:
    assert _facts(title="Senior Software Engineer").seniority == Seniority.SENIOR


def test_seniority_entry_words() -> None:
    assert _facts(title="Junior Backend Developer").seniority == Seniority.ENTRY
    assert _facts(description="This is an entry-level role.").seniority == Seniority.ENTRY
    assert _facts(description="We hire new grads.").seniority == Seniority.ENTRY
    assert _facts(description="Open to new graduates.").seniority == Seniority.ENTRY


def test_seniority_unknown() -> None:
    assert _facts().seniority == Seniority.UNKNOWN


def test_workplace_filled_only_when_unknown() -> None:
    assert _facts(description="This is a fully remote position.").workplace_type == (
        WorkplaceType.REMOTE
    )
    job = _facts(workplace=WorkplaceType.HYBRID, description="This is a fully remote position.")
    assert job.workplace_type == WorkplaceType.HYBRID


def test_salary_from_text() -> None:
    job = _facts(description="Pay is $100,000 - $120,000 per year")
    assert (job.salary_min, job.salary_max, job.salary_currency) == (100000, 120000, "USD")
    job = _facts()
    assert (job.salary_min, job.salary_max, job.salary_currency) == (None, None, None)


def test_tags_from_vocabulary() -> None:
    job = _facts(title="Backend Engineer", description="We use Python, Postgres and Kafka.")
    assert job.tags == ["python", "postgresql", "kafka"]
    assert _facts(description="We go above and beyond.").tags == []


def test_user_message_header() -> None:
    job = _facts(
        title="Junior Engineer",
        location="New York, NY",
        description="Remote. Salary $100,000 - $120,000 per year. We use Python.",
    )
    msg = build_user_message(job)
    lines = msg.split("\n")
    assert lines[:6] == [
        "Location check: US",
        "Seniority: entry",
        "Workplace: remote",
        "Salary: $100,000–$120,000/year",
        "Technologies named: python",
        "Title: Junior Engineer",
    ]


def test_user_message_not_stated_and_none() -> None:
    msg = build_user_message(_facts(title="Junior Engineer", location="Taiwan"))
    assert msg.startswith("Location check: outside the US\n")
    assert "Salary: not stated\n" in msg
    assert "Technologies named: none\n" in msg
    assert build_user_message(_facts()).startswith("Location check: unclear\n")


def test_salary_line_omitted_when_seniority_unknown() -> None:
    desc = "Salary $100,000 - $120,000 per year."
    assert "Salary:" not in build_user_message(_facts(description=desc))
    assert "Salary:" in build_user_message(_facts(title="Junior Engineer", description=desc))


def _intern(description: str = "d", location: str | None = None) -> Job:
    return _facts(title="Software Engineer Intern", description=description, location=location)


def test_cap_intern() -> None:
    job = _intern()
    apply_classification(job, _cls(fit_score=80), NOW)
    assert job.fit_score == 25
    assert job.fit_reason.endswith(" Capped at 25: internship.")
    job = _intern()
    apply_classification(job, _cls(fit_score=20), NOW)
    assert (job.fit_score, job.fit_reason) == (20, "ok")


def test_intern_open_to_recent_grads_not_capped() -> None:
    job = _intern("Recent graduates are eligible to apply.")
    apply_classification(job, _cls(fit_score=80), NOW)
    assert job.fit_score == 80
    for text in ("Open to new grad candidates.", "A recent graduate may apply."):
        job = _intern(text)
        apply_classification(job, _cls(fit_score=80), NOW)
        assert job.fit_score == 80
    job = _intern("Students graduating in 2027 only.")
    apply_classification(job, _cls(fit_score=80), NOW)
    assert job.fit_score == 25


def test_cap_non_intern_untouched() -> None:
    job = _facts(title="Junior Engineer")
    apply_classification(job, _cls(fit_score=80), NOW)
    assert (job.fit_score, job.fit_reason) == (80, "ok")


def test_cap_intern_outside_us_lowest_wins() -> None:
    job = _intern(location="Taiwan")
    apply_classification(job, _cls(fit_score=80), NOW)
    assert job.fit_score == 10
    assert "Capped at 10" in job.fit_reason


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


def test_apply_sets_only_fit_fields() -> None:
    job = _facts(title="Junior Engineer", description="Python. $90,000 - $100,000 per year")
    before = (job.seniority, job.workplace_type, job.tags, job.salary_min, job.salary_max)
    apply_classification(job, _cls(), NOW)
    assert (job.fit_score, job.fit_reason) == (70, "ok")
    assert (job.seniority, job.workplace_type, job.tags, job.salary_min, job.salary_max) == before
    assert job.classification_status == ClassificationStatus.CLASSIFIED
    assert job.prompt_version == PROMPT_VERSION
    assert job.classified_at == NOW


def test_mark_unclassified() -> None:
    job = _job()
    mark_unclassified(job, NOW)
    assert job.classification_status == ClassificationStatus.UNCLASSIFIED
    assert job.prompt_version == PROMPT_VERSION


def test_prompt_version_and_prompt() -> None:
    assert PROMPT_VERSION.startswith("classify_v5-")
    assert len(PROMPT_VERSION) <= 32
    assert _PROFILE in SYSTEM_PROMPT
    assert "{profile}" not in SYSTEM_PROMPT


def test_load_prompt_by_name() -> None:
    system, version = load_prompt("classify_v2")
    assert version.startswith("classify_v2-")
    assert "{profile}" not in system

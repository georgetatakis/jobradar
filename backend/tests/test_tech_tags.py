from jobradar.pipeline.tech_tags import TECH_TERMS, match_tags


def test_java_not_javascript() -> None:
    assert match_tags("We use JavaScript daily") == ["javascript"]
    assert match_tags("Java and JavaScript") == ["java", "javascript"]


def test_cpp_and_csharp() -> None:
    assert match_tags("C++ or C# experience") == ["c++", "c#"]


def test_dotnet() -> None:
    assert match_tags("Build services on .NET") == [".net"]
    assert match_tags("ASP.NET shop") == ["asp.net"]


def test_go_case_sensitive() -> None:
    assert match_tags("Backend in Go.") == ["go"]
    assert match_tags("we go above and beyond") == []


def test_golang_any_case() -> None:
    assert match_tags("experience with GOLANG") == ["go"]


def test_postgres_dedupes_with_postgresql() -> None:
    assert match_tags("Postgres, PostgreSQL, postgres") == ["postgresql"]


def test_order_by_first_appearance() -> None:
    assert match_tags("Docker, then Python, then SQL") == ["docker", "python", "sql"]


def test_cap_at_ten() -> None:
    text = "python java rust ruby php kotlin scala django flask fastapi mysql redis"
    assert len(match_tags(text)) == 10


def test_empty_when_no_tech() -> None:
    assert match_tags("We value teamwork and curiosity.") == []


def test_multiword_synonym() -> None:
    assert match_tags("Amazon Web Services") == ["aws"]
    assert match_tags("amazon   web\nservices") == ["aws"]


def test_no_duplicate_canonicals() -> None:
    tags = match_tags("k8s kubernetes Kubernetes node nodejs Node.js")
    assert len(tags) == len(set(tags))
    assert tags == ["kubernetes", "node.js"]


def test_all_keys_lowercase() -> None:
    assert all(k == k.lower() for k in TECH_TERMS)


def test_case_sensitive_plain_words() -> None:
    assert match_tags("react quickly to incidents") == []
    assert match_tags("We use React") == ["react"]
    assert match_tags("at the helm") == []
    assert match_tags("Helm charts") == ["helm"]
    assert match_tags("guard rails") == []


def test_ambiguous_spellings_dropped() -> None:
    assert match_tags("TS/SCI clearance") == []
    assert match_tags("worker node") == []
    assert match_tags("Node.js") == ["node.js"]


def test_synonyms_stay_case_insensitive() -> None:
    assert match_tags("AWS Lambda") == ["aws", "lambda"]
    assert match_tags("PySpark") == ["spark"]
    assert match_tags("reactjs") == ["react"]

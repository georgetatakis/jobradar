"""Technology tags matched against posting text from a fixed vocabulary (no LLM)."""

import re

MAX_TAGS = 10

# canonical lowercase tag -> extra spellings
TECH_TERMS: dict[str, tuple[str, ...]] = {
    # languages
    "python": (),
    "java": (),
    "javascript": ("js",),
    "typescript": (),
    "go": ("golang",),
    "rust": (),
    "ruby": (),
    "php": (),
    "kotlin": (),
    "scala": (),
    "c#": (),
    "c++": (),
    ".net": ("dotnet",),
    "asp.net": (),
    "sql": (),
    "bash": (),
    "perl": (),
    "elixir": (),
    # backend frameworks
    "django": (),
    "flask": (),
    "fastapi": (),
    "spring boot": ("springboot", "spring framework"),
    "rails": ("ruby on rails",),
    "laravel": (),
    "express.js": ("expressjs",),
    "node.js": ("nodejs",),
    "nestjs": ("nest.js",),
    "celery": (),
    "sqlalchemy": (),
    "pydantic": (),
    "pytest": (),
    "graphql": (),
    "grpc": (),
    "rest api": ("restful", "rest apis", "restful api", "restful apis"),
    # databases
    "postgresql": ("postgres",),
    "mysql": (),
    "mariadb": (),
    "sqlite": (),
    "sql server": ("mssql", "microsoft sql server"),
    "oracle": ("oracle db",),
    "mongodb": ("mongo",),
    "redis": (),
    "elasticsearch": ("opensearch",),
    "cassandra": (),
    "dynamodb": (),
    "nosql": (),
    "cockroachdb": (),
    "neo4j": (),
    # queues / streaming
    "kafka": ("apache kafka",),
    "rabbitmq": (),
    "sqs": ("amazon sqs",),
    "pubsub": ("pub/sub",),
    "kinesis": (),
    # cloud / infra
    "aws": ("amazon web services",),
    "gcp": ("google cloud",),
    "azure": ("microsoft azure",),
    "docker": (),
    "kubernetes": ("k8s",),
    "terraform": (),
    "ansible": (),
    "helm": (),
    "linux": (),
    "nginx": (),
    "jenkins": (),
    "github actions": (),
    "gitlab ci": (),
    "ci/cd": ("cicd",),
    "git": (),
    "lambda": ("aws lambda",),
    "s3": ("amazon s3",),
    "ec2": (),
    "prometheus": (),
    "grafana": (),
    "datadog": (),
    "opentelemetry": (),
    "serverless": (),
    # data tools
    "pandas": (),
    "numpy": (),
    "spark": ("apache spark", "pyspark"),
    "airflow": ("apache airflow",),
    "dbt": (),
    "snowflake": (),
    "bigquery": (),
    "redshift": (),
    "databricks": (),
    "hadoop": (),
    "flink": ("apache flink",),
    "etl": (),
    "tableau": (),
    "power bi": ("powerbi",),
    "looker": (),
    "scikit-learn": ("sklearn",),
    "pytorch": (),
    "tensorflow": (),
    "dagster": (),
    "prefect": (),
    # frontend
    "react": ("react.js", "reactjs"),
    "vue": ("vue.js", "vuejs"),
    "angular": ("angularjs",),
    "next.js": ("nextjs",),
    "tailwind": ("tailwind css", "tailwindcss"),
    "html": ("html5",),
    "css": ("css3",),
    "redux": (),
    # misc
    "microservices": (),
    "websockets": ("websocket",),
    "oauth": ("oauth2",),
    "jwt": (),
}

# Token chars include + # . so "java" misses "JavaScript" and ".net" matches ".NET".
_BEFORE = r"(?<![\w+#.])"
_AFTER = r"(?![\w+#]|\.\w)"


# Ordinary English words: the bare name matches only in this form; synonyms stay case-insensitive.
_CASE_SENSITIVE: dict[str, str] = {
    "go": "Go",
    "react": "React",
    "helm": "Helm",
    "rails": "Rails",
    "spark": "Spark",
    "lambda": "Lambda",
    "oracle": "Oracle",
}


def _spelling(s: str) -> str:
    return r"\s+".join(re.escape(part) for part in s.split())


def _compile(canonical: str, extras: tuple[str, ...]) -> re.Pattern[str]:
    # shortcut: a proper-form name at sentence start ("Go beyond...") still matches,
    # upgrade to a context check (neighbouring tech terms) if false positives show up.
    names = sorted((canonical, *extras), key=len, reverse=True)
    alts = [
        re.escape(_CASE_SENSITIVE[n])
        if n == canonical and n in _CASE_SENSITIVE
        else f"(?i:{_spelling(n)})"
        for n in names
    ]
    return re.compile(rf"{_BEFORE}(?:{'|'.join(alts)}){_AFTER}")


_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (tag, _compile(tag, extras)) for tag, extras in TECH_TERMS.items()
)


def match_tags(text: str) -> list[str]:
    """Canonical tags found in text, ordered by first appearance, at most 10."""
    found: list[tuple[int, str]] = []
    for tag, pattern in _PATTERNS:
        m = pattern.search(text)
        if m:
            found.append((m.start(), tag))
    found.sort()
    return [tag for _, tag in found[:MAX_TAGS]]

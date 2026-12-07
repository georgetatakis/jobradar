from pathlib import Path

import yaml
from pydantic import BaseModel, ValidationError

from jobradar.db.models import AtsType

# shortcut: path assumes the repo layout; the worker container (C6) will need it mounted or
# passed via --companies
DEFAULT_COMPANIES_PATH = Path(__file__).resolve().parents[2] / "config" / "companies.yaml"


class CompanyConfig(BaseModel):
    name: str
    ats_type: AtsType
    ats_slug: str
    active: bool = True


class CompaniesFile(BaseModel):
    companies: list[CompanyConfig]


def load_companies(path: Path) -> list[CompanyConfig]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        return CompaniesFile.model_validate(raw).companies
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"cannot read companies file {path}: {exc}") from exc
    except ValidationError as exc:
        raise ValueError(f"invalid companies file {path}: {exc}") from exc


DEFAULT_PROFILES_PATH = Path(__file__).resolve().parents[2] / "config" / "search_profiles.yaml"


class SearchProfileConfig(BaseModel):
    name: str
    active: bool = True
    keywords: list[str]
    exclude_keywords: list[str] = []
    seniority: list[str] = []
    workplace: list[str] = []
    min_salary: int | None = None  # stored only, the prefilter does not use it yet
    regions: list[str] = []
    max_years_experience: int | None = None


class ProfilesFile(BaseModel):
    profiles: list[SearchProfileConfig]


def load_search_profiles(path: Path) -> list[SearchProfileConfig]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        return ProfilesFile.model_validate(raw).profiles
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"cannot read profiles file {path}: {exc}") from exc
    except ValidationError as exc:
        raise ValueError(f"invalid profiles file {path}: {exc}") from exc

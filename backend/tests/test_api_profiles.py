import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.config import SearchProfileConfig
from jobradar.db.repositories import SearchProfileRepository

_PREFIX = "apitest-"


async def _add(session: AsyncSession, *profiles: SearchProfileConfig) -> None:
    repo = SearchProfileRepository(session)
    for p in profiles:
        await repo.upsert(p)
    await session.flush()


async def _mine(api_client: httpx.AsyncClient) -> list[dict[str, object]]:
    response = await api_client.get("/search-profiles")
    assert response.status_code == 200
    return [p for p in response.json() if str(p["name"]).startswith(_PREFIX)]


async def test_profile_shape(api_client: httpx.AsyncClient, session: AsyncSession) -> None:
    await _add(
        session,
        SearchProfileConfig(
            name=f"{_PREFIX}one",
            keywords=["python", "sql"],
            exclude_keywords=["senior"],
            seniority=["junior"],
            workplace=["remote"],
            min_salary=50000,
            regions=["US"],
            max_years_experience=2,
        ),
    )
    (profile,) = await _mine(api_client)
    updated_at = profile.pop("updated_at")
    assert isinstance(updated_at, str) and updated_at.endswith("Z")
    assert profile == {
        "id": profile["id"],
        "name": f"{_PREFIX}one",
        "active": True,
        "keywords": ["python", "sql"],
        "exclude_keywords": ["senior"],
        "seniority": ["junior"],
        "workplace": ["remote"],
        "min_salary": 50000,
        "regions": ["US"],
        "max_years_experience": 2,
    }


async def test_profiles_ordered_by_name_and_inactive_included(
    api_client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _add(
        session,
        SearchProfileConfig(name=f"{_PREFIX}b", keywords=["x"], active=False),
        SearchProfileConfig(name=f"{_PREFIX}a", keywords=["y"]),
    )
    mine = await _mine(api_client)
    assert [(p["name"], p["active"]) for p in mine] == [
        (f"{_PREFIX}a", True),
        (f"{_PREFIX}b", False),
    ]


async def test_profiles_are_read_only(api_client: httpx.AsyncClient) -> None:
    assert (await api_client.post("/search-profiles", json={})).status_code == 405
    assert (await api_client.put("/search-profiles", json={})).status_code == 405

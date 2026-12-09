from fastapi import APIRouter

from jobradar.api.deps import SessionDep
from jobradar.db.repositories import SearchProfileOut, SearchProfileRepository

router = APIRouter(tags=["search-profiles"])


@router.get("/search-profiles")
async def list_profiles(session: SessionDep) -> list[SearchProfileOut]:
    return await SearchProfileRepository(session).list_all()
